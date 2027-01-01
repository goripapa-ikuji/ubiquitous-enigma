"""Build per-venue lightweight JSON (data/{jcd}.json) for all 15 venues x 1R-12R (180 races).

Source: BOATRACE official racelist pages (2026-12-26, fetched under work/boatrace/pages/racelist_{jcd}_{rno}.html),
raceindex pages (close times), racer season (期別成績) pages, and data_plus.json (featured 10R predictions + course stats).
"""
import json, os, re, sys, glob

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parse_racelist import parse
from build_data_plus import parse_racer_season, grade_for_venue

# 動的取得（2026-12-27 自動化）: 日付・開催場は環境変数 / index ページから取得
HD = os.environ['PEGASUS_HD']
DATE = os.environ['PEGASUS_DATE']
PAGES = os.environ.get('PEGASUS_PAGES', 'work/boatrace/pages')
WORK = os.environ.get('PEGASUS_WORK', 'work/boatrace')
OUT_DIR = os.environ.get('PEGASUS_HUB', 'github-pages/goripapa-ikuji.github.io/boatrace') + '/data'
WORK_OUT = f'{WORK}/data_all'
JCDS = [x for x in (os.environ.get('PEGASUS_JCDS', '') or '').split(',') if x]
if not JCDS:
    _idx = f'{PAGES}/index_{HD}.html'
    _h = open(_idx, encoding='utf-8').read()
    _seen = []
    for _m in re.finditer(r'text_place\d+_(\d+)', _h):
        if _m.group(1) not in _seen:
            _seen.append(_m.group(1))
    JCDS = sorted(_seen)
    assert JCDS, 'JCDS empty: index page parse failed'


# 穴・波乱ルート（build_site_tab.py と同じ選定）
ANA_TICKETS = {
    '23': ['1-4-6', '1-6-4', '6-1-5', '3-5-4', '4-3-5'],
    '17': ['3-1-4', '3-4-2', '4-1-3', '4-2-3', '1-4-3'],
    '11': ['2-6-1', '6-2-3', '4-1-6', '5-1-2', '2-3-6'],
    '06': ['4-1-2', '4-2-3', '5-1-4', '2-4-1', '5-4-1'],
    '03': ['6-3-1', '3-6-4', '6-4-3', '2-6-4', '3-1-6'],
    '13': ['6-1-2', '6-4-1', '2-1-6', '6-2-4', '4-6-1'],
    '09': ['4-3-1', '4-1-3', '4-5-1', '5-3-4', '6-3-5'],
    '07': ['5-1-4', '4-1-5', '5-2-4', '4-5-1', '6-1-4'],
    '19': ['4-2-3', '4-1-2', '2-4-3', '6-4-3', '4-6-1'],
    '24': ['5-1-6', '6-5-4', '4-6-1', '5-6-1', '3-1-5'],
}


def fnum(v):
    if v is None:
        return None
    s = str(v).strip().replace('%', '').replace(',', '')
    if s in ('', '-', '—', 'None', '&nbsp;'):
        return None
    try:
        return float(s)
    except Exception:
        return None


def num_or_str(v):
    """Return float when numeric else the raw trimmed string (or None)."""
    s = (str(v).strip() if v is not None else '')
    f = fnum(s)
    if f is not None:
        return int(f) if f == int(f) and '.' not in s else f
    return None if s in ('', '-', '—', '&nbsp;') else s


def race_times(jcd):
    h = open(f'{PAGES}/raceindex_{jcd}.html', encoding='utf-8').read()
    times = {}
    for m in re.finditer(r'racelist\?rno=(\d+)(?:&amp;|&)jcd=' + jcd + r'(?:&amp;|&)hd=' + HD + r'[^>]*>(\d+)R</a>\s*</td>\s*<td[^>]*>(\d{2}:\d{2})</td>', h):
        times[int(m.group(1))] = m.group(3)
    return times


def clean_class(s):
    # "優勝戦 1800m" -> ("優勝戦", "1800m")
    s = re.sub(r'\s+', ' ', s or '').strip()
    m = re.match(r'^(.*?)\s*(\d{3,4}m)$', s)
    if m:
        return m.group(1).strip(), m.group(2)
    return s, ''


def course_of_boat(fc, no):
    arr = (fc or {}).get(str(no))
    if not arr or all(x is None for x in arr):
        return no
    return max(range(1, 7), key=lambda i: arr[i - 1] if arr[i - 1] is not None else -1)


