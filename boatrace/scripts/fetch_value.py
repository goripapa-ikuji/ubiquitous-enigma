#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🚨 緊急・妙味レース検知: 独自モデル算出確率 × 公式3連単オッズ の期待値が高いレースを data/value_races.json へ。

GitHub Actions (.github/workflows/update_boatrace_results.yml) の15分おき実行で
fetch_results.py → fetch_odds.py の続きで呼ばれる（単独実行も可）。

2027-01-02 の方針（ユーザー決定「的中率は追わず、あくまで2点ベットで妙味を狙う」）:
  - 対象レースは **6R以降（rno >= 6）** のみ。前半戦（1〜5R）は外れが多く除外する。
  - さらに **レース代表の妙味目（picks[0]）の予想確率 p >= 12.0%** のレースだけを採用する。
  - 買い目は **妙味2点のみ**（picks 1〜2点）。以前付けていた本命5点 main_picks は生成しない。

仕組み:
  - boatrace/data/{jcd}.json（当日の出走表）から value_model.race_probs() で
    3連単120通りの予想確率を算出。
  - BOAT RACE 公式 odds3t（3連単オッズ）を取得し、買い目ごとに
        EV(%) = 予想確率 × オッズ × 100
    を計算。EV がしきい値（既定 200% 超）の買い目があるレースを「妙味レース」として
    期待値の高い順に上位最大 TOP 件（既定50R）ピックアップする。
  - 取得対象は「当日開催・6R以降・まだ締切前・締切まで WINDOW 分（既定30分）以内」のレースだけ。
    締切の近い順に最大 MAX_FETCH 件（既定24件）まで。10分おきに各レースを数回チェックする。
    ※ 公式ページの応答が1件10秒前後かかることがあり、GitHub Actions の15分タイムアウトを
    超えないよう「window=30分・最大24件・リトライなし(timeout 12s)」に抑えている。
  - 妙味目の買い目基準（2026-12-27〜）: 買い目は 予想確率 p>=10%・公式オッズ o>=30倍（上限なし・青天井）・
    期待値スコア ev>=200% をすべて満たすものだけ（MIN_ODDS=30.0・MAX_ODDS なし）。
    条件を満たす目が1点だけ（A-B-C）のときは、その2・3着折り返し A-C-B を
    実測オッズ（取得済み odds 辞書から）で2点目に自動補充して、妙味目を常に2点にそろえる。
  - レース採用条件（2027-01-02〜）: rno>=6（MIN_RNO）かつ picks[0] の予想確率 p>=12.0%（MIN_RACE_P）。
    これを満たさないレースは妙味Rにしない（既存エントリも再チェック時に外す）。
  - オッズ発売前（ページにオッズが無い）は何も作らず checked/evaluated だけ記録する。
    捏造・仮数値は一切書かない。フロントは evaluated==0 のとき「オッズ発売待ち」を表示する。
  - いったん妙味レースに選ばれたレースは、再チェックで条件を下回ったら外す。
    締切後（レース確定待ち〜確定後）は最後に取得した値をそのまま残す（結果はフロントが
    results.json と照合して的中/不的中・決まり目・3連単配当を表示する）。

出力形式（軽量）:
  {
    "date": "2026-12-26",
    "updated": "2026-12-26 12:35:10",
    "threshold": 200, "window": 30, "checked": 16, "evaluated": 16,
    "min_rno": 6, "min_p": 12.0,
    "races": [
      {"jcd": "03", "name": "江戸川", "rno": 8, "time": "12:43",
       "ticket": "1-3-6", "o": 35.1, "p": 13.8, "ev": 468,
       "picks": [{"t": "1-3-6", "o": 35.1, "p": 13.8, "ev": 468},
                 {"t": "1-6-3", "o": 15.7, "p": 14.4, "ev": 226, "rev": true}],
       "at": "2026-12-27 15:53:19"}
    ]
  }
  o = 公式3連単オッズ(倍), p = 独自モデル算出確率(%), ev = 期待値スコア(%), ticket = 妙味目（picks[0]）
  picks[1] の rev:true は「2・3着折り返し A-C-B を自動補充した2点目」
  races は「妙味2点のみ」。main_picks（旧・本命5点）は 2027-01-02 以降は出力しない
  （過去アーカイブの value_races.json には残っているがフロントは参照しない）。

