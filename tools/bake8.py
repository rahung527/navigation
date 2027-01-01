# 國道、快速道路與橋梁的位置（g），以及真的在這些路上的號誌（f）：Overture 道路（原始資料 OSM ODbL）＋ Layercake 號誌
import pyarrow.parquet as pq,pyarrow.compute as pc,shapely,shapely.ops,json,math,os,collections,time
t=time.time();G=.05;OUT='/home/user/navigation/road/';key=lambda p:(int(p[0]/G+1e-9),int(p[1]/G+1e-9));rel=lambda p,K:(round((p[0]-K[0]*G)*1e5),round((p[1]-K[1]*G)*1e5))
T=pq.read_table('/tmp/real/seg.parquet',columns=['subtype','class','road_flags','geometry']);T=T.filter(pc.is_in(T['class'],value_set=__import__('pyarrow').array(['motorway','trunk','primary','secondary','tertiary','residential','unclassified'])))
g=shapely.from_wkb(T['geometry'].to_numpy(zero_copy_only=False));cl=T['class'].to_pylist();fl=T['road_flags'].to_pylist()
B=collections.defaultdict(list);V=set();C=collections.Counter();r6=lambda p:(round(p[0],6),round(p[1],6))
for L,c,f in zip(g,cl,fl):
    F=collections.defaultdict(list)
    for x in f or []:
        for v in x['values']: F[v].append(x['between'] or [0,1])
    hi=c in('motorway','trunk');br=F.get('is_bridge',[])
    if not hi and not br or F.get('is_under_construction'): continue
    cuts=sorted({0,1,*[q for k in('is_bridge','is_link') for b in F.get(k,[]) for q in b]})
    for a,b in zip(cuts,cuts[1:]):
        if b-a<1e-6: continue
        m=(a+b)/2;isb=any(x<=m<=y for x,y in br);lk=any(x<=m<=y for x,y in F.get('is_link',[]))
        if not hi and not isb: continue
        s=shapely.ops.substring(L,a,b,normalized=True)
        if s.geom_type!='LineString' or len(s.coords)<2: continue
        P=list(s.coords);V.update(map(r6,P));ln=sum(math.hypot((p[0]-q[0])*.91,p[1]-q[1]) for p,q in zip(P,P[1:]))*111195
        if not hi and ln<40: continue
        code=(2 if lk else 1) if c=='motorway' else 3 if c=='trunk' else 4
        D=list(s.simplify(2e-5).coords);C[code,isb]+=1
        for K in {key(p) for p in D}|{key(s.interpolate(.5,normalized=True).coords[0])}: B[K].append([code+(10 if isb else 0)]+[v for p in D for v in rel(p,K)])
S=pq.read_table('/tmp/real/lc_tw.parquet');S=S.filter(pc.equal(S['highway'],'traffic_signals'));sg=shapely.from_wkb(S['geometry'].to_numpy(zero_copy_only=False));X=collections.defaultdict(list);n=0
mw=set()
for p in sg:
    if p.geom_type!='Point': continue
    q=(p.x,p.y)
    if r6(q) in V: n+=1;K=key(q);X[K]+=rel(q,K)
print(C,'號誌在這些路上',n,'/',len(sg));add=0
for K in set(B)|set(X):
    f=f'{OUT}{K[0]}_{K[1]}.json';d=json.load(open(f)) if os.path.exists(f) else {};o=len(json.dumps(d,separators=(',',':')));d.pop('g',None);d.pop('f',None)
    if B.get(K): d['g']=B[K]
    if X.get(K): d['f']=X[K]
    s=json.dumps(d,separators=(',',':'));add+=len(s)-o;open(f,'w').write(s)
print('增加',add/1e6,'MB',round(time.time()-t),'秒')