def load_day_cxl(date):
    """当日 results.json の中止・順延を {jcd: {'label','from','races':{rno: reason}}} で返す（2027-01-01）。

    個別場 JSON（data/{jcd}.json）にも中止フラグを持たせて、出走表データ単体でも
    「その場・そのレースが中止／中止順延」と分かるようにする（results.json と整合）。
    ビルド時点（朝07:30）の状態。日中に増えた中止は results.json 側をフロントが読んで反映する。
    """
    try:
        res = json.load(open(f'{OUT_DIR}/results.json', encoding='utf-8'))
    except Exception:
        return {}
    if str(res.get('date') or '') != str(date):
        return {}
    rv = res.get('venues') or {}
    summ = res.get('canceled') or {}
    out = {}
    for j, v in rv.items():
        if not isinstance(v, dict):
            continue
        races = {}
        for k, e in v.items():
            if str(k).isdigit() and isinstance(e, dict) and e.get('status') == 'canceled':
                races[int(k)] = str(e.get('reason') or '中止')
        sm = summ.get(j) if isinstance(summ.get(j), dict) else {}
        try:
            fr = int(sm.get('from') or 0)
        except Exception:
            fr = 0
        if fr:
            for r in range(fr, 13):
                if r not in races:
                    races[r] = '中止順延' if '順延' in str(sm.get('label') or '') else '中止'
        if races:
            label = str(sm.get('label') or '')
            if not label:
                label = '中止順延' if '中止順延' in set(races.values()) else '中止'
            out[str(j)] = {'label': label, 'from': min(races), 'races': races}
    return out


