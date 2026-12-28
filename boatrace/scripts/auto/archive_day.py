"""前日データのアーカイブ（2日切替スナップショット）.

競艇ペガサスは「前日 確定結果 ｜ 本日 開催」の2日切替を表示する。
新しい日のデータで data/{jcd}.json を上書きする前に、まだ 12/25 等の前日データが
data/ に残っていれば data/archive/{date}/ へ丸ごとコピーして meta.json を作る。

レイアウト:
  boatrace/data/archive/{YYYY-MM-DD}/
    meta.json       … {date, dateLabel, dateDot, weekday, fetched, fetchedRaw, venues{...}, races[...]}
    {jcd}.json × N  … その日の venue データ（races/feat 入り）
    results.json    … その日の確定結果（results.date == date のときだけコピー）
    odds.json / value_races.json … その日のオッズ・緊急・妙味レース（あれば）
"""
import json, os, re, glob, shutil, datetime

import os as _os
HUB = _os.environ.get('PEGASUS_HUB', 'github-pages/goripapa-ikuji.github.io/boatrace')
DATA_DIR = f'{HUB}/data'
ARCHIVE_ROOT = f'{DATA_DIR}/archive'
WD = ['月', '火', '水', '木', '金', '土', '日']


def date_label(iso):
    """'2026-12-25' -> ('2026年12月25日（金）', '2026.12.25', '金')"""
    y, m, d = [int(x) for x in str(iso).split('-')]
    wd = WD[datetime.date(y, m, d).weekday()]
    return f'{y}年{m}月{d}日（{wd}）', f'{y}.{m:02d}.{d:02d}', wd


def _venue_meta_from_data(d):
    """data/{jcd}.json 1つから venue tile 用のメタを作る"""
    races = d.get('races') or []
    t12 = ''
    if len(races) >= 12:
        t12 = str(races[11].get('t') or '')
    return {
        'jcd': d.get('jcd'), 'name': d.get('name'), 'title': d.get('title', ''),
        'grade': d.get('grade', '一般'), 'day': d.get('day', ''), 'kind': d.get('kind', ''),
        'range': d.get('range', ''), 'yusho': d.get('yusho', ''), 'r12': t12,
    }


def _featured_from_data(d):
    """data/{jcd}.json の feat から厳選レース情報を作る"""
    f = d.get('feat')
    if not f:
        return None
    races = d.get('races') or []
    rno = int(f.get('r') or 12)
    race = races[rno - 1] if 0 < rno <= len(races) else {}
    return {
        'jcd': d.get('jcd'), 'venue': d.get('name'), 'title': d.get('title', ''), 'day': d.get('day', ''),
        'kind': d.get('kind', ''), 'time': str(race.get('t') or ''), 'class': str(race.get('c') or ''),
        'cat': f.get('cat', 'tokusen'), 'catlabel': f.get('label', ''), 'stars': f.get('stars', 4),
        'picks': f.get('picks') or {}, 'tickets': list(f.get('tickets') or []) + list(f.get('ana') or []),
        'comment': f.get('comment', ''),
    }


def build_meta(data_dir, date_iso):
    venues = {}
    races = []
    fetched_all = []
    for fn in sorted(glob.glob(f'{data_dir}/*.json')):
        if not re.fullmatch(r'\d{2}\.json', os.path.basename(fn)):
            continue
        d = json.load(open(fn, encoding='utf-8'))
        if str(d.get('date')) != str(date_iso):
            continue
        j = d['jcd']
        venues[j] = _venue_meta_from_data(d)
        fr = _featured_from_data(d)
        if fr:
            races.append(fr)
        if d.get('fetched'):
            fetched_all.append(str(d['fetched']))
    races.sort(key=lambda r: (r.get('time') or '', r['jcd']))
    label, dot, wd = date_label(date_iso)
    fmin = min(fetched_all) if fetched_all else ''
    fmax = max(fetched_all) if fetched_all else ''
    raw = fmin if fmin == fmax else (f'{fmin}〜{fmax[11:]}' if fmin and fmax and fmin[:10] == fmax[:10] else f'{fmin}〜{fmax}')
    fetched_label = ''
    if fmax:
        m = re.search(r'(\d{4})/(\d{1,2})/(\d{1,2})\s*(\d{1,2}:\d{2})', fmax)
        if m:
            fetched_label = f'{m.group(1)}年{int(m.group(2))}月{int(m.group(3))}日 {m.group(4)}時点'
    return {
        'date': date_iso, 'dateLabel': label, 'dateDot': dot, 'weekday': wd,
        'fetched': fetched_label, 'fetchedRaw': raw,
        'venues': venues, 'races': races,
    }


def archive_prev_day(new_date=None, data_dir=DATA_DIR, verbose=True):
    """data/{jcd}.json が new_date と違う日付（前日など）なら data/archive/{その日}/ に退避する。

    戻り値: 退避した date（無ければ None）。
    """
    dates = {}
    for fn in sorted(glob.glob(f'{data_dir}/*.json')):
        if not re.fullmatch(r'\d{2}\.json', os.path.basename(fn)):
            continue
        try:
            d = json.load(open(fn, encoding='utf-8'))
        except Exception:
            continue
        dt = str(d.get('date') or '')
        if dt:
            dates[dt] = dates.get(dt, 0) + 1
    if not dates:
        return None
    # 最も新しい日付（= いま data/ に入っている日）
    cur = max(dates.keys())
    if new_date and cur == new_date:
        return None
    ad = f'{ARCHIVE_ROOT}/{cur}'
    os.makedirs(ad, exist_ok=True)
    n = 0
    for fn in sorted(glob.glob(f'{data_dir}/*.json')):
        if not re.fullmatch(r'\d{2}\.json', os.path.basename(fn)):
            continue
        d = json.load(open(fn, encoding='utf-8'))
        if str(d.get('date')) != cur:
            continue
        shutil.copy(fn, f'{ad}/{os.path.basename(fn)}')
        n += 1
    for fn_extra, key in (('results.json', 'date'), ('odds.json', 'date'), ('value_races.json', 'date'), ('tilt_races.json', 'date')):
        rp = f'{data_dir}/{fn_extra}'
        if os.path.exists(rp):
            try:
                r = json.load(open(rp, encoding='utf-8'))
                if str(r.get(key)) == cur:
                    shutil.copy(rp, f'{ad}/{fn_extra}')
            except Exception:
                pass
    meta = build_meta(ad, cur)
    json.dump(meta, open(f'{ad}/meta.json', 'w', encoding='utf-8'), ensure_ascii=False)
    if verbose:
        print(f'archived {cur} -> {ad} ({n} venues, {len(meta["races"])} featured)')
    return cur


if __name__ == '__main__':
    import sys
    nd = sys.argv[1] if len(sys.argv) > 1 else None
    print(archive_prev_day(nd))
