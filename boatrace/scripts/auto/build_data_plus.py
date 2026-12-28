import json, re, html, os
PAGES = os.environ.get('PEGASUS_PAGES', 'work/boatrace/pages')
WORK = os.environ.get('PEGASUS_WORK', 'work/boatrace')

def txt(s):
    s = re.sub(r'<br\s*/?>', ' ', s)
    s = re.sub(r'<[^>]+>', ' ', s)
    return re.sub(r'\s+', ' ', html.unescape(s)).strip()

def rows_of(table_html):
    out = []
    for m in re.finditer(r'<tr[^>]*>(.*?)</tr>', table_html, re.S):
        cells = re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', m.group(1), re.S)
        out.append([txt(c) for c in cells])
    return out

def parse_stadium(jcd):
    path = f'{PAGES}/stadium_{jcd}.html'
    h = open(path, encoding='utf-8').read()
    data = {'jcd': jcd, 'available': False}
    m = re.search(r'<h1[^>]*>(.*?)</h1>', h, re.S)
    data['heading'] = txt(m.group(1)) if m else ''
    # MEMO dl.list1
    memo = {}
    for m in re.finditer(r'<dt[^>]*>(.*?)</dt>\s*<dd[^>]*>(.*?)</dd>', h, re.S):
        memo[txt(m.group(1))] = txt(m.group(2))
    data['memo'] = memo
    # as-of dates
    asofs = [txt(x) for x in re.findall(r'<p class="h-alignR">(.*?)</p>', h, re.S)]
    data['asof'] = asofs
    tables = re.findall(r'<table[^>]*>.*?</table>', h, re.S)
    if len(tables) < 6:
        return data
    # table0: course stats + kimarite
    r0 = rows_of(tables[0])
    courses = {}
    for r in r0:
        if r and re.fullmatch(r'[1-6]', r[0]) and len(r) >= 13:
            c = int(r[0])
            courses[c] = {
                'finish': [fnum(x) for x in r[1:7]],
                'kimarite': {
                    '逃げ': fnum(r[7]), '捲り': fnum(r[8]), '差し': fnum(r[9]),
                    '捲り差し': fnum(r[10]), '抜き': fnum(r[11]), '恵まれ': fnum(r[12]),
                }
            }
    data['courses'] = {str(k): v for k, v in courses.items()}
    # table1: 枠番別コース取得率
    r1 = rows_of(tables[1])
    frame_course = {}
    for r in r1:
        if r and re.fullmatch(r'[1-6]', r[0]) and len(r) >= 7:
            frame_course[r[0]] = [fnum(x) for x in r[1:7]]
    data['frame_course'] = frame_course
    # tables 2..5: seasonal 1着率 (spring, autumn, summer, winter per official order)
    seasons = ['春季', '秋季', '夏季', '冬季']
    seasonal = {}
    for idx, name in enumerate(seasons):
        if 2 + idx < len(tables):
            rs = rows_of(tables[2 + idx])
            vals = {}
            for r in rs:
                if r and re.fullmatch(r'[1-6]', r[0]) and len(r) >= 2:
                    vals[r[0]] = fnum(r[1])
            seasonal[name] = vals
    data['seasonal'] = seasonal
    data['available'] = len(courses) == 6
    return data

def fnum(v):
    if v is None:
        return None
    m = re.search(r'-?\d+(?:\.\d+)?', str(v))
    return float(m.group(0)) if m else None


# ------------------------------------------------------------ official meet grade (SG / PG1 / G1 / PG2 / G2 / G3 / 一般)
GRADE_TOKEN_MAP = {'sg': 'SG', 'pg1': 'G1', 'g1': 'G1', 'pg2': 'G2', 'g2': 'G2', 'g3': 'G3', 'ippan': '一般'}
GRADE_TOKEN_RE = r'is-(?:SG|PG1|PG2|G1|G2|G3|ippan)[A-Za-z0-9]*'


def norm_grade_token(tok):
    t = re.sub(r'^is-', '', (tok or '').strip(), flags=re.I)
    t = re.sub(r'[ab]$', '', t, flags=re.I).lower()
    if t == 'pg1':
        t = 'pg1'
    return GRADE_TOKEN_MAP.get(t, '')


def grade_from_index_html(h, jcd):
    """Parse official meet grade from the boatrace.jp index page venue row (is-G3b / is-ippan etc.)."""
    for m in re.finditer(r'<tr[^>]*>(.*?)</tr>', h, re.S):
        row = m.group(1)
        if 'text_place' not in row:
            continue
        jm = re.search(r'text_place\d+_(\d+)', row)
        if not jm or jm.group(1) != str(jcd):
            continue
        gm = re.search(r'<td[^>]*class="\s*(' + GRADE_TOKEN_RE + r')\s*"', row, re.I)
        if gm:
            return norm_grade_token(gm.group(1))
    return ''


def grade_from_page(path):
    """Fallback: parse grade from raceindex/racelist heading class (heading2_title is-G3b / is-ippan)."""
    if not os.path.exists(path):
        return ''
    h = open(path, encoding='utf-8').read()
    m = re.search(r'heading2_title\s+(' + GRADE_TOKEN_RE + r')', h, re.I)
    return norm_grade_token(m.group(1)) if m else ''


def grade_for_venue(jcd, idx_html=None):
    g = grade_from_index_html(idx_html, jcd) if idx_html else ''
    if g:
        return g
    for p in (f'{PAGES}/raceindex_{jcd}.html', f'work/boatrace/pages/racelist_{jcd}_1.html'):
        g = grade_from_page(p)
        if g:
            return g
    return '一般'

