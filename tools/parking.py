"""把台北、新北、桃園的路外停車場整理成網頁能直接讀的小檔：座標、收費、類型。由 open-data.yml 每天執行。
用法：python3 tools/parking.py <下載資料夾> <輸出資料夾>"""
import glob, json, math, os, re, sys
import xml.etree.ElementTree as ET

def wgs(x, y):
    """TWD97 二度分帶（121 度）換成經緯度"""
    a, b, k0 = 6378137.0, 6356752.314245, .9999; e2 = 1 - (b / a) ** 2; ep = e2 / (1 - e2); x = x - 250000; M = y / k0
    mu = M / (a * (1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256)); e1 = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
    f = mu + (1.5 * e1 - 27 * e1 ** 3 / 32) * math.sin(2 * mu) + (21 * e1 ** 2 / 16 - 55 * e1 ** 4 / 32) * math.sin(4 * mu) + 151 * e1 ** 3 / 96 * math.sin(6 * mu)
    s, c, t = math.sin(f), math.cos(f), math.tan(f); C, T = ep * c * c, t * t; N = a / math.sqrt(1 - e2 * s * s); R = a * (1 - e2) / (1 - e2 * s * s) ** 1.5; D = x / (N * k0)
    lat = f - N * t / R * (D ** 2 / 2 - (5 + 3 * T + 10 * C - 4 * C * C - 9 * ep) * D ** 4 / 24)
    lon = math.radians(121) + (D - (1 + 2 * T + C) * D ** 3 / 6 + (5 - 2 * C + 28 * T - 3 * C * C + 8 * ep + 24 * T * T) * D ** 5 / 120) / c
    return math.degrees(lon), math.degrees(lat)

TOK = re.compile(r'(?P<skip>身障機車|身障車|大型重型機車|重機|大型車|大客車|大貨車|貨車|貨櫃車|聯結車|拖車|遊覽車)|(?P<moto>機車)|(?P<car>小型車|汽車|小客車|自用車)|(?P<month>月租|季租|月票|季繳|年租)|(?P<hour>計時|臨停|臨時停車)|(?P<once>計次)|(?P<top>上限|最高)|(?P<per>1H/(?P<n0>\d+)元?)|(?P<num>(?P<n>\d[\d,]*)\s*元?\s*(?:/|每)?\s*(?P<u>半小時|小時|時|次|日|天|月|季|年|雙月)?(?P<y>元)?)|(?P<free>免費)|(?P<end>。)')
def fees(text):
    """回傳 {'car': [每小時最低, 最高, 計次, 當日上限], 'moto': …}；讀不出來的留 None"""
    text = re.sub(r'/\s*(?:H|一小時)', '/時', text); text = re.sub(r'(?<![未逾])(?:每|全程)?半小時\s*(\d+)\s*元?', r'\1元/半小時 ', text); text = re.sub(r'每小時\s*(\d+)\s*元?', r'\1元/時 ', text)
    text = re.sub(r'[（(][^（）()]*[)）]', '', text.replace('\u3000', ' ')); text = re.sub(r'\d+\s*(?:分鐘?|格|歲|樓)[^，。；;]*?免費', '', text); text = re.sub(r'\d{1,2}[:：]\d{2}|\d+\s*[-~～至]\s*\d+\s*[時點:：]?|滿\s*\d+\s*小時|逾\s*\d+\s*小時|以\s*\d+\s*小時|\d+\s*(?:分鐘?|分)', '', text)
    text = re.sub(r'\s*(?:及|、|/|和|與|含)\s*(?:大型重型機車|大型重機|大重機|重型機車|重機)', '', text); who, how = 'car', ''; out = {k: {'h': [], 'o': [], 'top': None, 'free': False} for k in ('car', 'moto', 'skip')}
    for m in TOK.finditer(text):
        k = m.lastgroup if m.lastgroup in ('skip', 'moto', 'car', 'month', 'hour', 'once', 'top', 'free', 'end') else 'per' if m['per'] else 'num'
        o = out[who]
        if k in ('skip', 'moto', 'car'): who = k; continue
        if k == 'end': who, how = 'car', ''; continue
        if k in ('month', 'hour', 'once', 'top'): how = k; continue
        if k == 'free':
            if re.search(r'(車|^|：|:)\s*$', text[:m.start()][-6:]): o['free'] = True
            continue
        v = int((m['n0'] or m['n']).replace(',', '')); u = m['u'] or ''; tail = text[m.end():m.end() + 3]
        if k == 'per': o['h'].append(v); continue
        if how == 'top' or tail.startswith('上限'):
            if v >= 30: o['top'] = min(v, o['top'] or v)
            how = ''; continue
        if '元' not in m[0] and '/' not in m[0] or v > 1000: continue
        if u in ('時', '小時') and how != 'month' or not u and how == 'hour': o['h'].append(v) if v <= 400 else None
        elif u == '半小時': o['h'].append(v * 2)
        elif u == '次' or (not u or u in '日天') and how == 'once' or u in ('日', '天') and how == 'hour': o['o'].append(v) if v <= 800 else None
    f = lambda o: [0, 0, None, None] if o['free'] and not o['h'] and not o['o'] else [min(o['h']), max(o['h']), None, o['top']] if any(o['h']) else [None, None, max(o['o']), None] if any(o['o']) else None
    return f(out['car']), f(out['moto'])

