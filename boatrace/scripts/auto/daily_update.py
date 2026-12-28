#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""競艇ペガサス 毎日自動更新（GitHub Actions・クレジット0消費）

実行タイミング（JST）:
  - 毎晩 22:30 … 翌日開催分を取得・ビルド（本番）
  - 23:00 / 23:30 / 00:00 / 06:30 … リトライ保険（対象日データがまだ無いときだけ実行）
  - 毎朝 07:30 … 当日の中止・順延を反映し、最終確定（再取得→再ビルド→results 更新）

モード（引数）:
  --mode auto     … 時刻から自動判定（7時〜19時台 = refresh、それ以外 = build）
  --mode build    … 対象日データが未生成のときだけ取得・ビルド（22:30・リトライ用）
  --mode refresh  … 常に取り直して再ビルド（07:30 用）
  --date YYYY-MM-DD … 対象日を明示（テスト用）

やること（build）:
  1. 公式ページ取得（index / raceindex / racelist×12 / stadium / racer season・course）
  2. 厳選10R 自動選定 → data.json
  3. data_plus.json（会場・選手コース統計）
  4. data/{jcd}.json（当日分）＋前日データを data/archive/{前日}/ へ退避
  5. template_all.html → index.html / 前日 {date}.html / kimarite サブセット / results・value_races リセット
  6. data/history.json（無料予想の通算成績）をアーカイブから再集計
