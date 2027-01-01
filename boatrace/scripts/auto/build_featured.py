#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""厳選10R（無料予想）を当日の 12R から動的に選定して data.json を作る（旧 build_data.py の自動化版）。

選定ルール（2026-12-26/27 の人的選定を完全再現することを検証済み）:
  候補 = 各開催場の 12R
  除外 = クラス名に「ドリーム」を含む（ドリーム戦）/ クラス名が「一般」そのもの / モデル1着確率 top > 0.78
  並び = strength（全国勝率上位4艇の平均）＋ top（1着確率） の降順で上位10レース
  買い目 = モデルの3連単上位5点（1着確率の高い順）
  コメント = 出走表の成績（全国・当地・ST・モーター2連対率・今節成績）から自動生成
"""
import os
import re
import sys
import html
import json
import datetime

_A = os.path.dirname(os.path.abspath(__file__))
if _A not in sys.path:
    sys.path.insert(0, _A)

from parse_racelist import parse
from build_data_plus import grade_for_venue
import model as M

PAGES = os.environ['PEGASUS_PAGES']
WORK = os.environ['PEGASUS_WORK']
DATE = os.environ['PEGASUS_DATE']
HD = os.environ['PEGASUS_HD']
WD = ['月', '火', '水', '木', '金', '土', '日']
TOP_N = 10
MAX_TOP = 0.78
CN_DIGITS = str.maketrans('０１２３４５６７８９', '0123456789')


def txt(s):
    s = re.sub(r'<br\s*/?>', ' ', s)
    s = re.sub(r'<[^>]+>', ' ', s)
    return re.sub(r'\s+', ' ', html.unescape(s)).strip()


def clean_class(s):
    s = re.sub(r'\s+', ' ', s or '').strip()
    return re.sub(r'\s*\d{3,4}m$', '', s).strip()


def is_dream_class(cname):
    """ドリーム戦（除外対象）か。2026-12-28: 初日の略称表記『ＤＲ』『サンライズＤ』等も除外する。
    例: ドリーム戦 / ドリーム / 静岡新聞社ＤＲ / 三重選抜ＤＲ戦 / サンライズＤ / サンライズドリーム
    """
    s = str(cname or '').strip()
    c = s.replace(' ', '').replace('　', '')
    if 'ドリーム' in c:
        return True
    if 'ＤＲ' in c or 'DR' in c.upper():
        return True
    if c.endswith('Ｄ') or c.endswith('D') or c.endswith('dr') or c.endswith('Dr'):
        return True
    return False


def parse_venues():
    idx = open(f'{PAGES}/index_{HD}.html', encoding='utf-8').read()
    venues = {}
    for m in re.finditer(r'<tr[^>]*>(.*?)</tr>', idx, re.S):
        r = m.group(1)
        if 'text_place' not in r:
            continue
        j = re.search(r'text_place\d+_(\d+)', r).group(1)
        name = re.search(r'alt="([^"]+)"', r).group(1)
        tds = re.findall(r'<td[^>]*>(.*?)</td>', r, re.S)
        cells = [txt(t) for t in tds]
        period = ''
        title = ''
        for ci, cval in enumerate(cells):
            if re.match(r'^\d{1,2}/\d{1,2}-\d{1,2}/\d{1,2}\s', cval or ''):
                period = cval
                for cj in range(ci - 1, -1, -1):
                    if (cells[cj] or '').strip():
                        title = cells[cj]
                        break
                break
        period = period.replace(' ', ' ')
        cls = re.findall(r'class="(is-(?:morning|midnight|nighter))"', r)
        kind = {'is-morning': 'モーニング', 'is-nighter': 'ナイター', 'is-midnight': 'ミッドナイト'}.get(cls[0], 'デイ') if cls else 'デイ'
        ri = open(f'{PAGES}/raceindex_{j}.html', encoding='utf-8').read()
        tm = re.search(r'<a href="/owpc/pc/race/racelist\?rno=12&amp;jcd=' + j + r'&amp;hd=' + HD + r'">12R</a>\s*</td>\s*<td>(\d{2}:\d{2})</td>', ri)
        t12 = tm.group(1) if tm else ''
        grade = grade_for_venue(j, idx)
        venues[j] = {'jcd': j, 'name': name, 'title': title, 'period': period, 'kind': kind, 'r12': t12, 'grade': grade}
    for j, v in venues.items():
        mm = re.match(r'([\d/-]+)\s*(.*)', v['period'])
        v['range'] = mm.group(1) if mm else ''
        v['day'] = mm.group(2) if mm else ''
        v['yusho'] = ('優勝戦' if v['day'] == '最終日' else '')
    return venues


def f2(v):
    if v in (None, '', '-'):
        return None
    try:
        return float(v)
    except Exception:
        return None


def st_txt(v):
    try:
        x = float(v)
        return f'{x:.2f}'
    except Exception:
        return None


def comment_for(es, m, cname):
    """出走表の成績から無料予想の解説文を自動生成する（捏造なし・取得値のみ使用）。"""
    by = {e['no']: e for e in es}
    picks = m['picks']
    a = by[picks[0]]
    b = by[picks[1]]
    c = by[picks[2]]

    def g(e, key):
        return str(e.get(key) or '').strip()

    def piece(e, with_series=True):
        seg = []
        nr = f2(e.get('nat_rate'))
        lr = f2(e.get('loc_rate'))
        stv = st_txt(e.get('ST'))
        if nr is not None:
            seg.append(f'全国{nr:.2f}')
        if lr is not None:
            seg.append(f'当地{lr:.2f}')
        if stv is not None:
            seg.append(f'ST{stv}')
        s = f"{e['no']}枠{e['name']}{'（' + g(e, 'grade') + '）' if g(e, 'grade') else ''}は" + '・'.join(seg) if seg else f"{e['no']}枠{e['name']}は"
        if with_series:
            top3 = 0
            n = 0
            for sr in e.get('series') or []:
                fin = str(sr.get('finish') or '').translate(CN_DIGITS)
                if fin.isdigit():
                    n += 1
                    if int(fin) <= 3:
                        top3 += 1
            if n:
                s += f'・今節{n}走{top3}連対'
        return s

    m2b = f2(b.get('motor_2'))
    parts = [piece(a), piece(b), piece(c)]
    head = '・'.join(parts) + '。'
    # 相手（2・3番手）のモーター2連対率が高ければ補足
    extras = []
    for e in (b, c):
        mm = f2(e.get('motor_2'))
        if mm is not None and mm >= 35:
            extras.append(f"{e['no']}枠{e['name']}はM2連{mm:.2f}%")
    tail = f"{picks[0]}＝{picks[1]}の折り返しを本線に、{picks[2]}枠・{picks[3]}枠まで。"
    if extras:
        tail = f"{picks[0]}＝{picks[1]}の折り返しを本線に、" + '、'.join(extras) + f"、{picks[3]}枠まで。"
    return head + tail


def main():
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
    y, mo, d = [int(x) for x in DATE.split('-')]
    date_label = f'{y}年{mo}月{d}日（{WD[datetime.date(y, mo, d).weekday()]}）'
    # 2027-01-01: 取得時刻は「対象日」ではなく実際の取得日（JST）で出す。
    #   前夜ビルド（例: 12/31 23:12に1/1分を生成）で「2027年1月1日 23:12時点」と未来表示になっていたバグの修正。
    fetched_at = f'{now.year}年{now.month}月{now.day}日 {now:%H:%M}時点'

    venues = parse_venues()
    cands = []
    for j in sorted(venues):
        try:
            m = M.model(j, 12)
        except Exception as e:
            print('  skip', j, 'model error', repr(e))
            continue
        cname = clean_class(m['class'])
        if is_dream_class(cname):
            continue
        if cname == '一般':
            continue
        if m['top'] > MAX_TOP:
            continue
        cands.append((j, cname, m))
        print(f"  cand {j} {venues[j]['name']} {cname} top={m['top']:.3f} strength={m['strength']:.2f} score={m['strength'] + m['top']:.2f}")
    cands.sort(key=lambda x: (-(x[2]['strength'] + x[2]['top']), x[0]))
    picks10 = cands[:TOP_N]
    print('selected', len(picks10), 'of', len(cands), 'candidates:', [p[0] for p in picks10])

    races = []
    for j, cname, m in picks10:
        v = venues[j]
        es = m['entries']
        if '優勝' in cname and '準優' not in cname:
            cat = 'yusho'
        elif '準優' in cname:
            cat = 'junyu'
        else:
            cat = 'tokusen'
        stars = 5 if m['top'] >= 0.72 else 4
        pk = m['picks']
        races.append({
            'jcd': j, 'venue': v['name'], 'title': v['title'], 'day': v['day'], 'kind': v['kind'],
            'time': v['r12'], 'class': cname, 'cat': cat,
            'catlabel': (cname[len(v['name']):].strip() if cname.startswith(v['name']) and len(cname) > len(v['name']) else cname),
            'stars': stars,
            'picks': {'honmei': pk[0], 'taikou': pk[1], 'tanka': pk[2], 'osae': pk[3]},
            'tickets': m['tickets'], 'comment': comment_for(es, m, cname),
            'entries': es,
        })
    races.sort(key=lambda r: (r['time'] or '99:99', r['jcd']))
    out = {'date': DATE, 'dateLabel': date_label, 'fetchedAt': fetched_at, 'venues': venues, 'races': races}
    os.makedirs(WORK, exist_ok=True)
    json.dump(out, open(f'{WORK}/data.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('wrote data.json venues', len(venues), 'races', len(races))
    for r in races:
        print(' ', r['time'], r['jcd'], r['venue'], r['class'], r['cat'], len(r['tickets']), '点')
        print('    ', r['comment'])


if __name__ == '__main__':
    main()
