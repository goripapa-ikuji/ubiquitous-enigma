# 競艇ペガサス 完全自動更新（GitHub Actions・クレジット0円）

`python3 boatrace/scripts/auto/daily_update.py` が毎日の取得〜ビルド〜本番反映を全部行います（Python標準ライブラリのみ・外部APIキー不要・クレジット消費0）。

## スケジュール（JST）

| 時刻 | モード | 内容 |
|---|---|---|
| 22:30 | `build` | 翌日開催分を公式ページから取得し、厳選10R自動選定→ data/{jcd}.json → index.html / 前日アーカイブ / history.json 更新 |
| 23:00 / 23:30 / 00:00 / 06:30 | `build` | リトライ保険。対象日データが未生成のときだけ実行（生成済みなら公式 index と照合して即 skip） |
| 07:30 | `refresh` | 当日の公式ページを取り直して再ビルド（中止・順延の反映・最終確定）＋ fetch_results.py で中止状況を results.json へ |

## いまの起動経路（2026-12-27〜）

GitHub App に `workflows` 権限が無く `.github/workflows/` へ新規ファイルを push できない（403）ため、
**既存の `update_boatrace_results.yml` に同乗**する形で動きます:

1. Cloudflare Worker（`boatrace/worker.js` の `scheduled` → `inDispatchWindow`）が 10分おき cron で
   夜間/早朝スロット（22:30・23:00・23:30・00:00・06:30・07:30 JST）にも `update_boatrace_results.yml` を `workflow_dispatch`。
2. `update_boatrace_results.yml` は `boatrace/scripts/fetch_results.py` を実行する。
3. `fetch_results.py` の先頭フック `daily_auto_slot()` が上記スロットのときだけ `boatrace/scripts/auto/daily_update.py` の `run(mode, hook=True)` を呼び、成果物を `git add` する。
4. 続く既存の「Commit and push if changed」ステップがまとめてコミット・push → Cloudflare Pages（boat-pegasus）へ自動デプロイ。

## workflows 権限が付いた場合

`boatrace/scripts/auto/workflows/` にある次の2ファイルを `.github/workflows/` へコピーすれば、
既存ワークフローに依存しない独立した定時ワークフローとしても動きます（併用しても daily_update の
生成済みチェックで二重実行しません）。

- `boatrace_night_build.yml` … 22:30 JST（`30 13 * * *`）＋ 23:00 / 23:30 / 00:00 / 06:30 JST リトライ
- `boatrace_morning_refresh.yml` … 07:30 JST（`30 22 * * *`）朝更新

## 自動化の要素

- `fetch_pages.py` … index / raceindex / racelist×12 / stadium / 全出走選手の期別成績 / 厳選10R候補のコース別成績 を取得
- `model.py` … 予想モデル（1着確率 p・上位4艇 picks・3連単上位5点 tickets）
- `build_featured.py` … 厳選10Rを動的に選定（ドリーム戦・一般・top>0.78 を除外し strength+top 上位10）→ `data.json`
- `build_data_plus.py` / `build_venue_data.py` … 日付・会場を index ページから動的取得（ハードコードなし）
- `make_template_all.py` / `build_site_all.py` … テンプレート生成・index.html・前日アーカイブ・kimarite サブセット同期・results/value_races リセット
- `assets/` … `template_tab.html` / `all_script.js` / `water_base.json` / `kimarite_venue.json.gz`（全会場×4期間マスター）/ `recent10_1y.json.gz`
- `daily_update.py` … 上記を順に実行し、`data/history.json`（無料予想の通算成績）をアーカイブから再集計

テスト実行（ローカル・ネットワーク取得なし）: `PEGASUS_HD=20261227 PEGASUS_DATE=2026-12-27 PEGASUS_PAGES=... python3 boatrace/scripts/auto/build_featured.py` など各スクリプト単体も実行可。
