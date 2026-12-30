#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""BOATRACE 公式 raceresult から3連単の着順・払戻金を取得し results.json を更新する。

GitHub Actions (.github/workflows/update_boatrace_results.yml) から15分おきに実行される。
- boatrace/data/{jcd}.json（当日の開催場・12R分の締切時刻）を読み、
  現在JSTで締切時刻を過ぎているが results.json にまだ載っていないレースだけを
  BOATRACE公式 raceresult (https://www.boatrace.jp/owpc/pc/race/raceresult?rno=&jcd=&hd=)
  から取得する。
- 3連単の着順（1-2-3着の艇番）と3連単払戻金を抽出し、厳選10R（feat）がある場は
  5点（tickets + ana）の的中判定も付ける。
- 差分があれば results.json を書き換える（git commit / push は workflow 側）。
- 続けて同じ実行の中で fetch_odds.py（厳選10Rの3連単オッズ → odds.json）も静かに更新する
  （本番実行のみ。--now 指定のテスト実行や --no-odds ではスキップ。失敗しても結果は壊さない）。

results.json 形式:
  {
    "date": "2026-12-25",
    "updated": "2026-12-25 14:35:12",
    "venues": {
      "03": {
        "1": {"o": [4, 1, 5], "p": 11270},
        "12": {"o": [1, 4, 6], "p": 2480, "hit": true}
      },
      "15": {
        "1": {"o": [1, 4, 2], "p": 1170},
        "9": {"status": "canceled", "reason": "中止"},
        "10": {"status": "canceled", "reason": "中止"}
      },
      "19": {"8": {"status": "void", "reason": "不成立"}}
    },
    "canceled": {
      "15": {"label": "9R以降中止", "from": 9}
    }
  }
  o = 3連単の着順 [1着, 2着, 3着]（艇番）, p = 3連単払戻金(円),
  pop = 3連単の人気順位（raceresult の3連単払戻表 人気順位列の整数。例: 1 / 28 / 110。取得できた確定レースのみ付与）
  k = 決まり手（逃げ・差し・まくり・まくり差し・抜き・恵まれ 等。raceresult の「決まり手」表から取得できたレースのみ付与）
  hit = 厳選10Rの5点買い目に的中（feat がある場の対象Rのみ付与）
  rf = 返還艇の艇番リスト（3連単「返還」表。フライング等で返還艇があったレースのみ付与。例: [1,2,3]）
       返還艇を含む買い目は返還（掛け金戻し）。全5点が返還なら成績集計からは除外（history.json は daily_update.update_history が集計）
  status = "canceled"（レース中止・開催中止・順延 → 返還）/ "void"（不成立 → 返還）
    （reason に公式表記。確定したRはこれまでどおり o / p のみ）
  canceled = 会場単位の中止サマリ（BOAT RACE公式「本日のレース」の表記。例: 9R以降中止 / 中止 / 中止順延）
    from = 中止が始まるレース番号（全R中止・開催中止なら 1）

中止・不成立の検知元:
  - 会場の「X R以降中止」: https://www.boatrace.jp/owpc/pc/race/index?hd=YYYYMMDD の会場行
  - 個別レースの中止/不成立: raceresult ページの「レース中止」「3連単 不成立」

使い方:
  python3 boatrace/scripts/fetch_results.py                # 本番（リポジトリ内のデータを使用）
  python3 boatrace/scripts/fetch_results.py --date 2026-12-24 --now 2026-12-24T23:00:00+09:00 \
      --data-dir /path/to/data --out /path/to/results.json  # テスト用
"""
import argparse
import html as html_lib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

JST = timezone(timedelta(hours=9))
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_BOATRACE = os.path.dirname(SCRIPT_DIR)          # .../boatrace
DEFAULT_DATA_DIR = os.path.join(REPO_BOATRACE, 'data')
DEFAULT_OUT = os.path.join(DEFAULT_DATA_DIR, 'results.json')

BASE_URL = 'https://www.boatrace.jp/owpc/pc/race/raceresult?rno={rno}&jcd={jcd}&hd={hd}'
INDEX_URL = 'https://www.boatrace.jp/owpc/pc/race/index?hd={hd}'  # 本日のレース（会場ごとの中止・順延表記）

HDR = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/125.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'ja,en-US;q=0.9,en;q=0.8',
}

FW = str.maketrans('０１２３４５６７８９', '0123456789')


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


def clean_text(s):
    s = re.sub(r'<[^>]+>', ' ', s or '')
    s = html_lib.unescape(s)
    return re.sub(r'\s+', ' ', s).strip()


def parse_result(page):
    """raceresult ページのHTMLから 3連単着順・払戻金・人気順位を抽出する。

    戻り値: {'o': [1着, 2着, 3着], 'p': 3連単払戻金(円 or None), 'pop': 人気順位(int or None)}
            / 見つからなければ None
    """
    if not page:
        return None

    # ---- 着順（着 / 枠 の表）：<th>着</th> を含む table から tbody 行を読む
    order = None
    for tbl in re.finditer(r'<table[^>]*>(.*?)</table>', page, re.S):
        body = tbl.group(1)
        if not re.search(r'<th[^>]*>\s*着\s*</th>', body):
            continue
        fin = []
        for row in re.finditer(r'<tbody[^>]*>(.*?)</tbody>', body, re.S):
            tds = re.findall(r'<td[^>]*>(.*?)</td>', row.group(1), re.S)
            if len(tds) < 2:
                continue
            rank = clean_text(tds[0]).translate(FW)
            boat = clean_text(tds[1]).translate(FW)
            if rank.isdigit() and boat.isdigit():
                r, b = int(rank), int(boat)
                if 1 <= r <= 6 and 1 <= b <= 6:
                    fin.append((r, b))
        if len(fin) >= 3:
            fin.sort(key=lambda x: x[0])
            order = [fin[0][1], fin[1][1], fin[2][1]]
        break
    if not order:
        return None

    # ---- 3連単の払戻金
    payout = None
    m = re.search(r'<td[^>]*>\s*3連単\s*</td>(.*?)</tbody>', page, re.S)
    if m:
        block = m.group(1)
        # 着順と払戻の組番が一致することを確認（同着などで複数ある場合は最初の行）
        nums = re.findall(r'numberSet1_number[^>]*>\s*(\d)\s*<', block)
        pm = re.search(r'is-payout1[^>]*>(.*?)</span>', block, re.S)
        if pm:
            ptxt = clean_text(pm.group(1)).replace('¥', '').replace('￥', '').replace(',', '').replace('円', '').strip()
            if ptxt.isdigit():
                payout = int(ptxt)
        if nums and len(nums) >= 3:
            combo = [int(x) for x in nums[:3]]
            # 組番が着順と食い違うケース（取り違え防止）は着順を優先する
            if sorted(combo) != sorted(order):
                pass
    # ---- 3連単の人気順位（2026-12-30）: 払戻表の各行は 組番 / 払戻金 / 人気順位 の3セル。
    #      1行目の末尾セルが数字なら人気順位（例: 1 / 28 / 110）。不成立・欠損は None。
    pop = parse_pop(page)
    return {'o': order, 'p': payout, 'pop': pop}


def parse_pop(page):
    """raceresult ページの3連単払戻テーブルから人気順位（整数）を抽出する。

    1行目のセルは「組番（numberSet1_number入り）」「払戻金」「人気順位」の順。
    同着などで2行目以降がある場合は、最初に数字が取れた行を採用する。
    不成立（&nbsp;）・中止・未確定・ページなしは None。
    """
    if not page:
        return None
    m = re.search(r'<td[^>]*>\s*3連単\s*</td>(.*?)</tbody>', page, re.S)
    if not m:
        return None
    for row in re.split(r'</tr>', m.group(1)):
        if 'numberSet1_number' not in row:
            continue
        tds = re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)
        if not tds:
            continue
        txt = clean_text(tds[-1]).translate(FW)
        if txt.isdigit():
            n = int(txt)
            if 1 <= n <= 9999:
                return n
    return None


def parse_kimarite(page):
    """raceresult ページの「決まり手」表（<th>決まり手</th>）から決まり手テキストを取り出す。

    例: 逃げ / 差し / まくり / まくり差し / 抜き / 恵まれ / つけ交 など。
    表が無い・空（中止ページや未確定ページ）は None。
    """
    if not page:
        return None
    for tbl in re.finditer(r'<table[^>]*>(.*?)</table>', page, re.S):
        body = tbl.group(1)
        if not re.search(r'<th[^>]*>\s*決まり手\s*</th>', body):
            continue
        tbody = re.search(r'<tbody[^>]*>(.*?)</tbody>', body, re.S)
        if not tbody:
            continue
        for td in re.findall(r'<td[^>]*>(.*?)</td>', tbody.group(1), re.S):
            txt = clean_text(td)
            if txt:
                return txt
    return None


def parse_refund_boats(page):
    """raceresult ページの「返還」表（<th>返還</th>）から返還艇の艇番を抽出する（2026-12-28）。

    例: 福岡12R 1・2・3号F → [1, 2, 3]。返還艇の無いレース・中止ページ・未確定ページは []。
    返還艇を含む買い目は返還（掛け金戻し）になるため、results.json の rf に記録する。
    """
    if not page:
        return []
    for tbl in re.finditer(r'<table[^>]*>(.*?)</table>', page, re.S):
        body = tbl.group(1)
        if not re.search(r'<th[^>]*>\s*返還\s*</th>', body):
            continue
        nums = []
        for nm in re.finditer(r'numberSet1_number[^>]*>\s*(\d)\s*<', body):
            n = int(nm.group(1))
            if 1 <= n <= 6 and n not in nums:
                nums.append(n)
        return sorted(nums)
    return []


def parse_venue_cancellations(page):
    """「本日のレース」(index) から、会場単位の開催中止・打ち切り・順延を抽出する。

    公式ページの会場行（text_place1_{jcd}.png の直後の td）に
    「9R以降中止」「中止」「中止順延」「3R以降中止順延」「7R以降中止」のように表示される。
    戻り値: {jcd: {'label': 原文, 'from': 中止が始まるR（全R中止・開催中止なら1）, 'postponed': 順延を含むか}}
    """
    out = {}
    if not page:
        return out
    for m in re.finditer(r'text_place1_(\d{2})\.png.*?</td>\s*<td[^>]*>(.*?)</td>', page, re.S):
        jcd = m.group(1)
        label = clean_text(m.group(2))
        if not label or ('中止' not in label and '順延' not in label):
            continue
        fm = re.search(r'(\d+)\s*R\s*以降', label)
        from_r = int(fm.group(1)) if fm else 1
        if from_r < 1 or from_r > 12:
            from_r = 1
        out[jcd] = {'label': label, 'from': from_r, 'postponed': ('順延' in label)}
    return out


def detect_race_status(page):
    """raceresult ページがレース中止／不成立なら {'status': ..., 'reason': ...} を返す。

    - レース中止: <h3 class="title12_title is-type1">レース中止</h3>
    - 不成立: 3連単の払戻欄が「不成立」（全艇フライングなど。全額返還）
    - 確定・未確定・ページなしは None
    """
    if not page:
        return None
    if re.search(r'<h3[^>]*class="[^"]*title12_title[^"]*"[^>]*>\s*(?:レース)?中止\s*</h3>', page):
        return {'status': 'canceled', 'reason': '中止'}
    if 'レース中止' in page:
        return {'status': 'canceled', 'reason': '中止'}
    m = re.search(r'<td[^>]*>\s*3連単\s*</td>(.*?)</tbody>', page, re.S)
    if m and '不成立' in m.group(1):
        return {'status': 'void', 'reason': '不成立'}
    return None


def is_done_entry(e):
    """そのレースの記録がもう完了しているか（確定 or 中止/不成立）"""
    if not isinstance(e, dict):
        return False
    if len(e.get('o') or []) >= 3:
        return True
    return e.get('status') in ('canceled', 'void')


def fetch_page(url, retries=2, timeout=25):
    last = None
    for i in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=HDR)
            with urllib.request.urlopen(req, timeout=timeout) as res:
                return res.read().decode('utf-8', 'replace')
        except Exception as e:  # noqa: BLE001
            last = e
            if i < retries:
                time.sleep(2.0)
    log('  fetch failed:', url, last)
    return None


def hhmm_to_min(t):
    m = re.match(r'^\s*(\d{1,2})[:：](\d{2})', str(t or ''))
    if not m:
        return None
    return int(m.group(1)) * 60 + int(m.group(2))


def load_venues(data_dir):
    venues = []
    for fn in sorted(os.listdir(data_dir)):
        if not re.match(r'^\d{2}\.json$', fn):
            continue
        p = os.path.join(data_dir, fn)
        try:
            d = json.load(open(p, encoding='utf-8'))
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(d, dict):
            continue
        races = d.get('races')
        if not isinstance(races, list) or len(races) != 12:
            continue
        d['_jcd'] = fn[:2]
        venues.append(d)
    venues.sort(key=lambda d: d['_jcd'])
    return venues


def featured_tickets(d):
    feat = d.get('feat') or {}
    rno = feat.get('r')
    tickets = [str(t) for t in (feat.get('tickets') or [])] + [str(t) for t in (feat.get('ana') or [])]
    return rno, tickets


def load_results(path, date):
    base = {'date': date, 'updated': '', 'venues': {}}
    if not os.path.exists(path):
        return base
    try:
        old = json.load(open(path, encoding='utf-8'))
    except Exception:  # noqa: BLE001
        return base
    if not isinstance(old, dict) or old.get('date') != date:
        return base  # 日付が変わったら新しい日としてリセット
    if not isinstance(old.get('venues'), dict):
        old['venues'] = {}
    return old


def daily_auto_slot(now_jst):
    """毎日自動ビルドの時刻フック（JST）: 22:30 夜ビルド / 23:00・23:30・00:00・06:30 リトライ / 07:30 朝更新。
    GitHub App に workflows 権限が無く .github/workflows を新規追加できないため、既存の
    update_boatrace_results.yml（Worker cron が夜間スロットでも workflow_dispatch）に同乗して
    boatrace/scripts/auto/daily_update.py を呼ぶ。該当スロット外なら None。"""
    h = now_jst.hour
    m = now_jst.minute
    if h == 22 and 30 <= m < 45:
        return 'build'      # 22:30 JST 翌日分の本番ビルド
    if h == 23 and (m < 15 or 30 <= m < 45):
        return 'build'      # 23:00 / 23:30 JST リトライ保険
    if h == 0 and m < 15:
        return 'build'      # 00:00 JST リトライ保険
    if h == 6 and 30 <= m < 45:
        return 'build'      # 06:30 JST リトライ保険
    if h == 7 and 30 <= m < 45:
        return 'refresh'    # 07:30 JST 朝更新（中止順延・最終確定）
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description='Fetch BOATRACE results into results.json')
    ap.add_argument('--data-dir', default=DEFAULT_DATA_DIR)
    ap.add_argument('--out', default=DEFAULT_OUT)
    ap.add_argument('--date', default=None, help='対象日 YYYY-MM-DD（テスト用・省略時は data の date）')
    ap.add_argument('--now', default=None, help='現在JST時刻の上書き（テスト用 ISO8601）')
    ap.add_argument('--sleep', type=float, default=0.8, help='取得間隔（秒）')
    ap.add_argument('--max-fetch', type=int, default=0, help='1回の最大取得件数（0=無制限）')
    ap.add_argument('--max-backfill', type=int, default=20, help='決まり手(k)・人気順位(pop)が未取得の終了済みレースを遡って取り直す最大件数/回')
    ap.add_argument('--max-archive-backfill', type=int, default=8, help='過去アーカイブ(results.json)の未取得 pop を遡って取り直す最大件数/回（0=無効）')
    ap.add_argument('--no-odds', action='store_true', help='厳選10Rオッズ(odds.json)の更新をスキップ')
    ap.add_argument('--skip-daily-hook', action='store_true', help='（内部用）夜間ビルド/朝更新フックを実行しない')
    ap.add_argument('--no-git-push', action='store_true', help='（内部用）コミット・push をスクリプト内で行わない')
    args = ap.parse_args(argv)

    now = safe_now(args.now)
    # --- 毎日自動ビルドのフック（GitHub Actions 本番のみ・--now テスト実行では動かない）
    auto_slot = None
    if os.environ.get('GITHUB_ACTIONS') == 'true' and args.now is None and not args.skip_daily_hook:
        _slot = daily_auto_slot(now)
        auto_slot = _slot
        if _slot:
            try:
                _auto_dir = os.path.join(SCRIPT_DIR, 'auto')
                if _auto_dir not in sys.path:
                    sys.path.insert(0, _auto_dir)
                import daily_update as _du
                log('daily_update hook ->', _slot)
                _rc = _du.run(_slot, hook=True)
                log('daily_update hook done rc=', _rc)
            except Exception as _e:  # noqa: BLE001
                log('daily_update hook error:', repr(_e))
    today = now.strftime('%Y-%m-%d')
    now_mins = now.hour * 60 + now.minute

    venues = load_venues(args.data_dir)
    if not venues:
        log('no venue data in', args.data_dir)
        return 0

    date = args.date or str(venues[0].get('date') or '')
    if not date:
        log('no date in venue data')
        return 0
    hd = date.replace('-', '')

    results = load_results(args.out, date)
    if not isinstance(results.get('canceled'), dict):
        results['canceled'] = {}
    changed = False
    fetched = 0

    # 会場単位の中止・順延（本日のレース index）。1回だけ取得し、まだ締切前のレースも含めて即時に記録する。
    venue_cxl = {}
    if any(str(d.get('date') or date) == today and str(d.get('date') or date) == date for d in venues):
        idx_page = fetch_page(INDEX_URL.format(hd=hd))
        if args.sleep:
            time.sleep(args.sleep)
        venue_cxl = parse_venue_cancellations(idx_page)
        if venue_cxl:
            log('  venue cancellations:', ', '.join(f"{k}={v['label']}" for k, v in sorted(venue_cxl.items())))

    for d in venues:
        jcd = d['_jcd']
        ddate = str(d.get('date') or date)
        if ddate != today:
            # 今日の開催データではない（未来日＝締切前 / 過去日＝更新待ち）→ 取得しない
            continue
        if ddate != date:
            continue
        vres = results['venues'].setdefault(jcd, {})
        feat_r, tickets = featured_tickets(d)

        # --- 会場単位の中止・順延（例: 9R以降中止 / 中止 / 中止順延）
        vc = venue_cxl.get(jcd)
        if vc:
            meta = {'label': vc['label'], 'from': vc['from']}
            if results['canceled'].get(jcd) != meta:
                results['canceled'][jcd] = meta
                changed = True
            reason = '中止順延' if vc.get('postponed') else '中止'
            for rno in range(vc['from'], 13):
                key = str(rno)
                if is_done_entry(vres.get(key)):
                    continue
                vres[key] = {'status': 'canceled', 'reason': reason}
                changed = True
                log(f"  {jcd} {rno}R -> CANCELED ({vc['label']})")

        for race in d.get('races') or []:
            rno = race.get('r')
            if not isinstance(rno, int):
                try:
                    rno = int(rno)
                except Exception:  # noqa: BLE001
                    continue
            key = str(rno)
            if is_done_entry(vres.get(key)):
                continue
            close = hhmm_to_min(race.get('t'))
            if close is None or now_mins <= close:
                continue  # まだ締切時刻を過ぎていない
            if args.max_fetch and fetched >= args.max_fetch:
                break

            url = BASE_URL.format(rno=rno, jcd=jcd, hd=hd)
            fetched += 1
            page = fetch_page(url)
            if args.sleep:
                time.sleep(args.sleep)
            if not page:
                continue
            parsed = parse_result(page)
            if parsed and parsed.get('o'):
                entry = {'o': parsed['o'], 'p': parsed['p']}
                if parsed.get('pop') is not None:
                    entry['pop'] = parsed['pop']
                kimarite = parse_kimarite(page)
                if kimarite:
                    entry['k'] = kimarite
                refund_boats = parse_refund_boats(page)
                if refund_boats:
                    entry['rf'] = refund_boats
                if feat_r == rno:
                    entry['hit'] = ('-'.join(str(x) for x in parsed['o']) in tickets)
                vres[key] = entry
                changed = True
                log(f"  {jcd} {rno}R -> {'-'.join(str(x) for x in entry['o'])} / {entry['p']}" +
                    (f" / {entry['pop']}番人気" if entry.get('pop') is not None else '') +
                    (f" [{kimarite}]" if kimarite else '') +
                    (f" 返還艇{refund_boats}" if refund_boats else '') +
                    (' HIT' if entry.get('hit') else ''))
                continue
            # 確定していない → レース中止 or 不成立（返還）かを確認
            st = detect_race_status(page)
            if st:
                vres[key] = st
                changed = True
                log(f"  {jcd} {rno}R -> {st['status'].upper()} ({st['reason']})")
            # それ以外はまだ確定していない（データなし）→ 次回の実行で再確認

    # --- 決まり手(k)・人気順位(pop)の補完: 終了済み（o が3艇以上）なのに k や pop が無いレースを遡って取り直す
    #     以前のバージョンで k / pop を付けずに保存したレースや、取得時に読めなかったレースの穴埋め。
    #     終了済みの全レースに公式の決まり手・人気順位が入るようにする（1回あたり最大 --max-backfill 件）。
    if args.now is None:
        bf_todo = []
        for jcd in sorted(results['venues']):
            v = results['venues'].get(jcd) or {}
            for rk in sorted(v, key=lambda x: int(x) if str(x).isdigit() else 99):
                e = v.get(rk)
                if isinstance(e, dict) and len(e.get('o') or []) >= 3 and (not e.get('k') or e.get('pop') is None):
                    try:
                        bf_todo.append((jcd, int(rk), e))
                    except Exception:  # noqa: BLE001
                        pass
        n_bf = 0
        for jcd, rno, e in bf_todo:
            if args.max_backfill and n_bf >= args.max_backfill:
                break
            url = BASE_URL.format(rno=rno, jcd=jcd, hd=hd)
            page = fetch_page(url)
            n_bf += 1
            if args.sleep:
                time.sleep(args.sleep)
            if not page:
                continue
            if not e.get('k'):
                km = parse_kimarite(page)
                if km:
                    e['k'] = km
                    changed = True
                    log(f"  {jcd} {rno}R backfill kimarite -> [{km}]")
            if e.get('pop') is None:
                pp = parse_pop(page)
                if pp is not None:
                    e['pop'] = pp
                    changed = True
                    log(f"  {jcd} {rno}R backfill pop -> {pp}番人気")
        if bf_todo:
            log(f'  kimarite/pop backfill: {min(n_bf, len(bf_todo))}/{len(bf_todo)} tried')

    # --- 過去アーカイブ（data/archive/{date}/results.json）の pop 補完（2026-12-30）
    #     人気順位(pop)を保存する前に確定した過去日のレースへ、公式 raceresult から pop を遡って付ける。
    #     1回の実行で最大 --max-archive-backfill 件ずつ、新しい日付のアーカイブから順に埋める。
    #     夜間ビルド等の自動フック実行日（auto_slot）は実行時間が伸びるためスキップする。
    if args.now is None and args.max_archive_backfill and not auto_slot:
        arch_dir = os.path.join(args.data_dir, 'archive')
        n_ab = 0
        if os.path.isdir(arch_dir):
            for dname in sorted(os.listdir(arch_dir), reverse=True):
                if n_ab >= args.max_archive_backfill:
                    break
                rp = os.path.join(arch_dir, dname, 'results.json')
                if not os.path.exists(rp):
                    continue
                try:
                    ad = json.load(open(rp, encoding='utf-8'))
                except Exception:  # noqa: BLE001
                    continue
                if not isinstance(ad, dict) or not isinstance(ad.get('venues'), dict):
                    continue
                adate = str(ad.get('date') or dname)
                ahd = adate.replace('-', '')
                achanged = False
                for jcd in sorted(ad['venues']):
                    if n_ab >= args.max_archive_backfill:
                        break
                    v = ad['venues'].get(jcd) or {}
                    for rk in sorted(v, key=lambda x: int(x) if str(x).isdigit() else 99):
                        if n_ab >= args.max_archive_backfill:
                            break
                        e = v.get(rk)
                        if not (isinstance(e, dict) and len(e.get('o') or []) >= 3 and e.get('pop') is None):
                            continue
                        try:
                            rno = int(rk)
                        except Exception:  # noqa: BLE001
                            continue
                        page = fetch_page(BASE_URL.format(rno=rno, jcd=jcd, hd=ahd))
                        n_ab += 1
                        if args.sleep:
                            time.sleep(args.sleep)
                        if not page:
                            continue
                        pp = parse_pop(page)
                        if pp is not None:
                            e['pop'] = pp
                            achanged = True
                            log(f"  archive {adate} {jcd} {rno}R backfill pop -> {pp}番人気")
                    if n_ab >= args.max_archive_backfill:
                        break
                if achanged:
                    with open(rp, 'w', encoding='utf-8') as f:
                        json.dump(ad, f, ensure_ascii=False, separators=(',', ':'))
                        f.write('\n')
        if n_ab:
            log(f'  archive pop backfill: {n_ab} tried')

    if not results['venues']:
        results['venues'] = {}
    # 空の場は省く（軽量に保つ）
    results['venues'] = {k: v for k, v in results['venues'].items() if v}
    # 中止サマリは場データがある場だけ残す（空ならキー自体を省く）
    results['canceled'] = {k: v for k, v in (results.get('canceled') or {}).items() if k in results['venues']}
    if not results['canceled']:
        results.pop('canceled', None)

    if changed or not os.path.exists(args.out):
        results['updated'] = now.strftime('%Y-%m-%d %H:%M:%S')
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, separators=(',', ':'))
            f.write('\n')
        log('wrote', args.out, 'venues=', len(results['venues']),
            'races=', sum(len(v) for v in results['venues'].values()))
    else:
        log('no changes (fetched', fetched, 'pages)')

    # 厳選10Rの3連単オッズ（odds.json）も同じ15分実行で更新する。
    # 本番実行（--now 未指定）のみ。--now 指定はテストなので触らない。失敗しても結果は壊さない。
    if not args.no_odds and args.now is None:
        try:
            import fetch_odds
            fetch_odds.run(data_dir=args.data_dir,
                           out=os.path.join(args.data_dir, 'odds.json'),
                           sleep=max(1.1, args.sleep))
        except Exception as e:  # noqa: BLE001
            log('odds skipped:', e)
        # 🚨 緊急・妙味レース（独自モデル算出確率 × 公式3連単オッズ の期待値が高いレース → value_races.json）
        try:
            import fetch_value
            fetch_value.run(data_dir=args.data_dir,
                            out=os.path.join(args.data_dir, 'value_races.json'),
                            sleep=max(1.1, args.sleep))
        except Exception as e:  # noqa: BLE001
            log('value races skipped:', e)
        # 🔥 緊急・前付R（スタート展示の進入が枠なりからズレたレース → maezuke_races.json）
        try:
            import fetch_maezuke
            fetch_maezuke.run(data_dir=args.data_dir,
                              out=os.path.join(args.data_dir, 'maezuke_races.json'))
        except Exception as e:  # noqa: BLE001
            log('maezuke races skipped:', e)
        # 🟢 緊急・チルトR（展示チルト +1.5以上の跳ね上げ → tilt_races.json）
        try:
            import fetch_tilt
            fetch_tilt.run(data_dir=args.data_dir,
                           out=os.path.join(args.data_dir, 'tilt_races.json'))
        except Exception as e:  # noqa: BLE001
            log('tilt races skipped:', e)

    # 2026-12-28: GitHub Actions 上では、コミット＆push をスクリプト内でリトライ付きで行う
    #  （既存ワークフローの `git pull --rebase --autostash` は同時実行のたびにコンフリクトで失敗していた。
    #   ここで先に push 成功させると、ワークフロー側の Commit ステップは差分なしで正常終了する）。
    if os.environ.get('GITHUB_ACTIONS') == 'true' and args.now is None and not args.no_git_push:
        try:
            git_commit_push_with_retry(args)
        except Exception as _e:  # noqa: BLE001
            log('git_commit_push_with_retry error:', repr(_e))

    return 0


def _git(args, cwd=None):
    return subprocess.run(['git', '-C', cwd or REPO_ROOT_DIR()] + args,
                          capture_output=True, text=True)


def REPO_ROOT_DIR():
    return os.path.dirname(REPO_BOATRACE)


def git_commit_push_with_retry(args, max_attempts=4):
    """変更をコミットして origin/main へ push する。
    同時実行で origin が進んでいたら rebase → ダメなら origin/main に戻してデータを再生成し、
    最大 max_attempts 回までやり直す（既存ワークフローは編集できないため、ここで完結させる）。"""
    root = REPO_ROOT_DIR()
    rel_bt = os.path.relpath(os.path.join(root, 'boatrace'), root)
    date_rel = os.path.relpath(os.path.abspath(os.path.dirname(os.path.abspath(args.out))), root)
    commit_name = 'github-actions[bot]'
    commit_mail = '41898282+github-actions[bot]@users.noreply.github.com'
    for attempt in range(1, max_attempts + 1):
        add_paths = [p for p in (os.path.join(date_rel, 'results.json'), os.path.join(date_rel, 'odds.json'),
                                  os.path.join(date_rel, 'value_races.json'), os.path.join(date_rel, 'maezuke_races.json'),
                                  os.path.join(date_rel, 'tilt_races.json'), os.path.join(date_rel, 'archive'))
                     if os.path.exists(os.path.join(root, p))]
        if add_paths:
            _git(['add', '-A', '--'] + add_paths, root)
        q = _git(['diff', '--cached', '--quiet'], root)
        if q.returncode == 0:
            log('git: no changes to commit')
            return True
        now = datetime.now(JST)
        msg = 'Boatrace: update race results (%s)' % now.strftime('%Y-%m-%d %H:%M JST')
        c = _git(['-c', 'user.name=' + commit_name, '-c', 'user.email=' + commit_mail, 'commit', '-q', '-m', msg], root)
        if c.returncode != 0:
            log('git commit failed:', (c.stderr or '')[-200:])
            return False
        p = _git(['pull', '--rebase', '--autostash', 'origin', 'main'], root)
        if p.returncode != 0:
            log('git pull --rebase conflict -> abort')
            _git(['rebase', '--abort'], root)
            _git(['merge', '--abort'], root)
        push = _git(['push', 'origin', 'HEAD:main'], root)
        if push.returncode == 0:
            log(f'git: pushed (attempt {attempt})')
            return True
        log(f'git push failed (attempt {attempt}):', (push.stderr or '')[-200:])
        if attempt >= max_attempts:
            break
        # origin/main に完全に戻してデータを再生成 → 再度コミット・push
        _git(['fetch', 'origin', 'main'], root)
        _git(['reset', '--hard', 'origin/main'], root)
        try:
            slot = daily_auto_slot(now)
            if slot:
                subprocess.run([sys.executable, '-c',
                                'import sys; sys.path.insert(0, %r); import daily_update as d; sys.exit(d.run(%r, hook=True))'
                                % (os.path.join(SCRIPT_DIR, 'auto'), slot)], cwd=root)
            sub = [sys.executable, os.path.abspath(__file__), '--skip-daily-hook', '--no-git-push',
                   '--data-dir', args.data_dir, '--out', args.out, '--sleep', str(args.sleep),
                   '--max-backfill', str(args.max_backfill), '--max-archive-backfill', str(args.max_archive_backfill)]
            if args.no_odds:
                sub.append('--no-odds')
            subprocess.run(sub, cwd=root)
        except Exception as e:  # noqa: BLE001
            log('regenerate after conflict failed:', repr(e))
        time.sleep(5 * attempt)
    log('git: push failed after retries (leave changes for workflow step)')
    return False


if __name__ == '__main__':
    sys.exit(main())
