#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""BOAT RACE 公式ページ取得（自動化用）: index / raceindex / racelist×12 / stadium / racer season・course。

環境変数:
  PEGASUS_PAGES  … 取得HTMLの保存先（scratch）
  PEGASUS_HD     … 対象日 YYYYMMDD（JST）
  PEGASUS_FORCE  … '1' なら既存ファイルも取り直す（朝の最終確定用）
"""
import os
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

_A = os.path.dirname(os.path.abspath(__file__))
if _A not in sys.path:
    sys.path.insert(0, _A)
from parse_racelist import parse

PAGES = os.environ['PEGASUS_PAGES']
HD = os.environ['PEGASUS_HD']
FORCE = os.environ.get('PEGASUS_FORCE', '') == '1'
HDR = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'ja,en-US;q=0.9,en;q=0.8',
}
BASE = 'https://www.boatrace.jp/owpc/pc/'


def fetch(url, out, min_size=10000, force=False, tries=3, timeout=25):
    if (not force) and os.path.exists(out) and os.path.getsize(out) > min_size:
        return 0
    last = ''
    for a in range(tries):
        try:
            d = urllib.request.urlopen(urllib.request.Request(url, headers=HDR), timeout=timeout).read()
            if len(d) > min_size:
                os.makedirs(os.path.dirname(out), exist_ok=True)
                with open(out, 'wb') as f:
                    f.write(d)
                return 1
        except Exception as e:
            last = repr(e)
        time.sleep(1.2 * (a + 1))
    print('ERR', url, last, flush=True)
    return -1


def run_jobs(jobs, workers=6, label=''):
    t = time.time()
    ok = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for res in ex.map(lambda job: fetch(*job), jobs):
            ok += (res == 1)
            time.sleep(0.03)
    print(f'{label} fetched {ok}/{len(jobs)} in {time.time() - t:.0f}s', flush=True)
    return ok


def parse_index_jcds(idx_path):
    h = open(idx_path, encoding='utf-8').read()
    jcds = []
    for m in re.finditer(r'<tr[^>]*>(.*?)</tr>', h, re.S):
        row = m.group(1)
        if 'text_place' not in row:
            continue
        j = re.search(r'text_place\d+_(\d+)', row).group(1)
        if j not in jcds:
            jcds.append(j)
    return jcds


def main():
    os.makedirs(PAGES, exist_ok=True)
    # 1) index（当日の開催場一覧）
    idx_out = f'{PAGES}/index_{HD}.html'
    fetch(f'{BASE}race/index?hd={HD}', idx_out, min_size=5000, force=True)
    if not (os.path.exists(idx_out) and os.path.getsize(idx_out) > 5000):
        print('index fetch failed: target date may not be published yet', flush=True)
        sys.exit(2)
    jcds = parse_index_jcds(idx_out)
    if len(jcds) < 2:
        print('no venues in index for', HD, flush=True)
        sys.exit(2)
    print('target', HD, 'venues', len(jcds), jcds, flush=True)

    # 2) raceindex + racelist（全場 × 1R〜12R）
    jobs = []
    for j in jcds:
        jobs.append((f'{BASE}race/raceindex?jcd={j}&hd={HD}', f'{PAGES}/raceindex_{j}.html', 10000, FORCE))
        for rno in range(1, 13):
            jobs.append((f'{BASE}race/racelist?rno={rno}&jcd={j}&hd={HD}', f'{PAGES}/racelist_{j}_{rno}.html', 10000, FORCE))
    ok = run_jobs(jobs, workers=8, label='racelist')

    # 3) stadium（会場データ・毎日取り直し）
    jobs = [(f'{BASE}data/stadium?jcd={j}', f'{PAGES}/stadium_{j}.html', 10000, True) for j in jcds]
    run_jobs(jobs, workers=4, label='stadium')

    # 4) 出走全選手の期別成績（racer_season）
    # 2026-12-28: 全選手（約670ページ・実測約9分）を毎回取り直すと15分タイムアウトに収まらないため、
    #  racer_cache（リポジトリ内 gzip JSON）に解析結果を保存し、日替わりで 1/3 ずつだけ取り直す。
    #  ・キャッシュが無い・14日以上古い選手は必ず取得
    #  ・朝の refresh（PEGASUS_FORCE=1）でも選手ページは再取得しない
    import racer_cache as RC
    cache = RC.load()
    today = RC.today_jst()

    tobans = set()
    missing_race = 0
    for j in jcds:
        for rno in range(1, 13):
            p = f'{PAGES}/racelist_{j}_{rno}.html'
            if not (os.path.exists(p) and os.path.getsize(p) > 10000):
                missing_race += 1
                continue
            try:
                d = parse(p)
            except Exception as e:
                print('parse error', j, rno, repr(e), flush=True)
                continue
            for e in d['entries']:
                if e.get('toban'):
                    tobans.add(e['toban'])
    print('racelist pages', len(jcds) * 12, 'missing', missing_race, 'unique racers', len(tobans), flush=True)
    jobs = []
    for tb in sorted(tobans):
        out = f'{PAGES}/racer_season_{tb}.html'
        if os.path.exists(out) and os.path.getsize(out) > 5000:
            continue
        if RC.need_fetch('season', cache, tb, today, 3):
            jobs.append((f'{BASE}data/racersearch/season?toban={tb}', out, 5000, False))
    run_jobs(jobs, workers=12, label='racer_season')
    # 取得できた選手ページを解析してキャッシュへ（全選手分揃ったキャッシュで次回以降は省略できる）
    try:
        import build_data_plus as BDP
        added = 0
        for tb in sorted(tobans):
            p = f'{PAGES}/racer_season_{tb}.html'
            if not (os.path.exists(p) and os.path.getsize(p) > 5000):
                continue
            dt = BDP.parse_racer_season(tb)
            if dt and dt.get('rate') is not None:
                RC.put_data('season', cache, tb, dt, today)
                added += 1
        # 出走メンバー外でも過去に取得済みの有効データは残す（サイズ抑制のため最大2000件）
        if len(cache['season']) > 2000:
            ordered = sorted(cache['season'].items(), key=lambda kv: str((kv[1] or {}).get('at') or ''), reverse=True)[:2000]
            cache['season'] = dict(ordered)
        if added or jobs:
            RC.save(cache)
            print(f'racer_cache season updated {added} entries (fetched {len(jobs)})', flush=True)
    except Exception as e:
        print('racer_cache season save failed', repr(e), flush=True)

    # 5) 厳選10R候補（12R）の選手のコース別成績（racer_course）: モデルで10Rを選んでから取る
    try:
        import model as M
        model_mod = M
    except Exception as e:
        print('model import failed', repr(e), flush=True)
        model_mod = None
    feat_jcds = []
    if model_mod is not None:
        cands = []
        for j in jcds:
            try:
                m = model_mod.model(j, 12)
            except Exception:
                continue
            cls = re.sub(r'\s*\d{3,4}m$', '', m['class']).strip()
            # 2026-12-28: ドリーム戦は略称表記（ＤＲ・サンライズＤ 等）も除外（build_featured.is_dream_class と同じ判定）
            _c = cls.replace(' ', '').replace('　', '')
            _dream = ('ドリーム' in _c) or ('ＤＲ' in _c) or ('DR' in _c.upper()) or _c.endswith('Ｄ') or _c.endswith('D')
            if _dream or cls == '一般' or m['top'] > 0.78:
                continue
            cands.append((m['strength'] + m['top'], j))
        cands.sort(reverse=True)
        feat_jcds = [j for _, j in cands[:10]]
    jobs = []
    course_tb = set()
    for j in feat_jcds:
        p = f'{PAGES}/racelist_{j}_12.html'
        if not os.path.exists(p):
            continue
        try:
            for e in parse(p)['entries']:
                if e.get('toban'):
                    course_tb.add(e['toban'])
        except Exception:
            pass
    for tb in sorted(course_tb):
        out = f'{PAGES}/racer_course_{tb}.html'
        if os.path.exists(out) and os.path.getsize(out) > 2000:
            continue
        if RC.need_fetch('course', cache, tb, today, 2):
            jobs.append((f'{BASE}data/racersearch/course?toban={tb}', out, 2000, False))
    run_jobs(jobs, workers=12, label=f'racer_course (feat {len(feat_jcds)})')
    try:
        import build_data_plus as BDP
        added = 0
        for tb in sorted(course_tb):
            p = f'{PAGES}/racer_course_{tb}.html'
            if not (os.path.exists(p) and os.path.getsize(p) > 2000):
                continue
            dc = BDP.parse_racer_course(tb)
            if dc and (dc.get('course') or dc.get('entry_rate')):
                RC.put_data('course', cache, tb, dc, today)
                added += 1
        if added or jobs:
            RC.save(cache)
            print(f'racer_cache course updated {added} entries (fetched {len(jobs)})', flush=True)
    except Exception as e:
        print('racer_cache course save failed', repr(e), flush=True)
    print('done', flush=True)


if __name__ == '__main__':
    main()
