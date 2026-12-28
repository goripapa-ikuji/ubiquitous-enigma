#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🟢 緊急・チルトR 検知: BOAT RACE公式「直前情報（beforeinfo）」のチルト欄から、
チルトを +1.5 以上（+1.5 / +2.0 / +2.5 / +3.0 等）へ跳ね上げている艇があるレースを自動検知して
data/tilt_races.json へ書き出す。

GitHub Actions (.github/workflows/update_boatrace_results.yml) の15分おき実行で
fetch_results.py → fetch_odds.py → fetch_value.py → fetch_maezuke.py の続きで呼ばれる（単独実行も可）。

仕組み:
  - boatrace/data/{jcd}.json（当日の出走表・12R分の締切時刻）から、
    「締切まで window 分（既定45分）以内・まだ締切前・未確定（results.json に無い）」のレースを対象にする。
  - 各レースの BOAT RACE公式「直前情報」ページ
      https://www.boatrace.jp/owpc/pc/race/beforeinfo?rno={rno}&jcd={jcd}&hd={YYYYMMDD}
    の「展示タイム・チルト」表（<thead> に「展示タイム」「チルト」列）を読む。
    艇ごとの <tbody class="is-fs12"> の1行目（4行束の先頭）の td は
      0: 枠番 / 1: 写真 / 2: ボートレーサー / 3: 体重 / 4: 展示タイム / 5: チルト / 6: プロペラ …
    の順。チルトは "-0.5" "0.0" "0.5" "1.0" "1.5" "2.0" …（符号付き小数）で入る。
  - チルト値が無い（展示前・表が無い）レースは判定できないので記録しない（捏造しない）。
  - チルト >= threshold（既定 1.5）の艇が1艇でもあれば「チルトR」として記録する。
      ・maxTilt = そのレースの最大チルト（+2.0以上は hot=true … 画面で「激アツ大跳ね🔥」強調）
      ・boats = 該当艇（チルト降順）。枠番・選手名・級別（出走表データから補完）・チルト値・展示タイム。
  - いったん記録したレースは、以降のチェックで全艇が閾値未満に戻ったら外す。締切後は最後の検知結果を
    closed=true で残す（結果はフロントが results.json と照合して表示する）。

出力形式（軽量）:
  {
    "date": "2026-12-29",
    "updated": "2026-12-29 14:20:05",
    "window": 45, "checked": 14, "threshold": 1.5, "hot": 2.0,
    "races": [
      {"jcd": "22", "name": "福岡", "rno": 5, "time": "14:38",
       "maxTilt": 2.0, "tiltText": "+2.0", "hot": true,
       "boats": [{"no": 6, "name": "小川竜太朗", "gr": "A2", "tilt": 2.0, "tiltText": "+2.0", "ex": "6.59"}],
       "at": "2026-12-29 14:20:05"}
    ]
  }

使い方:
  python3 boatrace/scripts/fetch_tilt.py                 # 本番
  python3 boatrace/scripts/fetch_tilt.py --date 2026-12-29 --now 2026-12-29T14:00:00+09:00 \
      --data-dir /path/to/data --out /path/to/tilt_races.json   # テスト用
