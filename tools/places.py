"""把充電站、換電站與公廁整理成網頁能直接讀的小檔。由 open-data.yml 每天執行。
用法：python3 tools/places.py <下載資料夾> <輸出資料夾>"""
import collections, csv, glob, json, math, os, re, sys, time
src, out = sys.argv[1], sys.argv[2]; here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
today = time.strftime('%Y-%m-%d', time.gmtime(time.time() + 28800)); inside = lambda x, y: 118 < x < 122.3 and 21.7 < y < 26.5
dist = lambda a, b: math.hypot((a[0] - b[0]) * 101000, (a[1] - b[1]) * 110700)
def save(f, d): json.dump(d, open(os.path.join(out, f), 'w', encoding='utf8'), ensure_ascii=False, separators=(',', ':')); print(f, len(d['list']), os.path.getsize(os.path.join(out, f)))

def fnv(s):
    x = 2166136261
    for b in s.encode(): x = (x ^ b) * 16777619 & 0xffffffff
    return x % 4096
packs = {}
def door(addr):   # 用本站的門牌資料把地址換成座標；要同一條路、同一個區、同號才採用
    a = re.sub(r'\s|臺灣省', '', addr.replace('臺', '台')).translate(str.maketrans('０１２３４５６７８９', '0123456789'))
    m = re.match(r'^(?:\d{3,6})?(..[縣市])(.{1,3}?[區鄉鎮市])(?:.{1,3}?里)?(?:\d+鄰)?(.+?(?:路|街|大道)(?:[一二三四五六七八九十\d]+段)?)(\d+巷)?(\d+弄)?(\d+)(?:[-之](\d+))?號', a)
    if not m: return None
    city, area, road, lane, alley, no, sub = m.groups(); road = re.sub(r'(\d)段$', lambda q: '零一二三四五六七八九'[int(q[1])] + '段', road); k = fnv(road)
    if k not in packs:
        try: packs[k] = json.load(open(os.path.join(here, 'addr', f'{k}.json'), encoding='utf8'))
        except OSError: packs[k] = {}
    for name, (x, y, lanes) in packs[k].get(road, {}).items():
        if city in name and area in name:
            v = lanes.get((lane or '') + (alley or ''), [])
            for want in ([int(no) + int(sub) / 1000] if sub else []) + [int(no)]:
                for i in range(0, len(v), 3):
                    if abs(v[i] - want) < 1e-6: return (x + v[i + 1]) / 1e5, (y + v[i + 2]) / 1e5
    return None

def charge():
    """種類：c 汽車充電、m 機車充電、w 機車換電"""
    L, lost, moved = [], 0, 0
    for r in csv.DictReader(open(os.path.join(src, 'ev_taoyuan.csv'), encoding='utf-8-sig')):
        note = r['備註']; k = 'c' if r['類別'] == '汽車' else 'w' if '換電' in note else 'm'
        brand = ('Gogoro' if re.search('睿能|Gogoro', note) else '光陽' if '光陽' in note else '中華' if '中華' in note else '') if k != 'c' else ''
        try: p = float(r['經度']), float(r['緯度'])
        except ValueError: p = None
        q = door(r['地址'] if r['地址'].startswith(('桃園市', '3')) else '桃園市' + r['地址'])   # 公告座標有些寫錯，和門牌差 400 公尺以上就用門牌
        if q and (not p or dist(p, q) > 400): p = q; moved += 1
        if p and 120.95 < p[0] < 121.5 and 24.55 < p[1] < 25.15: L.append([r['名稱'], *p, r['地址'], k, brand, r['營業時間']])
        else: lost += 1
    for f, k in (('car', 'c'), ('moto', 'm'), ('swap', 'w')):
        for r in csv.DictReader(open(os.path.join(src, f'ev_taipei_{f}.csv'), encoding='cp950', errors='replace')):
            p = door(r['地址']); brand = {'Gogoro Network': 'Gogoro', '光捷': '光陽', '中華汽車': '中華'}.get(r['廠商'], r['廠商'])
            if p: L.append([r['名稱'], *p, r['地址'], k, brand, ''])
            else: lost += 1
    res, grid = [], collections.defaultdict(list)
    for n, x, y, a, k, b, h in L:
        if not inside(x, y): lost += 1; continue
        g = (int(x * 1000), int(y * 1000))
        if any(q[4] == k and (q[5] == b or not b or not q[5]) and dist(q[1:3], (x, y)) < 40 and (b or q[0] == n) for i in (-1, 0, 1) for j in (-1, 0, 1) for q in grid[g[0] + i, g[1] + j]): continue
        a = re.sub(r'^(\d{3,6})?(桃園市|臺北市|台北市)?', '', a); e = [n.strip(), round(x, 5), round(y, 5), a[:40], k, b, '' if re.fullmatch(r'(00:00\s*[-~]\s*24:00|24小時|-|)', h.strip()) else h.strip()[:30]]; res.append(e); grid[g].append(e)
    print('charge', len(L), '沒有座標', lost, '改用門牌', moved, collections.Counter(x[4] for x in res)); save('charge.json', {'date': today, 'list': res})

