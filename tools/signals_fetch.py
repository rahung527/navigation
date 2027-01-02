"""下載警政署「傷亡道路交通事故資料」（政府資料開放授權條款第 1 版），只留座標、號誌種類與道路型態的次數，不留任何當事者資料。
用法：python3 tools/signals_fetch.py <輸出檔 .csv.gz>"""
import collections, csv, gzip, io, os, subprocess, sys, zipfile
B = 'https://opdadm.moi.gov.tw/api/v1/no-auth/resource/api/dataset/'
A2 = '986931B3-0E46-4F94-BF52-A2911499301F/resource/'
SRC = {
    '111': ['E52FB959-55BD-4D31-892C-21C87041FC87/resource/B54126E8-2DE3-4C41-8A64-8FCDF66DF0D9'],
    '113': ['CCAD7AA8-5139-4066-8BE3-D6CC3154C137/resource/0A260239-9958-4046-8834-E68E5EC38406'],
    '114': ['FCD9C2D4-CB71-4EAA-AA4C-B088E5FE3157/resource/EF9B9192-7E4D-4E48-BF8A-AA3D4B298788'],
    '115': [A2 + x for x in '''42949676-C88A-412A-B082-1805EF221603 E0DC330A-CF5E-4BE1-A7F8-1EA6D412961D B245141E-02A7-4DF4-A044-A08DA3703FCB
D96DE7E1-7579-4E9D-90AA-E357FACD6514 780EDC40-4F2D-4F56-A236-8560AF4C4D6D 01B1D0E1-5B4A-4F37-9307-257EB786D490 CED6A65C-CA6D-4CB2-A500-A201560D8306
CEA70F74-7665-4234-9CF5-830945DAA513 260E0ADF-2617-460C-8E6E-87B58DFA649A 51F0B427-6E94-414A-9FC8-9BEC1168A374 DE5D92B9-72C3-4DF8-A3C5-70A77186CF2A
D1B2D1E9-35BE-4ADF-9640-6D9E529D640F'''.split()]}
C = collections.Counter(); kinds = collections.Counter(); acts = collections.Counter(); shapes = collections.Counter()
def table(fh, name, year):
    head = fh.read(4); fh.seek(0); enc = 'utf-8-sig'
    try: fh.read(20000).decode('utf-8')
    except UnicodeDecodeError as e:
        if e.start < 19990: enc = 'cp950'
    fh.seek(0); rd = csv.reader(io.TextIOWrapper(fh, enc, errors='replace')); h = next(rd)
    col = lambda *w: next((i for i, x in enumerate(h) if all(k in x for k in w)), None)
    x, y, k, a, s, p, d, t, o = col('經度'), col('緯度'), col('號誌種類'), col('號誌動作'), col('道路型態子類別'), col('事故位置子類別'), col('發生日期'), col('發生時間'), col('當事者順位')
    if None in (x, y, k): print('  欄位不符', name, h[:60]); return
    n = 0; last = None
    for r in rd:
        try: q = float(r[x]), float(r[y])
        except (ValueError, IndexError): continue
        if not (118 < q[0] < 122.3 and 21.7 < q[1] < 26.5): continue
        me = (q, r[d] if d is not None else '', r[t] if t is not None else '')
        if me == last: continue                       # 同一件事故每位當事者一列，只算一次
        last = me; n += 1
        C[year, round(q[0], 5), round(q[1], 5), r[k], r[a] if a is not None else '', r[s] if s is not None else '', r[p] if p is not None else ''] += 1
        kinds[r[k]] += 1; acts[r[a] if a is not None else ''] += 1; shapes[r[s] if s is not None else ''] += 1
    print('  ', name, '事故', n, flush=True)
def unzip(f, year):
    with zipfile.ZipFile(f) as z:
        for i in z.infolist():
            if i.filename.lower().endswith('.zip'): unzip(io.BytesIO(z.read(i)), year)
            elif i.filename.lower().endswith('.csv'): 
                try: nm = i.filename.encode('cp437').decode('cp950')
                except UnicodeError: nm = i.filename
                table(io.BytesIO(z.read(i)), nm, year)
for year, L in SRC.items():
    for u in L:
        f = '/tmp/acc.zip'
        r = subprocess.run(['curl', '-sSL', '--connect-timeout', '20', '-m', '900', '--retry', '3', '-o', f, '-w', '%{http_code} %{size_download}', B + u + '/download'], capture_output=True, text=True)
        print(year, u[-36:], r.stdout, r.stderr[-200:], flush=True)
        try: unzip(f, year)
        except (zipfile.BadZipFile, OSError) as e: print('  讀不到', e, open(f, 'rb').read(200) if os.path.exists(f) else '')
print('種類', kinds.most_common(12)); print('動作', acts.most_common(12)); print('型態', shapes.most_common(25)); print('筆數', len(C))
with gzip.open(sys.argv[1], 'wt', encoding='utf8', newline='') as g:
    w = csv.writer(g)
    for k, n in sorted(C.items()): w.writerow([*k, n])