"""
import argparse
import concurrent.futures
import html as html_lib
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
DEFAULT_OUT = os.path.join(DEFAULT_DATA_DIR, 'tilt_races.json')
REPO_ROOT = os.path.dirname(REPO_BOATRACE)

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
THRESHOLD = 1.5      # 検知ライン（+1.5以上）
HOT = 2.0            # 激アツ大跳ねライン（+2.0以上）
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


def _clean(s):
    s = re.sub(r'<[^>]+>', '', s or '')
    s = html_lib.unescape(s)
    return re.sub(r'\s+', ' ', s).strip()


def _num(v):
    """チルト・展示タイムの文字列を float に（'1.5' / '+2.0' / '-0.5' / '0.0'）。それ以外は None。"""
    s = str(v or '').strip().replace('＋', '+').replace('－', '-').replace('−', '-')
    if not re.match(r'^[+-]?\d+(\.\d+)?$', s):
        return None
    try:
        return float(s)
    except Exception:  # noqa: BLE001
        return None


_TBODY_RE = re.compile(r'<tbody class="is-fs12\s*">(.*?)</tbody>', re.S)
_TR_RE = re.compile(r'<tr[^>]*>(.*?)</tr>', re.S)
_TD_RE = re.compile(r'<td[^>]*>(.*?)</td>', re.S)
_COLOR_RE = re.compile(r'class="is-boatColor(\d)[^"]*"[^>]*>\s*(\d+)\s*</td>')


def parse_tilt(page):
    """直前情報ページ → 艇ごとの {'no','name','tilt','ex'} のリスト（1〜6号艇）。判定できなければ None。

    「展示タイム」「チルト」列を持つ表（直前情報の展示タイム・チルト表）だけを読む。
    チルトが数値で読めない艇（展示前など）があればその艇は tilt=None（レース判定は tilt のある艇だけで行う）。
    6艇すべてのチルトが読めない場合は None（未展示）。
    """
    if not page:
        return None
    # 「チルト」ヘッダーを含む表があるか（別ページ・中止ページを弾く）
    if '展示' not in page or 'チルト' not in page:
        return None
    if not re.search(r'<th[^>]*>\s*チルト\s*</th>', page) and 'チルト' not in page:
        return None
    boats = []
    seen = set()
    for tb in _TBODY_RE.finditer(page):
        body = tb.group(1)
        m0 = _TR_RE.search(body)
        first_tr = m0.group(1) if m0 else body
        tds = _TD_RE.findall(first_tr)
        if len(tds) < 6:
            continue
        cm = _COLOR_RE.search(first_tr)
        no = None
        if cm:
            no = int(cm.group(2))
        if not no:
            no = _num(_clean(tds[0]))
            no = int(no) if no is not None else None
        if not no or no < 1 or no > 6 or no in seen:
            continue
        name = ''
        nm = re.search(r'is-fs18[^>]*>\s*(?:<a[^>]*>)?(.*?)(?:</a>)?\s*</td>', first_tr, re.S)
        if nm:
            name = _clean(nm.group(1))
        if not name:
            name = _clean(tds[2])
        ex_raw = _clean(tds[4]) if len(tds) > 4 else ''
        tilt_raw = _clean(tds[5]) if len(tds) > 5 else ''
        tilt = _num(tilt_raw)
        ex = _num(ex_raw)
        seen.add(no)
        boats.append({
            'no': no, 'name': name,
            'tilt': tilt,
            'ex': str(ex_raw) if ex is not None else '',
        })
    boats.sort(key=lambda b: b['no'])
    if len(boats) != 6 or sorted(b['no'] for b in boats) != FRAME_ORDER:
        return None
    if not any(b['tilt'] is not None for b in boats):
        return None
    return boats


def tilt_text(v):
    if v is None:
        return ''
    s = f'{v:.1f}'
    if v > 0:
        return '+' + s
    return s


def detect_boats(boats, threshold=THRESHOLD):
    """チルト >= threshold の艇をチルト降順で返す。"""
    hit = [b for b in boats if b.get('tilt') is not None and b['tilt'] >= float(threshold)]
    hit.sort(key=lambda b: (-b['tilt'], b['no']))
    return hit


def _aside_int(v):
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


def venue_class_map(d):
    """{rno: {no: 級別}} （出走表データの e[].gr から補完）"""
    out = {}
    for race in d.get('races') or []:
        rno = _aside_int(race.get('r'))
        if not rno:
            continue
        m = {}
        for e in race.get('e') or []:
            no = _aside_int(e.get('no'))
            if no and e.get('gr'):
                m[no] = str(e.get('gr'))
        out[rno] = m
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
    """GitHub Actions 上でだけ tilt_races.json を git add（ワークフロー未変更でもコミット対象へ）。"""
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
        workers=WORKERS, fetch_func=None, threshold=THRESHOLD, hot=HOT):
    """チルト +1.5以上のレースを検知して tilt_races.json を更新する。失敗しても例外を外へ出さない。"""
    data_dir = data_dir or DEFAULT_DATA_DIR
    out = out or os.path.join(data_dir, 'tilt_races.json')
    fetch_func = fetch_func or fetch_page
    try:
        now_dt = safe_now(now)
        today = now_dt.strftime('%Y-%m-%d')
        now_mins = now_dt.hour * 60 + now_dt.minute
        venues = load_venues(data_dir)
        if not venues:
            log('tilt: no venue data in', data_dir)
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
        cls_map = {}
        if date == today:
            for d in venues:
                jcd = d['_jcd']
                if str(d.get('date') or date) != today:
                    continue
                cls_map[jcd] = venue_class_map(d)
                for race in d.get('races') or []:
                    rno = _aside_int(race.get('r'))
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

        parsed = {}
        if cands:
            with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(workers, len(cands)))) as ex:
                for c, page in ex.map(_probe, cands):
                    close, jcd, rno, tm, name = c
                    parsed[(jcd, str(rno))] = parse_tilt(page)

        for c in cands:
            close, jcd, rno, tm, name = c
            key = (jcd, str(rno))
            boats = parsed.get(key)
            old = entries.get(key)
            if boats is None:
                continue
            hit = detect_boats(boats, threshold)
            if hit:
                gmap = (cls_map.get(jcd) or {}).get(rno) or {}
                out_boats = []
                for b in hit:
                    out_boats.append({
                        'no': b['no'],
                        'name': b.get('name') or '',
                        'gr': gmap.get(b['no'], ''),
                        'tilt': round(float(b['tilt']), 3),
                        'tiltText': tilt_text(b['tilt']),
                        'ex': b.get('ex') or '',
                    })
                max_tilt = max(b['tilt'] for b in hit)
                ent = {
                    'jcd': jcd, 'name': name, 'rno': rno, 'time': tm,
                    'maxTilt': round(float(max_tilt), 3),
                    'tiltText': tilt_text(max_tilt),
                    'hot': bool(max_tilt >= float(hot)),
                    'boats': out_boats,
                    'at': stamp,
                }
                if (old and old.get('maxTilt') == ent['maxTilt'] and old.get('time') == tm
                        and old.get('boats') == out_boats):
                    ent['at'] = old.get('at') or stamp
                entries[key] = ent
                log(f"  tilt {jcd} {rno}R -> {ent['tiltText']} ({len(out_boats)}艇)")
            elif old is not None and not old.get('closed'):
                del entries[key]
                log(f"  tilt {jcd} {rno}R -> dropped (チルト跳ね上げなし)")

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
        payload = {
            'date': date, 'updated': stamp,
            'window': int(window), 'checked': checked,
            'threshold': float(threshold), 'hot': float(hot),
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
        log('tilt: skipped due to error:', e)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description='Detect tilt >= +1.5 races into tilt_races.json')
    ap.add_argument('--data-dir', default=DEFAULT_DATA_DIR)
    ap.add_argument('--out', default=DEFAULT_OUT)
    ap.add_argument('--date', default=None, help='対象日 YYYY-MM-DD（テスト用・省略時は data の date）')
    ap.add_argument('--now', default=None, help='現在JST時刻の上書き（テスト用 ISO8601）')
    ap.add_argument('--window', type=int, default=WINDOW_MIN, help='締切の何分前からチェックするか')
    ap.add_argument('--max-fetch', type=int, default=MAX_FETCH, help='1回の最大取得件数')
    ap.add_argument('--workers', type=int, default=WORKERS)
    ap.add_argument('--threshold', type=float, default=THRESHOLD, help='検知ライン（既定 1.5）')
    ap.add_argument('--hot', type=float, default=HOT, help='激アツ強調ライン（既定 2.0）')
    args = ap.parse_args(argv)
    return run(data_dir=args.data_dir, out=args.out, date=args.date, now=args.now,
               window=args.window, max_fetch=args.max_fetch, workers=args.workers,
               threshold=args.threshold, hot=args.hot)


if __name__ == '__main__':
    sys.exit(main())