"""
import os
import re
import sys
import glob
import json
import time
import shutil
import datetime
import argparse
import subprocess
import urllib.request

A = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(A, '..', '..', '..'))
HUB = os.path.abspath(os.environ['PEGASUS_HUB']) if os.environ.get('PEGASUS_HUB') else os.path.join(REPO_ROOT, 'boatrace')
JST = datetime.timezone(datetime.timedelta(hours=9))
WORK = os.environ.get('PEGASUS_WORK') or '/tmp/boatrace_auto_work'
HDR = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0 Safari/537.36',
    'Accept-Language': 'ja,en-US;q=0.9',
}


def log(*a):
    print(f'[{datetime.datetime.now(JST):%m-%d %H:%M:%S} JST]', *a, flush=True)


def run_step(name, script, env, allow_codes=(0,)):
    log('step:', name)
    r = subprocess.run([sys.executable, script], env=env, cwd=REPO_ROOT)
    if r.returncode not in allow_codes:
        log(f'step FAILED: {name} (exit {r.returncode})')
        sys.exit(r.returncode or 1)
    return r.returncode


def probe_official_jcds(hd):
    """公式 index ページを取得して当日の開催場 jcd 一覧を返す（未公開なら None）。"""
    out_dir = os.path.join(WORK, 'probe')
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f'index_{hd}.html')
    url = f'https://www.boatrace.jp/owpc/pc/race/index?hd={hd}'
    ok = False
    for a in range(2):
        try:
            d = urllib.request.urlopen(urllib.request.Request(url, headers=HDR), timeout=25).read()
            if len(d) > 5000:
                open(out, 'wb').write(d)
                ok = True
                break
        except Exception as e:
            log('probe fetch error', repr(e))
            time.sleep(1.5)
    if not ok:
        return None
    h = open(out, encoding='utf-8').read()
    jcds = []
    for m in re.finditer(r'<tr[^>]*>(.*?)</tr>', h, re.S):
        row = m.group(1)
        if 'text_place' not in row:
            continue
        j = re.search(r'text_place\d+_(\d+)', row).group(1)
        if j not in jcds:
            jcds.append(j)
    return sorted(jcds) if jcds else None


def current_data_dates():
    out = {}
    for fp in glob.glob(os.path.join(HUB, 'data', '[0-9][0-9].json')):
        try:
            d = json.load(open(fp, encoding='utf-8'))
        except Exception:
            continue
        out.setdefault(str(d.get('date') or ''), set()).add(str(d.get('jcd') or ''))
    return out


def already_built(target, official_jcds):
    dates = current_data_dates()
    have = dates.get(target)
    if not have:
        return False
    return set(have) == set(official_jcds)


def _refund_label(rf):
    """返還艇の番号リストを短い表記にする（例: [1,2,3] -> '1〜3号F' / [1,3] -> '1・3号F'）。"""
    nums = sorted({int(x) for x in (rf or []) if str(x).isdigit()})
    if not nums:
        return '返還'
    if len(nums) >= 2 and nums == list(range(nums[0], nums[-1] + 1)):
        return f'{nums[0]}〜{nums[-1]}号F'
    return '・'.join(f'{n}号F' for n in nums)


def update_history():
    """data/archive/*/ の確定結果（無料予想 厳選10R）から data/history.json を再集計する。

    2026-12-28: 返還艇（results.json の rf。フライング等）があるレースは、返還艇を含む買い目が
    返還（掛け金戻し）になる。全5点が返還なら中止・不成立と同じく成績集計から除外（races・stake に
    含めず canceled に記録）。一部の買い目だけが返還の場合は、残りの買い目分だけを投資・的中判定に使う。
    """
    days = []
    for ad in sorted(glob.glob(os.path.join(HUB, 'data', 'archive', '*', ''))):
        date = os.path.basename(ad.rstrip('/'))
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', date):
            continue
        rp = os.path.join(ad, 'results.json')
        mp = os.path.join(ad, 'meta.json')
        if not (os.path.exists(rp) and os.path.exists(mp)):
            continue
        try:
            res = json.load(open(rp, encoding='utf-8'))
            meta = json.load(open(mp, encoding='utf-8'))
        except Exception:
            continue
        if str(res.get('date')) != date:
            continue
        races = hits = stake = payout = 0
        canceled = []
        for fr in meta.get('races') or []:
            j = str(fr.get('jcd') or '')
            if not j:
                continue
            rr = (res.get('venues') or {}).get(j, {}).get('12') or {}
            o = rr.get('o')
            if isinstance(o, list) and len(o) >= 3:
                tickets = [str(t) for t in (fr.get('tickets') or [])]
                rf = [int(x) for x in (rr.get('rf') or []) if str(x).isdigit()]
                if rf and tickets:
                    # 返還艇を含む買い目は返還（掛け金戻し）
                    live_tickets = [t for t in tickets if not any(int(x) in rf for x in t.split('-') if x.strip().isdigit())]
                    if not live_tickets:
                        canceled.append(f"{j} {fr.get('venue') or ''} 12R {_refund_label(rf)} 全点返還（返還）")
                        continue
                    races += 1
                    stake += 100 * len(live_tickets)
                    win_key = '-'.join(str(x) for x in o[:3])
                    if rr.get('hit') and win_key in live_tickets:
                        hits += 1
                        payout += int(rr.get('p') or 0)
                    continue
                races += 1
                stake += 500  # 厳選5点 × 100 PGcoin
                if rr.get('hit'):
                    hits += 1
                    payout += int(rr.get('p') or 0)
            elif rr.get('status') in ('canceled', 'void'):
                canceled.append(f"{j} {fr.get('venue') or ''} 12R {rr.get('reason') or '中止'}（返還）")
        if races or canceled:
            ent = {'date': date, 'races': races, 'hits': hits, 'stake': stake, 'payout': payout}
            if canceled:
                ent['canceled'] = canceled
            days.append(ent)
    days.sort(key=lambda x: x['date'])
    if not days:
        return
    now = datetime.datetime.now(JST)
    out = {'updated': f'{now:%Y-%m-%d %H:%M}', 'days': days}
    op = os.path.join(HUB, 'data', 'history.json')
    old = None
    if os.path.exists(op):
        try:
            old = json.load(open(op, encoding='utf-8'))
        except Exception:
            old = None
    if old and old.get('days') == days:
        log('history.json up-to-date', len(days), 'days')
        return
    with open(op, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
        f.write('\n')
    log('wrote history.json', len(days), 'days', 'hits', sum(d['hits'] for d in days), 'stake', sum(d['stake'] for d in days), 'payout', sum(d['payout'] for d in days))


def git_stage_outputs():
    """GitHub Actions 上で、ビルドで変わったファイルをコミット対象に stage する
    （既存ワークフロー update_boatrace_results.yml は results.json しか git add しないため、
    fetch_results.py フック経由のときはここで追加分を stage しておく）。"""
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        return
    # REPO_ROOT は repo ルート（.../goripapa-ikuji.github.io）。boatrace/ 配下を相対パスで stage
    rel_boatrace = os.path.relpath(HUB, REPO_ROOT)
    paths = [os.path.join(rel_boatrace, 'index.html'), os.path.join(rel_boatrace, 'data'), os.path.join(rel_boatrace, 'assets'),
             os.path.join(rel_boatrace, 'scripts', 'auto', 'assets', 'racer_cache.json.gz')]
    for fp in sorted(glob.glob(os.path.join(HUB, '2*.html'))):
        paths.append(os.path.relpath(fp, REPO_ROOT))
    try:
        subprocess.run(['git', 'add', '-A'] + paths, cwd=REPO_ROOT, check=False)
        log('git add done:', paths)
    except Exception as e:
        log('git add failed', repr(e))


def run(mode='auto', date=None, force=False, hook=False):
    now = datetime.datetime.now(JST)
    if mode == 'auto':
        mode = 'refresh' if 7 <= now.hour < 20 else 'build'
    if date:
        target = date
    elif mode == 'refresh':
        target = now.date().isoformat()
    else:
        target = (now.date() + datetime.timedelta(days=1)).isoformat() if now.hour >= 20 else now.date().isoformat()
    hd = target.replace('-', '')
    log(f'start mode={mode} target={target} (now {now:%Y-%m-%d %H:%M} JST) hook={hook}')

    os.makedirs(WORK, exist_ok=True)
    official = probe_official_jcds(hd)
    if not official:
        if mode == 'build':
            log('公式 index にまだ対象日の開催場がありません（未公開）→ 何もせず終了（後のリトライで再実行）')
            return 0
        log('ERROR: 公式 index から開催場を取得できません', target)
        return 2

    if mode == 'build' and not force and already_built(target, official):
        log(f'already built for {target} ({len(official)} venues) → skip')
        return 0

    pages = os.path.join(WORK, 'pages')
    env = os.environ.copy()
    env.update({
        'PEGASUS_HUB': HUB,
        'PEGASUS_WORK': WORK,
        'PEGASUS_PAGES': pages,
        'PEGASUS_HD': hd,
        'PEGASUS_DATE': target,
        'PEGASUS_MASTER': os.path.join(A, 'assets'),
        'PEGASUS_TPL_TAB': os.path.join(A, 'assets', 'template_tab.html'),
        'PEGASUS_JS_SRC': os.path.join(A, 'assets', 'all_script.js'),
        'PEGASUS_TPL_ALL': os.path.join(WORK, 'template_all.html'),
        'PEGASUS_JCDS': ','.join(official),
    })
    if mode == 'refresh':
        env['PEGASUS_FORCE'] = '1'
    shutil.copyfile(os.path.join(A, 'assets', 'water_base.json'), os.path.join(WORK, 'water_base.json'))

    rc = run_step('fetch_pages', os.path.join(A, 'fetch_pages.py'), env, allow_codes=(0, 2))
    if rc == 2:
        if mode == 'build':
            log('fetch_pages: 対象日ページ未公開 → 何もせず終了（後のリトライで再実行）')
            return 0
        log('ERROR: fetch_pages failed in refresh mode')
        return 2

    run_step('build_featured (data.json)', os.path.join(A, 'build_featured.py'), env)
    run_step('build_data_plus', os.path.join(A, 'build_data_plus.py'), env)
    run_step('build_venue_data', os.path.join(A, 'build_venue_data.py'), env)
    # 2026-12-27 夜: アーカイブ退避（build_venue_data）で前日 results.json が archive/{前日}/ に移った直後に
    # history.json を再集計する。build_site_all の後に回すと、ビルドした index.html に前日分が載らない（1日遅れ）。
    update_history()
    run_step('make_template_all', os.path.join(A, 'make_template_all.py'), env)
    run_step('build_site_all', os.path.join(A, 'build_site_all.py'), env)
    update_history()

    if mode == 'refresh' and not hook:
        # 朝07:30: 中止・順延/開催状況を results.json に反映（fetch_results.py は repo 既定パスで動く）
        fr = os.path.join(HUB, 'scripts', 'fetch_results.py')
        log('step: fetch_results (--no-odds) for cancellations')
        r = subprocess.run([sys.executable, fr, '--no-odds', '--max-backfill', '0', '--skip-daily-hook'], cwd=REPO_ROOT)
        if r.returncode != 0:
            log('WARN: fetch_results exited', r.returncode)
        update_history()

    if hook:
        git_stage_outputs()
    log('done mode', mode, 'target', target)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--mode', default='auto', choices=['auto', 'build', 'refresh'])
    ap.add_argument('--date', default=None, help='対象日 YYYY-MM-DD（省略時は時刻から自動判定）')
    ap.add_argument('--force', action='store_true', help='build でも生成済みチェックを無視して作り直す')
    args = ap.parse_args()
    return run(args.mode, args.date, args.force)


if __name__ == '__main__':
    sys.exit(main() or 0)
