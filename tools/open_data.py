"""把台北市號誌時制與台鐵時刻表整理成網頁能直接讀的小檔。由 .github/workflows/open-data.yml 每天執行。
用法：python3 tools/open_data.py <下載資料夾> <輸出資料夾>"""
import csv, heapq, json, math, os, sys
src, out = sys.argv[1], sys.argv[2]; here = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.makedirs(out, exist_ok=True)
read = lambda f: json.load(open(os.path.join(src, f), encoding='utf-8-sig'))
def save(f, d): json.dump(d, open(os.path.join(out, f), 'w', encoding='utf8'), ensure_ascii=False, separators=(',', ':')); print(f, os.path.getsize(os.path.join(out, f)))
dist = lambda a, b: math.hypot((a[0] - b[0]) * 101000, (a[1] - b[1]) * 110700)

def taipei():
    """每個路口：座標、每天的時段表（週一到週日）、各時制的週期、時差、每個時相的綠、黃、全紅秒數"""
    seq = 'planid（SeqNo）'; plans, tables, when = {}, {}, ''
    for x in read('plan.json'): plans.setdefault(x['icid'], {})[str(x[seq])] = x; when = max(when, x['InfoTime'][:10])
    for x in read('plan_table.json'): tables.setdefault(x['icid'], {})[int(x['segmenttype'])] = [[int(s['time'][:2]) * 60 + int(s['time'][2:]), str(s[seq])] for s in x['subsegment']]
    res = []
    for r in csv.DictReader(open(os.path.join(src, 'junctions.csv'), encoding='utf-8-sig')):
        i = r['icid']
        try: p = [round(float(r['經度']), 5), round(float(r['緯度']), 5)]
        except ValueError: continue
        if i not in plans or not all(d in tables.get(i, {}) for d in range(1, 8)) or not 121.3 < p[0] < 121.8: continue
        days, kinds = [], []   # 一樣的日子只存一次
        for d in range(1, 8):
            t = []
            for m, n in sorted(tables[i][d]):
                if not t or t[-1][1] != n: t.append([m, n])
            if t not in kinds: kinds.append(t)
            days.append(kinds.index(t))
        use = {}
        for n in {n for t in kinds for _, n in t}:
            x = plans[i].get(n)
            if not x: continue
            ph = [[s['green'], s['yellow'], s['allred']] for s in x['subplan']]; C = x['cycletime']
            if 30 <= C <= 300 and sum(map(sum, ph)) == C and len(ph) > 1: use[n] = [C, x['offset'] % C, [v for s in ph for v in s]]
        if use: res.append([*p, days, kinds, use])
    assert len(res) > 1500, len(res); save('lamps.json', {'date': when, 'junctions': res})

def rail():
    """每個台鐵平交道：今天與明天的預估列車通過時刻（分鐘）。停靠站之間依距離內插，不含誤點、貨車與回送車"""
    st = {}
    for s in read('stations.json'):
        try: y, x = map(float, s['gps'].replace(',', ' ').split()); st[s['stationCode']] = (x, y)
        except (ValueError, KeyError): pass
    runs = {}
    for f in ('tra0.json', 'tra1.json'):
        if os.path.exists(os.path.join(src, f)):
            d = read(f); runs[f] = [[(i['Station'], i['ARRTime'], i['DEPTime']) for i in sorted(t['TimeInfos'], key=lambda i: int(i['Order']))] for t in d['TrainInfos']]
    near = {}
    for t in (t for r in runs.values() for t in r):
        for a, b in zip(t, t[1:]):
            if a[0] in st and b[0] in st and a[0] != b[0]: d = dist(st[a[0]], st[b[0]]); near.setdefault(a[0], {})[b[0]] = d; near.setdefault(b[0], {})[a[0]] = d
    def path(a, b, skip=False, most=1e9):
        best, q = {a: 0}, [(0, a, (a,))]
        while q:
            d, u, way = heapq.heappop(q)
            if u == b: return d, way
            if d > best.get(u, 1e9): continue
            for v, w in net[u].items():
                if skip and u == a and v == b: continue
                n = d + w
                if n <= most and n < best.get(v, 1e9): best[v] = n; heapq.heappush(q, (n, v, way + (v,)))
    net = near; edges = sorted({tuple(sorted((a, b))) for a in near for b in near[a]}, key=lambda e: -near[e[0]][e[1]])
    for a, b in edges:   # 快車跳過小站的長邊，改走中間各站
        if path(a, b, True, near[a][b] * 1.18 + 300): del near[a][b], near[b][a]
    seg = sorted({tuple(sorted((a, b))) for a in near for b in near[a]}); memo = {}
    xs = [p for p in json.load(open(os.path.join(here, 'cameras.json')))['points'] if p[0] == 'x']; on = {}; crossings = []
    for x in xs:   # 平交道落在哪兩站之間
        best = min(((dist(st[a], x[1:3]) + dist(st[b], x[1:3])) / max(dist(st[a], st[b]), 1), a, b) for a, b in seg if min(dist(st[a], x[1:3]), dist(st[b], x[1:3])) < 9000) if any(min(dist(st[a], x[1:3]), dist(st[b], x[1:3])) < 9000 for a, b in seg) else None
        if best and best[0] < 1.12: a, b = best[1:]; f = dist(st[a], x[1:3]); on.setdefault((a, b), []).append((len(crossings), f / (f + dist(st[b], x[1:3])))); crossings.append([x[1], x[2], [[] for _ in runs]])
    sec = lambda t: sum(int(v) * k for v, k in zip(t.split(':'), (3600, 60, 1)))
    for k, f in enumerate(runs):
        for t in runs[f]:
            add, last = 0, 0
            for a, b in zip(t, t[1:]):
                t0, t1 = sec(a[2]) + add, sec(b[1]) + add
                if t0 < last - 43200: add += 86400; t0 += 86400; t1 += 86400
                if t1 < t0 - 43200: t1 += 86400; add += 86400
                last = t1
                if a[0] not in st or b[0] not in st or t1 <= t0 or t1 - t0 > 7200: continue
                if (a[0], b[0]) not in memo: memo[a[0], b[0]] = path(a[0], b[0]) if a[0] in near else None
                if not memo[a[0], b[0]]: continue
                d, way = memo[a[0], b[0]]; at = 0
                for u, v in zip(way, way[1:]):
                    w = near[u][v]; key = tuple(sorted((u, v)))
                    for i, fr in on.get(key, ()): crossings[i][2][k].append(round((t0 + (t1 - t0) * (at + w * (fr if key[0] == u else 1 - fr)) / d) / 60))
                    at += w
    for c in crossings: c[2] = [sorted(l) for l in c[2]]
    crossings = [c for c in crossings if any(c[2])]; assert len(crossings) > 150, len(crossings)
    days = open(os.path.join(src, 'days.txt')).read().split()
    save('trains.json', {'days': days[:len(runs)], 'crossings': crossings})

bad = 0
for job in (taipei, rail):
    try: job()
    except Exception as e: bad += 1; print('失敗', job.__name__, repr(e))   # 一份失敗不影響另一份，網頁會沿用看得到的資料
sys.exit(bad == 2)
