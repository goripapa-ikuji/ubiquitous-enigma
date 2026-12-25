#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
競輪ペガサス ビルドスクリプト
- work/keirin/races.json（fetch_keirin.py の出力）を読み込み
- 各レースの独自スコア（競走得点＋記者印＋直近成績＋連対率）で印と買い目を算出
- 厳選8レースに「無料予想（3連単12点／2車単4点／3連複6点／2車複4点）＋ なぜこの買い目？」を付与
- template.html に DATA JSON を埋め込んで site/index.html を出力

使い方:
  python3 build_site.py
  python3 build_site.py --out site
"""
import os, re, sys, json, shutil, datetime, argparse
from itertools import combinations

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(HERE, 'site')

# 厳選レース（無料予想を付けるレース）: (vid, raceNo)
FEATURED = [
    ('toride', 12), ('toride', 11),
    ('hiratsuka', 12), ('hiratsuka', 11),
    ('matsusaka', 7), ('matsusaka', 6),
    ('sasebo', 7), ('sasebo', 6),
]

TIP_BONUS = {'◎': 2.6, '○': 1.9, '▲': 1.4, '△': 0.9, '注': 0.6, '×': 0.3}
PLACE_PTS = {'1': 1.6, '2': 1.0, '3': 0.6, '4': 0.3, '5': 0.1}
MARK_ORDER = ['◎', '○', '▲', '△', '×', '注']
LEG_STR = {
    '逃': '先行で主導権を狙う脚質',
    '両': '自在に立ち回れる脚質',
    '追': '差し・マークから伸びる脚質',
}


def fmt_num(v, dp=2):
    if v is None:
        return '—'
    if dp == 0:
        return f'{int(round(v)):,}'
    return f'{v:,.{dp}f}'


def recent_places(r):
    out = []
    for x in (r.get('recent') or [])[:3]:
        p = (x.get('place') or '').strip()
        m = re.match(r'(\d+)着', p)
        out.append(f'{m.group(1)}着' if m else '—')
    return out


def model_scores(race):
    """当サイト独自スコア: 競走得点 + 記者印 + 直近3走 + 2連対率"""
    sc = {}
    for r in race['riders']:
        s = float(r.get('score') or 0)
        s += TIP_BONUS.get(r.get('tip') or '', 0.0)
        rp = []
        for x in (r.get('recent') or [])[:3]:
            m = re.match(r'(\d+)着', x.get('place') or '')
            rp.append(PLACE_PTS.get(m.group(1), 0.0) if m else 0.0)
        if rp:
            s += sum(rp) / len(rp)
        s += float(r.get('quinRate') or 0) * 0.02
        sc[r['car']] = round(s, 2)
    return sc


def narabi_text(race):
    nb = race.get('narabi') or []
    return ' → '.join(f"{x['car']}{x['pos']}" for x in nb)


def build_pred(race):
    riders = race['riders']
    sc = model_scores(race)
    order = sorted([r['car'] for r in riders], key=lambda c: (-sc[c], c))
    by = {r['car']: r for r in riders}
    marks = {}
    for i, c in enumerate(order[:len(MARK_ORDER)]):
        marks[str(c)] = MARK_ORDER[i]

    a, b, c, d, e = order[:5]
    t3 = [f'{x}-{y}-{z}' for x in (a, b) for y in (a, b, c)
          for z in (a, b, c, d, e) if len({x, y, z}) == 3]
    t2 = [f'{a}-{b}', f'{a}-{c}', f'{a}-{d}', f'{b}-{a}']
    tf = sorted([tuple(sorted(t)) for t in combinations([a, b, c, d, e], 3)
                 if a in t])
    tf = ['-'.join(str(x) for x in t) for t in tf]
    sf = [f'{min(x, y)}-{max(x, y)}' for x, y in [(a, b), (a, c), (a, d), (a, e)]]

    # ---- なぜこの買い目？（3行解説）
    score_rank = {c_: i + 1 for i, c_ in enumerate(sorted([r['car'] for r in riders],
                                                          key=lambda k: -by[k]['score']))}
    ra = by[a]
    rb = by[b]
    rc = by[c]
    rd = by[d]
    re_ = by[e]
    rp_a = recent_places(ra)
    rp_b = recent_places(rb)
    rp_c = recent_places(rc)

    line1 = f"本命◎{ra['name']}（{ra['cls']}・{ra['leg']}）：競走得点{ra['score']:.2f}はメンバー{score_rank[a]}位"
    if ra.get('tip'):
        line1 += f"、記者予想も{ra['tip']}"
    line1 += '。'
    if rp_a:
        line1 += f"直近3走は{'・'.join(rp_a)}"
    line1 += f"、2連対率{ra['quinRate']:.1f}%・{ra['nige']}逃げ{ra['maku']}捲り。"
    line1 += f"脚質は「{ra['leg']}」で{LEG_STR.get(ra['leg'], '')}。"

    line2 = f"対抗○{rb['name']}（競走得点{rb['score']:.2f}・2連対率{rb['quinRate']:.1f}%）"
    if rp_b:
        line2 += f"は直近{'・'.join(rp_b)}"
    line2 += f"、単穴▲{rc['name']}（競走得点{rc['score']:.2f}"
    if rc.get('tip'):
        line2 += f"・記者{rc['tip']}"
    line2 += '）が続く。'

    nb_txt = narabi_text(race)
    if nb_txt:
        line3 = f"並び予想は {nb_txt}。この並びを軸に、△{rd['name']}・×{re_['name']}まで3着に押さえる。"
    else:
        legs = [r['leg'] for r in riders]
        line3 = (f"並び予想は未公開。構成は逃{legs.count('逃')}車・両{legs.count('両')}車・追{legs.count('追')}車で、"
                 f"△{rd['name']}・×{re_['name']}まで3着に押さえる。")
    if race.get('review'):
        line3 += f"（レース評：{race['review'][:48]}{'…' if len(race['review']) > 48 else ''}）"

    race['pred'] = {
        'order': order,
        'marks': marks,
        'model': sc,
        'scoreRank': score_rank,
        'bets': {
            '3rentan': t3, '2shatan': t2, '3renhuku': tf, '2shahuku': sf,
        },
        'why': [line1, line2, line3],
        'axis': a,
    }


def attach_preds(data):
    feat = []
    for v in data['venues']:
        for r in v['races']:
            build_pred(r)
            r['venueName'] = v['name']
            r['venueGrade'] = v['grade']
            r['venueDay'] = v['day']
            r['venueFlag'] = v['flag']
            r['featured'] = False
    for vid, no in FEATURED:
        for v in data['venues']:
            if v['vid'] == vid:
                for r in v['races']:
                    if r['no'] == no:
                        r['featured'] = True
                        r['featuredKey'] = f"{vid}-{no}"
                        feat.append({
                            'key': r['featuredKey'], 'vid': vid, 'no': no,
                            'venue': v['name'], 'grade': v['grade'],
                            'name': r['name'], 'start': r['start'],
                            'rid': r['rid'],
                        })
    # 並び順: 発走時刻順
    feat.sort(key=lambda x: x['start'])
    return feat


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=SITE)
    ap.add_argument('--src', default=os.path.join(HERE, 'races.json'))
    args = ap.parse_args()

    with open(args.src, encoding='utf-8') as f:
        data = json.load(f)

    feat = attach_preds(data)
    data['featuredCount'] = len(feat)
    data['featOrder'] = feat

    # 会場にメイン情報を追加
    for v in data['venues']:
        main = v['races'][-1] if v['races'] else None
        if main:
            v['mainStart'] = main['start']
            v['mainName'] = f"{main['no']}R {main['name']}"

    out = args.out
    os.makedirs(os.path.join(out, 'assets'), exist_ok=True)
    os.makedirs(os.path.join(out, 'data'), exist_ok=True)

    # アセットのコピー（競馬ペガサスと共通のペガサス紋章）
    src_assets = os.path.join(HERE, '..', 'keiba', 'site', 'assets')
    if not os.path.isdir(src_assets):
        src_assets = os.path.join(HERE, '..', '..', 'github-pages', 'goripapa-ikuji.github.io', 'keiba', 'assets')
    for fn in os.listdir(src_assets):
        if fn.lower().endswith('.png'):
            shutil.copy2(os.path.join(src_assets, fn), os.path.join(out, 'assets', fn))

    # 結果ファイル（無ければ空。15分おき更新用）
    res_path = os.path.join(out, 'data', 'results.json')
    if not os.path.exists(res_path):
        with open(res_path, 'w', encoding='utf-8') as f:
            json.dump({'updatedAt': '', 'races': {}}, f, ensure_ascii=False)

    with open(os.path.join(HERE, 'template.html'), encoding='utf-8') as f:
        tpl = f.read()

    data_json = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
    y = data['date'].split('-')
    repl = {
        '__DATA_JSON__': data_json,
        '__GENERATED__': data['generatedAt'],
        '__DATE_LABEL__': data['dateLabel'],
        '__YOUYOU__': data.get('youbi', ''),
        '__DATE_ISO__': data['date'],
        '__DATE_DOT__': f'{y[0]}.{int(y[1]):02d}.{int(y[2]):02d}',
        '__VENUES__': str(data['venueCount']),
        '__RACES__': str(data['raceCount']),
        '__FEATURED__': str(data['featuredCount']),
        '__FEAT_LIST__': json.dumps(feat, ensure_ascii=False, separators=(',', ':')),
    }
    html = tpl
    for k, v in repl.items():
        html = html.replace(k, v)

    with open(os.path.join(out, 'index.html'), 'w', encoding='utf-8') as f:
        f.write(html)
    print(f"[build] {out}/index.html ({len(html.encode('utf-8'))/1024:.0f} KB)  "
          f"{data['venueCount']} venues / {data['raceCount']} races / featured {data['featuredCount']}")


if __name__ == '__main__':
    main()
