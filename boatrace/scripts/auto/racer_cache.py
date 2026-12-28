#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""選手ページ（racer_season / racer_course）の解析結果キャッシュ（2026-12-28）。

背景:
  GitHub Actions の既存ワークフロー（.github/workflows/update_boatrace_results.yml）は
  GitHub App に workflows 権限が無く編集できない。15分タイムアウトの中で夜間ビルド・朝更新を
  終わらせるため、全選手の期別成績（約670ページ・実測 約9分）を毎回取り直さずに済むよう、
  解析済みの成績をリポジトリ内の小さな gzip JSON に保存して再利用する。

方式:
  ・キャッシュ: boatrace/scripts/auto/assets/racer_cache.json.gz
      { "v":1, "season": { toban: {"at": "YYYY-MM-DD", "data": {...parse_racer_season...}} },
                  "course": { toban: {"at": "YYYY-MM-DD", "data": {...parse_racer_course...}} } }
  ・毎日の夜間/朝更新では、toban の番号を日替わりで 1/3（season）・1/2（course）のバケットに分けて
    少しずつ取り直す（1回あたり season 約220ページ → 12並列で約2分）。
  ・キャッシュが無い選手・14日以上古い選手は必ず取り直す。
  ・daily_update.git_stage_outputs がこのファイルを git add するので、既存ワークフローの
    コミットに同乗して次回以降のランナーへ引き継がれる。
"""
import datetime
import gzip
import json
import os

_A = os.path.dirname(os.path.abspath(__file__))
CACHE_PATH = os.environ.get('PEGASUS_RACER_CACHE') or os.path.join(_A, 'assets', 'racer_cache.json.gz')
JST = datetime.timezone(datetime.timedelta(hours=9))
MAX_AGE_DAYS = 14


def today_jst():
    return datetime.datetime.now(JST).date().isoformat()


def day_index():
    """日替わりバケット用の連番（UTC ではなく JST 日付ベース）。"""
    return (datetime.datetime.now(JST).date() - datetime.date(2024, 1, 1)).days


def bucket_for(toban, n):
    digits = ''.join(ch for ch in str(toban or '') if ch.isdigit())
    try:
        return int(digits or '0') % max(1, int(n))
    except Exception:
        return 0


def age_days(at, today=None):
    try:
        d0 = datetime.date.fromisoformat(str(at)[:10])
        d1 = datetime.date.fromisoformat(today or today_jst())
        return (d1 - d0).days
    except Exception:
        return 9999


def load(path=None):
    p = path or CACHE_PATH
    try:
        with gzip.open(p, 'rt', encoding='utf-8') as f:
            d = json.load(f)
        if isinstance(d, dict):
            d.setdefault('v', 1)
            if not isinstance(d.get('season'), dict):
                d['season'] = {}
            if not isinstance(d.get('course'), dict):
                d['course'] = {}
            return d
    except Exception:
        pass
    return {'v': 1, 'season': {}, 'course': {}}


def save(d, path=None):
    p = path or CACHE_PATH
    d['v'] = 1
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + '.tmp'
    with gzip.open(tmp, 'wt', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, p)
    return p


def need_fetch(kind, cache, toban, today=None, n_buckets=3):
    """kind: 'season' | 'course'。取り直しが必要なら True。"""
    today = today or today_jst()
    e = (cache.get(kind) or {}).get(str(toban))
    if not e or not isinstance(e, dict) or not e.get('data'):
        return True
    if age_days(e.get('at'), today) >= MAX_AGE_DAYS:
        return True
    return bucket_for(toban, n_buckets) == (day_index() % n_buckets)


def get_data(kind, cache, toban):
    e = (cache.get(kind) or {}).get(str(toban))
    if isinstance(e, dict) and isinstance(e.get('data'), dict):
        return e['data']
    return None


def put_data(kind, cache, toban, data, today=None):
    today = today or today_jst()
    cache.setdefault(kind, {})[str(toban)] = {'at': today, 'data': data}
