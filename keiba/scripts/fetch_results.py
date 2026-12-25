#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
競馬ペガサス 結果・払戻 取得スクリプト（15分おき自動更新 / Cloudflare Workers 移植用）
- netkeiba の公開結果ページ（JRA=race.netkeiba.com / NAR=nar.netkeiba.com）から
  確定済みレースの着順（上位5頭）と払戻金（単勝・複勝・馬連・3連複・3連単）を取得
- 出力: ../data/results.json （index.html が起動時に fetch して自動マージ→PGcoin自動精算）

使い方:
  python3 scripts/fetch_results.py                    # 既定の3日分（12/25〜12/27）
  python3 scripts/fetch_results.py --dates 20261225   # 日付を指定（カンマ区切り）
  python3 scripts/fetch_results.py --out ../data/results.json
  python3 scripts/fetch_results.py --no-cache         # キャッシュ無視で再取得

依存: Python3 標準ライブラリ + lxml のみ
"""
import os, re, sys, json, time, gzip, argparse, urllib.request
import lxml.html

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, '.cache')
DEFAULT_OUT = os.path.normpath(os.path.join(HERE, '..', 'data', 'results.json'))

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/124.0 Safari/537.36')
JRA_GROUP = '1020261226'
DATES = ['20261225', '20261226', '20261227']


def fetch(url, cache_path, refresh=False, min_interval=0.35, state=None):
    if state is None:
        state = {'t': 0.0}
    if cache_path and os.path.exists(cache_path) and os.path.getsize(cache_path) > 500 and not refresh:
        with open(cache_path, 'rb') as f:
            return f.read().decode('utf-8', 'ignore')
    last = None
    for attempt in range(3):
        dt = time.time() - state['t']
        if dt < min_interval:
            time.sleep(min_interval - dt)
        try:
            req = urllib.request.Request(url, headers={
                'User-Agent': UA, 'Accept-Language': 'ja,en;q=0.8',
                'Referer': 'https://race.netkeiba.com/top/race_list.html',
                'Accept-Encoding': 'gzip',
            })
            with urllib.request.urlopen(req, timeout=25) as r:
                data = r.read()
                if r.headers.get('Content-Encoding') == 'gzip':
                    data = gzip.decompress(data)
            state['t'] = time.time()
            if cache_path:
                os.makedirs(os.path.dirname(cache_path), exist_ok=True)
                with open(cache_path, 'wb') as f:
                    f.write(data)
            return data.decode('utf-8', 'ignore')
        except Exception as e:  # noqa
            last = e
            time.sleep(1.0 * (attempt + 1))
    print('[warn] fetch fail', url, last, file=sys.stderr)
    return ''


def clean(s):
    return re.sub(r'\s+', ' ', s or '').strip()


def txt(el):
    return clean(el.text_content()) if el is not None else ''


def parse_result(html):
    """netkeiba 結果ページ → {'finish': [...], 'payouts': {...}} / 未確定は None"""
    if 'All_Result_Table' not in html:
        return None
    doc = lxml.html.fromstring(html)
    finish = []
    for tr in doc.xpath('//table[@id="All_Result_Table"]//tr[td]'):
        tds = tr.xpath('./td')
        if len(tds) < 12:
            continue
        rk = txt(tds[0])
        if not rk:
            continue
        waku = txt(tds[1]); no = txt(tds[2])
        finish.append({
            'rank': int(rk) if rk.isdigit() else rk,
            'w': int(waku) if waku.isdigit() else 0,
            'no': int(no) if no.isdigit() else 0,
            'name': txt(tds[3]), 'barei': txt(tds[4]), 'wt': txt(tds[5]),
            'jockey': txt(tds[6]), 'time': txt(tds[7]), 'diff': txt(tds[8]),
            'pop': int(txt(tds[9])) if txt(tds[9]).isdigit() else txt(tds[9]),
            'odds': txt(tds[10]), 'f3': txt(tds[11]),
        })
    if not any(isinstance(f.get('rank'), int) for f in finish):
        return None
    payouts = {}
    keys = {'Tansho': 'tan', 'Fukusho': 'fuku', 'Wakuren': 'wakuren', 'Umaren': 'umaren',
            'Wide': 'wide', 'Umatan': 'umatan', 'Fuku3': 'fuku3', 'Tan3': 'tan3'}
    for tr in doc.xpath('//table[contains(@class,"Payout_Detail_Table")]//tr'):
        cls = tr.get('class') or ''
        k = None
        for c, kk in keys.items():
            if c in cls.split():
                k = kk
        if not k:
            continue
        tds = tr.xpath('./td')
        if len(tds) < 2:
            continue
        res_td, pay_td = tds[0], tds[1]
        if k == 'tan':
            sels = [txt(x) for x in res_td.xpath('.//div/span') if txt(x)]
            combos = [[int(s) for s in sels[:1] if s.isdigit()]]
        elif k == 'fuku':
            combos = []
            for g in res_td.xpath('.//div'):
                s = txt(g)
                if s.isdigit():
                    combos.append([int(s)])
        else:
            uls = res_td.xpath('.//ul')
            combos = []
            if uls:
                for ul in uls:
                    nums = [int(txt(li)) for li in ul.xpath('./li') if txt(li).isdigit()]
                    if nums:
                        combos.append(nums)
            else:
                nums = [int(x) for x in re.findall(r'\d+', txt(res_td))]
                if nums:
                    combos.append(nums)
        amounts = [int(x.replace(',', '')) for x in re.findall(r'([\d,]+)\s*円', txt(pay_td))]
        payouts[k] = [{'sel': combos[i], 'amt': amounts[i] if i < len(amounts) else 0}
                      for i in range(min(len(combos), len(amounts)))]
    fin = [f for f in finish if isinstance(f.get('rank'), int)]
    fin.sort(key=lambda f: f['rank'])
    return {'finish': fin[:5], 'payouts': payouts}


def race_ids_for_date(date, state, no_cache=False):
    """その日のJRA・地方の race_id 一覧を取得"""
    ids = []
    # NAR（地方）
    url = f'https://nar.netkeiba.com/top/race_list_sub.html?kaisai_date={date}'
    html = fetch(url, os.path.join(CACHE, f'list_nar_{date}.html'), refresh=no_cache, state=state)
    ids += sorted(set(re.findall(r'race_id=(\d{12})', html)))
    # JRA（中央）: 開催がある日だけ（12/26・27）
    url = f'https://race.netkeiba.com/top/race_list_sub.html?kaisai_date={date}&current_group={JRA_GROUP}'
    html = fetch(url, os.path.join(CACHE, f'list_jra_{date}.html'), refresh=no_cache, state=state)
    ids += sorted(set(re.findall(r'race_id=(\d{12})', html)))
    return sorted(set(ids))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dates', default=','.join(DATES))
    ap.add_argument('--out', default=DEFAULT_OUT)
    ap.add_argument('--no-cache', action='store_true')
    args = ap.parse_args()
    dates = [d.strip() for d in args.dates.split(',') if d.strip()]

    state = {'t': 0.0}
    races = {}
    total = 0
    for date in dates:
        for rid in race_ids_for_date(date, state, args.no_cache):
            total += 1
            origin = 'https://race.netkeiba.com' if rid[4:6] in ('01', '02', '03', '04', '05', '06', '07', '08', '09', '10') else 'https://nar.netkeiba.com'
            html = fetch(f'{origin}/race/result.html?race_id={rid}',
                         os.path.join(CACHE, f'result_{rid}.html'), refresh=True, state=state)
            res = parse_result(html) if html else None
            if res:
                races[rid] = res

    out = {'date': dates[0] if len(dates) == 1 else f'{dates[0]}~{dates[-1]}',
           'updated': time.strftime('%Y-%m-%d %H:%M:%S'), 'races': races}
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    tmp = args.out + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, args.out)
    print(f'results saved: {args.out}  races={len(races)}/{total}  updated={out["updated"]}')


if __name__ == '__main__':
    main()
