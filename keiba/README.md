# 競馬ペガサス（JRA 中央 ＋ NAR 地方）

競艇ペガサス（漆黒×シャンパンゴールド）の姉妹サイト。競馬版は**ミッドナイトネイビー×メタリックブルー**のサファイアVIPカードUIで、中央競馬（JRA）と地方競馬（NAR）の公式出走データ・厳選5点無料予想・PGcoinエア馬券シミュレーションを提供します（枠番公式8色と1〜3着ハイライトは視認性優先でそのまま）。

- 公開URL: https://goripapa-ikuji.github.io/ubiquitous-enigma/keiba/
- 完全無料のシミュレーション（実際の投票・金銭とは無関係）／誇大表現なし

## 構成

```
keiba/
├── index.html            本体（データ埋め込み済み・単体で動作）
├── assets/               ペガサス紋章・favicon・アプリアイコン
├── data/
│   └── results.json      結果・払戻（15分おき自動更新用。index.htmlが起動時に読み込んで自動マージ）
└── scripts/
    └── fetch_results.py  結果取得スクリプト（netkeiba公開結果ページ → data/results.json）
```

## 収録データ（ビルド時）

- 2026/12/25（金）地方競馬（NAR）4場 47R: 浦和・大井・金沢・名古屋
- 2026/12/26（土）JRA 2場 24R: 中山・阪神 ／ NAR 3場 36R: 水沢・高知・佐賀
- 2026/12/27（日）JRA 2場 24R: 中山（有馬記念 G1）・阪神 ／ NAR 3場 33R: 水沢・金沢・佐賀
- 合計 14場 164レース（重賞: ホープフルS G1・阪神C G2・中山大障害 J・G1・有馬記念 G1 ほか）
- 厳選予想: 重賞・各場メイン（11R）中心 18レース（3連単/3連複/馬連/単勝の厳選5点＋3行解説）
- 出典: netkeiba 公開ページ（出馬表・馬柱5走・結果・払戻）を取得・加工
- 12/27 JRAの一部レースなど枠番・馬番が抽選前のレース（23R）は、出馬表の並び順に仮番号（1〜）を振って表示し、枠番は「—」＋注記で表示

## 結果の自動更新（15分おき）

`index.html` は読み込み時に `./data/results.json` を fetch し、未反映レースに結果があれば自動マージ→PGcoin自動精算します（HTMLの再ビルド不要）。

```bash
# 全開催日（12/25〜12/27）の確定分を取得
python3 scripts/fetch_results.py

# 日付を指定
python3 scripts/fetch_results.py --dates 20261225
```

cron 例（15分おき）:
```
*/15 * * * * cd /path/to/keiba && python3 scripts/fetch_results.py >> /tmp/keiba_results.log 2>&1 && git add data/results.json && git commit -m "Keiba: update race results" && git push
```

Cloudflare Workers 移植時は `scripts/fetch_results.py` の `parse_result()` / `race_ids_for_date()` をそのまま JS に移植し、KV に `results.json` を保存する構成にできます。

## フロントエンド仕様

- メインタブ: 全場データ ／ 無料予想 ／ 遊び方・用語 ／ 戦績・照会
- 全場データ: フィルターピル `すべて｜JRA（中央）｜地方（NAR）`、開催場タイル（タップで直近レースへ）、1R〜12Rピル、発走カウントダウン
- 出走表: 枠番公式8色（1白・2黒・3赤・4青・5黄・6緑・7橙・8桃）、馬番・印（◎○▲△☆）・馬名・性齢・斤量・騎手・人気/単勝オッズ・脚質・近走・馬体重。確定レースは1〜3着ハイライト＋払戻表示
- エア馬券: 3連単（1着/2着/3着 縦並びフォーメーション・最大18頭）／馬連／3連複／単勝／複勝、1点100 PGcoin〜、金額チップ（100・1,000・10,000・全ツッパ）、厳選5点ワンタップ投票
- 厳選予想: 3連単/3連複/馬連/単勝・複勝の5点切替、なぜこの5点？（3行解説）、印一覧、「無料予想でチャレンジ！」1タップバー
- 遊び方・用語: 遊び方4ステップ、券種解説、競馬用語ミニ辞典22語
- VIP PEGASUS CARD: 残高1,000,000 PGcoin、カード縮小トグル、カード名義変更、戦績・投票照会（投票履歴・自動精算・残高1,000未満で1日1回復活ボーナス+100,000）
- localStorage キー（競艇ペガサスと独立）: `keiba_pegasus_v1_balance` / `keiba_pegasus_v1_bets` / `keiba_pegasus_v1_nick` / `keiba_pegasus_v1_bonus_date` / `keiba_pegasus_vip_compact_v1`
- アイコンは全て自作SVG（絵文字なし）、レスポンシブ（360/390/1280px 横はみ出し0）
- テーマ: ミッドナイトネイビー `#050a14`／`#081121`／`#0a1428` × メタリックブルー `#4DA3FF`・`#7CC4FF`・`#2B7FFF`・アイスホワイト `#EAF5FF`。VIPカードはサファイアネイビー＋プラチナ／アイスブルーの極細ヘアライン、ペガサス紋章・faviconも青系にレカラー済み

## 再ビルド手順（制作側）

制作ソースは `work/keiba/` にあります。

```bash
cd work/keiba
python3 fetch_data.py            # 出走表・馬柱・結果を取得 → races.json
python3 build_site.py            # 印・スコア・厳選5点・3行解説を算出 → site/index.html, site/data/results.json
# site/ を github-pages/goripapa-ikuji.github.io/keiba/ へコピーして commit/push
```

## 免責

※本サイトは無料のシミュレーション（PGcoin）です。実際のお金・公営投票とは無関係の独自コンテンツで、的中を保証するものではありません。掲載データは公開情報をもとにした参考値であり、正式な情報は JRA・各地方競馬主催者の公式発表をご確認ください。
