#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🔥 緊急・前付けR 検知: BOAT RACE公式「直前情報（beforeinfo）」のスタート展示の並びから、
展示進入が枠なり（1,2,3,4,5,6）から1艇でもズレているレース（前付け発生）を自動検知して
data/maezuke_races.json へ書き出す。

GitHub Actions (.github/workflows/update_boatrace_results.yml) の10分おき実行で
fetch_results.py → fetch_odds.py → fetch_value.py の続きで呼ばれる（単独実行も可）。

仕組み:
  - boatrace/data/{jcd}.json（当日の出走表・12R分の締切時刻）から、
    「締切まで window 分（既定45分）以内・まだ締切前・未確定（results.json に無い）」のレースを対象にする。
  - 各レースの BOAT RACE公式「直前情報」ページ
      https://www.boatrace.jp/owpc/pc/race/beforeinfo?rno={rno}&jcd={jcd}&hd={YYYYMMDD}
    を取得し、「スタート展示」表（コース｜並び｜ST）の艇番の並び（内側のコース順に並んだ艇番）を読む。
    表の行は 1コース→6コース の順で、各行の艇番（.table1_boatImage1Number の数字）がそのコースに入る艇。
      例: [1,2,3,4,6,5] → 1号艇1C・2号艇2C・3号艇3C・4号艇4C・6号艇5C・5号艇6C（前付け発生）
  - 並びが [1,2,3,4,5,6] 以外なら「前付けレース」として記録。スタート展示がまだ無い（表・6艇分が無い）レースは
    判定できないので記録しない（捏造しない）。
  - いったん記録したレースは、以降のチェックで枠なりに戻ったら外す。締切後は最後の検知結果を closed=true で残す
    （結果はフロントが results.json と照合して表示する）。

出力形式（軽量）:
  {
    "date": "2026-12-26",
    "updated": "2026-12-26 14:20:05",
    "window": 45, "checked": 14,
    "races": [
      {"jcd": "22", "name": "福岡", "rno": 5, "time": "14:38",
       "order": [1,2,3,4,6,5],          // 1C→6C の順の艇番
       "orderText": "1-2-3-4-6-5",
       "shifted": 2,                    // 枠なりからズレた艇の数
       "boats": [{"no": 6, "course": 5}, {"no": 5, "course": 6}],  // ズレた艇（艇番→進入コース）
       "at": "2026-12-26 14:20:05"}
    ]
  }
  boats は「6号艇→5C」のように前付けした艇（course < no）を先に並べる。

使い方:
  python3 boatrace/scripts/fetch_maezuke.py                 # 本番
  python3 boatrace/scripts/fetch_maezuke.py --date 2026-12-18 --now 2026-12-18T14:00:00+09:00 \
      --data-dir /path/to/data --out /path/to/maezuke_races.json   # テスト用
