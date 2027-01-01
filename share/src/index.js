// 導航地圖的共用回報：紅綠燈變換時刻與路況事件。不收帳號、不存 IP、不存行車軌跡。
const ORIGINS = ['https://rahung527.github.io'];   // 只接受自己的網頁
const MIN = 60e3, HOUR = 60 * MIN, DAY = 24 * HOUR;
// 種類：[自動消失時間, 從第一次回報算起的上限, 同一件事的距離（公尺）, 只有一人回報時的消失時間, 已有人證實時要幾個人說沒有, 只有一人回報時要幾個人說沒有]
// trap 臨時測速：沒人再確認就很快消失，避免把昨天的當成今天的；cam 固定測速：不會自己撤走，所以留得久，但沒人證實的 14 天後消失
export const KINDS = { trap: [45 * MIN, 4 * HOUR, 300, 30 * MIN, 2, 1], cam: [180 * DAY, Infinity, 150, 14 * DAY, 3, 2], crash: [45 * MIN, 3 * HOUR], broke: [45 * MIN, 3 * HOUR], jam: [30 * MIN, 3 * HOUR], flood: [2 * HOUR, 12 * HOUR], closed: [4 * HOUR, DAY], work: [12 * HOUR, DAY] };
const KEEP = 30 * DAY, NEWER = ['trap', 'cam'], DOUBT = 10 * MIN;   // NEWER：舊版網頁不認得，所以只給有註明 v=3 的網頁
const SETUP = [
  'CREATE TABLE IF NOT EXISTS lamp (cell TEXT NOT NULL, k TEXT NOT NULL, c TEXT NOT NULL, t INTEGER NOT NULL, src TEXT NOT NULL, who TEXT NOT NULL, at INTEGER NOT NULL)',
  'CREATE INDEX IF NOT EXISTS lamp_cell ON lamp (cell, at)', 'CREATE INDEX IF NOT EXISTS lamp_at ON lamp (at)',
  'CREATE TABLE IF NOT EXISTS event (id TEXT PRIMARY KEY, cell TEXT NOT NULL, kind TEXT NOT NULL, x REAL NOT NULL, y REAL NOT NULL, head INTEGER NOT NULL, who TEXT NOT NULL, born INTEGER NOT NULL, seen INTEGER NOT NULL, ends INTEGER NOT NULL, yes INTEGER NOT NULL DEFAULT 1)',
  'CREATE INDEX IF NOT EXISTS event_cell ON event (cell, ends)', 'CREATE INDEX IF NOT EXISTS event_ends ON event (ends)',
  'CREATE TABLE IF NOT EXISTS gone (id TEXT NOT NULL, who TEXT NOT NULL, at INTEGER NOT NULL, PRIMARY KEY (id, who))',
  'CREATE TABLE IF NOT EXISTS sure (id TEXT NOT NULL, who TEXT NOT NULL, at INTEGER NOT NULL, PRIMARY KEY (id, who))',
  'CREATE TABLE IF NOT EXISTS used (who TEXT NOT NULL, slot INTEGER NOT NULL, n INTEGER NOT NULL, PRIMARY KEY (who, slot))',
  'CREATE TABLE IF NOT EXISTS note (id TEXT PRIMARY KEY, kind TEXT NOT NULL, body TEXT NOT NULL, x REAL, y REAL, ver TEXT NOT NULL, dev TEXT NOT NULL, at INTEGER NOT NULL)'];
export const NOTES = { place: '店家或地點', route: '路線或路標', park: '停車場', cam: '監視器', idea: '功能建議', other: '其他' }, NOTE_KEEP = 180 * DAY;
const BOX = '4b5e66b0d7b0bd127b4d93316ddea4fc1536c369cd6986db6c011a02a0c17ee2';   // 站長代碼的雜湊值；代碼本身不在這裡，用它推不回去
const owner = async k => ok(k, /^[0-9a-f]{32}$/) && [...new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(k)))].map(x => x.toString(16).padStart(2, '0')).join('') === (owner.test || BOX);
export const testOwner = h => { owner.test = h; };
let ready = null;
const setup = db => ready ||= db.batch(SETUP.map(q => db.prepare(q))).catch(e => { ready = null; throw e; });