使い方:
  python3 boatrace/scripts/fetch_value.py                 # 本番
  python3 boatrace/scripts/fetch_value.py --date 2026-12-26 --now 2026-12-26T12:30:00+09:00 \
      --data-dir /path/to/data --out /path/to/value_races.json   # テスト用
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import fetch_odds  # noqa: E402  (parse_odds / fetch_page / hhmm_to_min を共用)
import value_model  # noqa: E402

JST = timezone(timedelta(hours=9))
REPO_BOATRACE = os.path.dirname(SCRIPT_DIR)          # .../boatrace
REPO_ROOT = os.path.dirname(REPO_BOATRACE)           # repo root
DEFAULT_DATA_DIR = os.path.join(REPO_BOATRACE, 'data')
DEFAULT_OUT = os.path.join(DEFAULT_DATA_DIR, 'value_races.json')

ODDS_URL = 'https://www.boatrace.jp/owpc/pc/race/odds3t?rno={rno}&jcd={jcd}&hd={hd}'

THRESHOLD = 200.0     # 期待値スコア(%) これ以上を「妙味」とみなす
WINDOW_MIN = 30       # 締切の何分前からチェックするか
MAX_FETCH = 24        # 1回の実行で取得する最大レース数（1ページ約10秒かかる時があるため15分タイムアウト内に収まる上限）
TOP_N = 50            # value_races.json に残す最大レース数（1日分を実質全件残す・履歴押し出し防止）
MIN_PROB = 0.10       # 候補にする買い目の予想確率の下限（10%未満の極端な大穴は除外）
MIN_ODDS = 30.0       # 候補にする公式オッズの下限（倍）。上限は設けない（30倍〜青天井）
PICKS_PER_RACE = 2    # 1レースあたり残す妙味目の数（1点しか無いときは折り返しを足して2点にそろえる）
MIN_RNO = 6           # 2027-01-02: 妙味Rは6R以降のみ対象（前半戦1〜5Rは除外）
MIN_RACE_P = 12.0     # 2027-01-02: レース代表妙味目（picks[0]）の予想確率の下限(%)。これ未満のレースは妙味Rにしない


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
    return fetch_odds.hhmm_to_min(t)


def load_venues(data_dir):
    venues = []
    try:
        names = sorted(os.listdir(data_dir))
    except Exception:  # noqa: BLE001
        return venues
    for fn in names:
        if not re.match(r'^\d{2}\.json$', fn):
            continue
        try:
            d = json.load(open(os.path.join(data_dir, fn), encoding='utf-8'))
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(d, dict):
            continue
        races = d.get('races')
        if not isinstance(races, list) or len(races) != 12:
            continue
        d['_jcd'] = fn[:2]
        venues.append(d)
    venues.sort(key=lambda x: x['_jcd'])
    return venues


def load_done_races(data_dir, date):
    """results.json に中止・不成立・確定が載っているレース {(jcd, rno): entry}"""
    out = {}
    p = os.path.join(data_dir, 'results.json')
    if not os.path.exists(p):
        return out
    try:
        rj = json.load(open(p, encoding='utf-8'))
    except Exception:  # noqa: BLE001
        return out
    if not isinstance(rj, dict) or rj.get('date') != date or not isinstance(rj.get('venues'), dict):
        return out
    for j, v in rj['venues'].items():
        if not isinstance(v, dict):
            continue
        for rno, e in v.items():
            if not isinstance(e, dict):
                continue
            if e.get('status') in ('canceled', 'void') or len(e.get('o') or []) >= 3:
                out[(str(j), str(rno))] = e
    return out