def main():
    # 新しい日付で data/{jcd}.json を上書きする前に、まだ前日のデータが残っていれば data/archive/{前日}/ へ退避（2日切替用）
    try:
        from archive_day import archive_prev_day
        archive_prev_day(DATE)
    except Exception as e:
        print('archive_prev_day skipped:', e)
    D = json.load(open(f'{WORK}/data_plus.json', encoding='utf-8'))
    venues = D['venues']
    idx_path = f'{PAGES}/index_{HD}.html'
    idx_html = open(idx_path, encoding='utf-8').read() if os.path.exists(idx_path) else ''
    featured = {r['jcd']: r for r in D['races']}
    venue_stats = D.get('venueStats', {})
    racer_stats = D.get('racerStats', {})
    fetched = D.get('fetchedAt', '')
    m = re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日\s*(\d{1,2}:\d{2})', fetched)
    fetched_short = f'{m.group(1)}/{int(m.group(2)):02d}/{int(m.group(3)):02d} {m.group(4)}' if m else fetched

    season_cache = {}
    for p in glob.glob(f'{PAGES}/racer_season_*.html'):
        tb = os.path.basename(p).replace('racer_season_', '').replace('.html', '')
        season_cache[tb] = parse_racer_season(tb)
    # 2026-12-28: 取得ページが無いランナーは racer_cache（リポジトリ内キャッシュ）から補完
    try:
        import racer_cache as RC
        for tb, ent in (RC.load().get('season') or {}).items():
            if tb not in season_cache and isinstance(ent, dict) and isinstance(ent.get('data'), dict):
                season_cache[tb] = ent['data']
    except Exception:
        pass

    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(WORK_OUT, exist_ok=True)
    day_cxl = load_day_cxl(DATE)

    total_races = 0
    report = []
    for jcd in JCDS:
        if jcd not in venues:
            print('  skip venue (not in venues):', jcd)
            continue
        if not all(os.path.exists(f'{PAGES}/racelist_{jcd}_{r}.html') for r in range(1, 13)):
            print('  skip venue (missing racelist):', jcd)
            continue
        v = venues[jcd]
        try:
            times = race_times(jcd)
        except Exception:
            times = {}
        fc = (venue_stats.get(jcd, {}) or {}).get('frame_course')
        feat = featured.get(jcd)
        races = []
        for rno in range(1, 13):
            p = parse(f'{PAGES}/racelist_{jcd}_{rno}.html')
            cname, dist = clean_class(p['race_class'])
            entries = []
            for e in p['entries']:
                tb = e['toban']
                c = course_of_boat(fc, e['no'])
                se = season_cache.get(tb) or {}
                se_arr = None
                if se.get('rate') is not None:
                    def iv(x):
                        return int(x) if x is not None and x == int(x) else x
                    se_arr = [se.get('rate'), se.get('top2_rate'), se.get('top3_rate'), se.get('avg_st'),
                              iv(se.get('ability')), iv(se.get('starts')), iv(se.get('wins')), iv(se.get('final_count'))]
                sr = []
                for s in e['series']:
                    if not s.get('finish') and not s.get('r'):
                        continue
                    fin = (s.get('finish') or '').translate(str.maketrans('０１２３４５６７８９', '0123456789'))
                    sr.append(':'.join([str(s.get('r', '')), str(s.get('course', '')), str(s.get('st', '')), fin]))
                sr = '|'.join(sr)
                item = {
                    'no': e['no'], 'to': e['toban'], 'gr': e['grade'], 'nm': e['name'], 'br': e['branch'],
                    'ag': num_or_str(e['age']), 'wt': num_or_str(e['weight']),
                    'f': e['F'], 'l': e['L'],
                    'st': num_or_str(e['ST']),
                    'nr': num_or_str(e['nat_rate']), 'n2': num_or_str(e['nat_2']), 'n3': num_or_str(e['nat_3']),
                    'lr': num_or_str(e['loc_rate']), 'l2': num_or_str(e['loc_2']), 'l3': num_or_str(e['loc_3']),
                    'm': e['motor_no'], 'm2': num_or_str(e['motor_2']), 'm3': num_or_str(e['motor_3']),
                    'b': e['boat_no'], 'b2': num_or_str(e['boat_2']), 'b3': num_or_str(e['boat_3']),
                    'c': c, 'se': se_arr, 'sr': sr,
                }
                # 厳選10R（無料予想対象）には公式コース別成績を付与
                if feat and rno == 12:
                    cs = ((racer_stats.get(tb, {}) or {}).get('courseStats') or {})
                    cc = (cs.get('course') or {}).get(str(c)) or {}
                    item['k'] = [
                        cc.get('win'), cc.get('top3_total'),
                        (cs.get('entry_rate') or {}).get(str(c)),
                        (cs.get('st') or {}).get(str(c)),
                        (cs.get('start_order') or {}).get(str(c)),
                    ]
                entries.append(item)
            racedef = {'r': rno, 't': times.get(rno, ''), 'c': cname, 'd': dist, 'e': entries}
            if feat and rno == 12:
                racedef['feat'] = True
            races.append(racedef)

        # 取得時刻：この場の出走表12ページの最新更新時刻（ページ取得時刻）
        # 2027-01-01: GitHub Actions の runner は UTC なので、fromtimestamp のローカルTZ依存だと
        #   実際の取得（朝07:31 JST）が「前日22:31」と9時間ズレて表示されていた。JSTを明示する。
        import datetime
        mt = max(os.path.getmtime(f'{PAGES}/racelist_{jcd}_{r}.html') for r in range(1, 13))
        _JST = datetime.timezone(datetime.timedelta(hours=9))
        fetched_short = datetime.datetime.fromtimestamp(mt, _JST).strftime('%Y/%m/%d %H:%M')

        grade = v.get('grade') or grade_for_venue(jcd, idx_html)
        out = {
            'date': DATE, 'jcd': jcd, 'name': v['name'], 'title': v.get('title', ''), 'grade': grade,
            'day': v.get('day', ''), 'kind': v.get('kind', ''), 'range': v.get('range', ''), 'yusho': v.get('yusho', ''),
            'fetched': fetched_short,
            'races': races,
        }
        cxi = day_cxl.get(jcd)
        if cxi:
            out['cxl'] = {'label': cxi['label'], 'from': cxi['from'], 'count': len(cxi['races'])}
            for rd in races:
                rr = cxi['races'].get(rd.get('r'))
                if rr:
                    rd['cxl'] = rr
        if feat:
            # ユーザー決定：厳選5点（👑王道本線3点＋⚡穴・波乱2点）。バックテストで回収率97.2%だったモデル採点上位5点を採用。
            top5 = list(feat['tickets'])[:5]
            out['feat'] = {
                'r': 12, 'cat': feat['cat'], 'label': feat['catlabel'], 'stars': feat['stars'],
                'picks': feat['picks'], 'tickets': top5[:3], 'ana': top5[3:5],
                'comment': feat['comment'],
            }
        s = json.dumps(out, ensure_ascii=False, separators=(',', ':'))
        open(f'{OUT_DIR}/{jcd}.json', 'w', encoding='utf-8').write(s)
        open(f'{WORK_OUT}/{jcd}.json', 'w', encoding='utf-8').write(s)
        total_races += len(races)
        report.append((jcd, v['name'], len(s), 'feat' if feat else '-', sum(len(r['e']) for r in races)))

    # 前日以前の会場ファイル（アーカイブ済み）は data/ に残さない
    for fp in sorted(glob.glob(f'{OUT_DIR}/[0-9][0-9].json')):
        try:
            dd = json.load(open(fp, encoding='utf-8'))
        except Exception:
            continue
        if str(dd.get('date')) != DATE:
            os.remove(fp)
            print('  removed stale', os.path.basename(fp), dd.get('date'))
    print('venues', len(report), 'races', total_races)
    for r in report:
        print(' ', r[0], r[1], f'{r[2]/1024:.1f}KB', 'entries', r[4], 'featured' if r[3] == 'feat' else '')
    if report:
        print('max size KB', max(r[2] for r in report) / 1024, 'avg', sum(r[2] for r in report) / len(report) / 1024)


if __name__ == '__main__':
    main()