"""
import argparse
import concurrent.futures
import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

JST = timezone(timedelta(hours=9))
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_BOATRACE = os.path.dirname(SCRIPT_DIR)          # .../boatrace
DEFAULT_DATA_DIR = os.path.join(REPO_BOATRACE, 'data')
DEFAULT_OUT = os.path.join(DEFAULT_DATA_DIR, 'maezuke_races.json')
REPO_ROOT = os.path.dirname(os.path.dirname(REPO_BOATRACE))

BASE_URL = 'https://www.boatrace.jp/owpc/pc/race/beforeinfo?rno={rno}&jcd={jcd}&hd={hd}'
HDR = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/125.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'ja,en-US;q=0.9,en;q=0.8',
}
WINDOW_MIN = 45
MAX_FETCH = 36
WORKERS = 6
FRAME_ORDER = [1, 2, 3, 4, 5, 6]


def log(*args):
    print(*args, flush=True)


def safe_now(override):
    if override:
        try:
            s = str(override).replace('Z', '+00:00')
            dt = datetime.fromisoformat(s)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=JST)
            return dt.astimezone(JST)
        except Exception:  # noqa: BLE001
            pass
    return datetime.now(JST)


def hhmm_to_min(t):
    m = re.match(r'^\s*(\d{1,2}):(\d{2})\s*$', str(t or ''))
    if not m:
        return None
    return int(m.group(1)) * 60 + int(m.group(2))


def fetch_page(url, timeout=20):
    req = urllib.request.Request(url, headers=HDR)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            if getattr(res, 'status', 200) != 200:
                return ''
            return res.read().decode('utf-8', 'ignore')
    except Exception:  # noqa: BLE001
        return ''


# ------------------------------------------------------------ スタート展示の並びを読む
_ROW_RE = re.compile(r'table1_boatImage1Number\s+is-type(\d+)\s*"[^>]*>\s*(\d+)\s*</span>.*?img_boat2_(\d+)', re.S)


def parse_tenji_order(page):
    """直前情報ページ → スタート展示の並び（1C→6C の順の艇番リスト）。判定できなければ None。

    表の行は 1コース→6コースの順。各行に表示された艇番（is-typeN の数字）をそのコースの艇とする。
    表示艇番が1〜6の全6艇がちょうど一度ずつ出ていれば並びとして成立。
    """
    if not page:
        return None
    i = page.find('スタート展示')
    if i < 0:
        return None
    seg = page[i:i + 16000]
    end = seg.find('</table>')
    if end > 0:
        seg = seg[:end]
    order = []
    for m in _ROW_RE.finditer(seg):
        num = int(m.group(2))
        if 1 <= num <= 6:
            order.append(num)
    if len(order) != 6 or sorted(order) != FRAME_ORDER:
        # 表がまだ無い（スタート展示前）・欠損 → 判定しない
        return None
    return order


def shifted_from_order(order):
    """並び（1C→6C の艇番）→ ズレた艇のリスト。前付け（内側へ入った艇）を先に並べる。"""
    boats = []
    for ci, no in enumerate(order, start=1):
        if no != ci:
            boats.append({'no': no, 'course': ci})
    boats.sort(key=lambda b: (0 if b['course'] < b['no'] else 1, b['course'], b['no']))
    return boats


def _parse_int(v):
    try:
        return int(v)
    except Exception:  # noqa: BLE001
        return None


def load_venues(data_dir):
    out = []
    try:
        names = sorted(os.listdir(data_dir))
    except Exception:  # noqa: BLE001
        return out
    for fn in names:
        if not re.match(r'^\d{2}\.json$', fn):
            continue
        try:
            d = json.load(open(os.path.join(data_dir, fn), encoding='utf-8'))
        except Exception:  # noqa: BLE001
            continue
        if isinstance(d, dict) and isinstance(d.get('races'), list):
            d['_jcd'] = fn[:2]
            out.append(d)
    return out


def load_results(data_dir):
    p = os.path.join(data_dir, 'results.json')
    try:
        j = json.load(open(p, encoding='utf-8'))
        return j if isinstance(j, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def result_done(results, date, jcd, rno):
    """results.json で確定済み（着順 or 中止/不成立）か。"""
    if not results or str(results.get('date') or '') != str(date):
        return False
    v = (results.get('venues') or {}).get(str(jcd)) or {}
    e = v.get(str(rno))
    if not isinstance(e, dict):
        return False
    if e.get('status') in ('canceled', 'void'):
        return True
    return isinstance(e.get('o'), list) and len(e.get('o')) >= 3


def load_prev(out, date):
    try:
        j = json.load(open(out, encoding='utf-8'))
        if isinstance(j, dict) and str(j.get('date') or '') == str(date):
            return j
    except Exception:  # noqa: BLE001
        pass
    return {}


def git_stage_if_ci(path):
    """GitHub Actions 上でだけ maezuke_races.json を git add（ワークフロー未変更でもコミット対象へ）。"""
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


def run(data_dir=None, out=None, date=None, now=None, window=WINDOW_MIN, max_fetch=MAX_FETCH,
        workers=WORKERS, fetch_func=None):
    """前付けレースを検知して maezuke_races.json を更新する。失敗しても例外を外へ出さない。"""
    data_dir = data_dir or DEFAULT_DATA_DIR
    out = out or os.path.join(data_dir, 'maezuke_races.json')
    fetch_func = fetch_func or fetch_page
    try:
        now_dt = safe_now(now)
        today = now_dt.strftime('%Y-%m-%d')
        now_mins = now_dt.hour * 60 + now_dt.minute
        venues = load_venues(data_dir)
        if not venues:
            log('maezuke: no venue data in', data_dir)
            return 0
        date = date or str(venues[0].get('date') or today)
        hd = date.replace('-', '')
        stamp = now_dt.strftime('%Y-%m-%d %H:%M:%S')
        results = load_results(data_dir)

        prev = load_prev(out, date)
        entries = {}
        for r in (prev.get('races') or []):
            if isinstance(r, dict) and r.get('jcd') and r.get('rno'):
                entries[(str(r['jcd']), str(r['rno']))] = dict(r)

        # 対象: 当日・締切まで window 分以内・締切前・未確定
        cands = []
        if date == today:
            for d in venues:
                jcd = d['_jcd']
                if str(d.get('date') or date) != today:
                    continue
                for race in d.get('races') or []:
                    rno = _parse_int(race.get('r'))
                    if not rno:
                        continue
                    close = hhmm_to_min(race.get('t'))
                    if close is None or now_mins >= close:
                        continue
                    if close - now_mins > window:
                        continue
                    if result_done(results, date, jcd, rno):
                        continue
                    if (jcd, str(rno)) in entries and entries[(jcd, str(rno))].get('closed'):
                        continue
                    cands.append((close, jcd, rno, str(race.get('t') or ''), d.get('name') or ''))
        cands.sort(key=lambda x: (x[0], x[1], x[2]))
        cands = cands[:max_fetch]
        checked = len(cands)

        def _probe(c):
            close, jcd, rno, tm, name = c
            url = BASE_URL.format(rno=rno, jcd=jcd, hd=hd)
            return c, fetch_func(url)

        orders = {}
        if cands:
            with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(workers, len(cands)))) as ex:
                for c, page in ex.map(_probe, cands):
                    close, jcd, rno, tm, name = c
                    orders[(jcd, str(rno))] = parse_tenji_order(page)

        for c in cands:
            close, jcd, rno, tm, name = c
            key = (jcd, str(rno))
            order = orders.get(key)
            old = entries.get(key)
            if order is None:
                continue
            boats = shifted_from_order(order)
            if boats:
                ent = {
                    'jcd': jcd, 'name': name, 'rno': rno, 'time': tm,
                    'order': order, 'orderText': '-'.join(str(x) for x in order),
                    'shifted': len(boats), 'boats': boats, 'at': stamp,
                }
                if old and old.get('order') == order and old.get('time') == tm:
                    ent['at'] = old.get('at') or stamp
                entries[key] = ent
                log(f"  maezuke {jcd} {rno}R -> {ent['orderText']} ({len(boats)}艇ズレ)")
            elif old is not None and not old.get('closed'):
                del entries[key]
                log(f"  maezuke {jcd} {rno}R -> dropped (枠なりに戻った)")

        # 締切済み・確定済みのエントリは closed=true で凍結（翌日まで残す）
        for key, ent in entries.items():
            close = hhmm_to_min(ent.get('time'))
            is_closed = (close is not None and now_mins >= close) or result_done(results, date, key[0], key[1])
            if is_closed:
                ent['closed'] = True
            elif ent.get('closed'):
                ent.pop('closed', None)

        def sort_key(ent):
            close = hhmm_to_min(ent.get('time'))
            open_ = not ent.get('closed') and close is not None and now_mins < close
            return (0 if open_ else 1, close if close is not None else 9999, ent.get('jcd', ''), ent.get('rno', 0))
        races = sorted(entries.values(), key=sort_key)
        # 開催日が変わったら当日分だけ（前日以前の closed は持ち越さない）
        payload = {
            'date': date, 'updated': stamp,
            'window': int(window), 'checked': checked,
            'races': races,
        }
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        tmp = out + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(payload, f, ensure_ascii=False, separators=(',', ':'))
            f.write('\n')
        os.replace(tmp, out)
        log('wrote', out, 'checked=', checked, 'races=', len(races))
        git_stage_if_ci(out)
    except Exception as e:  # noqa: BLE001
        log('maezuke: skipped due to error:', e)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description='Detect 前付け (exhibition entering shifted from frame order) races into maezuke_races.json')
    ap.add_argument('--data-dir', default=DEFAULT_DATA_DIR)
    ap.add_argument('--out', default=DEFAULT_OUT)
    ap.add_argument('--date', default=None, help='対象日 YYYY-MM-DD（テスト用・省略時は data の date）')
    ap.add_argument('--now', default=None, help='現在JST時刻の上書き（テスト用 ISO8601）')
    ap.add_argument('--window', type=int, default=WINDOW_MIN, help='締切の何分前からチェックするか')
    ap.add_argument('--max-fetch', type=int, default=MAX_FETCH, help='1回の最大取得件数')
    ap.add_argument('--workers', type=int, default=WORKERS)
    args = ap.parse_args(argv)
    return run(data_dir=args.data_dir, out=args.out, date=args.date, now=args.now,
               window=args.window, max_fetch=args.max_fetch, workers=args.workers)


if __name__ == '__main__':
    sys.exit(main())
