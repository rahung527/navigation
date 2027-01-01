# 從 Overture（OpenStreetMap）道路拓撲算出每條匝道通往哪條國道、哪個方向
import pyarrow.parquet as pq,shapely,math,collections,json,sys
T=[s for s in pq.read_table('seg.parquet').to_pylist()]
for s in T: s['g']=list(shapely.from_wkb(s['geometry']).coords)
# 只留台灣本島與離島：扣掉中國路網（有 CN 路線，或與其相鄰）用粗略範圍
T=[s for s in T if s['g'][0][0]>119.9 or s['g'][0][1]<24.0 and s['g'][0][0]>119.2]
K=math.cos(math.radians(24))*111195
def dist(a,b): return math.hypot((a[0]-b[0])*K,(a[1]-b[1])*111195)
def length(g): return sum(dist(g[i-1],g[i]) for i in range(1,len(g)))
out=collections.defaultdict(list); inn=collections.defaultdict(list); E=[]
for n,s in enumerate(T):
    den=[a['when'].get('heading') for a in s['access_restrictions'] or [] if a['access_type']=='denied' and a['when'] and a['when'].get('heading') and not a['when'].get('mode') and not a['when'].get('vehicle') and not a['when'].get('during')]
    s['link']=s['subclass']=='link'; s['mw']=s['class']=='motorway' and not s['link']
    c=sorted(s['connectors'],key=lambda c:c['at']); L=length(s['g'])
    def part(a,b):
        from shapely.ops import substring
        l=shapely.LineString(s['g']); return list(substring(l,a,b,normalized=True).coords)
    for i in range(1,len(c)):
        if c[i]['at']-c[i-1]['at']<1e-9: continue
        g=part(c[i-1]['at'],c[i]['at'])
        for h in ('forward','backward'):
            if h in den: continue
            e=dict(s=n,a=c[i-1]['connector_id'],b=c[i]['connector_id'],g=g,link=s['link'],mw=s['mw'],cls=s['class'])
            if h=='backward': e.update(a=e['b'],b=e['a'],g=g[::-1])
            e['id']=len(E);E.append(e);out[e['a']].append(e);inn[e['b']].append(e)
REF={'1','2','3','4','5','6','8','10','3甲','1甲'}
def rel(s):
    for r in s['routes'] or []:
        if r['network']=='TW:freeway' and r['ref'] in REF: return r['ref'],r['name']
    return None
KEEL=(121.735,25.125); NG=(121.62,25.035)
def ahead(e,m=12000):   # 沿主線往前走 m 公尺
    d=0;seen=set()
    while d<m:
        seen.add(e['id']);d+=length(e['g']);n=[x for x in out[e['b']] if x['mw'] and x['id'] not in seen]
        if not n: break
        h=lambda p,q:math.atan2((q[0]-p[0])*K,(q[1]-p[1])*111195); h0=h(*e['g'][-2:]); n.sort(key=lambda x:abs((h(*x['g'][:2])-h0+math.pi)%(2*math.pi)-math.pi)); e=n[0]
    return e['g'][-1],d
def geo(ref,e):
    p=e['g'][0];q,d=ahead(e)
    if d<1500: q=e['g'][-1]
    if ref in('1','3','5'):
        t=NG if ref=='5' else KEEL; v=(dist(p,t)-dist(q,t))/max(1,dist(p,q)); return ('N' if v>0 else 'S'),abs(v)
    v=(q[0]-p[0])*K/max(1,dist(p,q)); return ('E' if v>0 else 'W'),abs(v)
bad=collections.Counter();low=collections.Counter()
for e in E:
    if not e['mw']: continue
    r=rel(T[e['s']])
    if not r: continue
    g,c=geo(r[0],e); nm=r[1]; t='N' if '北' in nm[-5:] else 'S' if '南' in nm[-5:] else 'E' if '東' in nm[-5:] else 'W' if '西' in nm[-5:] else None
    e['lab']=(r[0],t or g); bad[(r[0],nm[-4:],t,g)]+=1
    if t and t!=g: low[(r[0],t,g,round(c,1))]+=1
