#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
競輪ペガサス データ取得スクリプト（楽天Kドリームス 公開出走表・オッズ）

- 本日（--date 省略時はシステム日付）の開催場・レース一覧・出走表・
  直近成績・並び予想・レース評・オッズ（3連単/2車単/3連複/2車複）を取得
- 出典: https://keirin.kdreams.jp/ の公開ページ（racecard / racedetail）
- キャッシュ: _raw/ 配下にHTML保存（--refresh で取り直し）
- 出力: work/keirin/races.json

使い方:
  python3 fetch_keirin.py                 # 今日（JST）の開催
  python3 fetch_keirin.py --date 2026-12-26
  python3 fetch_keirin.py --limit 3       # 動作確認用に3場だけ
"""
import os, re, sys, json, time, gzip, argparse, datetime, urllib.request, urllib.error
import lxml.html

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, '_raw')
DET = os.path.join(RAW, 'detail')
os.makedirs(DET, exist_ok=True)

BASE = 'https://keirin.kdreams.jp'
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/124.0 Safari/537.36')

_state = {'t': 0.0}


def fetch(url, path, refresh=False, min_interval=0.45, retries=3):
    if (not refresh) and os.path.exists(path) and os.path.getsize(path) > 500:
        with open(path, 'rb') as f:
            return f.read().decode('utf-8', 'ignore')
    last = None
    for attempt in range(retries):
        dt = time.time() - _state['t']
        if dt < min_interval:
            time.sleep(min_interval - dt)
        try:
            req = urllib.request.Request(url, headers={
                'User-Agent': UA, 'Accept-Language': 'ja,en;q=0.8',
                'Referer': BASE + '/', 'Accept-Encoding': 'gzip'})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = r.read()
                if r.headers.get('Content-Encoding') == 'gzip':
                    data = gzip.decompress(data)
            _state['t'] = time.time()
            with open(path, 'wb') as f:
                f.write(data)
            return data.decode('utf-8', 'ignore')
        except Exception as e:  # noqa
            last = e
            time.sleep(1.5 * (attempt + 1))
    print('  [warn] fetch fail', url, last, file=sys.stderr)
    return ''


def clean(s):
    return re.sub(r'\s+', ' ', (s or '')).strip()


def num(s, default=None):
    s = clean(s).replace(',', '')
    m = re.search(r'-?\d+(?:\.\d+)?', s)
    if not m:
        return default
    v = m.group(0)
    return float(v) if '.' in v else int(v)


def to_doc(html):
    return lxml.html.fromstring(html) if html else None


# ------------------------------------------------------------------ index
def parse_index(html):
    """出走表トップ（/racecard/YYYY/MM/DD/）から当日の開催場・レースURL一覧"""
    doc = to_doc(html)
    venues = []
    for tr in doc.xpath('//table//tr'):
        tds = tr.xpath('./td')
        if len(tds) < 4:
            continue
        links = [a.get('href') or '' for a in tds[3].xpath('.//a')]
        rc = [l for l in links if '/racecard/' in l]
        dets = [l for l in links if '/racedetail/' in l]
        if not rc or not dets:
            continue
        name = clean(tds[0].text_content()).replace('競輪', '')
        slug = re.search(r'kdreams\.jp/([^/]+)/', rc[0]).group(1)
        code = re.search(r'/racecard/(\d{2})', rc[0]).group(1)
        grade_span = tds[1].xpath('.//span[contains(@class,"icon_grade")]')
        grade_cls = grade_span[0].get('class') if grade_span else ''
        st_span = tds[2].xpath('.//span[contains(@class,"icon_status")]')
        st_cls = st_span[0].get('class') if st_span else ''
        girls = bool(tds[2].xpath('.//span[contains(@class,"icon_girls")]'))
        venues.append({
            'slug': slug, 'code': code, 'name': name,
            'racecardUrl': rc[0],
            'detailUrls': dets,
            'gradeClass': grade_cls, 'statusClass': st_cls, 'girls': girls,
        })
    return venues


def parse_racecard_meta(html, date_yyyymmdd):
    """開催場ページ（/racecard/ID/）から開催名・グレード・日目を取得"""
    doc = to_doc(html)
    meta = {}
    title = clean(doc.xpath('string(//title)'))
    # 例: 佐世保競輪 出走表一覧 | Ｆ２ | ＣＴＣなら３分前まで買える杯 | 2026年12月26日 ...
    parts = [p.strip() for p in title.split('|')]
    meta['grade'] = ''
    meta['title'] = ''
    for p in parts[1:]:
        if re.fullmatch(r'[ＦF]\s*[１２12]|[ＧG][ＩI]{1,3}|[A-Z]\d', p.replace(' ', '')):
            meta['grade'] = p.replace('Ｆ', 'F').replace('１', '1').replace('２', '2').replace(' ', '')
        elif re.match(r'20\d\d年', p):
            break
        elif p and not meta['title']:
            meta['title'] = p
    day = ''
    for li in doc.xpath('//ul[@id="JS_UL_KAISAI_DATE_TAB"]/li'):
        kd = li.get('kaisaiDate') or li.get('kaisaidate') or ''
        if kd == date_yyyymmdd:
            day = clean(li.xpath('string(.//span[@class="day"])'))
    meta['day'] = day
    return meta


# ------------------------------------------------------------------ detail
TIP_NORM = {'◎': '◎', '○': '○', '▲': '▲', '△': '△', '×': '×', '注': '注'}


def parse_narabi(doc):
    """並び予想: [{car, pos}]"""
    out = []
    dd = doc.xpath('//dl[contains(@class,"racecard_footer-contents")][dt[contains(.,"並び予想")]]/dd')
    if not dd:
        return out
    for sp in dd[0].xpath('.//span[@class="icon_p"]'):
        spans = sp.xpath('./span')
        if len(spans) >= 2:
            car = num(spans[0].text_content())
            pos = clean(spans[1].text_content())
            if car is not None and pos:
                out.append({'car': int(car), 'pos': pos})
    return out


def parse_review(doc):
    p = doc.xpath('//p[contains(@class,"racereview")]')
    return clean(p[0].text_content()) if p else ''


def parse_riders(doc):
    """出走表本体（最初の racecard_table）→ 選手配列"""
    tabs = doc.xpath('//table[contains(@class,"racecard_table") and not(contains(@class,"past_racecard_table"))]')
    tabs = [t for t in tabs if 'none' not in (t.get('class') or '').split()]
    if not tabs:
        return []
    table = tabs[0]
    riders = []
    guide = ''
    for tr in table.xpath('./tr'):
        cls = (tr.get('class') or '').strip()
        if cls == 'approach':
            guide = clean(tr.text_content()).replace('【誘導員】', '').strip()
            continue
        if not re.fullmatch(r'n\d+', cls):
            continue
        tds = tr.xpath('./td')
        # 位置に依存せずクラスで拾う
        tip = clean(''.join(tds[0].text_content().split())) if tds[0].get('class') == 'tip' else ''
        rider_td = None
        for i, td in enumerate(tds):
            if 'rider' in (td.get('class') or '').split():
                rider_td = i
                break
        if rider_td is None:
            continue
        rt = tds[rider_td]
        # 名前 = <br> の前
        name = clean(rt.xpath('string(.//text()[1])'))
        if not name:
            name = clean(rt.text_content().split('/')[0])
        name = re.sub(r'[0-9/]+$', '', name).strip()
        home_el = rt.xpath('.//span[@class="home"]')
        home = clean(home_el[0].text_content()) if home_el else ''
        pref, age, term = '', None, None
        m = re.match(r'(.+?)/(\d+)/(\d+)', home.replace(' ', ''))
        if m:
            pref, age, term = m.group(1), int(m.group(2)), int(m.group(3))
        else:
            pref = home
        # 車番
        car = None
        for td in tds:
            if (td.get('class') or '').strip() == 'num':
                car = num(td.text_content())
        if car is None:
            car = num(cls[1:])
        car = int(car)
        vals = [clean(td.text_content()) for td in tds[rider_td + 1:]]
        # vals: 級班, 脚質, ギヤ倍数, 競走得点, S, B, 逃, 捲, 差, マ, 1着, 2着, 3着, 着外, 勝率, 2連対率, 3連対率
        if len(vals) < 17:
            vals = vals + [''] * (17 - len(vals))
        ev = ''
        for td in tds:
            if 'evaluation' in (td.get('class') or ''):
                ev = clean(td.text_content())
        riders.append({
            'car': car, 'name': name, 'pref': pref, 'age': age, 'term': term,
            'cls': vals[0], 'leg': vals[1], 'gear': num(vals[2]),
            'score': num(vals[3], 0.0),
            'S': num(vals[4], 0), 'B': num(vals[5], 0),
            'nige': num(vals[6], 0), 'maku': num(vals[7], 0),
            'sashi': num(vals[8], 0), 'mark': num(vals[9], 0),
            'w1': num(vals[10], 0), 'w2': num(vals[11], 0), 'w3': num(vals[12], 0),
            'out': num(vals[13], 0), 'winRate': num(vals[14], 0.0),
            'quinRate': num(vals[15], 0.0), 'triRate': num(vals[16], 0.0),
            'tip': TIP_NORM.get(tip, tip), 'evaluation': num(ev, 0),
            'comment': '', 'recent': [],
            'guide': False,
        })
    # 誘導員も並びに表示できるよう riders の外に guide を返す用に付ける
    if riders:
        riders[0]['_guide'] = guide
    return riders


def parse_past(doc):
    """今場所・前場所・前々場所 出走レース成績 → {car: [ {date, venue, race, place, time} ]}"""
    out = {}
    tabs = doc.xpath('//table[contains(@class,"past_racecard_table")]')
    if not tabs:
        return out
    table = tabs[0]
    for tr in table.xpath('./tr'):
        cls = (tr.get('class') or '').strip()
        if not re.fullmatch(r'n\d+', cls):
            continue
        tds = tr.xpath('./td')
        car = None
        for td in tds:
            if (td.get('class') or '').strip() == 'num':
                car = num(td.text_content())
        if car is None:
            car = num(cls[1:])
        car = int(car)
        # rider セルの後ろ：得点, 今場所, 前場所, 前々場所
        rider_i = None
        for i, td in enumerate(tds):
            if 'rider' in (td.get('class') or '').split():
                rider_i = i
                break
        blocks = tds[rider_i + 2:] if rider_i is not None else []
        rec = []
        for b in blocks:
            venue_p = b.xpath('.//p[contains(@class,"stadium")]')
            venue = clean(venue_p[0].text_content()) if venue_p else ''
            venue_name = venue.split(' ')[0] if venue else ''
            for li in b.xpath('./ul/li'):
                spans = li.xpath('./span')
                if len(spans) >= 4:
                    rec.append({
                        'date': clean(spans[0].text_content()),
                        'venue': venue_name,
                        'race': clean(spans[1].text_content()),
                        'place': clean(spans[2].text_content()),
                        'time': clean(spans[3].text_content()),
                    })
        out[car] = rec
    return out


def parse_comments(doc):
    """選手コメント（tipster_table の comment 行）→ {car: comment}"""
    out = {}
    for tab in doc.xpath('//table[contains(@class,"tipster_table")]'):
        num_row = None
        com_row = None
        for tr in tab.xpath('./tr'):
            cls = (tr.get('class') or '')
            if 'num' in cls.split():
                num_row = tr
            if 'comment' in cls.split():
                com_row = tr
        if num_row is None or com_row is None:
            continue
        nums = [num(td.text_content()) for td in num_row.xpath('./td')]
        coms = [clean(''.join(td.text_content().split())) for td in com_row.xpath('./td')]
        for n, c in zip(nums, coms):
            if n is not None:
                out[int(n)] = c
        break
    return out


# ------------------------------------------------------------------ odds
def _inside(doc, id_):
    els = doc.xpath('//*[@id="%s"]' % id_)
    return els[0] if els else None


def parse_odds_3rentan(doc):
    box = _inside(doc, 'JS_ODDSCONTENTS_3rentan')
    out = {}
    if box is None:
        return out
    for tab in box.xpath('.//table[contains(@class,"odds_table")]'):
        first = None
        h = tab.xpath('./tr/th[contains(@class,"number")]') or tab.xpath('./tr/th/span[@class="number"]')
        if h:
            first = num(h[0].text_content())
        if first is None:
            th = tab.xpath('./tr[1]/th')
            if th:
                first = num(th[0].text_content())
        if first is None:
            continue
        first = int(first)
        rows = tab.xpath('./tr')
        # 3着ヘッダー行: nX クラスの th が並ぶ行（td なし）
        third_nums = None
        for tr in rows:
            if tr.xpath('./td'):
                continue
            ths = [t for t in tr.xpath('./th') if re.fullmatch(r'n\d+', (t.get('class') or '').strip())]
            if len(ths) >= 2:
                third_nums = [num(t.text_content()) for t in ths]
                break
        if not third_nums:
            continue
        third_nums = [int(x) for x in third_nums if x is not None]
        for tr in rows:
            th = tr.xpath('./th')
            td = tr.xpath('./td')
            if len(th) < 1 or len(td) != len(third_nums):
                continue
            second = num(th[0].text_content())
            if second is None:
                continue
            second = int(second)
            for tcar, tdn in zip(third_nums, td):
                if 'empty' in (tdn.get('class') or ''):
                    continue
                v = num(tdn.text_content())
                if v is None or v >= 9000:
                    continue
                key = f'{first}-{second}-{int(tcar)}'
                out[key] = float(v)
    return out


def parse_odds_2shatan(doc):
    box = _inside(doc, 'JS_ODDSCONTENTS_2shatan')
    out = {}
    if box is None:
        return out
    tabs = box.xpath('.//table[contains(@class,"odds_table")]')
    if not tabs:
        return out
    tab = tabs[0]
    rows = tab.xpath('./tr')
    head = None
    for tr in rows:
        ths = tr.xpath('./th[contains(@class,"n")]')
        if len(ths) >= 2 and not tr.xpath('./td'):
            head = [num(t.text_content()) for t in ths]
            break
    if not head:
        return out
    head = [int(x) for x in head]
    for tr in rows:
        th = tr.xpath('./th')
        td = tr.xpath('./td')
        if len(th) == 0 or len(td) < len(head):
            continue
        first = num(th[0].text_content())
        if first is None:
            continue
        first = int(first)
        for j, tdn in enumerate(td[:len(head)]):
            if 'empty' in (tdn.get('class') or ''):
                continue
            v = num(tdn.text_content())
            if v is None or v >= 9000:
                continue
            out[f'{first}-{head[j]}'] = float(v)
    return out


def parse_odds_3renhuku(doc):
    box = _inside(doc, 'JS_ODDSCONTENTS_3renhuku')
    out = {}
    if box is None:
        return out
    for tab in box.xpath('.//table[contains(@class,"odds_table")]'):
        # 先頭セル = 最小番号
        first = None
        for tr in tab.xpath('./tr'):
            th = tr.xpath('./th')
            if len(th) == 1 and th[0].get('colspan'):
                first = num(th[0].text_content())
                break
        if first is None:
            continue
        first = int(first)
        cur_second = None
        for tr in tab.xpath('./tr'):
            th = tr.xpath('./th')
            td = tr.xpath('./td')
            if not td:
                continue
            if len(th) >= 2:
                cur_second = num(th[0].text_content())
                third = num(th[1].text_content())
            elif len(th) == 1:
                third = num(th[0].text_content())
            else:
                third = None
            if cur_second is None or third is None:
                continue
            v = num(td[0].text_content())
            if v is None or v >= 9000:
                continue
            trip = tuple(sorted([first, int(cur_second), int(third)]))
            out['-'.join(str(x) for x in trip)] = float(v)
    return out


def parse_odds_2shahuku(doc):
    box = _inside(doc, 'JS_ODDSCONTENTS_2shahuku')
    out = {}
    if box is None:
        return out
    tabs = box.xpath('.//table[contains(@class,"odds_table")]')
    if not tabs:
        return out
    tab = tabs[0]
    rows = tab.xpath('./tr')
    head = None
    for tr in rows:
        ths = tr.xpath('./th[contains(@class,"n")]')
        if len(ths) >= 2 and not tr.xpath('./td'):
            head = [num(t.text_content()) for t in ths]
            break
    if not head:
        return out
    head = [int(x) for x in head]
    for tr in rows:
        th = tr.xpath('./th')
        td = tr.xpath('./td')
        if len(th) == 0 or len(td) < len(head):
            continue
        r = num(th[0].text_content())
        if r is None:
            continue
        r = int(r)
        for j, tdn in enumerate(td[:len(head)]):
            c = head[j]
            if c >= r:
                continue
            if 'empty' in (tdn.get('class') or ''):
                continue
            v = num(tdn.text_content())
            if v is None or v >= 9000:
                continue
            pair = tuple(sorted([r, c]))
            out[f'{pair[0]}-{pair[1]}'] = float(v)
    return out


# ------------------------------------------------------------------ detail parse
def parse_detail(html, url):
    doc = to_doc(html)
    rid = re.search(r'/racedetail/(\d+)/', url).group(1)
    out = {'rid': rid, 'sourceUrl': url}
    # race no from rid: last 2 digits
    out['no'] = int(rid[-2:])
    # header
    hd = doc.xpath('//div[contains(@class,"racecard_header")]')
    if hd:
        h2 = hd[0].xpath('.//h2[@class="title"]')
        if h2:
            status = h2[0].xpath('./span[@class="status"]')
            out['name'] = clean(status[0].text_content()) if status else ''
            full = clean(h2[0].text_content())
            out['catch'] = full.replace(out.get('name', ''), '').strip()
        dl = hd[0].xpath('.//dl[@class="time"]')
        if dl:
            st = dl[0].xpath('./dt[@class="start"]/following-sibling::dd[1]')
            bt = dl[0].xpath('./dt[@class="bet"]/following-sibling::dd[1]')
            out['start'] = clean(st[0].text_content()) if st else ''
            out['close'] = clean(bt[0].text_content()) if bt else ''
    cond = doc.xpath('//dl[contains(@class,"condition")]//dd')
    out['cond'] = clean(cond[0].text_content()) if cond else ''
    tipster = doc.xpath('//dl[contains(@class,"tipster")]')
    out['tipster'] = ''
    out['narabiProvider'] = ''
    if tipster:
        dts = tipster[0].xpath('./dt')
        dds = tipster[0].xpath('./dd')
        for dt, dd in zip(dts, dds):
            t = clean(dt.text_content())
            if '予想担当' in t:
                out['tipster'] = clean(dd.text_content())
            elif '並び提供' in t:
                out['narabiProvider'] = clean(dd.text_content())
    riders = parse_riders(doc)
    guide = ''
    if riders and '_guide' in riders[0]:
        guide = riders[0].pop('_guide')
    out['guide'] = guide
    past = parse_past(doc)
    comments = parse_comments(doc)
    for r in riders:
        r['comment'] = comments.get(r['car'], '')
        r['recent'] = past.get(r['car'], [])[:3]
    out['riders'] = riders
    out['narabi'] = parse_narabi(doc)
    out['review'] = parse_review(doc)
    # odds
    out['odds'] = {
        't': parse_odds_3rentan(doc),
        's': parse_odds_2shatan(doc),
        'tf': parse_odds_3renhuku(doc),
        'sf': parse_odds_2shahuku(doc),
    }
    # 発売票数 / オッズ取得時刻
    m = re.search(r'発売票数\s*</dt>\s*<dd>\s*([\d,]+)', html)
    out['ticketsSold'] = int(m.group(1).replace(',', '')) if m else 0
    m2 = re.search(r'(20\d\d/\d\d/\d\d \d\d:\d\d)現在', html)
    out['oddsAt'] = m2.group(1) + '現在' if m2 else ''
    return out


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', default=None, help='YYYY-MM-DD（省略時は今日）')
    ap.add_argument('--refresh', action='store_true')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--out', default=os.path.join(HERE, 'races.json'))
    args = ap.parse_args()

    if args.date:
        d = datetime.date.fromisoformat(args.date)
    else:
        d = datetime.date.today()
    ymd = d.strftime('%Y%m%d')
    y, m, dd = d.strftime('%Y'), d.strftime('%m'), d.strftime('%d')
    youbi = '月火水木金土日'[d.weekday()]

    idx_url = f'{BASE}/racecard/{y}/{m}/{dd}/'
    idx_html = fetch(idx_url, os.path.join(RAW, f'racecard_{ymd}.html'), args.refresh)
    venues = parse_index(idx_html)
    if args.limit:
        venues = venues[:args.limit]
    print(f'[index] {idx_url} -> {len(venues)} venues')

    result = {
        'date': f'{y}-{m}-{dd}',
        'dateShort': f'{int(m)}/{int(dd)}',
        'youbi': youbi,
        'dateLabel': f'{int(m)}/{int(dd)}({youbi})',
        'generatedAt': datetime.datetime.now().strftime('%Y-%m-%d %H:%M'),
        'sourceName': '楽天Kドリームス（keirin.kdreams.jp）公開 出走表・オッズ',
        'sourceUrl': idx_url,
        'venues': [],
    }

    for vi, v in enumerate(venues, 1):
        rc_html = fetch(v['racecardUrl'], os.path.join(RAW, f"rc_{v['code']}_{ymd}.html"), args.refresh)
        meta = parse_racecard_meta(rc_html, ymd)
        allurls = sorted(set(v['detailUrls']), key=lambda u: int(re.search(r'/(\d+)/?$', u).group(1)) if re.search(r'/(\d+)/?$', u) else 0)
        venue = {
            'vid': v['slug'], 'code': v['code'], 'name': v['name'],
            'grade': meta.get('grade', ''), 'title': meta.get('title', ''),
            'day': meta.get('day', ''), 'girls': v['girls'],
            'flag': '', 'races': [], 'sourceUrl': v['racecardUrl'],
        }
        if 's1' in (v.get('statusClass') or ''):
            venue['flag'] = 'モーニング'
        elif 's2' in (v.get('statusClass') or ''):
            venue['flag'] = 'ナイター'
        elif 's3' in (v.get('statusClass') or ''):
            venue['flag'] = 'ミッドナイト'

        for u in allurls:
            rid = re.search(r'/racedetail/(\d+)/', u).group(1)
            html = fetch(u, os.path.join(DET, f'{rid}.html'), args.refresh)
            if not html:
                continue
            try:
                r = parse_detail(html, u)
            except Exception as e:  # noqa
                print('  [warn] parse fail', u, e, file=sys.stderr)
                continue
            venue['races'].append(r)
        venue['races'].sort(key=lambda x: x['no'])
        venue['raceCount'] = len(venue['races'])
        result['venues'].append(venue)
        print(f"  [{vi}/{len(venues)}] {v['name']} {venue['grade']} {venue['day']} {venue['flag']} {venue['title']} -> {venue['raceCount']}R")

    result['venueCount'] = len(result['venues'])
    result['raceCount'] = sum(v['raceCount'] for v in result['venues'])

    with open(args.out, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, separators=(',', ':'))
    print(f"[done] {result['venueCount']} venues / {result['raceCount']} races -> {args.out} "
          f"({os.path.getsize(args.out)/1024:.0f} KB)")


if __name__ == '__main__':
    main()
