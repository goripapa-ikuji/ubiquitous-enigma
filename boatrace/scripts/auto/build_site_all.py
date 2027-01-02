#!/usr/bin/env python3
"""Build 競艇データバンク ペガサス pages: index.html (最新開催日) + 前日アーカイブ {date}.html.

2日切替（2026-12-26〜）:
  - index.html … 最新開催日（data_plus.json / data/{jcd}.json）。切替ピルは「前日 確定結果 ｜ 本日開催」
  - {date}.html … 前日の確定結果ページ。データは data/archive/{date}/（meta.json・{jcd}.json・results.json）
  - 新しい日をビルドすると、前日のデータは archive_day.archive_prev_day() が data/archive/{前日}/ に退避する。
    （呼び出しは build_venue_data.main() の先頭。すでに退避済みなら中身を上書きしない）

おすすめタブ（鉄板・波乱レースランキング）:
  - 鉄板レースランキング TOP20 … イン逃げ期待度が高い順
  - 波乱レースランキング TOP20 … 波乱期待度（= 100 − イン逃げ期待度）が高い順
  - 本日のピックアップ6R = 鉄板TOP3 + 波乱TOP3 → VIPルームの6部屋と完全連動
  - 確定後は JS（all_script.js）が results.json から 的中/不的中・3連単配当 を自動表示
"""
import json, html, re, os, sys, datetime, glob, hashlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pegasus_icons import IC

HUB = os.environ.get('PEGASUS_HUB', 'github-pages/goripapa-ikuji.github.io/boatrace')
WORK = os.environ.get('PEGASUS_WORK', 'work/boatrace')
TPL_PATH = f'{WORK}/template_all.html'
WATER_PATH = f'{WORK}/water_base.json'
HIST_PATHS = [
    f'{HUB}/data/history.json',
    f'{WORK}/history.json',
]
WEEKDAY_EN = ['MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT', 'SUN']
# 2027-01-02: 固定のサイト情報ページ（sitemap.xml に収録。ページを改定したら lastmod を更新する）
STATIC_PAGES = ['about', 'terms', 'privacy', 'contact']
STATIC_PAGES_LASTMOD = '2027-01-02'
# 2027-01-02: Google AdSense 確認用コード（publisher ID: pub-4036052249480953）。全公開HTMLの <head> 内に1回。
ADSENSE_SNIPPET = '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-4036052249480953" crossorigin="anonymous"></script>'

ALL_VENUES = [
    ('01', '桐生'), ('02', '戸田'), ('03', '江戸川'), ('04', '平和島'), ('05', '多摩川'), ('06', '浜名湖'),
    ('07', '蒲郡'), ('08', '常滑'), ('09', '津'), ('10', '三国'), ('11', 'びわこ'), ('12', '住之江'),
    ('13', '尼崎'), ('14', '鳴門'), ('15', '丸亀'), ('16', '児島'), ('17', '宮島'), ('18', '徳山'),
    ('19', '下関'), ('20', '若松'), ('21', '芦屋'), ('22', '福岡'), ('23', '唐津'), ('24', '大村'),
]
KIND_ICON = {'モーニング': IC['sunrise'], 'デイ': IC['sun'], 'ナイター': IC['moon'], 'ミッドナイト': IC['moon']}
# 2026-12-28: 時間帯カラー区分（class: tb-*／右上はアイコンのみの丸バッジ・文字なし）
#   モーニング=黄 / デイ=橙 / ナイター=紫（ミッドナイトは深い紫）
TIME_BAND = {'モーニング': 'tb-morning', 'デイ': 'tb-day', 'ナイター': 'tb-nighter', 'ミッドナイト': 'tb-midnight'}


def esc(s):
    return html.escape(str(s), quote=True)


def normalize(s):
    table = {ord(c): ord(c) - 0xFEE0 for c in '０１２３４５６７８９ＡＢＣＤＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺａｂｃｄｅｆｇｈｉｊｋｌｍｎｏｐｑｒｓｔｕｖｗｘｙｚ'}
    s = str(s).translate(table)
    return re.sub(r'\s+', ' ', s).strip()


def fnum(v):
    if v is None:
        return None
    s = str(v).strip()
    if s in ('', '-', '—', 'None'):
        return None
    try:
        return float(s.replace('%', ''))
    except Exception:
        return None


def fmt_pct(v, digits=1):
    if v is None:
        return '—'
    return f'{v:.{digits}f}%'


# ------------------------------------------------------------ official meet grade badge
def grade_key(g):
    u = normalize(g or '').upper()
    if u.startswith('SG'):
        return 'sg'
    if u.startswith('PG1') or u in ('G1', 'PG1'):
        return 'g1'
    if u.startswith('PG2') or u in ('G2', 'PG2'):
        return 'g2'
    if u.startswith('G3'):
        return 'g3'
    return 'ippan'


def grade_label(g):
    u = normalize(g or '').upper()
    if u.startswith('SG'):
        return 'SG'
    if u.startswith('PG1'):
        return 'G1'
    if u.startswith('PG2'):
        return 'G2'
    if u in ('G1', 'G2', 'G3'):
        return u
    return '一般'


def grade_badge(g, extra_cls=''):
    label = grade_label(g)
    cls = 'grd grd-' + grade_key(g) + ((' ' + extra_cls) if extra_cls else '')
    return f'<span class="{cls}">{esc(label)}</span>', label


def _stat_num(n):
    return f'{int(round(float(n or 0))):,}'


def _stat_signed(n):
    n = int(round(float(n or 0)))
    if n > 0:
        return '+' + f'{n:,}'
    if n < 0:
        return '−' + f'{abs(n):,}'
    return '±0'


def _stat_date_label(iso):
    try:
        y, m, d = str(iso).split('-')
        return f'{int(m)}/{int(d)}'
    except Exception:
        return str(iso or '—')


def load_history():
    for p in HIST_PATHS:
        if os.path.exists(p):
            try:
                return json.load(open(p, encoding='utf-8'))
            except Exception:
                return None
    return None


# ------------------------------------------------------------ 荒れ度スコア（イン逃げ期待度／波乱期待度）
# 2026-12-26: 4段階・すべて4文字（70%〜 鉄板期待／55〜69% 本命期待／40〜54% 中穴期待／〜39% 波乱期待）
SCORE_LEVELS = [(70, '鉄板期待', 'katai'), (55, '本命期待', 'yayakatai'), (40, '中穴期待', 'chuana'), (0, '波乱期待', 'haran')]


def _e_gr(e):
    return str(e.get('gr') or '—')


def _e_st(e):
    if e.get('st') not in (None, ''):
        try:
            return float(e['st'])
        except Exception:
            pass
    se = e.get('se')
    if se and len(se) > 3 and se[3] not in (None, ''):
        try:
            return float(se[3])
        except Exception:
            pass
    return 0.17


def _e_nr(e):
    try:
        return float(e.get('nr'))
    except Exception:
        return 5.0


def _e_lr(e):
    v = e.get('lr')
    if v in (None, '', 0, 0.0):
        return _e_nr(e)
    try:
        return float(v)
    except Exception:
        return _e_nr(e)


def _e_m2(e, avg):
    v = e.get('m2')
    if v in (None, '', 0, 0.0):
        return avg
    try:
        return float(v)
    except Exception:
        return avg


def _pct_txt(v):
    s = f'{v:.1f}'
    return s[:-2] if s.endswith('.0') else s


def score_race(j, race, venue_c1):
    E = {e['no']: e for e in race.get('e', []) if e.get('no')}
    if 1 not in E or len(E) < 6:
        return None
    b1 = E[1]
    others = [E[i] for i in range(2, 7)]
    k = b1.get('k')
    personal = bool(k)
    if personal and k and k[0] is not None:
        c1 = float(k[0])
    elif venue_c1 is not None:
        c1 = float(venue_c1)
    else:
        c1 = 58.0
    mvals = []
    for e in race['e']:
        v = e.get('m2')
        if v not in (None, '', 0, 0.0):
            try:
                mvals.append(float(v))
            except Exception:
                pass
    mavg = sum(mvals) / len(mvals) if mvals else 35.0

    nr1 = _e_nr(b1); lr1 = _e_lr(b1); st1 = _e_st(b1); m1 = _e_m2(b1, mavg)
    anr = sum(_e_nr(e) for e in others) / 5
    alr = sum(_e_lr(e) for e in others) / 5
    am2 = sum(_e_m2(e, mavg) for e in others) / 5
    ast = sum(_e_st(e) for e in others) / 5

    s = 50 + (c1 - 58) * 1.1 + (nr1 - anr) * 4.5 + (lr1 - alr) * 2.0 + (m1 - am2) * 0.35 + (ast - st1) * 60
    threat = 0.0
    who = others[0]
    for e in others:
        t = (_e_nr(e) - nr1) * 3.2 + (_e_lr(e) - lr1) * 1.2 + (_e_m2(e, mavg) - m1) * 0.12 + (st1 - _e_st(e)) * 25
        if t > threat:
            threat = t
            who = e
    s -= threat * 0.9
    si = int(round(max(8.0, min(95.0, s))))
    lv, cls = '波乱期待', 'haran'
    for th, l, c in SCORE_LEVELS:
        if si >= th:
            lv, cls = l, c
            break
    if cls in ('katai', 'yayakatai'):
        why = f'1号ST{st1:.2f}・1C1着率{_pct_txt(c1)}%'
    else:
        wl = f'外枠{who["no"]}号{_e_gr(who)} {_e_nr(who):.2f}' if who['no'] >= 4 else f'{who["no"]}号{_e_gr(who)} {_e_nr(who):.2f}'
        why = f'1号勝率{nr1:.2f}・{wl}'
    # s=イン逃げ期待度（0〜100%）, h=波乱期待度（= 100 − s）, sf=丸め前のスコア（並び順の同点解消に使う）
    return {'s': si, 'sf': round(s, 2), 'h': 100 - si, 'lv': lv, 'cls': cls, 'w': why}


def compute_scores(alldata, ven_c1):
    scores = {}
    for j, d in alldata.items():
        vc1 = ven_c1.get(j)
        for r in d.get('races', []):
            if r.get('r') is None:
                continue
            sc = score_race(j, r, vc1)
            if sc:
                scores[f'{j}-{r["r"]}'] = sc
    return scores


def venue_c1_map(venue_stats):
    out = {}
    for j, vs in (venue_stats or {}).items():
        if vs and vs.get('available'):
            c = (vs.get('courses') or {}).get('1', {}).get('finish', [None])
            if c and c[0] is not None:
                out[j] = c[0]
    return out