def load_prev(path, date):
    """前回の value_races.json（同じ日付のときだけ races を引き継ぐ）。races はリスト。"""
    base = {'date': date, 'updated': '', 'races': []}
    if not os.path.exists(path):
        return base
    try:
        old = json.load(open(path, encoding='utf-8'))
    except Exception:  # noqa: BLE001
        return base
    if not isinstance(old, dict) or old.get('date') != date:
        return base
    races = old.get('races')
    if isinstance(races, dict):          # 旧形式（dict）も一応読めるように
        races = list(races.values())
    if not isinstance(races, list):
        races = []
    base['races'] = [r for r in races if isinstance(r, dict)]
    base['updated'] = str(old.get('updated') or '')
    return base


def rev_ticket(tk):
    """3連単 A-B-C の2・3着折り返し A-C-B を返す（形式が違えば ''）。"""
    p = str(tk or '').split('-')
    if len(p) != 3 or any(not x for x in p):
        return ''
    return f'{p[0]}-{p[2]}-{p[1]}'


def pick_from_odds(tk, probs, allodds):
    """買い目 tk の実測オッズとモデル確率から pick dict を作る（オッズが無ければ None）。"""
    p = probs.get(tk)
    if p is None:
        return None
    try:
        o = float(allodds.get(tk))
    except Exception:  # noqa: BLE001
        return None
    if o <= 1.2:
        return None
    return {'t': tk, 'o': round(o, 1), 'p': round(p * 100.0, 1), 'ev': int(round(p * o * 100.0))}


def evaluate_race(race, allodds, threshold=THRESHOLD, min_prob=MIN_PROB, min_odds=MIN_ODDS, rno=None):
    """1レース分の妙味買い目を返す（EV降順、最大 PICKS_PER_RACE 点）。無ければ []。

    レース条件（2027-01-02〜）: rno>=6（MIN_RNO）かつ picks[0] の予想確率 p>=12.0%（MIN_RACE_P）。
    買い目条件: p>=10%・o>=30倍（上限なし）・EV>=200%。
    条件を満たす目が1点だけ（A-B-C）のときは、その2・3着折り返し A-C-B を実測オッズで
    2点目に自動補充して、妙味目を常に2点にそろえる（オッズが取れないときは1点のまま）。
    """
    try:
        rno_i = int(rno if rno is not None else race.get('r'))
    except Exception:  # noqa: BLE001
        return []
    if rno_i < MIN_RNO:
        return []
    probs = value_model.race_probs(race)
    if not probs or not allodds:
        return []
    picks = []
    for tk, o in allodds.items():
        p = probs.get(tk)
        if p is None or p < min_prob:
            continue
        try:
            o = float(o)
        except Exception:  # noqa: BLE001
            continue
        if o < min_odds:
            continue
        ev = p * o * 100.0
        if ev < threshold:
            continue
        picks.append({'t': tk, 'o': round(o, 1), 'p': round(p * 100.0, 1), 'ev': int(round(ev))})
    picks.sort(key=lambda x: (-x['ev'], -x['p'], x['t']))
    picks = picks[:PICKS_PER_RACE]
    if len(picks) == 1:
        rv = rev_ticket(picks[0]['t'])
        if rv and rv != picks[0]['t']:
            rp = pick_from_odds(rv, probs, allodds)
            if rp is not None:
                rp['rev'] = True
                picks.append(rp)
    # 2027-01-02: レース代表（picks[0]）の予想確率が12.0%未満のレースは妙味Rにしない
    if not picks or picks[0]['p'] < MIN_RACE_P:
        return []
    return picks


