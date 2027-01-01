// 用 Node 內建的 SQLite 模擬 D1，檢查回報、合併、自動消失
import { DatabaseSync } from 'node:sqlite'; import test from 'node:test'; import assert from 'node:assert/strict';
import { createHash } from 'node:crypto'; import worker, { testOwner, handle, sweep, KINDS, cellOf } from './src/index.js';
const sq = new DatabaseSync(':memory:');
const stmt = (q, v = []) => ({ bind: (...a) => stmt(q, a), args: () => /\?1/.test(q) ? v : v, run: async () => sq.prepare(q).run(...v), first: async () => sq.prepare(q).get(...v) ?? null, all: async () => ({ results: sq.prepare(q).all(...v) }), go() { return /^SELECT/.test(q) ? { results: sq.prepare(q).all(...v) } : (sq.prepare(q).run(...v), { results: [] }); } });
const DB = { prepare: q => stmt(q), batch: async l => l.map(s => s.go()) };
const A = 'aaaaaaaaaaaaaaaa', B = 'bbbbbbbbbbbbbbbb', C = 'cccccccccccccccc', T = Date.UTC(2027, 0, 2, 4), M = 6e4;
const post = (p, b, t) => handle(new Request('https://x.dev' + p, { method: 'POST', body: JSON.stringify(b) }), DB, t), near = async (x, y, t, v = 3) => (await handle(new Request('https://x.dev/near?c=' + cellOf(x, y) + '&v=' + v), DB, t))[1];
const at = { x: 121.5432, y: 25.0333 };
test('事故 45 分鐘自動消失，按還在會延長，最多 3 小時', async () => {
  const [s, r] = await post('/event', { who: A, kind: 'crash', ...at, head: 90 }, T); assert.equal(s, 200);
  assert.equal((await near(at.x, at.y, T + 44 * M)).events.length, 1); assert.equal((await near(at.x, at.y, T + 46 * M)).events.length, 0);
  let t = T; for (let i = 0; i < 8; i++) { t += 40 * M; await post('/vote', { who: B, id: r.id, still: true }, t); }
  assert.equal((await near(at.x, at.y, T + 179 * M)).events.length, 1); assert.equal((await near(at.x, at.y, T + 181 * M)).events.length, 0);
});
test('同一地點重複回報會合併；回報者一次、其他人兩次可消除', async () => {
  const t = T + 1e9, a = (await post('/event', { who: A, kind: 'work', ...at, head: 90 }, t))[1], b = (await post('/event', { who: B, kind: 'work', x: at.x + .0005, y: at.y, head: 100 }, t + M))[1];
  assert.equal(b.id, a.id); assert.equal((await post('/event', { who: B, kind: 'work', ...at, head: 270 }, t))[1].merged, undefined);
  assert.equal((await post('/vote', { who: B, id: a.id }, t + 2 * M))[1].gone, false); assert.equal((await post('/vote', { who: B, id: a.id }, t + 3 * M))[1].gone, false); assert.equal((await post('/vote', { who: C, id: a.id }, t + 4 * M))[1].gone, true);
  const d = (await post('/event', { who: A, kind: 'jam', ...at }, t))[1]; assert.equal((await post('/vote', { who: A, id: d.id }, t + M))[1].gone, true);
});
test('變燈回報：別人看得到，可撤回，30 天後清除', async () => {
  const k = '121.5432,25.0333,2', t = T + 2e9; assert.equal((await post('/lamp', { who: A, k, c: 'g', t: t + 23000, src: 's' }, t))[0], 200);
  const got = (await near(at.x, at.y, t + 9000)).lamps; assert.deepEqual([got.length, got[0].t, got[0].src], [1, t + 23000, 's']); assert.equal('who' in got[0], false);
  await post('/undo', { who: B, k }, t); assert.equal((await near(at.x, at.y, t)).lamps.length, 1); await post('/undo', { who: A, k }, t); assert.equal((await near(at.x, at.y, t)).lamps.length, 0);
  await post('/lamp', { who: A, k, c: 'r', t }, t); await sweep(DB, t + 31 * 864e5); assert.equal(sq.prepare('SELECT COUNT(*) n FROM lamp').get().n, 0);
});
test('拒絕不合理的內容、過量與別的網站', async () => {
  const t = T + 3e9; for (const [p, b] of [['/event', { who: A, kind: 'toString', ...at }], ['/event', { who: A, kind: 'crash', x: 139, y: 35 }], ['/lamp', { who: A, k: "1' OR 1", c: 'g', t }], ['/lamp', { who: A, k: '121.5432,25.0333,2', c: 'g', t: t + 9e6 }], ['/lamp', { who: 'x', k: '', c: 'g', t }]]) assert.equal((await post(p, b, t))[0], 400);
  let last; for (let i = 0; i < 61; i++) last = (await post('/vote', { who: 'dddddddddddddddd', id: crypto.randomUUID() }, t))[0]; assert.equal(last, 429);
  const r = await worker.fetch(new Request('https://x.dev/event', { method: 'POST', headers: { Origin: 'https://evil.example' }, body: '{}' }), { DB }); assert.equal(r.status, 403);
});
test('短網址只還原 Google 與 Apple 地圖', async () => {
  const real = globalThis.fetch, asked = []; globalThis.fetch = async u => { asked.push(u); return new Response(null, { status: 302, headers: { Location: u.includes('bad') ? 'https://evil.example/' : 'https://www.google.com/maps/dir/A/B' } }); };
  const go = async u => (await handle(new Request('https://x.dev/open?u=' + encodeURIComponent(u)), DB))[0];
  assert.deepEqual([await go('https://maps.app.goo.gl/abc'), await go('https://maps.app.goo.gl/bad'), await go('http://169.254.169.254/'), await go('https://maps.app.goo.gl.evil.example/x')], [200, 400, 400, 400]); assert.equal(asked.length, 2); globalThis.fetch = real;
});
test('回報問題：只有站長能讀和刪除，有次數上限，180 天後清除', async () => {
  const key = 'ab'.repeat(16), t = T + 4e9; testOwner(createHash('sha256').update(key).digest('hex'));
  assert.equal((await post('/note', { who: A, kind: 'park', body: '收費改了', x: 121.3, y: 25, ver: '22' }, t))[0], 200); assert.equal((await post('/note', { who: A, kind: 'x', body: '收費改了' }, t))[0], 400); assert.equal((await post('/note', { who: A, kind: 'idea', body: ' ' }, t))[0], 400);
  for (const k of [undefined, '', 'cd'.repeat(16)]) assert.equal((await post('/notes', { who: A, key: k }, t))[0], 403);
  const got = (await post('/notes', { who: B, key }, t))[1].notes; assert.deepEqual([got.length, got[0].body, 'who' in got[0]], [1, '收費改了', false]); assert.equal((await post('/notes', { who: B, key, done: got[0].id }, t))[1].notes.length, 0);
  let last; for (let i = 0; i < 6; i++) last = (await post('/note', { who: C, kind: 'idea', body: '建議' }, t))[0]; assert.equal(last, 429); await sweep(DB, t + 181 * 864e5); assert.equal(sq.prepare('SELECT COUNT(*) n FROM note').get().n, 0);
});
const D = 'dddddddddddddddd', H = 60 * M, DAY = 24 * H, seen = async (t, v) => (await near(at.x, at.y, t, v)).events.filter(e => e.ends > t);
test('臨時測速：沒人證實 30 分鐘消失，有人證實後每次延長 45 分鐘，最多 4 小時', async () => {
  const t = T + 5e9, a = (await post('/event', { who: A, kind: 'trap', ...at, head: 90 }, t))[1]; assert.equal(a.ends, t + 30 * M);
  assert.equal((await seen(t + 29 * M)).length, 1); assert.equal((await seen(t + 31 * M)).length, 0);
  const u = t + DAY, b = (await post('/event', { who: A, kind: 'trap', ...at, head: 90 }, u))[1]; assert.equal((await post('/vote', { who: A, id: b.id, still: true }, u + M))[1].yes, 1);   // 自己再按一次不算證實
  const c = (await post('/event', { who: B, kind: 'trap', x: at.x + .002, y: at.y, head: 95 }, u + 20 * M))[1]; assert.deepEqual([c.id, c.yes, c.ends], [b.id, 2, u + 65 * M]);
  let w = u; for (let i = 0; i < 7; i++) { w += 40 * M; if (w < u + 4 * H) await post('/vote', { who: C, id: b.id, still: true }, w); }
  assert.equal((await seen(u + 239 * M)).length, 1); assert.equal((await seen(u + 241 * M)).length, 0);
});
test('臨時測速取消：一人通報只要一人說沒有；證實過要兩人，第一人說沒有後只再留 10 分鐘', async () => {
  const t = T + 6e9, a = (await post('/event', { who: A, kind: 'trap', ...at }, t))[1]; assert.equal((await post('/vote', { who: B, id: a.id }, t + M))[1].gone, true); assert.equal((await seen(t + M)).length, 0);
  const b = (await post('/event', { who: A, kind: 'trap', ...at }, t + 2 * M))[1]; await post('/vote', { who: B, id: b.id, still: true }, t + 3 * M);
  const one = (await post('/vote', { who: A, id: b.id }, t + 4 * M))[1]; assert.deepEqual([one.gone, one.left, one.ends], [false, 1, t + 14 * M]); assert.equal((await seen(t + 5 * M))[0].no, 1);
  const back = (await post('/vote', { who: C, id: b.id, still: true }, t + 6 * M))[1]; assert.equal(back.ends, t + 51 * M); assert.equal((await seen(t + 6 * M))[0].no, 0);
  await post('/vote', { who: B, id: b.id }, t + 7 * M); assert.equal((await post('/vote', { who: B, id: b.id }, t + 8 * M))[1].gone, false); assert.equal((await post('/vote', { who: D, id: b.id }, t + 8 * M))[1].gone, true);
});
test('固定測速：沒人證實 14 天，證實後 180 天；取消的票不會因為每日清理而消失', async () => {
  const t = T + 7e9, a = (await post('/event', { who: A, kind: 'cam', ...at, head: 90 }, t))[1]; assert.equal(a.ends, t + 14 * DAY);
  assert.equal((await post('/vote', { who: B, id: a.id, still: true }, t + DAY))[1].ends, t + 181 * DAY); await post('/vote', { who: A, id: a.id }, t + 2 * DAY); await post('/vote', { who: C, id: a.id }, t + 3 * DAY);
  await sweep(DB, t + 20 * DAY); assert.equal((await seen(t + 20 * DAY))[0].no, 2); assert.equal((await post('/vote', { who: D, id: a.id }, t + 20 * DAY))[1].gone, true);
  await sweep(DB, t + 22 * DAY); assert.equal(sq.prepare('SELECT (SELECT COUNT(*) FROM gone WHERE id = ?) + (SELECT COUNT(*) FROM sure WHERE id = ?) n').get(a.id, a.id).n, 0);
});
test('舊版網頁看不到新種類；對向分開；回報者可收回；新通報有次數上限', async () => {
  const t = T + 9e9, E = 'eeeeeeeeeeeeeeee', a = (await post('/event', { who: E, kind: 'trap', ...at, head: 90 }, t))[1]; await post('/event', { who: E, kind: 'crash', ...at, head: 90 }, t);
  assert.deepEqual((await seen(t, 2)).map(e => e.kind), ['crash']); assert.equal((await seen(t)).length, 2); assert.equal((await post('/event', { who: B, kind: 'trap', ...at, head: 270 }, t))[1].merged, undefined);
  assert.equal((await post('/vote', { who: E, id: a.id }, t))[1].gone, true); let last; for (let i = 0; i < 6; i++) last = (await post('/event', { who: E, kind: 'jam', x: at.x + .01 * (i + 1), y: at.y }, t))[0]; assert.equal(last, 429);
});