# ------------------------------------------------------------ venue analysis (水面タブ: 固定データ water_base.json)
def compute_venues(water):
    va = {}
    for j, v in (water.get('venues') or {}).items():
        vs = (water.get('venueStats') or {}).get(j, {})
        memo = vs.get('memo', {}) or {}
        courses = vs.get('courses', {}) or {}
        item = {
            'jcd': j, 'name': v['name'], 'kind': v.get('kind', ''), 'day': v.get('day', ''),
            'loc': memo.get('所在地', '—'), 'water': memo.get('水質', '—'),
            'tide': memo.get('干満差', '—'), 'motor': memo.get('モーター', '—'),
            'record': memo.get('レコード', '—'), 'available': bool(vs.get('available')),
            'title': normalize(v.get('title', '')), 'range': v.get('range', ''), 'r12': v.get('r12', ''),
            'in1': None, 'esc': None, 'mak': None, 'sashi': None,
            'course_r1': [None] * 6, 'winter1': None,
        }
        if vs.get('available'):
            r1 = [courses[str(c)]['finish'][0] for c in range(1, 7)]
            tot = sum(x for x in r1 if x is not None)
            if tot > 0:
                w = {'逃げ': 0.0, '捲り': 0.0, '差し': 0.0, '捲り差し': 0.0, '抜き': 0.0, '恵まれ': 0.0}
                for c in range(1, 7):
                    share = (r1[c - 1] or 0) / tot
                    km = courses[str(c)]['kimarite']
                    for k in w:
                        w[k] += share * (km.get(k) or 0)
                item['in1'] = r1[0]
                item['course_r1'] = r1
                item['esc'] = w['逃げ']
                item['mak'] = w['捲り'] + w['捲り差し']
                item['sashi'] = w['差し'] + w['抜き']
                item['meg'] = w['恵まれ']
            seasonal = vs.get('seasonal', {}) or {}
            item['winter1'] = (seasonal.get('冬季') or {}).get('1')
        va[j] = item
    valid = [x for x in va.values() if x['in1'] is not None]
    for x in valid:
        x['rank'] = 1 + sum(1 for y in valid if y['in1'] > x['in1'])
        if x['in1'] >= 60:
            x['level'], x['lv_cls'] = '強い', 'lv-strong'
        elif x['in1'] >= 56:
            x['level'], x['lv_cls'] = 'やや強い', ''
        elif x['in1'] >= 53:
            x['level'], x['lv_cls'] = '標準', 'lv-mid'
        else:
            x['level'], x['lv_cls'] = 'やや弱い', 'lv-weak'
        mak, sashi, in1 = x['mak'] or 0, x['sashi'] or 0, x['in1']
        if in1 < 53:
            x['advice'] = 'イン受難水面。外枠のまくり・差しの一撃を狙うならチャンス。'
        elif mak >= 28:
            x['advice'] = 'まくり比率が高め。2〜4コースの攻め上がりを警戒。'
        elif sashi >= 13.5:
            x['advice'] = '差しが決まりやすい水面。2〜3コースの差し込みに注意。'
        elif in1 >= 60:
            x['advice'] = 'イン信頼度が高い水面。1コースを軸にした堅実な組み立てが有効。'
        else:
            x['advice'] = 'インやや優勢。1コース主軸に、まくり・差しの押さえを添えて。'
    for x in va.values():
        if x['in1'] is None:
            x['rank'] = '—'
            x['level'], x['lv_cls'] = '—', ''
            x['advice'] = '公式データ未取得のため分析なし。'
    return va