def city_toilets():   # 台北市有座標；新北市只有地址，用門牌資料換成座標
    old = None
    try: old = json.load(open(os.path.join(out, 'wc.json'), encoding='utf8'))
    except (OSError, ValueError): pass
    if old and not old.get('part'): print('wc 環境部讀不到，沿用上一次的全國資料', old.get('date')); return
    def read(f):
        try: b = open(os.path.join(src, f), 'rb').read()
        except OSError: return []
        for enc in ('utf-8-sig', 'cp950'):
            try: t = b.decode(enc); break
            except UnicodeDecodeError: t = b.decode('cp950', 'replace')
        q = list(csv.DictReader(t.splitlines())); print(f, len(q), '欄位', list(q[0])[:20] if q else ''); return q
    num = lambda v: float(v) if re.fullmatch(r'\s*-?[\d.]+\s*', v or '') else 0
    pick = lambda r, *ks: next((r[k] for k in r for w in ks if k and w in k and r[k]), '')
    res, seen, lost, part = [], {}, 0, []
    for f, city in (('wc_taipei.csv', '臺北市'), ('wc_ntpc.csv', '新北市')):
        n0 = len(res)
        for r in read(f):
            name, a, area = (pick(r, '公廁名稱', 'name').strip(), pick(r, '公廁地址', '地址', 'address').strip(), pick(r, '行政區', '鄉鎮', 'area', 'district').strip()); x, y = num(pick(r, '經度', 'longitude')), num(pick(r, '緯度', 'latitude'))
            p = (x, y) if inside(x, y) else door(a if a.startswith(city[1:]) or a.startswith(city) or a[:3].isdigit() else city + ('' if a.startswith(area) else area) + a)
            if not p: lost += 1; continue
            tags = ('a' if num(pick(r, '無障礙')) > 0 or '無障礙' in name else '') + ('b' if num(pick(r, '親子')) > 0 or '親子' in name else '')
            name = re.sub(r'[-－_（(\s]*(?:(?:B?\d+|[一二三四五六七八九十]+)[F樓])?[-－_（(\s]*(男|女|無障礙|親子|性別友善|混合|身障|殘障)[廁室]?所?.*$', '', name).strip() or '公廁'   # 同一處的男廁、女廁合成一筆
            k = (name, round(p[0] * 3000), round(p[1] * 3000)); e = seen.get(k)
            if not e: e = seen[k] = [name, round(p[0], 5), round(p[1], 5), a[:40], '']; res.append(e)
            e[4] = ''.join(c for c in 'ab' if c in e[4] + tags)
        if len(res) - n0 > 50: part.append(city)
    print('wc 各市資料', len(res), '找不到座標', lost, part)
    if part: save('wc.json', {'date': today, 'part': part, 'list': res})

def toilets():
    rows = []
    for f in glob.glob(os.path.join(src, 'wc*.json')):
        try: d = json.load(open(f, encoding='utf-8-sig'))
        except ValueError: continue
        rows += d if isinstance(d, list) else d.get('records', [])
    if len(rows) < 1000: return city_toilets()   # 環境部的公開代碼大家共用，當天次數用完就改用各市自己的資料
    by, res = collections.defaultdict(list), []
    for r in rows:
        try: x, y = float(r['longitude']), float(r['latitude'])
        except (ValueError, TypeError, KeyError): continue
        if not inside(x, y): continue
        name = re.sub(r'[-－_（(\s]*(?:\d+樓?)?(男|女|無障礙|親子|性別友善|混合|身障|殘障)[廁室]?所?.*$', '', r.get('name') or '').strip() or '公廁'; kinds = r.get('type') or ''; g = (round(x * 3000), round(y * 3000))
        e = next((e for e in by[g] if e[0] == name), None)
        if not e: e = [name, round(x, 5), round(y, 5), re.sub(r'^(\d{3,6})?', '', r.get('address') or '')[:40], '']; by[g].append(e); res.append(e)
        for w, c in (('無障礙', 'a'), ('親子', 'b')):
            if w in kinds and c not in e[4]: e[4] += c
    save('wc.json', {'date': today, 'list': res})
for f in (charge, toilets):
    try: f()
    except Exception as e: print(f.__name__, 'failed', repr(e))
