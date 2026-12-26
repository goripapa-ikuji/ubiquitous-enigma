# -*- coding: utf-8 -*-
"""競艇ペガサス 予想モデル（旧 work/boatrace/_model_check.py の自動化用移植）。

出走表（racelist）から各艇の1着確率 p・上位4艇 picks・3連単上位5点 tickets・強さ strength を計算する。
"""
import os
import sys
import json
import math
from itertools import permutations

_A = os.path.dirname(os.path.abspath(__file__))
if _A not in sys.path:
    sys.path.insert(0, _A)
from parse_racelist import parse

PAGES = os.environ.get('PEGASUS_PAGES', 'work/boatrace/pages')

INNER = [1.95, 0.70, 0.35, 0.05, -0.35, -0.75]
LAMBDA = 0.5
W = {'nat_rate': 0.55, 'nat_2': 0.12, 'loc_rate': 0.30, 'motor_2': 0.38,
     'boat_2': 0.08, 'neg_st': 0.18, 'series_top3': 0.16, 'series_pts': 0.16}
ZCAP = 1.5
F_PEN = 0.15
L_PEN = 0.08
PTS = {1: 1.0, 2: 0.7, 3: 0.45, 4: 0.25, 5: 0.1, 6: 0.0}
FMAP = {'１': 1, '２': 2, '３': 3, '４': 4, '５': 5, '６': 6}


def num(s):
    if s in ('', None, '-', '0.00', '0'):
        return None
    try:
        return float(s)
    except Exception:
        return None


def zs(vals, cap=ZCAP):
    vv = [x for x in vals if x is not None]
    if len(vv) < 2:
        return [0.0] * len(vals)
    mu = sum(vv) / len(vv)
    sd = math.sqrt(sum((x - mu) ** 2 for x in vv) / len(vv)) or 1.0
    return [max(-cap, min(cap, (x - mu) / sd)) if x is not None else 0.0 for x in vals]


def model(jcd, rno=None):
    rno = rno or 12
    d = parse(f'{PAGES}/racelist_{jcd}_{rno}.html')
    es = d['entries']
    assert len(es) == 6, (jcd, rno, len(es))
    nat = [num(e['nat_rate']) for e in es]
    nat2 = [num(e['nat_2']) for e in es]
    loc = [num(e['loc_rate']) for e in es]
    mot = [num(e['motor_2']) for e in es]
    bot = [num(e['boat_2']) for e in es]
    st = [num(e['ST']) for e in es]
    ser_top, ser_pts = [], []
    for e in es:
        fins = []
        for s in e['series']:
            fins.append(FMAP.get(s['finish'], 6))
        if fins:
            ser_top.append(sum(1 for x in fins if x <= 3) / len(fins))
            ser_pts.append(sum(PTS[x] for x in fins) / len(fins))
        else:
            ser_top.append(None)
            ser_pts.append(None)
    Z = {'nat_rate': zs(nat), 'nat_2': zs(nat2), 'loc_rate': zs(loc), 'motor_2': zs(mot),
         'boat_2': zs(bot), 'neg_st': zs([(-x if x is not None else None) for x in st]),
         'series_top3': zs(ser_top), 'series_pts': zs(ser_pts)}
    scores = []
    for i, e in enumerate(es):
        s = sum(W[k] * Z[k][i] for k in W) + LAMBDA * INNER[i]
        if e['F'] and e['F'].startswith('F') and e['F'][1:].isdigit():
            s -= F_PEN * int(e['F'][1:])
        if e['L'] and e['L'].startswith('L') and e['L'][1:].isdigit():
            s -= L_PEN * int(e['L'][1:])
        scores.append(s)
    mx = max(scores)
    ex = [math.exp(x - mx) for x in scores]
    tot = sum(ex)
    p = [x / tot for x in ex]
    combos = []
    for i, j, k in permutations(range(6), 3):
        pr = p[i] * (p[j] / (1 - p[i])) * (p[k] / (1 - p[i] - p[j]))
        combos.append((pr, f"{es[i]['no']}-{es[j]['no']}-{es[k]['no']}"))
    combos.sort(key=lambda x: (-x[0], x[1]))
    order = sorted(range(6), key=lambda i: (-p[i], es[i]['no']))
    picks = [es[order[i]]['no'] for i in range(4)]
    return {'class': d['race_class'].strip(), 'p': p, 'top': max(p), 'picks': picks,
            'tickets': [t for _, t in combos[:5]], 'scores': scores,
            'strength': sum(sorted([num(e['nat_rate']) or 0 for e in es], reverse=True)[:4]) / 4,
            'entries': es}