def _entry_qualifies(ent):
    """前回ファイルから引き継ぐ既存エントリが現行条件（rno>=6・p>=12.0%）を満たすか。

    条件変更前に作られた当日エントリ（1〜5Rや p<12%のもの）を自動で掃除するために使う。
    """
    if not isinstance(ent, dict):
        return False
    try:
        rno = int(ent.get('rno'))
        p = float(ent.get('p'))
    except Exception:  # noqa: BLE001
        return False
    return rno >= MIN_RNO and p >= MIN_RACE_P


def git_stage_if_ci(path):
    """GitHub Actions 上でだけ value_races.json を git add（ワークフロー未変更でもコミット対象へ）。"""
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


def run(data_dir=None, out=None, date=None, now=None, sleep=1.1, max_fetch=MAX_FETCH,
        window=WINDOW_MIN, threshold=THRESHOLD, top=TOP_N):
    """妙味レースを検知して value_races.json を更新する。失敗しても例外を外へ出さない。"""
    data_dir = data_dir or DEFAULT_DATA_DIR
    out = out or os.path.join(data_dir, 'value_races.json')
    try:
        now_dt = safe_now(now)
        today = now_dt.strftime('%Y-%m-%d')
        now_mins = now_dt.hour * 60 + now_dt.minute

        venues = load_venues(data_dir)
        if not venues:
            log('value: no venue data in', data_dir)
            return 0

        date = date or str(venues[0].get('date') or today)
        hd = date.replace('-', '')
        stamp = now_dt.strftime('%Y-%m-%d %H:%M:%S')

        prev = load_prev(out, date)
        entries = {}
        for r in (prev.get('races') or []):
            if isinstance(r, dict) and r.get('jcd') and r.get('rno'):
                if not _entry_qualifies(r):
                    log(f"  value {r.get('jcd')} {r.get('rno')}R -> dropped (旧条件のエントリ: rno<{MIN_RNO} または p<{MIN_RACE_P})")
                    continue
                entries[(str(r['jcd']), str(r['rno']))] = dict(r)

        done = load_done_races(data_dir, date)

        # 取得対象（当日開催・締切まで window 分以内・締切前・未確定）を締切の近い順に
        cands = []
        if date == today:
            for d in venues:
                jcd = d['_jcd']
                if str(d.get('date') or date) != today:
                    continue
                for race in d.get('races') or []:
                    rno = race.get('r')
                    try:
                        rno = int(rno)
                    except Exception:  # noqa: BLE001
                        continue
                    if rno < MIN_RNO:
                        continue  # 2027-01-02: 妙味Rは6R以降のみ対象（1〜5Rはオッズ取得もしない）
                    close = hhmm_to_min(race.get('t'))
                    if close is None or now_mins >= close:
                        continue
                    if close - now_mins > window:
                        continue
                    if (jcd, str(rno)) in done:
                        continue
                    if (jcd, str(rno)) in entries and entries[(jcd, str(rno))].get('closed'):
                        continue
                    cands.append((close, jcd, rno, race, d.get('name') or ''))
        cands.sort(key=lambda x: (x[0], x[1], x[2]))

        checked = 0
        evaluated = 0
        for close, jcd, rno, race, vname in cands:
            if max_fetch and checked >= max_fetch:
                break
            checked += 1
            url = ODDS_URL.format(rno=rno, jcd=jcd, hd=hd)
            page = fetch_odds.fetch_page(url, retries=0, timeout=12)
            if sleep:
                time.sleep(sleep)
            allodds = fetch_odds.parse_odds(page) if page else {}
            if not allodds:
                continue  # 未発売・オッズなし → 既存エントリはそのまま
            evaluated += 1
            picks = evaluate_race(race, allodds, threshold=threshold, rno=rno)
            key = (jcd, str(rno))
            old = entries.get(key)
            if picks:
                p0 = picks[0]
                # 2027-01-02: 買い目は妙味2点のみ（本命5点 main_picks は生成しない）
                ent = {
                    'jcd': jcd, 'name': vname, 'rno': rno, 'time': str(race.get('t') or ''),
                    'ticket': p0['t'], 'o': p0['o'], 'p': p0['p'], 'ev': p0['ev'],
                    'picks': picks, 'at': stamp,
                }
                entries[key] = ent
                log(f"  value {jcd} {rno}R -> {p0['t']} odds {p0['o']} prob {p0['p']}% EV {p0['ev']}%"
                    f" ({len(picks)}点{'・折り返し補充' if len(picks) > 1 and picks[1].get('rev') else ''})")
            elif old is not None:
                del entries[key]
                log(f"  value {jcd} {rno}R -> dropped (no longer qualifies)")

        # 締切済みのエントリは凍結（closed フラグ）
        for key, ent in entries.items():
            close = hhmm_to_min(ent.get('time'))
            is_closed = close is None or now_mins >= close
            if is_closed and not ent.get('closed'):
                ent['closed'] = True
            elif not is_closed and ent.get('closed'):
                ent.pop('closed', None)

        # 並び順: まだ発売中 → EV降順 / 締切後 → 締切が新しい順。上位 top 件だけ残す
        def sort_key(ent):
            close = hhmm_to_min(ent.get('time'))
            open_ = close is not None and now_mins < close
            return (0 if open_ else 1, -float(ent.get('ev') or 0), -close if close else 0, ent.get('jcd', ''), ent.get('rno', 0))
        ranked = sorted(entries.values(), key=sort_key)
        kept = ranked[:top]
        races = []
        for ent in kept:
            e = {k: ent[k] for k in ('jcd', 'name', 'rno', 'time', 'ticket', 'o', 'p', 'ev', 'picks', 'at') if k in ent}
            if ent.get('closed'):
                e['closed'] = True
            races.append(e)

        # 毎回書き出す（updated = 最後に15分おきチェックが走った時刻。フロントが「最終チェック HH:MM」に使う）。
        # 発売前で何も取れなかった回も checked/evaluated を残す（フロントの「発売待ち」判定用）。
        payload = {
            'date': date, 'updated': stamp,
            'threshold': int(threshold), 'window': int(window),
            'min_rno': MIN_RNO, 'min_p': MIN_RACE_P,
            'checked': checked, 'evaluated': evaluated,
            'races': races,
        }
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        tmp = out + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(payload, f, ensure_ascii=False, separators=(',', ':'))
            f.write('\n')
        os.replace(tmp, out)
        log('wrote', out, 'checked=', checked, 'evaluated=', evaluated, 'races=', len(races))
        git_stage_if_ci(out)
    except Exception as e:  # noqa: BLE001
        log('value: skipped due to error:', e)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description='Detect value races (model prob x official trifecta odds) into value_races.json')
    ap.add_argument('--data-dir', default=DEFAULT_DATA_DIR)
    ap.add_argument('--out', default=DEFAULT_OUT)
    ap.add_argument('--date', default=None, help='対象日 YYYY-MM-DD（テスト用・省略時は data の date）')
    ap.add_argument('--now', default=None, help='現在JST時刻の上書き（テスト用 ISO8601）')
    ap.add_argument('--sleep', type=float, default=1.1, help='取得間隔（秒・1以上推奨）')
    ap.add_argument('--max-fetch', type=int, default=MAX_FETCH, help='1回の最大取得件数')
    ap.add_argument('--window', type=int, default=WINDOW_MIN, help='締切の何分前からチェックするか')
    ap.add_argument('--threshold', type=float, default=THRESHOLD, help='妙味とみなす期待値スコア(%)')
    ap.add_argument('--top', type=int, default=TOP_N, help='残す最大レース数')
    args = ap.parse_args(argv)
    return run(data_dir=args.data_dir, out=args.out, date=args.date, now=args.now,
               sleep=args.sleep, max_fetch=args.max_fetch, window=args.window,
               threshold=args.threshold, top=args.top)


if __name__ == '__main__':
    sys.exit(main())