print(sorted(bad.items()));print(low.most_common(12))
# 沒有路線關係的主線：往前接到有標的
nl=[e for e in E if e['mw'] and 'lab' not in e]
for e in nl:
    q=[(e,0)];seen={e['id']};f=set()
    while q:
        x,d=q.pop(0)
        if 'lab' in x: f.add(x['lab']);continue
        if d>40000: continue
        for y in out[x['b']]:
            if y['mw'] and y['id'] not in seen: seen.add(y['id']);q.append((y,d+length(y['g'])))
    e['_f']=f
n=collections.Counter()
for e in nl: n[len(e['_f'])]+=1; 
for e in nl:
    if len(e['_f'])==1: e['lab']=list(e['_f'])[0]
print('unlabelled main',len(nl),n)
def trace(e):   # 沿匝道往前，直到併入國道
    q=[(e,0)];seen={e['id']};f=set();leave=False
    while q:
        x,d=q.pop(0)
        if x['mw']: 
            if 'lab' in x: f.add(x['lab'])
            else: f.add(('?',''))
            continue
        if not x['link'] or d>6000: leave=True;continue
        for y in out[x['b']]:
            if y['id'] not in seen: seen.add(y['id']);q.append((y,d+length(y['g'])))
    return f,leave
for e in E:
    if e['link']: e['to'],e['leave']=trace(e)
json.dump([],open('/dev/null','w'))
if __name__=='__main__':
    near=lambda p:dist(p,(121.3005,25.0375))<700
    for e in E:
        if e['link'] and near(e['g'][0]): print(e['cls'],[round(v,5) for v in e['g'][0]],[round(v,5) for v in e['g'][-1]],round(length(e['g'])),e['to'],e['leave'],[ (x['cls'],x['link']) for x in inn[e['a']]],T[e['s']]['road_flags'] and [f['values'] for f in T[e['s']]['road_flags']],[d['labels'][0]['value'] for d in T[e['s']]['destinations'] or [] if d['labels']])
    # 輸出入口：標示是新出現的那一段匝道
    res=[];seen=set()
    def at(e,m):
        g=list(e['g']);x=e;d=0;used={x['id']}
        while True:
            for i in range(1,len(g)):
                L=dist(g[i-1],g[i])
                if d+L>=m: t=(m-d)/L; return (g[i-1][0]+(g[i][0]-g[i-1][0])*t,g[i-1][1]+(g[i][1]-g[i-1][1])*t)
                d+=L
            n=[y for y in out[x['b']] if y['link'] and y['to']==e['to'] and y['id'] not in used]
            if not n: return g[-1]
            x=n[0];used.add(x['id']);g=x['g']
    for e in E:
        if not e['link'] or not e['to'] or any(r=='?' for r,_ in e['to']) or len(e['to'])>2: continue
        if len(e['to'])==2 and (len({r for r,_ in e['to']})>1 or e['leave'] and e['cls']!='motorway'): continue
        rev=T[e['s']];prev=[x for x in inn[e['a']] if x['s']!=e['s']];sib=[x for x in out[e['a']] if x['id']!=e['id'] and not(x['a']==e['b'] and x['b']==e['a'])]
        new=not prev or any(not x['link'] for x in prev) or any(x['link'] and x['to']!=e['to'] for x in prev) or any(not x['link'] or x['to']!=e['to'] for x in sib)
        if not new: continue
        if not prev or any(x['mw'] and x.get('lab') in e['to'] for x in prev): continue   # 從同一條國道分出來又接回去的是出口側車道，不標
        ref=sorted(e['to'])[0][0];dr=''.join(sorted(d for _,d in e['to']))
        pts=[e['g'][0],at(e,18),at(e,45)]
        k=(tuple(round(v,5) for p in pts for v in p),ref,dr)
        if k in seen: continue
        seen.add(k);res.append([ref,dr]+[round(v*1e5) for p in pts for v in p])
    # 主線去向也檢查：出口匝道不標
    import os
    json.dump({'d':'2026-12-16','r':res},open('/home/user/navigation/ramps.json','w'),ensure_ascii=False,separators=(',',':'));print(len(res),os.path.getsize('/home/user/navigation/ramps.json'),collections.Counter((a,b) for a,b,*_ in res).most_common(40))
    for r in res:
        if abs(r[2]-12129900)<700 and abs(r[3]-2503800)<500: print(r)
