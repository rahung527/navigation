"""把警政署事故資料裡的「號誌種類」對到路網的路口，補上地圖社群還沒登記的紅綠燈。
用法：python3 tools/signals.py <signals.csv.gz> <路網 parquet（highway, geometry）> [road 資料夾；不給就只統計]
判斷方式：路口 30 公尺內、登記為岔路的事故，近兩年權重加倍；號誌票數要過六成，只有一件事故時不採用。"""
import collections, csv, glob, gzip, json, math, os, sys
import numpy as np, pyarrow.parquet as pq, shapely
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
SRC, NET = sys.argv[1:3]; OUT = sys.argv[3] if len(sys.argv) > 3 else None
KX, KY, G = 101000, 110700, .05
key = lambda p: (int(p[0] / G + 1e-9), int(p[1] / G + 1e-9)); rel = lambda p, K: [round((p[0] - K[0] * G) * 1e5), round((p[1] - K[1] * G) * 1e5)]
RANK = dict(trunk=5, primary=5, secondary=4, tertiary=3, unclassified=2, residential=1, living_street=1, trunk_link=3, primary_link=3, secondary_link=3, tertiary_link=2)
T = pq.read_table(NET, columns=['highway', 'geometry']); hw = T['highway'].to_pylist(); gm = T['geometry'].to_pylist()
arms = collections.Counter(); top = collections.defaultdict(list); osm = []
for h, b in zip(hw, gm):
    if h == 'traffic_signals': p = shapely.from_wkb(b); osm.append((p.x, p.y)) if p.geom_type == 'Point' else None; continue
    k = RANK.get(h)
    if not k: continue
    c = [(round(x, 6), round(y, 6)) for x, y in shapely.get_coordinates(shapely.from_wkb(b))]
    for i, p in enumerate(c): n = (i > 0) + (i < len(c) - 1); arms[p] += n; top[p].append((k, n))
N = [p for p, n in arms.items() if n >= 3]; XY = np.array(N) * (KX, KY); print('路口節點', len(N), '社群登記的號誌', len(osm))
def group(P, d):
    q = cKDTree(P).query_pairs(d, output_type='ndarray'); return connected_components(coo_matrix((np.ones(len(q)), (q[:, 0], q[:, 1])), (len(P),) * 2))[1]
# 分隔島道路的路口由好幾個節點組成：大路的節點 32 公尺內併成一個，小路口 12 公尺內才併
big = np.array([sum(n for k, n in top[p] if k >= 3) >= 3 or max(k for k, n in top[p]) >= 4 for p in N]); lab = group(XY, 12); tree = cKDTree(XY)
q = cKDTree(XY[big]).query_pairs(30, output_type='ndarray'); ib = np.flatnonzero(big)
a = cKDTree(XY).query_pairs(12, output_type='ndarray'); e = np.vstack([a, ib[q]]); lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(N),) * 2))[1]; J = lab.max() + 1; print('路口', J)
sig = np.zeros(J); non = np.zeros(J); fla = np.zeros(J); cnt = np.zeros(J, int)
rows = [r for r in csv.reader(gzip.open(SRC, 'rt', encoding='utf8')) if '岔路' in r[5] or r[5] == '圓環' or '交叉路口' in r[6]]
P = np.array([(float(r[1]) * KX, float(r[2]) * KY) for r in rows]); d, i = tree.query(P, distance_upper_bound=30); used = 0
for r, d1, i1 in zip(rows, d, i):
    if not np.isfinite(d1): continue
    n = int(r[7]); w = (2 if r[0] in ('114', '115') else 1) * (1 if d1 < 15 else .6) * (1 if '內' in r[6] else .7); j = lab[i1]; used += n; cnt[j] += n
    if r[3].startswith('行車管制'): sig[j] += w * n
    elif r[3].startswith('閃光'): fla[j] += w * n
    else: non[j] += w * n
print('岔路事故', len(rows), '對到路口', used)
rk = np.zeros(J); cen = np.zeros((J, 2)); num = np.zeros(J); np.add.at(num, lab, 1)
for p, l in zip(N, lab): rk[l] = max(rk[l], max(k for k, n in top[p]))
O = np.array(osm) * (KX, KY); dO, iO = tree.query(O, distance_upper_bound=45); has = np.zeros(J, bool); has[lab[iO[np.isfinite(dO)]]] = True
near = cKDTree(O).query(XY)[0]; mn = np.full(J, 1e9); np.minimum.at(mn, lab, near); has |= mn < 32
tot = sig + non + fla; share = sig / np.maximum(tot, .01)
yes = (cnt >= 2) & (sig >= 1.2) & (share >= np.where(cnt >= 5, .6, .75))
def show(name, m):
    k = m & (cnt >= 4); print(f'{name}：證據足的路口裡，警方說有號誌 {int((k & yes).sum())}，其中社群也有 {int((k & yes & has).sum())}（{(k & yes & has).sum() / max(1, (k & yes).sum()):.0%}）；社群有的裡警方也說有 {(k & yes & has).sum() / max(1, (k & has).sum()):.0%}；可補 {int((m & yes & ~has).sum())}')
cx = np.bincount(lab, XY[:, 0]) / num / KX; cy = np.bincount(lab, XY[:, 1]) / num / KY
AREAS = {'全國': (118, 21, 123, 27), '桃園市區': (121.25, 24.95, 121.36, 25.06), '中壢': (121.17, 24.92, 121.27, 25.0), '台北': (121.48, 25.0, 121.62, 25.1), '新北西側': (121.4, 24.97, 121.48, 25.09), '台中': (120.6, 24.1, 120.72, 24.2), '台南': (120.15, 22.95, 120.26, 23.05), '高雄': (120.27, 22.57, 120.36, 22.7)}
for a, (x0, y0, x1, y1) in AREAS.items(): show(a, (cx > x0) & (cx < x1) & (cy > y0) & (cy < y1))
np.savez('/tmp/w2/sigj.npz', lab=lab, N=np.array(N), sig=sig, non=non, fla=fla, cnt=cnt, has=has, yes=yes, rk=rk)
if OUT:   # 寫進 road/ 的 p 欄；同一個路口的節點相距 15 公尺以上才分開寫
    mem = collections.defaultdict(list); [mem[l].append(p) for p, l in zip(N, lab) if yes[l] and not has[l]]; X = collections.defaultdict(list); n = 0
    for l, L in mem.items():
        got = []
        for p in sorted(L, key=lambda p: math.hypot((p[0] - cx[l]) * KX, (p[1] - cy[l]) * KY)):
            if all(math.hypot((p[0] - q[0]) * KX, (p[1] - q[1]) * KY) > 15 for q in got): got.append(p); X[key(p)] += rel(p, key(p)); n += 1
    add = 0
    for f in glob.glob(os.path.join(OUT, '*.json')):
        K = tuple(map(int, os.path.basename(f)[:-5].split('_'))); s0 = open(f).read(); d = json.loads(s0); d.pop('p', None)
        if K in X: d['p'] = X.pop(K)
        s1 = json.dumps(d, separators=(',', ':'), ensure_ascii=False)
        if s1 != s0: add += len(s1) - len(s0); open(f, 'w').write(s1)
    print('補上路口', len(mem), '點', n, '沒有檔案的格子', len(X), '增加位元組', add)
