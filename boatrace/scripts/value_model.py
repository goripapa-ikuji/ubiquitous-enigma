#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""競艇ペガサス「緊急・妙味レース」用の 3連単確率モデル（出走表データのみ使用）。

先週7日間（2026-12-18〜24）70R 盲検バックテスト（work/boatrace_backtest/build_predictions.py）
と同じ特徴量・重みのモデルを、サイトの boatrace/data/{jcd}.json の出走表から再現する。

  1) 6艇それぞれのスコア = Σ(重み × レース内z-score) ＋ 枠番（進入コース）アドバンテージ − F/L持ち越し
  2) softmax で 1着確率 p_i に変換
  3) Harville 式（Plackett-Luce）で 3連単 120 通りの確率を算出
       P(i→j→k) = p_i × p_j/(1−p_i) × p_k/(1−p_i−p_j)

この確率と BOAT RACE 公式の 3連単オッズ（払戻倍率）を掛けたものが「期待値スコア（%）」:
    EV(%) = P(3連単) × オッズ × 100
"""
import math
from itertools import permutations

# ---- model definition (backtest 70R と同一・固定) ----
INNER = {1: 1.95, 2: 0.70, 3: 0.35, 4: 0.05, 5: -0.35, 6: -0.75}   # 進入コースごとの内枠アドバンテージ
LAMBDA = 0.5
W = {'nat_rate': 0.55, 'nat_2': 0.12, 'loc_rate': 0.30, 'motor_2': 0.38,
     'boat_2': 0.08, 'neg_st': 0.18, 'series_top3': 0.16, 'series_pts': 0.16}
ZCAP = 1.5
F_PEN = 0.15
L_PEN = 0.08
PTS = {1: 1.0, 2: 0.7, 3: 0.45, 4: 0.25, 5: 0.1, 6: 0.0}


def _num(v):
    """'' / None / 0 は欠損として None（z=0 の中立になる）。"""
    if v is None or v == '':
        return None
    try:
        x = float(v)
    except Exception:  # noqa: BLE001
        return None
    if not math.isfinite(x) or x == 0:
        return None
    return x


def _zs(vals, cap=ZCAP):
    vv = [x for x in vals if x is not None]
    if len(vv) < 2:
        return [0.0] * len(vals)
    mu = sum(vv) / len(vv)
    sd = math.sqrt(sum((x - mu) ** 2 for x in vv) / len(vv)) or 1.0
    return [max(-cap, min(cap, (x - mu) / sd)) if x is not None else 0.0 for x in vals]


def _fl(v):
    """'F0' -> 0, 'F2' -> 2, それ以外 -> 0"""
    s = str(v or '')
    digits = ''.join(ch for ch in s if ch.isdigit())
    try:
        return int(digits) if digits else 0
    except Exception:  # noqa: BLE001
        return 0


def _series(e):
    """sr = '1:3:.14:2|5:2:.19:4'（R:コース:ST:着順）から今節の3着内率・ポイントを出す。"""
    fins = []
    for item in str(e.get('sr') or '').split('|'):
        parts = item.split(':')
        if len(parts) < 4:
            continue
        fin = parts[3].strip()
        if not fin:
            continue
        fins.append(int(fin) if fin.isdigit() and 1 <= int(fin) <= 6 else 6)
    if not fins:
        return None, None
    return (sum(1 for x in fins if x <= 3) / len(fins), sum(PTS[x] for x in fins) / len(fins))


def _course(e):
    try:
        c = int(e.get('c'))
        if c in INNER:
            return c
    except Exception:  # noqa: BLE001
        pass
    try:
        n = int(e.get('no'))
        if n in INNER:
            return n
    except Exception:  # noqa: BLE001
        pass
    return 1


def win_probs(race):
    """1着確率（艇番順のリスト）を返す。6艇揃っていなければ None。"""
    es = sorted([e for e in (race.get('e') or []) if e.get('no') is not None],
                key=lambda e: int(e['no']))
    if len(es) != 6:
        return None
    st = []
    for e in es:
        s = _num(e.get('st'))
        if s is None:
            se = e.get('se')
            if isinstance(se, list) and len(se) > 3:
                s = _num(se[3])
        st.append(s)
    ser_top, ser_pts = [], []
    for e in es:
        t3, pt = _series(e)
        ser_top.append(t3)
        ser_pts.append(pt)
    Z = {
        'nat_rate': _zs([_num(e.get('nr')) for e in es]),
        'nat_2': _zs([_num(e.get('n2')) for e in es]),
        'loc_rate': _zs([_num(e.get('lr')) for e in es]),
        'motor_2': _zs([_num(e.get('m2')) for e in es]),
        'boat_2': _zs([_num(e.get('b2')) for e in es]),
        'neg_st': _zs([(-x if x is not None else None) for x in st]),
        'series_top3': _zs(ser_top),
        'series_pts': _zs(ser_pts),
    }
    scores = []
    for i, e in enumerate(es):
        s = sum(W[k] * Z[k][i] for k in W)
        s += LAMBDA * INNER[_course(e)]
        s -= F_PEN * _fl(e.get('f'))
        s -= L_PEN * _fl(e.get('l'))
        scores.append(s)
    mx = max(scores)
    ex = [math.exp(x - mx) for x in scores]
    tot = sum(ex)
    return [x / tot for x in ex]


def race_probs(race):
    """3連単 120 通りの予想確率 {'1-2-3': 0.0123, ...} を返す。"""
    es = sorted([e for e in (race.get('e') or []) if e.get('no') is not None],
                key=lambda e: int(e['no']))
    if len(es) != 6:
        return {}
    p = win_probs(race)
    if not p:
        return {}
    nos = [int(e['no']) for e in es]
    out = {}
    for i, j, k in permutations(range(6), 3):
        a = p[i]
        b = p[j] / max(1e-9, 1.0 - p[i])
        c = p[k] / max(1e-9, 1.0 - p[i] - p[j])
        out[f'{nos[i]}-{nos[j]}-{nos[k]}'] = a * b * c
    return out
