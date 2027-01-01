# 橋梁名稱、橋型、顏色 → bridges.json（Overture 基礎設施，原始資料 OSM ODbL；顏色另依報導文字）
import pyarrow.dataset as ds,pyarrow.fs as fs,pyarrow.compute as pc,pyarrow.parquet as pq,time
t=time.time();S=fs.S3FileSystem(anonymous=True,region='us-west-2');rel=sorted(x.path for x in S.get_file_info(fs.FileSelector('overturemaps-us-west-2/release/')))[-1];print(rel)
D=ds.dataset(rel+'/theme=base/type=infrastructure/',filesystem=S,format='parquet');print(D.schema.names)
f=(pc.field('bbox','xmin')>118.1)&(pc.field('bbox','xmax')<122.1)&(pc.field('bbox','ymin')>21.8)&(pc.field('bbox','ymax')<26.5)&(pc.field('subtype')=='bridge')
T=D.to_table(columns=['class','names','source_tags','geometry','bbox'],filter=f);pq.write_table(T,'/tmp/br/inf.parquet');print(T.num_rows,time.time()-t)

import pyarrow.parquet as pq,collections,shapely,math,json,re
T=pq.read_table('/tmp/br/inf.parquet').to_pylist()
def ok(x,y):
    if y>25.85: return x>119.85 and x<120.6
    if x<119.0: return 118.13<x<118.52 and 24.36<y<24.54
    if y>24.6 and x<120.6: return False
    return x>119.2
M=re.compile('^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|living_street|road|busway)');G=collections.defaultdict(list)
def D(a,b): return math.hypot((a[0]-b[0])*.91,a[1]-b[1])*111195
polys=[]
for r in T:
    t=dict(r['source_tags'] or []);g=shapely.from_wkb(r['geometry']);c=g.centroid
    if not ok(c.x,c.y): continue
    nm=(r['names'] or {}).get('primary') or '';bn=t.get('bridge:name') or t.get('bridge:name:zh') or ''
    hw=t.get('highway','');n=bn or nm;n=re.sub(r'[\s　]','',n.split('(')[0].split('（')[0].split(';')[0])
    if g.geom_type=='Polygon':
        if t.get('man_made')=='bridge' and re.search('橋$',n): polys.append((n,g,t.get('bridge:structure')))
        continue
    if g.geom_type!='LineString' or not M.match(hw): continue
    G[n if re.search('橋$',n) else ''].append((g,t.get('bridge:structure'),hw,t))
out=[]
for n,L in G.items():
    if not n: continue
    L=L[:];
    while L:
        cl=[L.pop()];go=True
        while go:
            go=False
            for x in L[:]:
                if any(x[0].distance(y[0])<.0009 for y in cl): cl.append(x);L.remove(x);go=True
        P=[p for x in cl for p in (x[0].coords[0],x[0].coords[-1])];a,b=max(((p,q) for p in P for q in P),key=lambda z:D(*z));st=[x[1] for x in cl if x[1]]
        out.append(dict(n=n,a=a,b=b,L=D(a,b),s=collections.Counter(st).most_common(1)[0][0] if st else None,hw=cl[0][2],k=len(cl)))
# polygons: give unnamed road bridges a name / structure
un=G['']
tr=shapely.STRtree([x[0] for x in un]);add=0
for n,g,s in polys:
    near=[o for o in out if o['n']==n and g.distance(shapely.LineString([o['a'],o['b']]))<.001]
    if near:
        for o in near: o['s']=o['s'] or s
        continue
    cl=[un[i] for i in tr.query(g) if g.intersection(un[i][0]).length>.5*min(un[i][0].length,g.length/3)]
    if not cl: continue
    P=[p for x in cl for p in (x[0].coords[0],x[0].coords[-1]) if g.distance(shapely.Point(p))<.0004]
    if len(P)<2: continue
    a,b=max(((p,q) for p in P for q in P),key=lambda z:D(*z));out.append(dict(n=n,a=a,b=b,L=D(a,b),s=s or next((x[1] for x in cl if x[1]),None),hw=cl[0][2],k=len(cl)));add+=1
json.dump(out,open('/tmp/br/out.json','w'),ensure_ascii=False)
print(len(out),add,sum(o['L']>=40 for o in out),sum(o['L']>=30 for o in out))
sp=[o for o in out if o['s'] and o['s'] not in('beam','humpback','simple-suspension') and o['L']>40];sp.sort(key=lambda o:-o['L']);print(len(sp));print([(o['n'],o['s'],int(o['L']),round(o['a'][0],2),round(o['a'][1],2)) for o in sp])
b=[o for o in out if o['hw'] in('motorway','trunk','primary','secondary') and o['L']>350 and not re.search('高架|陸橋|跨越',o['n'])];b.sort(key=lambda o:-o['L']);print(len(b),[(o['n'],int(o['L'])) for o in b[:160]])

import json,re
O=json.load(open('/tmp/br/out.json'));TY={'arch':'a','cable-stayed':'c','suspension':'s','simple-suspension':'s','truss':'t','cantilever':'t'}
# 有文字來源的橋型與顏色
K={'關渡大橋':('A','#d0342c'),'西螺大橋':('t','#d0342c'),'羅浮橋':('a','#d0342c'),'興隆大橋':(None,'#e79ab2'),'海天橋':(None,'#4b8fc9'),'重陽橋':('c',None),'高屏溪斜張橋':('c',None),'淡江大橋':('c',None)}
LOC={'羅浮橋':(121.36,24.79),'興隆大橋':(121.04,24.82),'海天橋':(120.71,24.19),'關渡大橋':(121.45,25.12),'西螺大橋':(120.46,23.81),'重陽橋':(121.49,25.08),'高屏溪斜張橋':(120.43,22.73),'淡江大橋':(121.42,25.17)}
R=[];seen=set()
for o in O:
    if o['L']<50 or re.search('高架|陸橋|跨越|交流道|人行|天橋|行人',o['n']) or o['hw'] in('motorway_link','trunk_link','living_street'): continue
    t=TY.get(o['s'],'');c=''
    if o['n'] in K and abs(o['a'][0]-LOC[o['n']][0])<.06 and abs(o['a'][1]-LOC[o['n']][1])<.06: t=K[o['n']][0] or t;c=K[o['n']][1] or '';print(o['n'],o['s'],int(o['L']),o['a'],c);seen.add(o['n'])
    if '吊橋' in o['n'] and not t: t='s'
    # 長引道的橋，拱或桁架不會整座都有：另外由網頁依長度分跨
    R.append([o['n'],*[round(v*1e5) for v in (*o['a'],*o['b'])],t,c])
print(len(R),'missing',set(K)-seen,[ (o['n'],o['a'],int(o['L'])) for o in O if o['n'] in set(K)-seen][:12])
R.sort(key=lambda r:r[1]);s=json.dumps(dict(v=1,src='OpenStreetMap ODbL / Overture 2026-12-16',b=R),ensure_ascii=False,separators=(',',':'));open('/home/user/navigation/web/bridges.json' if __import__('os').path.isdir('/home/user/navigation/web') else '/home/user/navigation/bridges.json','w').write(s);print(len(s))