def parse_racer_course(toban):
    path = f'{PAGES}/racer_course_{toban}.html'
    out = {'course': {}, 'entry_rate': {}, 'st': {}, 'start_order': {}}
    if not os.path.exists(path):
        # 2026-12-28: 取得ページが無いランナーでは racer_cache の解析済みデータを使う
        try:
            import racer_cache as RC
            cached = RC.get_data('course', RC.load(), toban)
            if cached:
                return cached
        except Exception:
            pass
        return out
    h = open(path, encoding='utf-8').read()
    tables = re.findall(r'<table[^>]*>.*?</table>', h, re.S)
    if len(tables) >= 1:
        for r in rows_of(tables[0]):
            if r and re.fullmatch(r'[1-6]', r[0]) and len(r) >= 2:
                out['entry_rate'][r[0]] = fnum(r[1])
    if len(tables) >= 2:
        # each row: th course, td with spans widths for 1着率/2着率/3着率 and total label
        for m in re.finditer(r'<tr[^>]*>(.*?)</tr>', tables[1], re.S):
            row = m.group(1)
            cm = re.search(r'<th[^>]*>([1-6])</th>', row)
            if not cm:
                continue
            c = cm.group(1)
            widths = [float(x) for x in re.findall(r'<span class="is-progress" style="width:\s*([\d.]+)%">', row)]
            # widths: 1着率, 2着率, 3着率 (may contain nested span is-progress1..3; outer is-progress only)
            total = re.search(r'<span class="table1_progress2Label">\s*([\d.]+|-)\s*%?', row)
            out['course'][c] = {
                'win': widths[0] if len(widths) > 0 else None,
                'second': widths[1] if len(widths) > 1 else None,
                'third': widths[2] if len(widths) > 2 else None,
                'top3_total': float(total.group(1)) if total and total.group(1) != '-' else None,
            }
    if len(tables) >= 3:
        for r in rows_of(tables[2]):
            if r and re.fullmatch(r'[1-6]', r[0]) and len(r) >= 2:
                out['st'][r[0]] = fnum(r[1])
    if len(tables) >= 4:
        for r in rows_of(tables[3]):
            if r and re.fullmatch(r'[1-6]', r[0]) and len(r) >= 2:
                out['start_order'][r[0]] = fnum(r[1])
    return out

def parse_racer_season(toban):
    path = f'{PAGES}/racer_season_{toban}.html'
    out = {}
    if not os.path.exists(path):
        # 2026-12-28: 取得ページが無いランナーでは racer_cache の解析済みデータを使う
        try:
            import racer_cache as RC
            cached = RC.get_data('season', RC.load(), toban)
            if cached:
                return cached
        except Exception:
            pass
        return out
    h = open(path, encoding='utf-8').read()
    m = re.search(r'集計期間：\s*([\d/]+-[\d/]+)', txt(h))
    out['period'] = m.group(1) if m else ''
    kv = {}
    for m in re.finditer(r'<th[^>]*>(.*?)</th>\s*<td[^>]*>(.*?)</td>', h, re.S):
        k = txt(m.group(1)).replace('　', ' ')
        v = txt(m.group(2))
        if k and k not in kv:
            kv[k] = v
    out['raw'] = kv
    def num(key):
        v = kv.get(key, '')
        mm = re.search(r'-?[\d.]+', v)
        return float(mm.group(0)) if mm else None
    out['rate'] = num('勝率')
    out['top2_rate'] = num('2連対率')
    out['top3_rate'] = num('3連対率')
    out['starts'] = num('出走回数')
    out['final_count'] = num('優出回数')
    out['wins'] = num('優勝回数')
    out['avg_st'] = num('平均スタートタイミング')
    out['f_count'] = num('フライング回数')
    out['late_count'] = num('出遅れ回数（選手責任）')
    out['ability'] = num('能力指数')
    finishes = {}
    for k in ['1着', '2着', '3着', '4着', '5着', '6着']:
        v = kv.get(k, '')
        mm = re.search(r'([\d.]+)%.*?（(\d+)回）', v)
        if mm:
            finishes[k] = {'pct': float(mm.group(1)), 'count': int(mm.group(2))}
    out['finishes'] = finishes
    return out

def main():
    D = json.load(open(f'{WORK}/data.json', encoding='utf-8'))
    # venues
    D['venueStats'] = {}
    for jcd in sorted(D['venues'].keys()):
        st = parse_stadium(jcd)
        D['venueStats'][jcd] = st
    # racers
    D['racerStats'] = {}
    seen = set()
    for r in D['races']:
        for e in r['entries']:
            tb = e.get('toban', '')
            if tb and tb not in seen:
                seen.add(tb)
                D['racerStats'][tb] = {
                    'courseStats': parse_racer_course(tb),
                    'season': parse_racer_season(tb),
                }
    json.dump(D, open(f'{WORK}/data_plus.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    # report
    print('venue stats available:', sum(1 for v in D['venueStats'].values() if v.get('available')), '/', len(D['venueStats']))
    for j in sorted(D['venueStats']):
        v = D['venueStats'][j]
        c1 = v.get('courses', {}).get('1', {}).get('finish', [None])[0] if v.get('available') else None
        print(' ', j, v.get('heading'), 'c1_win', c1, 'memo', v.get('memo'))
    print('racer stats:', len(D['racerStats']))
    missing_course = [tb for tb, rs in D['racerStats'].items() if not rs['courseStats'].get('st')]
    missing_season = [tb for tb, rs in D['racerStats'].items() if not rs['season'].get('rate')]
    print('missing course', missing_course[:10], len(missing_course))
    print('missing season', missing_season[:10], len(missing_season))

if __name__ == '__main__':
    main()