def kind(name, addr, text, summary=''):
    """t 機械塔、m 機械式、u 室內地下、s 立體停車場、i 室內（建築附設）、o 露天平面、f 平面車位但沒寫室內或露天；看不出來是空字串"""
    a = name + ' ' + addr
    if re.search('塔臺|塔台|停車塔|塔式', a + summary): return 't'
    if re.search('機械', a + summary + text): return 'm'
    if re.search(r'立體停車|立體公有|地上\s*\d|立體', name) or re.search(r'地上\s*[1-9一二三四五六七八九]', addr): return 's'
    if re.search(r'地下|B\d', a): return 'u'
    if '建築附設' in summary: return 'i'
    if '立體式' in summary: return 's'
    if re.search('臨時路外', summary) or re.search('空地|平面|對面|旁$|橋下|河濱|地號', a): return 'o'
    return 'f' if '平面式' in summary else ''

def lots(src):
    for p in ET.parse(os.path.join(src, 'pk_taipei.xml')).getroot().iter('PARK'):
        g = lambda k: (p.findtext(k) or '').strip()
        yield g('NAME'), g('TW97X'), g('TW97Y'), g('AREA') + g('ADDRESS'), g('PAYEX'), '', g('TOTALCAR'), g('TOTALMOTOR'), g('SERVICETIME').replace('00:00:00-23:59:59', '24 小時')
    for f in sorted(glob.glob(os.path.join(src, 'pk_newtaipei*.json'))):
        for p in json.load(open(f, encoding='utf-8-sig')):
            g = lambda k: (p.get(k) or '').strip()
            yield g('NAME'), g('TW97X'), g('TW97Y'), g('ADDRESS'), g('PAYEX'), g('SUMMARY') or '', g('TOTALCAR'), g('TOTALMOTOR'), g('SERVICETIME').replace('0~24時', '24 小時')
    for p in ET.fromstring(open(os.path.join(src, 'pk_taoyuan.xml'), encoding='utf-8-sig').read()).iter('parkingLot'):
        g = lambda k: (p.findtext(k) or '').strip()
        yield g('parkName'), g('wgsY'), g('wgsX'), g('address'), g('payGuide'), '', g('totalSpace'), '', ''

def build(src):
    res, seen = [], set()
    for name, x, y, addr, pay, summary, n, nm, hours in lots(src):
        try: x, y = float(x), float(y)
        except ValueError: continue
        if x > 1000: x, y = wgs(x, y)
        if not (119 < x < 122.3 and 21.8 < y < 25.5): continue
        name = re.sub(r'\((桃交|桃交機車)\)', '', name); key = (name, round(x, 4), round(y, 4))
        if key in seen: continue
        seen.add(key); pay = re.sub(r'\s+', ' ', pay).strip(' ;；'); car, moto = fees(pay); num = lambda v: int(v) if v.isdigit() else 0
        res.append([name, round(x, 5), round(y, 5), re.sub(r'^(桃園市|新北市|臺北市|台北市)', '', addr), car, moto, kind(name, addr, pay, summary), num(n), num(nm), pay[:220], hours[:40]])
    return res

if __name__ == '__main__':
    import time
    d = build(sys.argv[1]); f = os.path.join(sys.argv[2], 'parking.json')
    json.dump({'date': time.strftime('%Y-%m-%d', time.gmtime(time.time() + 28800)), 'lots': d}, open(f, 'w', encoding='utf8'), ensure_ascii=False, separators=(',', ':')); print(len(d), os.path.getsize(f))
