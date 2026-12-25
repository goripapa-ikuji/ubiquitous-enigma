#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""BOATRACE 公式 odds3t（3連単オッズ）から厳選10Rの5点買い目のオッズを取得し odds.json を更新する。

GitHub Actions (.github/workflows/update_boatrace_results.yml) の15分実行から
fetch_results.py 経由で呼ばれる（単独実行も可）。

- boatrace/data/{jcd}.json に feat（厳選10R）があるレースだけを対象にする。
- 当日開催（data.date == JST今日）かつ まだ締切前（発売中）のレースのみ取得する。
  未発売（ページにオッズが無い）／締切済み・確定済み（時刻経過 or 「オッズ更新時間」なし）はスキップ。
- 1レースごとに 1 秒以上（既定 1.1 秒）間隔を空けて静かに取得する。
- 失敗しても例外を外へ出さず、results.json の更新を壊さない。取れたレースだけ残す。
- 出力形式（超軽量・厳選10R×5点のみ）:
    {
      "date": "2026-12-25",
      "updated": "2026-12-25 13:45:10",
      "races": {
        "23-12": {"5-1-4": 146.1, "1-5-4": 35.2, "5-1-3": 121.7, "1-5-3": 27.8, "5-1-6": 185.3}
      }
    }
  ※ 一度取得したレースは、締切後もその日の間は最後の取得値を保持する（次の取得がないだけ）。
- GitHub Actions 上（GITHUB_ACTIONS=true）では書き出した odds.json を `git add` しておく。
  ワークフロー側の `git add boatrace/data/results.json` の後にそのままコミット対象へ入る
  （ワークフローのファイルは変更しない）。

使い方:
  python3 boatrace/scripts/fetch_odds.py                 # 本番（リポジトリ内のデータを使用）
  python3 boatrace/scripts/fetch_odds.py --date 2026-12-25 --now 2026-12-25T13:30:00+09:00 \
      --data-dir /path/to/data --out /path/to/odds.json  # テスト用