const inTaiwan = (x, y) => x > 118 && x < 122.2 && y > 21.7 && y < 26.5;
export const cellOf = (x, y) => Math.floor(x * 50 + 1e-6) + '_' + Math.floor(y * 50 + 1e-6);   // 約 2 公里一格
const far = (a, b) => Math.hypot((a[0] - b[0]) * 101000, (a[1] - b[1]) * 110700);
const ok = (v, re) => typeof v === 'string' && re.test(v);

async function allow(db, who, max, now) {   // 每個隨機代碼每 10 分鐘的上限
  const slot = Math.floor(now / (10 * MIN));
  const r = await db.prepare('INSERT INTO used (who, slot, n) VALUES (?1, ?2, 1) ON CONFLICT (who, slot) DO UPDATE SET n = n + 1 RETURNING n').bind(who, slot).first();
  return r.n <= max;
}

export async function handle(req, db, now = Date.now()) {
  const url = new URL(req.url), path = url.pathname;
  if (req.method === 'GET' && path === '/') return [200, { ok: true, name: 'navigation-share', v: 3 }];
  if (req.method === 'GET' && path === '/open') return openShort(url.searchParams.get('u') || '');
  await setup(db);
  if (req.method === 'GET' && path === '/near') {
    const cells = (url.searchParams.get('c') || '').split(',').filter(c => /^\d{4}_\d{4}$/.test(c)).slice(0, 12), since = Math.max(0, +url.searchParams.get('since') || 0);
    if (!cells.length) return [400, { error: 'cells' }];
    const q = cells.map(() => '?').join(',');
    const [lamps, events] = await db.batch([
      db.prepare(`SELECT k, c, t, src, at FROM lamp WHERE cell IN (${q}) AND at > ? ORDER BY at DESC LIMIT 3000`).bind(...cells, Math.max(since - 1, now - KEEP)),
      db.prepare(`SELECT id, kind, x, y, head, born, seen, ends, yes, (SELECT COUNT(*) FROM gone WHERE gone.id = event.id) AS no FROM event WHERE cell IN (${q}) AND ends > ?${url.searchParams.get('v') >= 3 ? '' : ` AND kind NOT IN ('${NEWER.join("','")}')`} ORDER BY seen DESC LIMIT 300`).bind(...cells, now)]);
    return [200, { now, lamps: lamps.results, events: events.results }];
  }
  if (req.method !== 'POST') return [404, { error: 'path' }];
  const raw = await req.text(); if (raw.length > 2000) return [413, { error: 'size' }];
  let b; try { b = JSON.parse(raw); } catch { return [400, { error: 'json' }]; }
  if (!b || !ok(b.who, /^[a-z0-9]{12,32}$/)) return [400, { error: 'who' }];
  if (!await allow(db, b.who, 60, now)) return [429, { error: 'busy' }];

  if (path === '/note') {   // 回報問題：只有站長看得到。一個隨機代碼每 10 分鐘最多 5 則，總數最多 3000 則
    const body = typeof b.body === 'string' ? b.body.trim().slice(0, 500) : ''; if (!Object.hasOwn(NOTES, b.kind) || body.length < 2) return [400, { error: 'note' }];
    if (!await allow(db, b.who + ':note', 5, now) || (await db.prepare('SELECT COUNT(*) AS n FROM note').first()).n >= 3000) return [429, { error: 'busy' }];
    const at = Number.isFinite(b.x) && Number.isFinite(b.y) && inTaiwan(b.x, b.y) ? [+b.x.toFixed(4), +b.y.toFixed(4)] : [null, null], id = crypto.randomUUID();
    await db.prepare('INSERT INTO note (id, kind, body, x, y, ver, dev, at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)').bind(id, b.kind, body, ...at, String(b.ver || '').slice(0, 20), String(b.dev || '').slice(0, 20), now).run();
    return [200, { ok: true }];
  }
  if (path === '/notes') {   // 站長讀取與刪除
    if (!await owner(b.key)) return [403, { error: 'owner' }];
    if (ok(b.done, /^[0-9a-f-]{36}$/)) await db.prepare('DELETE FROM note WHERE id = ?').bind(b.done).run();
    return [200, { now, notes: (await db.prepare('SELECT id, kind, body, x, y, ver, dev, at FROM note ORDER BY at DESC LIMIT 200').all()).results }];
  }
  if (path === '/lamp') {   // k：路口與方向；c：g 變綠、r 變紅；t：變換時刻（可以是未來，來自「現在剩幾秒」）
    const m = ok(b.k, /^\d{3}\.\d{4},\d{2}\.\d{4},[0-7]$/) && b.k.split(',').map(Number);
    if (!m || !inTaiwan(m[0], m[1]) || !/^[gr]$/.test(b.c) || !Number.isFinite(b.t) || b.t < now - 10 * MIN || b.t > now + 5 * MIN) return [400, { error: 'lamp' }];
    await db.prepare('INSERT INTO lamp (cell, k, c, t, src, who, at) VALUES (?, ?, ?, ?, ?, ?, ?)').bind(cellOf(m[0], m[1]), b.k, b.c, Math.round(b.t), b.src === 's' ? 's' : 'b', b.who, now).run();
    return [200, { ok: true, now }];
  }
  if (path === '/undo') {   // 刪掉自己剛才按錯的一筆
    if (!ok(b.k, /^[\d.,]{18,22}$/)) return [400, { error: 'undo' }];
    await db.prepare('DELETE FROM lamp WHERE rowid IN (SELECT rowid FROM lamp WHERE who = ? AND k = ? AND at > ? ORDER BY at DESC LIMIT 1)').bind(b.who, b.k, now - 10 * MIN).run();
    return [200, { ok: true }];
  }
  if (path === '/event') {
    const life = Object.hasOwn(KINDS, b.kind) && KINDS[b.kind];
    if (!life || !Number.isFinite(b.x) || !Number.isFinite(b.y) || !inTaiwan(b.x, b.y)) return [400, { error: 'event' }];
    const x = +b.x.toFixed(5), y = +b.y.toFixed(5), head = Number.isFinite(b.head) ? ((Math.round(b.head) % 360) + 360) % 360 : -1;
    // 附近已經有人回報同一件事，就當作「還在」
    const cells = [...new Set([-.002, 0, .002].flatMap(i => [-.002, 0, .002].map(j => cellOf(x + i, y + j))))];
    const { results } = await db.prepare(`SELECT * FROM event WHERE cell IN (${cells.map(() => '?').join(',')}) AND ends > ? AND kind = ?`).bind(...cells, now, b.kind).all();
    const turn = (p, q) => p < 0 || q < 0 ? 0 : Math.abs(((p - q) % 360 + 540) % 360 - 180);
    const same = results.find(e => far([e.x, e.y], [x, y]) < (life[2] || 150) && turn(e.head, head) < 60);
    if (same) return still(db, same, b.who, now);
    // 防灌水：一個代碼 10 分鐘最多 6 件新通報，一格最多 60 件
    if (!await allow(db, b.who + ':ev', 6, now) || (await db.prepare('SELECT COUNT(*) AS n FROM event WHERE cell = ? AND ends > ?').bind(cellOf(x, y), now).first()).n >= 60) return [429, { error: 'busy' }];
    const ends = now + (life[3] || life[0]), id = crypto.randomUUID();
    await db.prepare('INSERT INTO event (id, cell, kind, x, y, head, who, born, seen, ends) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)').bind(id, cellOf(x, y), b.kind, x, y, head, b.who, now, now, ends).run();
    await db.prepare('INSERT OR REPLACE INTO sure (id, who, at) VALUES (?, ?, ?)').bind(id, b.who, now).run();
    return [200, { ok: true, id, ends, yes: 1 }];
  }
  if (path === '/vote') {
    if (!ok(b.id, /^[0-9a-f-]{36}$/)) return [400, { error: 'vote' }];
    const e = await db.prepare('SELECT * FROM event WHERE id = ? AND ends > ?').bind(b.id, now).first(); if (!e) return [200, { ok: true, gone: true }];
    if (b.still) return still(db, e, b.who, now);
    await db.prepare('INSERT OR IGNORE INTO gone (id, who, at) VALUES (?, ?, ?)').bind(e.id, b.who, now).run();
    const { n } = await db.prepare('SELECT COUNT(*) AS n FROM gone WHERE id = ?').bind(e.id).first();
    // 還沒有別人證實時，回報的人可以自己收回；有人證實過，就和別人一樣算一票
    const life = KINDS[e.kind] || KINDS.jam, want = e.yes > 1 ? life[4] || 2 : life[5] || 2, gone = e.who === b.who && e.yes < 2 || n >= want;
    const ends = gone ? now : e.kind === 'trap' ? Math.min(e.ends, now + DOUBT) : e.ends;   // 臨時測速有人說沒看到，就只再留 10 分鐘，除非又有人說還在
    if (ends !== e.ends) await db.prepare('UPDATE event SET ends = ? WHERE id = ?').bind(ends, e.id).run();
    return [200, { ok: true, gone, ends, left: Math.max(0, want - n) }];
  }
  return [404, { error: 'path' }];
}
const SHORT = /^https:\/\/(maps\.app\.goo\.gl|goo\.gl\/maps|maps\.apple)\/[\w\-./?=&%]{1,200}$/, LONG = /^https:\/\/((www\.|maps\.)?google\.[a-z.]{2,6}\/maps|maps\.google\.[a-z.]{2,6}\/|maps\.apple\.com\/)/;
async function openShort(u) {   // 地圖短網址還原成長網址，只接受 Google 與 Apple 地圖
  for (let i = 0; i < 4 && SHORT.test(u); i++) { const r = await fetch(u, { redirect: 'manual' }), to = r.headers.get('Location'); if (!to) break; u = new URL(to, u).href; }
  return LONG.test(u) ? [200, { url: u }] : [400, { error: 'short' }];
}
async function still(db, e, who, now) {   // 「還在」：同一個人說很多次只算一人；先前說「沒有」的票作廢
  await db.batch([db.prepare('DELETE FROM gone WHERE id = ?').bind(e.id), db.prepare('INSERT OR REPLACE INTO sure (id, who, at) VALUES (?, ?, ?)').bind(e.id, who, now)]);
  const yes = Math.max(e.yes, (await db.prepare('SELECT COUNT(*) AS n FROM sure WHERE id = ?').bind(e.id).first()).n);
  const [life, most, , one] = KINDS[e.kind], ends = Math.min(Math.max(e.ends, now + (yes > 1 ? life : one || life)), e.born + most);
  await db.prepare('UPDATE event SET seen = ?, ends = ?, yes = ? WHERE id = ?').bind(now, ends, yes, e.id).run();
  return [200, { ok: true, id: e.id, ends, yes, merged: true }];
}
export async function sweep(db, now = Date.now()) {   // 每天清掉過期資料
  await setup(db);
  await db.batch([db.prepare('DELETE FROM lamp WHERE at < ?').bind(now - KEEP), db.prepare('DELETE FROM note WHERE at < ?').bind(now - NOTE_KEEP), db.prepare('DELETE FROM event WHERE ends < ?').bind(now - DAY), db.prepare('DELETE FROM gone WHERE id NOT IN (SELECT id FROM event)'), db.prepare('DELETE FROM sure WHERE id NOT IN (SELECT id FROM event)'), db.prepare('DELETE FROM used WHERE slot < ?').bind(Math.floor((now - HOUR) / (10 * MIN)))]);
}

export default {
  async fetch(req, env) {
    const from = req.headers.get('Origin') || '', mine = ORIGINS.includes(from);
    const head = { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store', 'Access-Control-Allow-Origin': mine ? from : ORIGINS[0], 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS', 'Access-Control-Allow-Headers': 'Content-Type', 'Access-Control-Max-Age': '86400', Vary: 'Origin' };
    if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: head });
    if (req.method === 'POST' && !mine) return new Response('{"error":"origin"}', { status: 403, headers: head });
    try { const [status, body] = await handle(req, env.DB); return new Response(JSON.stringify(body), { status, headers: head }); }
    catch (e) { console.error(e); return new Response('{"error":"server"}', { status: 500, headers: head }); }
  },
  async scheduled(_, env) { await sweep(env.DB); }
};