# ------------------------------------------------------------ stats box（無料予想タブ上部）
def build_stats_box(day):
    hist = day.get('history') or {}
    today_iso = str(day.get('date') or '')
    days = [d for d in (hist.get('days') or []) if int(d.get('races') or 0) > 0]
    today = next((d for d in days if str(d.get('date')) == today_iso), None)
    rows = sorted(days, key=lambda d: str(d.get('date') or ''), reverse=True)

    def agg(ds):
        return (sum(int(d.get('races') or 0) for d in ds),
                sum(int(d.get('hits') or 0) for d in ds),
                sum(int(d.get('stake') or 0) for d in ds),
                sum(int(d.get('payout') or 0) for d in ds))

    c_races, c_hits, c_stake, c_payout = agg(days)
    t_total = len(day.get('races') or []) or 10
    t_races = int(today.get('races') or 0) if today else 0
    t_hits = int(today.get('hits') or 0) if today else 0
    t_stake = int(today.get('stake') or 0) if today else 0
    t_payout = int(today.get('payout') or 0) if today else 0
    t_roi = (t_payout / t_stake * 100) if (t_races > 0 and t_stake > 0) else None
    c_roi = (c_payout / c_stake * 100) if c_stake > 0 else None
    c_hitrate = (c_hits / c_races * 100) if c_races > 0 else None
    c_net = c_payout - c_stake
    since = _stat_date_label(rows[-1].get('date')) if rows else ''
    updated = esc(hist.get('updated') or '')

    if today and t_races > 0:
        t_badge = '確定'
        t_note = f'確定 {t_races}/{t_total}R' + (f' ・ 集計 {updated}' if updated else ' ・ 22:30集計')
    else:
        t_badge = '結果集計待ち'
        t_note = '結果集計待ち（22:30更新）'

    day_rows = []
    for d in rows:
        r = int(d.get('races') or 0)
        h = int(d.get('hits') or 0)
        s = int(d.get('stake') or 0)
        p = int(d.get('payout') or 0)
        roi = (p / s * 100) if s > 0 else None
        net = p - s
        ncls = 'is-plus' if net > 0 else ('is-minus' if net < 0 else '')
        day_rows.append(
            '<li class="sday">'
            f'<div class="sday-l1"><b class="sday-date">{esc(_stat_date_label(d.get("date")))}</b><span class="sday-res">{h}/{r}R 的中</span>'
            f'<span class="sday-roi">{("—" if roi is None else f"{roi:.1f}")}<small>%</small></span></div>'
            f'<div class="sday-l2"><span>投資 {s:,}円</span><span>払戻 {p:,}円</span><span class="sday-net {ncls}">収支 {_stat_signed(net)}円</span></div>'
            '</li>')
    day_html = ''.join(day_rows) if day_rows else '<li class="sday-empty">集計済みの日はまだありません</li>'
    hist_json = json.dumps(hist, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')

    return (
        '<section class="stats-box" id="stats-box" role="region" aria-label="無料予想 今日の結果・累計成績・日別の結果一覧">\n'
        f'  <div class="stats-top"><span class="stats-title">{IC["trend"]} 無料予想 成績</span><span class="stats-tag">厳選5点・1点100円 平買い</span></div>\n'
        '  <p class="stats-note" id="stats-note">※予想の検証成績です。実際に舟券を購入したものではありません（1点100円換算）。</p>\n'
        '  <div class="stats-duo">\n'
        '    <article class="scard scard-today" id="st-today" aria-label="今日の結果">\n'
        f'      <div class="sc-head"><span class="sc-k">今日の結果</span><span class="sc-badge{" is-wait" if t_races == 0 else ""}" id="st-today-badge">{esc(t_badge)}</span></div>\n'
        f'      <div class="sc-main"><b class="sc-big" id="st-today-roi">{("—" if t_roi is None else f"{t_roi:.1f}")}</b><small>% 回収率</small></div>\n'
        '      <dl class="sc-grid">\n'
        f'        <div><dt>確定</dt><dd id="st-today-races">{t_races}<small>/{t_total}R</small></dd></div>\n'
        f'        <div><dt>的中</dt><dd id="st-today-hits">{t_hits}<small>R</small></dd></div>\n'
        f'        <div><dt>投資</dt><dd id="st-today-stake">{t_stake:,}<small>円</small></dd></div>\n'
        f'        <div><dt>払戻</dt><dd id="st-today-payout">{t_payout:,}<small>円</small></dd></div>\n'
        '      </dl>\n'
        f'      <p class="sc-note" id="st-today-note">{esc(t_note)}</p>\n'
        '    </article>\n'
        '    <article class="scard scard-total" id="st-total" aria-label="累計成績">\n'
        f'      <div class="sc-head"><span class="sc-k">累計成績</span><span class="sc-badge" id="st-total-since">{esc(since + "〜") if since else "集計前"}</span></div>\n'
        f'      <div class="sc-main"><b class="sc-big" id="st-total-roi">{("—" if c_roi is None else f"{c_roi:.1f}")}</b><small>% 回収率</small></div>\n'
        '      <dl class="sc-grid">\n'
        f'        <div><dt>実施</dt><dd id="st-total-races">{c_races}<small>R</small></dd></div>\n'
        f'        <div><dt>的中率</dt><dd id="st-total-hitrate">{("—" if c_hitrate is None else f"{c_hitrate:.1f}")}<small>%</small></dd></div>\n'
        f'        <div><dt>投資</dt><dd id="st-total-stake">{c_stake:,}<small>円</small></dd></div>\n'
        f'        <div><dt>払戻</dt><dd id="st-total-payout">{c_payout:,}<small>円</small></dd></div>\n'
        '      </dl>\n'
        f'      <p class="sc-note" id="st-total-note">{IC["cal"]} 収支 <b id="st-total-net">{_stat_signed(c_net)}円</b> ・ 1R500円 平買い</p>\n'
        '    </article>\n'
        '  </div>\n'
        '  <details class="sdays" id="sdays">\n'
        f'    <summary class="sdays-sum"><span>{IC["list"]} 日別の結果一覧</span><span class="sdays-cnt" id="sdays-cnt">{len(rows)}日分</span><span class="sdays-chev" aria-hidden="true"><svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="m6 9 6 6 6-6"/></svg></span></summary>\n'
        f'    <ul class="sdays-list" id="sdays-list">{day_html}</ul>\n'
        '  </details>\n'
        f'  <p class="stats-start">{IC["moon"]} <b>10分おきに公式結果から自動集計</b><span>日中は確定Rから途中経過を表示、夜22:30に確定集計</span></p>\n'
        '</section>\n'
        f'<script type="application/json" id="pg-history-json">{hist_json}</script>'
    )


def venue_times(day, j):
    d = day['alldata'].get(j)
    if d:
        races = d.get('races') or []
        ts = [str((r or {}).get('t') or '') for r in races]
        if len(ts) == 12 and all(ts):
            return str(d.get('date') or day['date']), ts
    return str(day['date']), []


def build_venue_tiles(day):
    out = []
    venues = day['venues']
    featured = {r['jcd']: r for r in day['races']}
    for j, name in ALL_VENUES:
        v = venues.get(j)
        if not v:
            out.append(f'''<div class="vtile is-off" aria-disabled="true">
  <span class="vt-top"><b class="vt-name">{esc(name)}</b><span class="vt-kind" aria-hidden="true">—</span></span>
  <span class="vt-off">本日開催なし</span>
</div>''')
            continue
        r = featured.get(j)
        dayw = normalize(v.get('day', ''))
        # 2026-12-27: 最終日を「優勝戦」に置換しない（最終日は最終日のまま表示。優勝戦は12R等のレース側の情報）
        if dayw == '最終日':
            day_html = '<span class="vt-day is-yusho">最終日</span>'
        else:
            day_html = f'<span class="vt-day is-day">{esc(dayw)}</span>'
        kind_ic = KIND_ICON.get(v.get('kind', ''), '')
        _kind = str(v.get('kind') or '').strip()
        tb_key = TIME_BAND.get(_kind, '')
        cls = 'vtile is-held has-race' + (' has-feat' if r else '') + (f' {tb_key}' if tb_key else '')
        if tb_key:
            kind_html = f'<span class="vt-kind vt-tb" aria-hidden="true">{kind_ic}</span>'
        else:
            kind_html = f'<span class="vt-kind" aria-hidden="true">{kind_ic}</span>'
        badge_html, g_label = grade_badge(v.get('grade', '一般'))
        aria = f'{name} {_kind + " " if _kind else ""}{g_label} {dayw} 直近締切のレース（1R〜12R）の出走表を表示' + (' 無料予想(12R)あり' if r else '')
        crown = f'<span class="vt-crown" aria-hidden="true">{IC["crown"]}</span>' if r else ''
        vdate, vtimes = venue_times(day, j)
        t1 = vtimes[0] if vtimes else '—'
        times_attr = f' data-date="{esc(vdate)}" data-times="{esc(",".join(vtimes))}"' if vtimes else ''
        out.append(f'''<button type="button" class="{cls}" data-jcd="{j}" data-grade="{esc(g_label)}" data-kind="{esc(_kind)}"{times_attr} aria-label="{esc(aria)}">
  <span class="vt-top"><b class="vt-name">{esc(name)}</b>{kind_html}</span>
  <span class="vt-badges">{badge_html}{day_html}</span>
  <span class="vt-time"><span class="vt-r">1R</span> <b>{esc(t1)}</b><span class="vt-dl"></span>{crown}</span>
  <span class="vt-done-tag" aria-hidden="true">全R終了</span>
  <span class="vt-cxl" aria-hidden="true">中止</span>
</button>''')
    return '\n'.join(out)


def feat_tickets_for(day, j):
    d = day['alldata'].get(j) or {}
    f = d.get('feat') or {}
    ts = [str(t) for t in (f.get('tickets') or []) + (f.get('ana') or [])]
    if f.get('r') and ts:
        return int(f['r']), ts
    return 12, []


CAT_BADGE = {
    'yusho': ('b-yusho', '優勝戦'),
    'dream': ('b-dream', 'DR'),
    'junyu': ('b-junyu', '準優'),
}


def build_race_pills(day):
    out = []
    for i, r in enumerate(day['races']):
        bc, bt = CAT_BADGE.get(r.get('cat'), ('b-toku', '特選'))
        badge = f'<span class="rp-badge {bc}">{bt}</span>'
        active = ' is-active' if i == 0 else ''
        fr, tk = feat_tickets_for(day, r['jcd'])
        extra = f' data-date="{esc(day.get("date", ""))}" data-feat-r="{fr}"'
        if tk:
            extra += f' data-tickets="{esc(",".join(tk))}"'
        out.append(f'''<button type="button" class="rpill{active}" data-jcd="{r["jcd"]}"{extra} aria-pressed="{'true' if i == 0 else 'false'}" aria-label="{esc(r["venue"])} {fr}R {r["time"]} {esc(r["catlabel"])} 無料予想">
  <span class="rp-main">
    <span class="rp-name"><span class="rp-ven">{esc(r["venue"])}</span><span class="rp-r">{fr}R</span>{badge}</span>
  </span>
  <span class="rp-time">{esc(r["time"])}</span>
</button>''')
    return '\n'.join(out)


def build_water_rank(va):
    order = sorted([x for x in va.values() if x['in1'] is not None], key=lambda x: -x['in1'])
    rows = []
    for i, x in enumerate(order, 1):
        w = max(0.0, min(100.0, x['in1']))
        cls = ' is-top3' if i <= 3 else ''
        rows.append(f'''<li class="wg-rank-row{cls}">
  <span class="wg-rank-no">{i}</span>
  <span class="wg-rank-name">{esc(x["name"])}</span>
  <span class="wg-rank-bar"><i style="width:{w:.1f}%"></i></span>
  <span class="wg-rank-val">{x["in1"]:.1f}<small>%</small></span>
  <span class="wg-rank-lv {x["lv_cls"]}">{esc(x["level"])}</span>
</li>''')
    return '\n'.join(rows)


def build_attack_list(va, key, scale=None):
    order = sorted([x for x in va.values() if x[key] is not None], key=lambda x: -x[key])[:5]
    rows = []
    for i, x in enumerate(order, 1):
        w = max(0.0, min(100.0, x[key]))
        cls = 'gd' if key == 'mak' else 'em'
        rows.append(f'''<div class="wg-attack-row"><span class="wg-attack-rank">{i}</span><b>{esc(x["name"])}</b><span class="wg-prog {cls} wg-attack-bar"><i style="width:{w:.1f}%"></i></span><span class="wg-attack-val">{x[key]:.1f}%</span></div>''')
    return '\n'.join(rows)


def build_water_cards(va, day, wn=None):
    '''水面データタブの会場カード。
    2026-12-27: 統計値（in1/コース別/攻略）は固定の水面データ（water_base.json）だが、
    「本日/当日の開催情報」（ミーティング名・日目・開催種別・12R締切時刻）は当日の会場データから差し替える。
    本日開催なしの会場は「本日開催なし」と表示し、出走表ボタン（data-goto-venue）は出さない。'''
    wn = wn or len(va)
    featured = {r['jcd']: r for r in day['races']}
    day_venues = day.get('venues') or {}
    alldata = day.get('alldata') or {}
    is_cur = bool(day.get('isCurrent'))
    tw = '本日' if is_cur else '当日'
    cards = []
    for j in sorted(va.keys()):
        x = va[j]
        c1 = x['in1']
        w_in = max(0.0, min(100.0, c1 or 0))
        tech = ''
        if x['esc'] is not None:
            def row(label, val, cls):
                w = max(0.0, min(100.0, val))
                return f'<div class="wg-tech-row"><span>{label}</span><div class="wg-prog {cls}"><i style="width:{w:.1f}%"></i></div><b>{val:.1f}%</b></div>'
            tech = (row('逃げ', x['esc'], 'em') + row('まくり', x['mak'], 'gd') + row('差し・抜き', x['sashi'], 'mt'))
        cboxes = []
        for c in range(1, 7):
            v = x['course_r1'][c - 1]
            if v is None:
                cboxes.append(f'<div class="wg-cbox"><em>—</em><div class="wg-cbar"><i style="height:2px"></i></div><small>{c}</small></div>')
            else:
                h = max(3, min(20, v / 70 * 20))
                cboxes.append(f'<div class="wg-cbox"><em>{v:.1f}</em><div class="wg-cbar"><i style="height:{h:.1f}px"></i></div><small>{c}</small></div>')
        winter = fmt_pct(x['winter1'], 1)
        # --- 当日の開催情報（開催中のみ）
        v = day_venues.get(j)
        held = bool(v)
        if held:
            w_title = normalize(v.get('title', '') or x['title'])
            w_day = normalize(v.get('day', '') or x['day'])
            w_kind = v.get('kind', '') or x['kind']
            w_r12 = ''
            races = (alldata.get(j) or {}).get('races') or []
            if len(races) >= 12 and races[11].get('t'):
                w_r12 = str(races[11].get('t'))
            if not w_r12:
                w_r12 = v.get('r12') or x['r12']
            meet_html = f'<p class="wg-meet">{esc(w_title)} ・ {esc(w_day)}</p>'
            foot_today = f'{tw}{esc(w_kind)} ・ 12R {esc(w_r12)}'
            r = featured.get(j)
            if r:
                goto = f'<br><button type="button" class="wg-goto" data-goto-race="{j}">{IC["target"]} {esc(x["name"])}の無料予想（12R）を見る →</button>'
            else:
                goto = f'<br><button type="button" class="wg-goto" data-goto-venue="{j}">{IC["flag"]} {esc(x["name"])}の全12レース出走表を見る →</button>'
        else:
            meet_html = f'<p class="wg-meet wg-meet-off">{tw}開催なし</p>'
            foot_today = f'{tw}開催なし'
            goto = ''
        cards.append(f'''<article class="wg-card{'' if held else ' is-notheld'}" id="wg-{j}">
  <div class="wg-top">
    <span class="wg-no">{j}</span>
    <div class="wg-name-w">
      <h3 class="wg-name">{esc(x["name"])}</h3>
      {meet_html}
      <p class="wg-loc">{esc(x["loc"])} ・ {esc(x["water"])} ・ 干満差{esc(x["tide"])} ・ モーター{esc(x["motor"])}</p>
    </div>
    <span class="wg-lv {x["lv_cls"]}">{esc(x["level"])}</span>
  </div>
  <div class="wg-in">
    <div class="wg-in-head"><span>イン逃げ力（1コース1着率）</span><strong>{c1:.1f}<small>%</small></strong></div>
    <div class="wg-prog gd"><i style="width:{w_in:.1f}%"></i></div>
    <div class="wg-in-foot"><span>{wn}場中 {x["rank"]}位 ・ {foot_today}</span><span>冬季 {winter}</span></div>
  </div>
  <div class="wg-tech">
    {tech}
  </div>
  <div class="wg-courses-title">コース別1着率（1→6コース）</div>
  <div class="wg-courses">
    {''.join(cboxes)}
  </div>
  <p class="wg-advice"><b>攻略</b>{esc(x["advice"])}</p>{goto}
</article>''')
    return '\n'.join(cards)


def glbtn(term, label=None):
    lab = label or term
    return (f'<button type="button" class="gl gl-q" data-gloss="{esc(term)}" aria-label="{esc(term)}の用語解説を開く">'
            f'{esc(lab)}{IC["help"]}</button>')


# ------------------------------------------------------------ おすすめ（鉄板・波乱レースランキング＋ピックアップ6R）
def rank_items(day):
    scores = day['scores']
    alldata = day['alldata']
    items = []
    for key, sc in scores.items():
        j, rno = key.split('-')
        rno = int(rno)
        d = alldata.get(j) or {}
        race = next((x for x in d.get('races', []) if x.get('r') == rno), None)
        if not race:
            continue
        items.append({'j': j, 'r': rno, 'name': d.get('name') or '', 't': race.get('t', ''), 'sc': sc})
    return items


def ranking_orders(day):
    """鉄板 TOP20（イン逃げ期待度が高い順）／波乱 TOP20（波乱期待度が高い順=イン逃げ期待度が低い順）。
    同点は従来の並び（場コード→R番）で安定的に決める（前日までの「ピックアップ6R」＝VIPルーム6部屋と一致させる）。"""
    items = rank_items(day)
    katai = sorted(items, key=lambda x: (-x['sc']['s'], x['j'], x['r']))[:20]
    haran = sorted(items, key=lambda x: (x['sc']['s'], x['j'], x['r']))[:20]
    return katai, haran


def _pk_item(it, rank, haran):
    sc = it['sc']
    cls = 'pk-haran' if haran else 'pk-katai'
    val = sc['h'] if haran else sc['s']
    aria = f"{it['name']} {it['r']}R {it['t']} 波乱度{sc['lv']} {'波乱期待度' if haran else 'イン逃げ期待度'}{val}% このレースへジャンプ"
    return (f'<div class="pk-item {cls} pk-{sc["cls"]}" data-pick-jcd="{it["j"]}" data-pick-rno="{it["r"]}" '
            f'data-level="{esc(sc["lv"])}" data-score="{val}">\n'
            f'  <button type="button" class="pk-go" data-pick-jump="1" aria-label="{esc(aria)}"></button>\n'
            f'  <span class="pk-rank" aria-hidden="true">{rank}</span>\n'
            f'  <span class="pk-main"><b class="pk-ven">{esc(it["name"])}</b><span class="pk-r">{it["r"]}R</span><span class="pk-t">{esc(it["t"])}</span></span>\n'
            f'  <span class="rbg-lv">{esc(sc["lv"])}</span>\n'
            f'  <span class="pk-val">{val}<small>%</small></span>\n'
            f'  <span class="pk-why">{esc(sc["w"])}</span>\n'
            f'  <button type="button" class="pk-vipgo" data-goto-vip-room="{it["j"]}-{it["r"]}" aria-label="{esc(it["name"])} {it["r"]}R のVIPルームで予想を投稿する">VIPルームへ行く（予想を投稿） <span aria-hidden="true">→</span></button>\n'
            f'</div>')


def _rank_row(it, rank, mode):
    sc = it['sc']
    haran = mode == 'haran'
    val = sc['h'] if haran else sc['s']
    is_pick = rank <= 3
    aria = (f"{it['name']} {it['r']}R {it['t']} 波乱度{sc['lv']} "
            f"{'波乱期待度' if haran else 'イン逃げ期待度'}{val}% 第{rank}位 このレースへジャンプ")
    vip = (f'<button type="button" class="rr-vip" data-goto-vip-room="{it["j"]}-{it["r"]}" '
           f'aria-label="{esc(it["name"])} {it["r"]}R のVIPルームで予想を投稿する">VIP (予想を投稿) <span aria-hidden="true">→</span></button>') if is_pick else ''
    medal = f'<span class="rk-medal">{rank}</span>' if rank <= 3 else f'<span class="rr-plain">{rank}</span>'
    return (f'<li class="rr-item rr-{sc["cls"]}{" is-pick" if is_pick else ""}" data-jcd="{it["j"]}" data-rno="{it["r"]}" '
            f'data-time="{esc(it["t"])}" data-sf="{sc["sf"]}" data-score="{sc["s"]}" data-haran="{sc["h"]}" '
            f'data-level="{esc(sc["lv"])}" data-cls="{sc["cls"]}" data-rank="{rank}" data-rr-mode="{mode}" '
            f'data-pick-jcd="{it["j"]}" data-pick-rno="{it["r"]}" aria-label="{esc(aria)}">\n'
            f'  <span class="rr-no">{medal}</span>\n'
            f'  <span class="rr-main">\n'
            f'    <span class="rr-l1"><b class="rr-ven">{esc(it["name"])}</b><span class="rr-r">{it["r"]}R</span><span class="rr-t">{esc(it["t"])}</span><span class="rbg-lv">{esc(sc["lv"])}</span></span>\n'
            f'    <span class="rr-why">{esc(sc["w"])}</span>\n'
            f'    <span class="rr-res" data-res-slot></span>\n'
            f'  </span>\n'
            f'  <span class="rr-side"><span class="rr-val">{val}<small>%</small></span>{vip}</span>\n'
            f'</li>')


def build_value_panel(day):
    """🚨 緊急・妙味レース（独自モデル期待値スコアの歪みを自動検知）の外枠。

    中身は JS（all_script.js の renderValueRaces）が約10分おき更新の ./data/value_races.json を読んで描画する。
    - 発売前（evaluated==0）は「本日のオッズ発売待ち」だけを表示（捏造・仮数値なし）
    - 前日アーカイブ（isCurrent=false）は hidden で静かに非表示（JSもそのまま非表示を維持）
    """
    siren = IC.get('siren', '')
    hour = IC.get('hourglass', '')
    hid = '' if day.get('isCurrent') else ' hidden'
    return f'''<section class="evr" id="evr" aria-label="緊急・妙味レース（独自モデル期待値スコアの高いレースを自動検知）"{hid}>
  <div class="evr-head">
    <span class="evr-siren" aria-hidden="true">{siren}</span>
    <div class="evr-ht">
      <h3 class="evr-title">緊急・妙味レース</h3>
      <span class="evr-kicker">6R以降・予想確率12%以上を厳選 ・ 妙味2点のみ（的中率は追わず2点ベットで期待値を狙う）</span>
    </div>
    <span class="evr-live" id="evr-live" hidden>LIVE</span>
  </div>
  <div class="evr-body" id="evr-body" aria-live="polite">
    <p class="evr-wait"><span class="evr-wait-ic" aria-hidden="true">{hour}</span><span><b>本日のオッズ発売待ち</b>（発売開始後、約10分おきの自動更新で6R以降・予想確率12%以上の妙味レースを自動検知します）</span></p>
  </div>
  <p class="evr-foot" id="evr-foot"></p>
  <p class="evr-note">※6R以降のレースを対象に、出走表データ（全国・当地勝率／モーター2連／平均STなど）から独自モデルで算出した予想確率が12%以上のレースだけを厳選しています。買い目は「妙味2点のみ」で、公式オッズ30倍以上・期待値スコア200%超の買い目（1点だけのときは2・3着折り返しを実測オッズで2点目に補充）を、期待値スコアに応じた5段階の「妙味期待度（★3〜★5）」とともに表示します。的中率は追わず、あくまで2点ベットで期待値を狙うコーナーです。予想であり的中を保証するものではありません。オッズは約10分おきに公式から自動更新（変動します）。</p>
</section>
'''


def build_maezuke_panel(day):
    """🔥 緊急・前付R（展示進入が枠なりからズレたレース）の外枠。

    中身は JS（all_script.js の renderMaeRaces）が約10分おき更新の ./data/maezuke_races.json を読んで描画する。
    """
    flame = IC.get('flame', '')
    hour = IC.get('hourglass', '')
    hid = '' if day.get('isCurrent') else ' hidden'
    return f'''<section class="evr mae" id="mae" aria-label="緊急・前付レース（展示進入が枠なりからズレたレースを自動検知）"{hid}>
  <div class="evr-head mae-head">
    <span class="evr-siren mae-siren" aria-hidden="true">{flame}</span>
    <div class="evr-ht">
      <h3 class="evr-title">緊急・前付レース</h3>
      <span class="evr-kicker">スタート展示の進入が枠なり（123456）から1艇でもズレたレースを約10分おきに自動検知</span>
    </div>
    <span class="evr-live mae-live" id="mae-live" hidden>LIVE</span>
  </div>
  <div class="evr-body" id="mae-body" aria-live="polite">
    <p class="evr-wait"><span class="evr-wait-ic" aria-hidden="true">{hour}</span><span><b>本日の前付レースをチェック中</b>（スタート展示の進入が枠なりからズレたレースを約10分おきに自動検知します）</span></p>
  </div>
  <p class="evr-foot" id="mae-foot"></p>
  <p class="evr-note">※ボートレース公式「直前情報」のスタート展示（コース・並び）から、進入が枠なり（1・2・3・4・5・6）と1艇でも異なるレースを自動検知しています。展示と本番で進入が変わることもあります。予想であり的中を保証するものではありません。約10分おきに自動更新。</p>
</section>
'''


def build_tilt_panel(day):
    """🟢 緊急・チルトR（展示チルト +1.5以上の跳ね上げ）の外枠。

    中身は JS（all_script.js の renderTiltRaces）が約10分おき更新の ./data/tilt_races.json を読んで描画する。
    """
    patrol = IC.get('patrol', '')
    hour = IC.get('hourglass', '')
    hid = '' if day.get('isCurrent') else ' hidden'
    return f'''<section class="evr tilt" id="tilt" aria-label="緊急・チルトR（チルト+1.5以上の跳ね上げを自動検知）"{hid}>
  <div class="evr-head tilt-head">
    <span class="evr-siren tilt-siren" aria-hidden="true">{patrol}</span>
    <div class="evr-ht">
      <h3 class="evr-title">緊急・チルトR</h3>
      <span class="evr-kicker">直前情報のチルト +1.5以上の跳ね上げ艇を約10分おきに自動検知（+2.0以上は激アツ大跳ね🔥）</span>
    </div>
    <span class="evr-live tilt-live" id="tilt-live" hidden>LIVE</span>
  </div>
  <div class="evr-body" id="tilt-body" aria-live="polite">
    <p class="evr-wait"><span class="evr-wait-ic" aria-hidden="true">{hour}</span><span><b>現在チルト+1.5以上の跳ね上げは未検知です</b>（展示後の直前情報で約10分おきに自動検知します）</span></p>
  </div>
  <p class="evr-foot" id="tilt-foot"></p>
  <p class="evr-note">※ボートレース公式「直前情報」の展示タイム・チルト表から、チルトを +1.5 以上（+1.5 / +2.0 / +2.5 / +3.0 等）へ跳ね上げている艇があるレースを自動検知しています。チルトは展示時点のセッティングで、展示後に調整される場合があります。予想であり的中を保証するものではありません。約10分おきに自動更新。</p>
</section>
'''


def build_pick_panel(day):
    katai, haran = ranking_orders(day)
    if not katai:
        return ''
    pk_k = '\n'.join(_pk_item(x, i + 1, False) for i, x in enumerate(katai[:3]))
    pk_h = '\n'.join(_pk_item(x, i + 1, True) for i, x in enumerate(haran[:3]))
    rk_k = '\n'.join(_rank_row(x, i + 1, 'katai') for i, x in enumerate(katai))
    rk_h = '\n'.join(_rank_row(x, i + 1, 'haran') for i, x in enumerate(haran))
    return f'''<section class="pickpanel" id="pickpanel" aria-label="本日のピックアップ6R（皆様の予想を投稿しよう！・VIPルーム連動）">
  <div class="pk-head">
    <h3 class="pk-title">{IC["star"]} 本日のピックアップ6R</h3>
    <span class="pk-tag">鉄板TOP3 ＋ 波乱TOP3 ・ 予想投稿コーナー</span>
  </div>
  <p class="pk-catch"><span class="pk-catch-k">VIPルーム</span><b>皆様の予想を投稿しよう！</b><span class="pk-catch-go" aria-hidden="true">→</span></p>
  <div class="pk-vipcta">
    <button type="button" class="pk-vipbtn" data-goto-vip="1">{IC["gem"]} <span>VIPルームへ行く（予想を投稿する）</span><em>ピックアップ6R限定 ・ 3連単12点以内</em></button>
  </div>
  <p class="pk-basis" role="note">※{IC["help"]} <b>期待度の根拠</b>：「イン逃げ期待度」「波乱期待度」の数値は、<b>1号艇の1着率（1C1着率）</b>・<b>平均ST</b>・<b>モーター2連対率</b>・<b>当地成績（当地勝率）</b>・全国勝率・今節成績などを<b>独自モデルで数値化</b>した目安です（的中を保証するものではありません）。</p>
  <div class="pk-cols">
    <div class="pk-col pk-col-katai">
      <div class="pk-col-h"><span class="pk-h-lv">鉄板3選</span><span class="pk-h-s">{glbtn("イン逃げ期待度")}上位3R</span></div>
{pk_k}
    </div>
    <div class="pk-col pk-col-haran">
      <div class="pk-col-h"><span class="pk-h-lv pk-h-haran">波乱3選</span><span class="pk-h-s">{glbtn("波乱期待度")}上位3R</span></div>
{pk_h}
    </div>
  </div>
  <p class="pk-foot">※この6レースが本日の「予想投稿コーナー（VIPルーム）」の対象レースです（皆様の予想を閲覧・投稿できます）。各行の「VIPルームへ行く（予想を投稿）→」でそのレースの部屋へ直行。</p>
</section>

<section class="rrwrap" id="rrwrap" aria-label="鉄板・波乱レースランキング TOP20">
  <div class="rr-ctrl">
    <div class="rr-seg" role="group" aria-label="並び替え">
      <button type="button" class="rr-seg-btn is-active" data-rr-sort="score" aria-pressed="true">{IC["crown"]} 期待度順</button>
      <button type="button" class="rr-seg-btn" data-rr-sort="time" aria-pressed="false">{IC["cal"]} 締切時間順</button>
    </div>
    <div class="rr-filt" role="group" aria-label="ランキング絞り込み">
      <button type="button" class="rr-filt-btn is-active" data-rr-filter="all" aria-pressed="true">すべて</button>
      <button type="button" class="rr-filt-btn" data-rr-filter="katai" aria-pressed="false">鉄板</button>
      <button type="button" class="rr-filt-btn" data-rr-filter="haran" aria-pressed="false">波乱</button>
    </div>
    <p class="rr-count" id="rr-count" role="status" aria-live="polite"></p>
  </div>

  <section class="rr-block rr-block-katai" id="rank-katai" aria-label="鉄板レースランキング TOP20">
    <div class="rr-head">
      <h3 class="rr-title"><span class="rr-tic" aria-hidden="true">{IC["crown"]}</span>鉄板レースランキング <small>TOP20</small></h3>
      <p class="rr-sub">{glbtn("イン逃げ期待度")}が高い順 ・ 1着＝1号艇で<strong>的中</strong></p>
    </div>
    <ol class="rr-list" id="rr-list-katai" data-rr-mode="katai">
{rk_k}
    </ol>
    <p class="rr-empty" data-rr-empty="katai" hidden>条件に該当するレースはありません</p>
  </section>

  <section class="rr-block rr-block-haran" id="rank-haran" aria-label="波乱レースランキング TOP20">
    <div class="rr-head">
      <h3 class="rr-title"><span class="rr-tic" aria-hidden="true">{IC["bolt"]}</span>波乱レースランキング <small>TOP20</small></h3>
      <p class="rr-sub">{glbtn("波乱期待度")}が高い順 ・ 1着＝2〜6号艇で<strong>的中</strong></p>
    </div>
    <ol class="rr-list" id="rr-list-haran" data-rr-mode="haran">
{rk_h}
    </ol>
    <p class="rr-empty" data-rr-empty="haran" hidden>条件に該当するレースはありません</p>
  </section>

  <p class="rr-note">※{glbtn("イン逃げ期待度")}・{glbtn("波乱期待度")}は公式出走表の数値（1号艇の{glbtn("1C1着率")}・全国／当地勝率・{glbtn("モーター2連")}・平均STと外枠の強さ）から独自に算出した目安です。的中を保証するものではありません。<br>※レース確定後は10分おきの公式結果から <b>的中／不的中</b> と <b>3連単配当</b> を自動表示（鉄板＝1号艇1着で的中／波乱＝2〜6号艇が1着で的中）。</p>
</section>'''


def day_short(iso):
    """'2026-12-26' -> ('12/26(土)', '12/26', '土')"""
    y, m, d = [int(x) for x in str(iso).split('-')]
    wd = '月火水木金土日'[datetime.date(y, m, d).weekday()]
    return f'{m}/{d}({wd})', f'{m}/{d}', wd


def _today_jst():
    return (datetime.datetime.utcnow() + datetime.timedelta(hours=9)).strftime('%Y-%m-%d')


def day_tag(iso, today):
    if iso == today:
        return '本日開催', 'today'
    if iso > today:
        return '明日', 'tomorrow'
    if iso < today:
        return '確定結果', 'result'
    return '開催', 'day'


def _pill_tag(d, day, today):
    iso = d['date']
    if iso == day['date']:
        if not day.get('isCurrent'):
            return '確定結果', 'result'
        return day_tag(iso, today)
    if iso < day['date']:
        # 前日側（アーカイブ）: その日が今日なら「結果」、過ぎていれば「確定結果」
        return ('確定結果' if iso < today else '結果'), 'result'
    return day_tag(iso, today)


def build_day_switch(day, days, today):
    """開催日ピッカー（2026-12-27 夜〜）: 普段は 2ボタン構成。
      左 = 最新開催日（当日 index.html）ボタン／右 = 「過去の結果を見る（全◯日）▾」ボタン。
      右ボタンを押すと、過去日アーカイブ（新しい順）を選べるパネル #ds-past-panel が開く。
      days: [{date, isCurrent}]（日付昇順）。どのページからも当日 index.html と全過去日に1タップで移動できる。"""
    days = sorted(days, key=lambda x: x['date'])
    latest = days[-1] if days else None
    archives = sorted([d for d in days if not d.get('isCurrent')], key=lambda x: x['date'], reverse=True)
    n_past = len(archives)
    on_current = bool(day.get('isCurrent'))

    # 左ボタン: 最新開催日（当日）
    left = ''
    if latest:
        lab, _, _ = day_short(latest['date'])
        tag, kind = day_tag(latest['date'], today)
        if not latest.get('isCurrent'):
            tag, kind = '確定結果', 'result'
        if on_current and latest['date'] == day['date']:
            left = (f'<span class="ds-pill ds-cur is-active" data-date="{latest["date"]}" data-kind="{kind}" aria-current="page">'
                    f'<span class="ds-date">{lab}</span><span class="ds-tag ds-{kind}">{tag}</span></span>')
        else:
            left = (f'<a class="ds-pill ds-cur" href="./index.html" data-date="{latest["date"]}" data-kind="{kind}">'
                    f'<span class="ds-date">{lab}</span><span class="ds-tag ds-{kind}">{tag}</span></a>')

    # 右ボタン: 過去の結果を見る（全◯日）▾
    right = ('<button type="button" class="ds-pill ds-past' + (' is-on' if not on_current else '') + '" id="ds-past-btn" '
             'aria-haspopup="true" aria-expanded="false" aria-controls="ds-past-panel">'
             f'<span class="ds-past-ic" aria-hidden="true">{IC["folder"]}</span>'
             '<span class="ds-past-t">過去の結果を見る</span>'
             f'<span class="ds-past-n">全{n_past}日</span>'
             f'<span class="ds-caret" aria-hidden="true">{IC["chevron"]}</span></button>')

    # パネル: 過去日アーカイブ一覧（新しい順）。今開いている過去日は「表示中」。
    opts = []
    for d in archives:
        lab, _, _ = day_short(d['date'])
        tag, kind = day_tag(d['date'], today)
        # 2026-12-27 夜: 過去の結果パネルは確定結果のみを並べる。夜の回で当日(12/27)をアーカイブした直後も
        # 「本日開催」ではなく「確定結果」と表示する（翌日以降も表記が古びないように）。
        if d['date'] <= today:
            tag, kind = '確定結果', 'result'
        if d['date'] == day['date']:
            opts.append(f'<li><span class="ds-opt is-active" data-date="{d["date"]}" aria-current="page">'
                        f'<span class="ds-opt-date">{lab}</span><span class="ds-opt-tag ds-{kind}">{tag}</span>'
                        f'<span class="ds-opt-now">表示中</span></span></li>')
        else:
            opts.append(f'<li><a class="ds-opt" href="./{d["date"]}.html" data-date="{d["date"]}">'
                        f'<span class="ds-opt-date">{lab}</span><span class="ds-opt-tag ds-{kind}">{tag}</span>'
                        f'<span class="ds-opt-go" aria-hidden="true">→</span></a></li>')
    if opts:
        body = '<ul class="ds-opts" role="list">' + ''.join(opts) + '</ul>'
    else:
        body = '<p class="ds-none">過去の結果はまだありません。</p>'

    panel = ('<div class="ds-panel" id="ds-past-panel" hidden>'
             '<div class="ds-panel-hd">'
             f'<span class="ds-panel-ic" aria-hidden="true">{IC["folder"]}</span>'
             '<span class="ds-panel-ttl">過去の結果を見る</span>'
             f'<span class="ds-panel-n">全{n_past}日</span>'
             '<button type="button" class="ds-panel-x" id="ds-past-close" aria-label="過去の結果一覧を閉じる">×</button>'
             '</div>' + body + '</div>')

    # 2026-12-27 深夜: 8タブの直上に置くため .wrap で包む（旧: main.wrap の中に置いていた）
    return ('<div class="wrap daybar" id="daybar">\n'
            + '<nav class="dayswitch" id="day-switch" aria-label="開催日の切替（最新の開催日 ｜ 過去の結果）">'
            + left + right + '</nav>\n' + panel + '\n</div>')


def build_archive_bar(day, days=None):
    """過去日アーカイブ閲覧中のシルバーブルー追従ヘッダー（index.html では空）。
    例: 📜 12/27(日) 過去のデータを閲覧中 ｜ [当日に戻る →]"""
    if day.get('isCurrent'):
        return ''
    lab, _, _ = day_short(day['date'])
    latest = ''
    if days:
        ds = sorted(days, key=lambda x: x['date'])
        if ds:
            latest = ds[-1]['date']
    scroll_ic = IC.get('scroll') or IC.get('list', '')
    return (f'<div class="archbar" id="archbar" role="status" aria-label="過去のデータを閲覧中">'
            f'<div class="wrap archbar-in">'
            f'<span class="archbar-ic" aria-hidden="true">{scroll_ic}</span>'
            f'<span class="archbar-tx"><b class="archbar-date">{lab}</b><span class="archbar-k">過去のデータを閲覧中</span></span>'
            f'<a class="archbar-back" href="./index.html" data-date="{latest}" data-arch-back="1">当日に戻る <span aria-hidden="true">→</span></a>'
            f'</div></div>')


def build_day_badge(day, today):
    lab, _, _ = day_short(day['date'])
    tag, kind = day_tag(day['date'], today)
    if day.get('isCurrent'):
        tag = '本日開催' if kind == 'today' else tag
        if kind == 'today':
            tag = '本日開催'
    else:
        tag = '確定結果'
    return (f'<p class="daybadge" data-day="{day["date"]}" role="note" aria-label="開催日 {lab} {tag}">'
            f'<span class="db-ic" aria-hidden="true">{IC["cal"]}</span>'
            f'<span class="db-k">開催日</span><b class="db-date">{lab}</b><span class="db-tag db-{kind}">{tag}</span></p>')


# ------------------------------------------------------------ data loading
def load_alldata(dirpath, date):
    out = {}
    for fn in sorted(glob.glob(f'{dirpath}/*.json')):
        if not re.fullmatch(r'\d{2}\.json', os.path.basename(fn)):
            continue
        try:
            d = json.load(open(fn, encoding='utf-8'))
        except Exception:
            continue
        if str(d.get('date')) == str(date):
            out[d['jcd']] = d
    return out


def load_water():
    if os.path.exists(WATER_PATH):
        return json.load(open(WATER_PATH, encoding='utf-8'))
    D = json.load(open(f'{WORK}/data_plus.json', encoding='utf-8'))
    return {'venues': D['venues'], 'venueStats': D.get('venueStats', {})}


def fetched_label_of(raw):
    """「2027/01/01 07:35」形式（JST）から「2027年1月1日 07:35時点」を作る。"""
    m = re.search(r'(\d{4})/(\d{1,2})/(\d{1,2})\s*(\d{1,2}:\d{2})', str(raw or ''))
    if not m:
        return ''
    return f'{m.group(1)}年{int(m.group(2))}月{int(m.group(3))}日 {m.group(4)}時点'


def load_results_json():
    """当日の data/results.json（中止・順延・結果）。無ければ {}。"""
    try:
        r = json.load(open(f'{HUB}/data/results.json', encoding='utf-8'))
        return r if isinstance(r, dict) else {}
    except Exception:
        return {}


def load_archive_results(day):
    """アーカイブ日の results.json（data/archive/{date}/results.json）。"""
    if day.get('isCurrent'):
        return load_results_json()
    db = str(day.get('dataBase') or '')
    if not db:
        return {}
    p = os.path.normpath(os.path.join(HUB, db.replace('./', '', 1).rstrip('/'), 'results.json'))
    try:
        r = json.load(open(p, encoding='utf-8'))
        return r if isinstance(r, dict) else {}
    except Exception:
        return {}


def cancel_info(day, res=None):
    """中止・順延（results.json の canceled）から、実際の開催場数・レース数・中止順延場を集計する。

    total_v / total_r … 出走表の予定場数・レース数（例 15 / 180）
    held_v / held_r   … 中止・順延を除いた開催場数・レース数
    full_v            … 全レース中止・順延の場数 / cxl_v … 中止・順延のある場数（一部のみを含む）
    cxl_r             … 中止・順延レース数 / items … 場ごとの内訳
    """
    venues = day.get('venues') or {}
    alldata = day.get('alldata') or {}
    date = str(day.get('date') or '')
    res = res if isinstance(res, dict) else {}
    if str(res.get('date') or '') != date:
        res = {}
    rv = res.get('venues') or {}
    summ = res.get('canceled') or {}
    total_v = len(venues)
    total_r = cxl_r = full_v = cxl_v = 0
    items = []
    for j, v in venues.items():
        races = (alldata.get(j) or {}).get('races') or []
        n = len(races) or 12
        total_r += n
        vr = rv.get(j) or {}
        cxl = [int(k) for k, e in vr.items()
               if str(k).isdigit() and isinstance(e, dict) and e.get('status') == 'canceled' and 1 <= int(k) <= n]
        sm = summ.get(j) if isinstance(summ.get(j), dict) else {}
        try:
            fr = int(sm.get('from') or 0)
        except Exception:
            fr = 0
        if fr:
            cxl = sorted(set(cxl) | set(range(fr, n + 1)))
        cnt = len(cxl)
        if not cnt:
            continue
        cxl_r += cnt
        cxl_v += 1
        is_full = cnt >= n
        if is_full:
            full_v += 1
        label = str(sm.get('label') or '').strip()
        if not label:
            first = min(cxl)
            reason = str((vr.get(str(first)) or {}).get('reason') or '中止')
            label = f'{first}R以降{reason}' if first > 1 else reason
        items.append({'jcd': j, 'name': (v.get('name') if isinstance(v, dict) else '') or '',
                      'label': label, 'from': min(cxl), 'count': cnt, 'full': is_full})
    items.sort(key=lambda x: x['jcd'])
    return {'total_v': total_v, 'total_r': total_r, 'held_v': total_v - full_v, 'held_r': total_r - cxl_r,
            'full_v': full_v, 'cxl_v': cxl_v, 'cxl_r': cxl_r, 'any': cxl_r > 0, 'items': items}


def cancel_note(ci):
    """「中止・順延36R・全R中止2場」のような件数メモ。"""
    s = f'中止・順延{ci["cxl_r"]}R'
    if ci['full_v']:
        s += f'・全R中止{ci["full_v"]}場'
    return s


def cancel_short(ci):
    """タイトル等の短い注記。「中止・順延2場」（全R中止が無い日は「中止・順延12R」）。"""
    return f'中止・順延{ci["full_v"]}場' if ci['full_v'] else f'中止・順延{ci["cxl_r"]}R'


def cancel_banner_text(ci, is_current=True):
    """全場データ上部に出す可視の中止・順延バナー文言（見出しの「中止・順延」バッジの続き）。"""
    parts = [f'{it["name"]}（{it["label"]}）' for it in ci['items']]
    return (f'{ci["cxl_v"]}場（うち全R中止{ci["full_v"]}場）・{ci["cxl_r"]}R：' + ' ／ '.join(parts)
            + f'。開催は{ci["held_v"]}場{ci["held_r"]}レースです。')


def apply_cancel_counts(out, day, ci):
    """中止・順延の件数連動（title・meta・og・aria・フッター・ヒーロー）を反映する。2027-01-01。"""
    nv, nr = ci['total_v'], ci['total_r']
    if not ci.get('any'):
        return out
    hv, hr, cr = ci['held_v'], ci['held_r'], ci['cxl_r']
    note = cancel_note(ci)
    short = cancel_short(ci)
    # title / og:title（「... 全15場180レース出走表＋...」）
    out = out.replace(f'全{nv}場{nr}レース出走表', f'開催{hv}場{hr}レース出走表（{short}）')
    # twitter:title 等の「全15場180レース（DBペガサス）」形
    out = out.replace(f'全{nv}場{nr}レース', f'開催{hv}場{hr}レース（{short}）')
    # og:description / twitter:description（「... 全15場180Rの公式出走表 ...」）
    out = out.replace(f'全{nv}場{nr}R', f'全{nv}場中{hv}場{hr}R（{short}）')
    # フッターの出典（「全15場・1R〜12R＝180レース、...取得」）
    out = out.replace(f'全{nv}場・1R〜12R＝{nr}レース', f'開催{hv}場・1R〜12R＝{hr}レース／{note}')
    # meta description（「全15場・1R〜12R（全180レース）の公式出走表」）
    out = out.replace(f'全{nv}場・1R〜12R（全{nr}レース）', f'全{nv}場中{hv}場・1R〜12R（{hr}レース／{note}）')
    # ヒーローチップ（数字は JS が data 属性ではなく #hc-venues / #hc-races を見て再計算する）
    out = out.replace(f'<b>{nv}</b>場開催</li>', f'<b>{hv}</b>場開催</li>')
    out = out.replace(f'<b>{nr}</b>レース</li>', f'<b>{hr}</b>レース</li>')
    _cxl_chip = (f'<li id="hc-cxl" class="hc-cxl"><b>{ci["full_v"]}</b>場中止・順延</li>' if ci['full_v']
                 else f'<li id="hc-cxl" class="hc-cxl"><b>{ci["cxl_r"]}</b>R中止・順延</li>')
    out = out.replace(f'<li id="hc-races"><b>{hr}</b>レース</li>',
                      f'<li id="hc-races"><b>{hr}</b>レース</li>\n      {_cxl_chip}', 1)
    # 全場データ上部の可視バナー
    banner = esc(cancel_banner_text(ci, bool(day.get('isCurrent'))))
    out = out.replace('<p class="cxl-note" id="cxl-note" role="status" hidden></p>',
                      f'<p class="cxl-note" id="cxl-note" role="status"><b>中止・順延</b><span>{banner}</span></p>', 1)
    return out


def load_current_day():
    D = json.load(open(f'{WORK}/data_plus.json', encoding='utf-8'))
    date = D['date']
    alldata = load_alldata(f'{HUB}/data', date)
    y, m, d = [int(x) for x in date.split('-')]
    wd = '月火水木金土日'[datetime.date(y, m, d).weekday()]
    fetched = D.get('fetchedAt', '')
    fs = sorted(str(x.get('fetched') or '') for x in alldata.values() if x.get('fetched'))
    if fs:
        raw = fs[0] if fs[0] == fs[-1] else f'{fs[0]}〜{fs[-1][11:]}'
        # 2027-01-01: 取得時刻は各会場の出走表ページを実際に取得した時刻（JST）の最新を使う。
        #   data_plus の fetchedAt はビルド時刻なので、取得時刻としてより正確な fs[-1] を優先する。
        fetched = fetched_label_of(fs[-1]) or fetched
    else:
        raw = ''
    return {
        'date': date, 'dateLabel': D.get('dateLabel') or f'{y}年{m}月{d}日（{wd}）',
        'dateDot': f'{y}.{m:02d}.{d:02d}', 'weekday': wd,
        'dateDotEn': f'{y}.{m:02d}.{d:02d} {WEEKDAY_EN[datetime.date(y, m, d).weekday()]}',
        'fetched': fetched, 'fetchedRaw': raw,
        'venues': D['venues'], 'races': D['races'], 'alldata': alldata,
        'venueStats': D.get('venueStats', {}),
        'isCurrent': True, 'dataBase': './data/', 'page': 'index.html',
        'history': load_history(),
    }


def load_archive_days(today=None):
    out = []
    for mp in sorted(glob.glob(f'{HUB}/data/archive/*/meta.json')):
        meta = json.load(open(mp, encoding='utf-8'))
        ad = os.path.dirname(mp)
        date = meta['date']
        alldata = load_alldata(ad, date)
        if len(alldata) < 3:
            continue
        out.append({
            'date': date, 'dateLabel': meta.get('dateLabel') or '', 'dateDot': meta.get('dateDot') or '',
            'weekday': meta.get('weekday') or '', 'dateDotEn': '',
            'fetched': meta.get('fetched', ''), 'fetchedRaw': meta.get('fetchedRaw', ''),
            'venues': meta.get('venues', {}), 'races': meta.get('races', []), 'alldata': alldata,
            'venueStats': {}, 'isCurrent': False,
            'dataBase': f'./data/archive/{date}/', 'page': f'{date}.html',
            'history': load_history(),
        })
    return out


# ------------------------------------------------------------ render
def render_page(day, days, water_va, today):
    """day: このページの日のデータ, days: 切替ピルに出す日 [{date,isCurrent}]"""
    alldata = day['alldata']
    ven_stats_all = dict(water_va and load_water().get('venueStats', {}) or {})
    ven_stats_all.update(day.get('venueStats') or {})
    ven_c1 = venue_c1_map(ven_stats_all)
    scores = compute_scores(alldata, ven_c1)
    day['scores'] = scores

    nv = len(day['venues'])
    nr = nv * 12
    # 2027-01-01: 中止・順延（results.json の canceled）と連動する件数
    ci = cancel_info(day, load_archive_results(day))
    # 水面データ節も、全R中止・順延の場を除いた場数に合わせて並べ直す（順位は再計算）
    wva = water_va
    if ci['any']:
        full_j = set(it['jcd'] for it in ci['items'] if it['full'])
        wva = {k: dict(v) for k, v in water_va.items() if k not in full_j}
        valid = [x for x in wva.values() if x.get('in1') is not None]
        for x in valid:
            x['rank'] = 1 + sum(1 for y in valid if y['in1'] > x['in1'])
    wn = len(wva)
    today_iso = today
    n_yusho = sum(1 for r in day['races'] if r.get('cat') == 'yusho')
    n_semi = sum(1 for d in alldata.values() for r in d.get('races', []) if '準優勝戦' in str(r.get('c') or ''))
    feat0 = day['races'][0]['jcd'] if day['races'] else next(iter(day['venues'].keys()), '01')

    tpl = open(TPL_PATH, encoding='utf-8').read()
    _k, _h = ranking_orders(day)
    vip_rooms = [f"{x['j']}-{x['r']}" for x in (_k[:3] + _h[:3])]
    day_json = json.dumps({
        'date': day['date'], 'hd': day['date'].replace('-', ''), 'isCurrent': bool(day.get('isCurrent')),
        'dataBase': day['dataBase'], 'defaultJcd': feat0, 'dateDotEn': day.get('dateDotEn', ''),
        'weekday': day.get('weekday', ''), 'dateLabel': day.get('dateLabel', ''),
        'vipRooms': vip_rooms,
    }, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')

    out = tpl
    out = out.replace('{{VENUE_TILES}}', build_venue_tiles(day))
    out = out.replace('{{EVR_PANEL}}', build_value_panel(day))
    out = out.replace('{{MAE_PANEL}}', build_maezuke_panel(day))
    out = out.replace('{{TILT_PANEL}}', build_tilt_panel(day))
    out = out.replace('{{PICK_PANEL}}', build_pick_panel(day))
    out = out.replace('{{SCORE_JSON}}', json.dumps(scores, ensure_ascii=False, separators=(',', ':')))
    out = out.replace('{{RACE_PILLS}}', build_race_pills(day))
    out = out.replace('{{STATS_BOX}}', build_stats_box(day))
    out = out.replace('{{WATER_RANK}}', build_water_rank(wva))
    out = out.replace('{{WATER_MAKURI}}', build_attack_list(wva, 'mak'))
    out = out.replace('{{WATER_SASHI}}', build_attack_list(wva, 'sashi'))
    out = out.replace('{{WATER_GUIDE}}', build_water_cards(wva, day, wn))
    out = out.replace('{{N_YUSHO}}', str(n_yusho))
    out = out.replace('{{N_SEMI}}', str(n_semi))
    out = out.replace('{{N_VENUES}}', str(nv))
    out = out.replace('{{N_RACES}}', str(nr))
    _dot_en = day.get('dateDotEn') or ''
    if not _dot_en:
        _yy, _mm, _dd = [int(x) for x in day['date'].split('-')]
        _dot_en = f'{_yy}.{_mm:02d}.{_dd:02d} ' + WEEKDAY_EN[datetime.date(_yy, _mm, _dd).weekday()]
    out = out.replace('{{DATE_DOT_EN}}', _dot_en)
    out = out.replace('{{DATE_DOT}}', day['dateDot'])
    out = out.replace('{{DATE_LABEL}}', day['dateLabel'])
    # 2026-12-27 深夜: タブ内の {{DAY_BADGE}}（開催日バッジ）は廃止して、8タブ上の日付切替バーに1本化。
    # 過去日アーカイブにはシルバーブルー追従ヘッダー（{{ARCH_BAR}}）を出す。
    out = out.replace('{{ARCH_BAR}}', build_archive_bar(day, days))
    if not day.get('isCurrent'):
        out = out.replace('<html lang="ja">', '<html lang="ja" class="is-archive">', 1)
    out = out.replace('{{DAY_SWITCH}}', build_day_switch(day, days, today_iso))
    out = out.replace('{{DAY_JSON}}', day_json)
    out = out.replace('{{FETCHED_RAW}}', day.get('fetchedRaw', ''))
    out = out.replace('{{FETCHED}}', day.get('fetched', ''))
    # 2027-01-01: 取得時刻の日付（例:「2026年12月25日 07:44時点」）が下の固定日付リテラル置換に
    #   巻き込まれて「2026年12月25日（金） 07:44時点」にならないよう、一時退避する。
    _F_SENT = '\x00PEGASUS_FETCHED\x00'
    _fv0 = str(day.get('fetched') or '')
    if _fv0:
        out = out.replace(_fv0, _F_SENT)
    _FR_SENT = '\x00PEGASUS_FETCHED_RAW\x00'
    _fvr0 = str(day.get('fetchedRaw') or '')
    if _fvr0:
        out = out.replace(_fvr0, _FR_SENT)

    # テンプレート内の固定表記（15場180レース・日付）を、その日の実際の値に置き換える
    #  ※ 既に {{DATE_LABEL}} 等から入った「2026年12月25日（金）」に再適用して曜日が二重（（金）（金））になる
    #    バグがあったため、dateLabel は一時的に退避（センチネル）してから固定リテラルだけを置換する。
    _DL_SENT = '\x00PEGASUS_DATE_LABEL\x00'
    out = out.replace(day['dateLabel'], _DL_SENT)
    out = out.replace('2026年12月25日', day['dateLabel'])
    out = out.replace(_DL_SENT, day['dateLabel'])
    out = out.replace(_F_SENT, _fv0).replace(_FR_SENT, _fvr0)
    out = out.replace('全15場180レース', f'全{nv}場{nr}レース')
    out = out.replace('全15場180R', f'全{nv}場{nr}R')
    out = out.replace('全15場・1R〜12R＝180レース', f'全{nv}場・1R〜12R＝{nr}レース')
    out = out.replace('全15場・1R〜12R（全180レース）', f'全{nv}場・1R〜12R（全{nr}レース）')
    out = out.replace('<li><b>15</b>場開催</li>', f'<li id="hc-venues"><b>{nv}</b>場開催</li>')
    out = out.replace('<li><b>180</b>レース</li>', f'<li id="hc-races"><b>{nr}</b>レース</li>')
    # ヒーロー先頭の見出しラベル: 当日は「本日開催」／前日夜の翌日分ビルドは「明日開催」／過去日アーカイブは「確定結果」
    #  （表示時は all_script.js の updateDateLabels() が JST 今日と比較して再判定する＝0:00跨ぎ対策）
    _hc = '確定結果'
    if day.get('isCurrent'):
        if str(day.get('date')) == str(today_iso):
            _hc = '本日開催'
        elif str(day.get('date')) > str(today_iso):
            _hc = '明日開催'
    out = out.replace('{{HC_LABEL}}', _hc)
    out = out.replace('年末開催 ・ 全15場', f'年末開催 ・ 全{nv}場')
    # 優勝戦0の日は hero チップを「準優勝戦」に
    if n_yusho == 0:
        out = out.replace(f'<li><b>0</b>優勝戦</li>', f'<li><b>{n_semi}</b>準優勝戦</li>')
    # 過去日アーカイブの title / og:title / og:url / canonical（「本日の」を外してその日の日付に）
    _lab_canon = day['dateLabel']
    _dd = day_short(day['date'])[0]   # 例: 12/26(土)
    _canon_base = 'https://boat-pegasus.pages.dev/'
    _canon = _canon_base if day.get('isCurrent') else (_canon_base + day['date'])
    if not day.get('isCurrent'):
        out = re.sub(r'<title>.*?</title>',
                     f'<title>競艇データバンク ペガサス【β版】｜{esc(_lab_canon)}の競艇予想・結果 全{nv}場{nr}レース出走表＋厳選10R無料予想｜展示前付リアルタイム検知・全国24会場の水面データ・バーチャルベット（DBペガサス）</title>',
                     out, count=1, flags=re.S)
        out = re.sub(r'<meta property="og:title" content="[^"]*">',
                     f'<meta property="og:title" content="競艇データバンク ペガサス【β版】｜{esc(_lab_canon)}の競艇予想・結果 全{nv}場{nr}レース出走表＋厳選10R無料予想｜展示前付リアルタイム検知・全国24会場の水面データ・バーチャルベット（DBペガサス）">',
                     out, count=1)
        out = re.sub(r'<meta name="twitter:title" content="[^"]*">',
                     f'<meta name="twitter:title" content="競艇データバンク ペガサス【β版】｜{esc(_dd)}の競艇予想・結果 全{nv}場{nr}レース（DBペガサス）">',
                     out, count=1)
    out = out.replace('<meta property="og:url" content="https://boat-pegasus.pages.dev/">',
                      f'<meta property="og:url" content="{_canon}">\n<link rel="canonical" href="{_canon}">', 1)
    # 2027-01-01: 中止・順延（results.json）と連動した開催場数・レース数・中止順延場の表記
    #   （title / meta / og・twitter / aria / フッター / ヒーロー / 水面データ節）
    out = out.replace('15場 水面データ', f'{wn}場 水面データ')
    out = out.replace('15場比較', f'{wn}場比較')
    out = apply_cancel_counts(out, day, ci)
    out = externalize_assets(out)
    # 2027-01-02: AdSense 確認用コード（make_template_all.py でも挿入済みだが、旧テンプレートでビルドされても欠けないよう保証）
    if ADSENSE_SNIPPET not in out:
        assert out.count('</head>') == 1, 'head end must be unique'
        out = out.replace('</head>', ADSENSE_SNIPPET + '\n</head>', 1)
    return out



ASSET_DIR = f'{HUB}/assets'


def externalize_assets(out):
    """HTML インラインの <style> と本体 <script> を assets/boat.css・assets/boat.js へ外出しする（2026-12-26 軽量化）。

    - 日付切替( index.html ⇄ {date}.html )で CSS/JS はブラウザキャッシュから即読み込みになり、
      HTML も約4分の1（720KB→180KB前後）まで小さくなる。
    - 参照 URL に内容ハッシュの ?v= を付けるので、更新しても確実に新版が読まれる。
    - 本体 JS は <head> に defer で置き、HTML のパース・初回描画をブロックしない。
    """
    css_m = re.search(r'<style>(.*?)</style>', out, re.S)
    assert css_m, 'inline <style> not found'
    css = css_m.group(1)
    # CSS は ./assets/ 配下へ移るので、CSS 内の相対 url(./img/...) は 1つ上（../img/...）へ直す
    css = css.replace('url("./', 'url("../').replace("url('./", "url('../")
    best = None
    for sm in re.finditer(r'<script>(.*?)</script>', out, re.S):
        if best is None or len(sm.group(1)) > len(best.group(1)):
            best = sm
    assert best is not None and len(best.group(1)) > 10000, 'main inline script not found'
    js = best.group(1)
    h_css = hashlib.sha1(css.encode('utf-8')).hexdigest()[:10]
    h_js = hashlib.sha1(js.encode('utf-8')).hexdigest()[:10]
    os.makedirs(ASSET_DIR, exist_ok=True)
    for name, data in (('boat.css', css), ('boat.js', js)):
        p = f'{ASSET_DIR}/{name}'
        old = None
        if os.path.exists(p):
            old = open(p, encoding='utf-8').read()
        if old != data:
            open(p, 'w', encoding='utf-8').write(data)
    # 1) 本体スクリプト本体を削除（最初に長さが変わる置換を済ませる）
    out = out.replace(best.group(0), '', 1)
    # 2) </body> 直前にスクリプトタグを挿入（従来と同じ実行タイミング: 本文パース後に実行。初回描画を待たせない）
    tag_js = f'<script src="./assets/boat.js?v={h_js}"></script>\n</body>'
    assert out.count('</body>') == 1, 'body end must be unique'
    out = out.replace('</body>', tag_js, 1)
    # 3) <style> を撤去し、<link rel="stylesheet"> は <head> の先頭（charset 直後）へ置く
    #    → preload スキャナが HTML パース初期に発見し、CSS の取得開始が早まる
    out = out.replace(css_m.group(0), '', 1)
    link_css = f'<link rel="stylesheet" href="./assets/boat.css?v={h_css}">\n'
    anchor = '<meta charset="utf-8">'
    assert out.count(anchor) == 1, 'charset meta must be unique'
    out = out.replace(anchor, anchor + '\n' + link_css.rstrip('\n'), 1)
    return out


KIM_MASTER_DIR = os.environ.get('PEGASUS_MASTER', f'{WORK}/kimarite_master')
KIMV_FN = 'kimarite_venue.json'


def _active_racer_regs():
    """当日（data/[0-9][0-9].json）＋アーカイブ（data/archive/*/）の出走表に出てくる選手の登録番号セット。"""
    regs, _rv = _active_racer_venues()
    return regs


def _active_racer_venues():
    """regs: 出走選手の登録番号セット / reg_venues: 選手 → その選手が出走する開催場(jcd)のセット。

    対象は「当日 data/[0-9][0-9].json」＋「直近の前日アーカイブ（day-switch ピルに出す1日）」だけ。
    古いアーカイブまで含めると日数分だけ選手が膨らんでいくため、直近前日1日分に限定する。
    """
    regs = set()
    reg_venues = {}
    cur_files = sorted(glob.glob(f'{HUB}/data/[0-9][0-9].json'))
    paths = list(cur_files)
    cur_date = ''
    for fp in cur_files:
        try:
            cur_date = str(json.load(open(fp, encoding='utf-8')).get('date') or cur_date)
        except Exception:
            pass
    arch = []
    for mp in sorted(glob.glob(f'{HUB}/data/archive/*/meta.json')):
        try:
            meta = json.load(open(mp, encoding='utf-8'))
            ad = str(meta.get('date') or '')
            if ad and (not cur_date or ad < cur_date):
                arch.append((ad, os.path.dirname(mp)))
        except Exception:
            pass
    if arch:
        last_ad, last_dir = sorted(arch)[-1]
        paths += sorted(glob.glob(f'{last_dir}/[0-9][0-9].json'))
    for fp in paths:
        try:
            d = json.load(open(fp, encoding='utf-8'))
        except Exception:
            continue
        jcd = str(d.get('jcd') or '').zfill(2)
        for r in d.get('races', []) or []:
            for e in r.get('e', []) or []:
                to = str(e.get('to') or '').strip()
                if to:
                    regs.add(to)
                    reg_venues.setdefault(to, set()).add(jcd)
    return regs, reg_venues


def _load_kimv_master():
    """会場別×4期間のマスター（非圧縮 or .gz）を読む。無ければ None。"""
    import gzip
    p0 = f'{KIM_MASTER_DIR}/{KIMV_FN}'
    p1 = p0 + '.gz'
    try:
        if os.path.exists(p0):
            return json.load(open(p0, encoding='utf-8'))
        if os.path.exists(p1):
            with gzip.open(p1, 'rt', encoding='utf-8') as f:
                return json.load(f)
    except Exception as e:
        print('sync_kimarite_subset: master read error', repr(e))
    return None


# 配信サブセットの列（16値）: 旧 kimarite_1y.json の nuki/other は枠別データ UI で未使用のため省く
KIMV_SUBSET_COLS = ['n', 'w', 't2', 't3', 'nage', 'sashi', 'makuri', 'makurisashi',
                    'sasare', 'makurare', 'makurisashare', 'st_sum', 'st_cnt', 'strank_sum', 'strank_cnt', 'nigashi']


def _kimv_subset(m, regs, reg_venues):
    """master から「当日＋直近前日アーカイブの出走選手」だけの全国（合算）＋当地（該当場）を抜き出す。"""
    mcols = m.get('cols') or []
    idx = [mcols.index(c) for c in KIMV_SUBSET_COLS]
    ncol = len(KIMV_SUBSET_COLS)
    periods = m.get('periods') or []
    nper = len(periods)
    venues = m.get('venues') or {}
    nat = {}
    ven_out = {}
    for jcd, v in venues.items():
        vm = v.get('racers') or {}
        want_here = None
        for reg, arr in vm.items():
            if reg not in regs:
                continue
            n = nat.get(reg)
            if n is None:
                n = [[[0] * ncol for _ in range(6)] for _ in range(nper)]
                nat[reg] = n
            for pi in range(nper):
                for ci in range(6):
                    src = arr[pi][ci]
                    if not src:
                        continue
                    dst = n[pi][ci]
                    for k, si in enumerate(idx):
                        if src[si]:
                            dst[k] += src[si]
            # 当地（この場に出走する選手のみ）
            if jcd in reg_venues.get(reg, ()):
                if want_here is None:
                    want_here = ven_out.setdefault(jcd, {'name': v.get('name') or jcd, 'racers': {}})['racers']
                want_here[reg] = [[([src[i] for i in idx] if (src and any(src)) else None) for src in arr[pi]] for pi in range(nper)]
    nat_out = {reg: [[(cell if (cell and any(cell)) else None) for cell in prow] for prow in arr]
               for reg, arr in sorted(nat.items())}
    return nat_out, ven_out


def sync_kimarite_subset():
    """枠別データ配信ファイルを「当日＋アーカイブの出走選手」に絞って再出力する。

    1) data/kimarite_venue.json … 全国／当地（開催場 jcd）× 4期間（1m/3m/6m/1y）の
       「枠別勝率」「進入コース別 決まり手」「平均ST時間・順位」共通データ。
       マスター（work/boatrace/kimarite_master/kimarite_venue.json[.gz]、build_kimarite_venue.py が生成）は全選手・全会場。
    2) data/recent10_1y.json … 直近10走フォーム（従来どおり subset）。
    旧 kimarite_1y.json / kimarite_course3.json は kimarite_venue.json に統合済み（配信しない）。
    """
    regs, reg_venues = _active_racer_venues()
    if not regs:
        return
    # --- 1) 会場別×4期間
    m = _load_kimv_master()
    if m:
        try:
            nat_out, ven_out = _kimv_subset(m, regs, reg_venues)
            out = {
                'v': m.get('v', 1),
                'periods': m.get('periods'),
                'cols': KIMV_SUBSET_COLS,
                'note': 'racers[reg] = [period 0=1m,1=3m,2=6m,3=1y][course 1C..6C][16 ints] = '
                        + ','.join(KIMV_SUBSET_COLS) + ' (null = no runs); racers = national (all venues), venues[jcd].racers = venue-only',
                'stats': m.get('stats'),
                'subset': {'racers': len(nat_out), 'venues': len(ven_out), 'requested': len(regs),
                           'note': 'current day + archive days racers only; full master = work/boatrace/kimarite_master/kimarite_venue.json.gz'},
                'racers': nat_out,
                'venues': {j: ven_out[j] for j in sorted(ven_out)},
            }
            body = json.dumps(out, ensure_ascii=False, separators=(',', ':')) + '\n'
            op = f'{HUB}/data/{KIMV_FN}'
            cur = open(op, encoding='utf-8').read() if os.path.exists(op) else None
            if cur != body:
                open(op, 'w', encoding='utf-8').write(body)
                print('wrote', op, len(body), 'bytes | national racers', len(nat_out), '/', len(regs), '| venues', len(ven_out))
            else:
                print('up-to-date', op, '| racers', len(nat_out), '/', len(regs))
        except Exception as e:
            print('sync_kimarite_subset: kimarite_venue skipped', repr(e))
    # --- 2) 直近10走
    for fn, key in (('recent10_1y.json', 'recent'),):
        mp = f'{KIM_MASTER_DIR}/{fn}'
        m2 = None
        try:
            if os.path.exists(mp):
                m2 = json.load(open(mp, encoding='utf-8'))
            elif os.path.exists(mp + '.gz'):
                import gzip
                with gzip.open(mp + '.gz', 'rt', encoding='utf-8') as gf:
                    m2 = json.load(gf)
        except Exception as e:
            print('sync_kimarite_subset: skip', fn, repr(e))
            continue
        if m2 is None:
            continue
        full = m2.get(key) or {}
        sub = {k: full[k] for k in sorted(full) if k in regs}
        if not sub:
            continue
        out = dict(m2)
        out[key] = sub
        out['subset'] = {'racers': len(sub), 'of': len(full),
                         'note': 'current day + archive days racers only; full master = work/boatrace/kimarite_master/' + fn}
        body = json.dumps(out, ensure_ascii=False, separators=(',', ':')) + '\n'
        op = f'{HUB}/data/{fn}'
        cur = open(op, encoding='utf-8').read() if os.path.exists(op) else None
        if cur != body:
            open(op, 'w', encoding='utf-8').write(body)
            print('wrote', op, len(body), 'bytes | racers', len(sub), '/', len(full))
        else:
            print('up-to-date', op, '| racers', len(sub), '/', len(full))


def main():
    today = _today_jst()
    sync_kimarite_subset()
    water = load_water()
    water_va = compute_venues(water)

    cur = load_current_day()
    archives = load_archive_days()
    archs = sorted([a for a in archives if a['date'] < cur['date']], key=lambda a: a['date'])
    # 2026-12-27: 日付切替ピルは過去日アーカイブ全部（12/27 ↔ 12/26 ↔ 12/25 …）を相互リンクする。
    #             過去日アーカイブの HTML も毎回この現行テンプレートで作り直す（旧テンプレート残留の解消）。
    all_days = [{'date': a['date'], 'isCurrent': False} for a in archs] + [{'date': cur['date'], 'isCurrent': True}]

    # 1) 当日 index.html
    out_cur = render_page(cur, all_days, water_va, today)
    dest = f'{HUB}/index.html'
    open(dest, 'w', encoding='utf-8').write(out_cur)
    print('wrote', dest, len(out_cur), 'bytes', '| date', cur['date'], '| venues', len(cur['venues']), '| scores', len(cur['scores']))
    print('unreplaced placeholders (index):', re.findall(r'\{\{[A-Z_]+\}\}', out_cur))

    # 2) 過去日アーカイブ {date}.html（全アーカイブ日を現行テンプレートで再生成）
    for a in archs:
        out_arc = render_page(a, all_days, water_va, today)
        adest = f'{HUB}/{a["date"]}.html'
        open(adest, 'w', encoding='utf-8').write(out_arc)
        print('wrote', adest, len(out_arc), 'bytes', '| archive date', a['date'], '| venues', len(a['venues']), '| scores', len(a['scores']))
        print('unreplaced placeholders (archive):', re.findall(r'\{\{[A-Z_]+\}\}', out_arc))

    # 2.5) sitemap.xml（トップ＋全アーカイブ日＋固定のサイト情報4ページ）
    try:
        sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        sm.append(f'  <url><loc>https://boat-pegasus.pages.dev/</loc><lastmod>{cur["date"]}</lastmod></url>')
        for a in sorted(archs, key=lambda x: x['date'], reverse=True):
            sm.append(f'  <url><loc>https://boat-pegasus.pages.dev/{a["date"]}</loc><lastmod>{a["date"]}</lastmod></url>')
        # 2027-01-02: AdSense審査用の固定ページ（運営者情報／利用規約・免責事項／プライバシーポリシー／お問い合わせ）
        for _pg in STATIC_PAGES:
            sm.append(f'  <url><loc>https://boat-pegasus.pages.dev/{_pg}</loc><lastmod>{STATIC_PAGES_LASTMOD}</lastmod></url>')
        sm.append('</urlset>')
        open(f'{HUB}/sitemap.xml', 'w', encoding='utf-8').write('\n'.join(sm) + '\n')
        print('wrote', f'{HUB}/sitemap.xml', 'urls', 1 + len(archs) + len(STATIC_PAGES))
    except Exception as e:
        print('sitemap write failed', repr(e))

    # 3) results.json: 前日以前のままなら当日用の空ファイルにリセット（当日分はそのまま保持）。
    res_path = f'{HUB}/data/results.json'
    target_date = str(cur.get('date') or '')
    cur_res = None
    if os.path.exists(res_path):
        try:
            cur_res = json.load(open(res_path, encoding='utf-8'))
        except Exception:
            cur_res = None
    if cur_res is None or cur_res.get('date') != target_date:
        if not (cur_res and cur_res.get('date') and target_date and str(cur_res.get('date')) > target_date):
            os.makedirs(os.path.dirname(res_path), exist_ok=True)
            with open(res_path, 'w', encoding='utf-8') as f:
                json.dump({'date': target_date, 'updated': '', 'venues': {}}, f, ensure_ascii=False, separators=(',', ':'))
                f.write('\n')
            print('reset', res_path, 'for', target_date)

    # 4) value_races.json（🚨 緊急・妙味レース）: 日付が変わったら当日用の空ファイルにリセット。
    #    当日分は GitHub Actions（fetch_value.py）が10分おきに追記するので保持する。
    val_path = f'{HUB}/data/value_races.json'
    cur_val = None
    if os.path.exists(val_path):
        try:
            cur_val = json.load(open(val_path, encoding='utf-8'))
        except Exception:
            cur_val = None
    if cur_val is None or cur_val.get('date') != target_date:
        if not (cur_val and cur_val.get('date') and target_date and str(cur_val.get('date')) > target_date):
            with open(val_path, 'w', encoding='utf-8') as f:
                json.dump({'date': target_date, 'updated': '', 'threshold': 200, 'window': 30,
                           'min_rno': 6, 'min_p': 12.0,
                           'checked': 0, 'evaluated': 0, 'races': []}, f, ensure_ascii=False, separators=(',', ':'))
                f.write('\n')
            print('reset', val_path, 'for', target_date)
    # 4.5) tilt_races.json（🟢 緊急・チルトR）: 日付が変わったら当日用の空ファイルにリセット。
    #      当日分は GitHub Actions（fetch_tilt.py）が10分おきに追記するので保持する。
    tilt_path = f'{HUB}/data/tilt_races.json'
    cur_tilt = None
    if os.path.exists(tilt_path):
        try:
            cur_tilt = json.load(open(tilt_path, encoding='utf-8'))
        except Exception:
            cur_tilt = None
    if cur_tilt is None or cur_tilt.get('date') != target_date:
        if not (cur_tilt and cur_tilt.get('date') and target_date and str(cur_tilt.get('date')) > target_date):
            with open(tilt_path, 'w', encoding='utf-8') as f:
                json.dump({'date': target_date, 'updated': '', 'window': 45, 'checked': 0,
                           'threshold': 1.5, 'hot': 2.0, 'races': []}, f, ensure_ascii=False, separators=(',', ':'))
                f.write('\n')
            print('reset', tilt_path, 'for', target_date)


if __name__ == '__main__':
    main()