"""
import argparse
import html as html_lib
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

JST = timezone(timedelta(hours=9))
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_BOATRACE = os.path.dirname(SCRIPT_DIR)          # .../boatrace
REPO_ROOT = os.path.dirname(REPO_BOATRACE)           # repo root
DEFAULT_DATA_DIR = os.path.join(REPO_BOATRACE, 'data')
DEFAULT_OUT = os.path.join(DEFAULT_DATA_DIR, 'odds.json')

ODDS_URL = 'https://www.boatrace.jp/owpc/pc/race/odds3t?rno={rno}&jcd={jcd}&hd={hd}'

HDR = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/125.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'ja,en-US;q=0.9,en;q=0.8',
}


def log(*args):
    print(*args, flush=True)


def now_jst():
    return datetime.now(JST)


def safe_now(override):
    if not override:
        return now_jst()
    dt = datetime.fromisoformat(override)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=JST)
    return dt.astimezone(JST)


def hhmm_to_min(t):
    m = re.match(r'^\s*(\d{1,2})[:：](\d{2})', str(t or ''))
    if not m:
        return None
    return int(m.group(1)) * 60 + int(m.group(2))


def fetch_page(url, retries=1, timeout=15):
    last = None
    for i in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=HDR)
            with urllib.request.urlopen(req, timeout=timeout) as res:
                return res.read().decode('utf-8', 'replace')
        except Exception as e:  # noqa: BLE001
            last = e
            if i < retries:
                time.sleep(1.5)
    log('  odds fetch failed:', url, last)
    return None


def _clean_num(s):
    s = html_lib.unescape(re.sub(r'<[^>]+>', '', s or '')).strip()
    s = s.replace(',', '').replace('¥', '').replace('￥', '')
    if not s or s in ('—', '-', '－', '****'):
        return None
    try:
        v = float(s)
    except Exception:  # noqa: BLE001
        return None
    if v <= 0:
        return None
    return v


def parse_odds(page):
    """3連単 odds3t ページから 120 通りのオッズ dict {'1-2-3': 12.4, ...} を返す。

    表の構造: 列グループ(6) = 1着艇、行ブロック(rowspan=4) = 2着艇、各行 = 3着艇、oddsPoint = オッズ。
    未発売・構造不一致・オッズ無しなら {}。発売中でない（「オッズ更新時間」なし＝締切時オッズ等）も {}。
    """
    if not page:
        return {}
    if 'オッズ更新時間' not in page:
        return {}  # 締切時オッズ / 発売前
    tables = re.findall(r'<table[^>]*>(.*?)</table>', page, re.S)
    tbl = None
    for t in tables:
        if 'oddsPoint' in t:
            tbl = t
            break
    if tbl is None:
        return {}
    body_m = re.search(r'<tbody[^>]*>(.*?)</tbody>', tbl, re.S)
    if not body_m:
        return {}
    rows = re.findall(r'<tr[^>]*>(.*?)</tr>', body_m.group(1), re.S)
    if not rows:
        return {}

    carry = {}   # col -> [text, remaining_rows]
    result = {}
    for r in rows:
        cells = []
        for attrs, c in re.findall(r'<td([^>]*)>(.*?)</td>', r, re.S):
            txt = html_lib.unescape(re.sub(r'<[^>]+>', '', c)).strip()
            rs = re.search(r'rowspan="(\d+)"', attrs)
            cells.append((txt, int(rs.group(1)) if rs else 1))
        col = 0
        idx = 0
        rowvals = {}
        while idx < len(cells):
            while col in carry:
                txt, rem = carry[col]
                rowvals[col] = txt
                carry[col][1] -= 1
                if carry[col][1] <= 0:
                    del carry[col]
                col += 1
            txt, rs = cells[idx]
            idx += 1
            rowvals[col] = txt
            if rs > 1:
                carry[col] = [txt, rs - 1]
            col += 1
        while col in carry:
            txt, rem = carry[col]
            rowvals[col] = txt
            carry[col][1] -= 1
            if carry[col][1] <= 0:
                del carry[col]
            col += 1
        for g in range(6):
            first = str(g + 1)
            second = rowvals.get(3 * g)
            third = rowvals.get(3 * g + 1)
            odd = _clean_num(rowvals.get(3 * g + 2))
            if not second or not third or odd is None:
                continue
            try:
                s2, s3 = int(second), int(third)
            except Exception:  # noqa: BLE001
                continue
            if not (1 <= s2 <= 6 and 1 <= s3 <= 6):
                continue
            if len({first, str(s2), str(s3)}) < 3:
                continue
            result[f'{first}-{s2}-{s3}'] = odd
    return result


def load_featured(data_dir):
    """feat がある venue データだけを返す（jcd 昇順）。"""
    venues = []
    try:
        names = sorted(os.listdir(data_dir))
    except Exception:  # noqa: BLE001
        return venues
    for fn in names:
        if not re.match(r'^\d{2}\.json$', fn):
            continue
        p = os.path.join(data_dir, fn)
        try:
            d = json.load(open(p, encoding='utf-8'))
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(d, dict) or not isinstance(d.get('feat'), dict):
            continue
        feat = d['feat']
        rno = feat.get('r')
        try:
            rno = int(rno)
        except Exception:  # noqa: BLE001
            continue
        tickets = [str(t) for t in (feat.get('tickets') or [])] + [str(t) for t in (feat.get('ana') or [])]
        if not (1 <= rno <= 12) or not tickets:
            continue
        d['_jcd'] = fn[:2]
        d['_rno'] = rno
        d['_tickets'] = tickets
        venues.append(d)
    venues.sort(key=lambda x: x['_jcd'])
    return venues


def load_odds(path, date):
    if not os.path.exists(path):
        return {'date': date, 'updated': '', 'races': {}}
    try:
        old = json.load(open(path, encoding='utf-8'))
    except Exception:  # noqa: BLE001
        return {'date': date, 'updated': '', 'races': {}}
    if not isinstance(old, dict) or old.get('date') != date or not isinstance(old.get('races'), dict):
        return {'date': date, 'updated': '', 'races': {}}
    return old


def git_stage_if_ci(path):
    """GitHub Actions 上でだけ odds.json を git add（ワークフロー無変更でコミット対象に入れるため）。"""
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        return
    if not os.path.exists(path):
        return
    try:
        rel = os.path.relpath(os.path.abspath(path), REPO_ROOT)
        cp = subprocess.run(['git', '-C', REPO_ROOT, 'add', '--', rel],
                            capture_output=True, text=True, timeout=30)
        if cp.returncode == 0:
            log('git add', rel)
        else:
            log('git add skipped:', (cp.stderr or '').strip()[:200])
    except Exception as e:  # noqa: BLE001
        log('git add skipped:', e)


def run(data_dir=None, out=None, date=None, now=None, sleep=1.1, max_fetch=0):
    """厳選10Rのオッズを取得して odds.json を更新する。失敗しても例外を出さない。"""
    data_dir = data_dir or DEFAULT_DATA_DIR
    out = out or os.path.join(data_dir, 'odds.json')
    try:
        now_dt = safe_now(now)
        today = now_dt.strftime('%Y-%m-%d')
        now_mins = now_dt.hour * 60 + now_dt.minute
        hd = today.replace('-', '')

        venues = load_featured(data_dir)
        if not venues:
            log('odds: no featured venue in', data_dir)
            return 0

        date = date or str(venues[0].get('date') or today)
        hd = date.replace('-', '')

        prev = load_odds(out, date)
        races = dict(prev.get('races') or {})
        changed = not os.path.exists(out) or prev.get('date') != date
        fetched = 0
        kept = 0

        # results.json に中止・不成立（返還）・確定が載っているレースはオッズを取りに行かない
        done_entries = {}
        try:
            res_path = os.path.join(data_dir, 'results.json')
            if os.path.exists(res_path):
                rj = json.load(open(res_path, encoding='utf-8'))
                if isinstance(rj, dict) and rj.get('date') == date and isinstance(rj.get('venues'), dict):
                    done_entries = rj['venues']
        except Exception:  # noqa: BLE001
            done_entries = {}

        feat_keys = set()
        for d in venues:
            jcd = d['_jcd']
            rno = d['_rno']
            key = f'{jcd}-{rno}'
            feat_keys.add(key)
            if str(d.get('date') or date) != today or date != today:
                continue  # 今日の開催データではない（未来日・過去日）→ 取得しない
            races_obj = d.get('races') or []
            close = hhmm_to_min(races_obj[rno - 1].get('t')) if len(races_obj) >= rno else None
            if close is not None and now_mins >= close:
                kept += 1
                continue  # 締切済み・確定済み → スキップ（前回の値を保持）
            rv = done_entries.get(jcd) if isinstance(done_entries, dict) else None
            re_ = rv.get(str(rno)) if isinstance(rv, dict) else None
            if isinstance(re_, dict) and (re_.get('status') in ('canceled', 'void') or len(re_.get('o') or []) >= 3):
                kept += 1
                continue  # 中止・不成立（返還）または確定済み → 取得しない
            if max_fetch and fetched >= max_fetch:
                break
            url = ODDS_URL.format(rno=rno, jcd=jcd, hd=hd)
            fetched += 1
            page = fetch_page(url)
            if sleep:
                time.sleep(sleep)
            if not page:
                continue
            allodds = parse_odds(page)
            if not allodds:
                continue  # 未発売・オッズなし
            entry = {}
            for tk in d['_tickets']:
                v = allodds.get(tk)
                if v is not None:
                    entry[tk] = v
            if not entry:
                continue
            if races.get(key) != entry:
                races[key] = entry
                changed = True
            log(f"  odds {jcd} {rno}R -> " + ', '.join(f'{k}:{v}' for k, v in entry.items()))

        # 厳選10R以外の場・レースの古いキーは消す
        for k in list(races.keys()):
            if k not in feat_keys:
                del races[k]
                changed = True

        if changed:
            payload = {
                'date': date,
                'updated': now_dt.strftime('%Y-%m-%d %H:%M:%S'),
                'races': races,
            }
            os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
            tmp = out + '.tmp'
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump(payload, f, ensure_ascii=False, separators=(',', ':'))
                f.write('\n')
            os.replace(tmp, out)
            log('wrote', out, 'races=', len(races), 'fetched=', fetched, 'kept=', kept)
        else:
            log('odds: no changes (fetched', fetched, 'kept', kept, ')')

        git_stage_if_ci(out)
    except Exception as e:  # noqa: BLE001
        log('odds: skipped due to error:', e)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description='Fetch BOATRACE 3連単 odds for featured races into odds.json')
    ap.add_argument('--data-dir', default=DEFAULT_DATA_DIR)
    ap.add_argument('--out', default=DEFAULT_OUT)
    ap.add_argument('--date', default=None, help='対象日 YYYY-MM-DD（テスト用・省略時は data の date）')
    ap.add_argument('--now', default=None, help='現在JST時刻の上書き（テスト用 ISO8601）')
    ap.add_argument('--sleep', type=float, default=1.1, help='取得間隔（秒・1以上推奨）')
    ap.add_argument('--max-fetch', type=int, default=0, help='1回の最大取得件数（0=無制限）')
    args = ap.parse_args(argv)
    return run(data_dir=args.data_dir, out=args.out, date=args.date, now=args.now,
               sleep=args.sleep, max_fetch=args.max_fetch)


if __name__ == '__main__':
    sys.exit(main())
