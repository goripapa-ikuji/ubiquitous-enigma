"""Create template_all.html = latest template_tab.html (font-boosted) + multi-tab UI (全場データ / ピックアップ / 無料予想 / VIPルーム / 水面 ほか).

tab structure:
  1. 🏁 全場データ   … 24場グリッド + 1R〜12R（180レース）閲覧タブ（初期表示）
  2. 🎯 無料予想 10R … 厳選10レース即ジャンプ + 累計的中率・平買い回収率枠 + 予想カード
  3. 🌊 水面データ   … 15場水面ランキング＆ガイド
The two race areas (data-view="all" / data-view="free") are driven by all_script.js.
"""
import re

import os as _os
_A = _os.path.dirname(_os.path.abspath(__file__))
_W = _os.environ.get('PEGASUS_WORK', '/tmp/boatrace_work')
SRC = _os.environ.get('PEGASUS_TPL_TAB', _os.path.join(_A, 'assets', 'template_tab.html'))
DST = _os.environ.get('PEGASUS_TPL_ALL', _os.path.join(_W, 'template_all.html'))
JS = _os.environ.get('PEGASUS_JS_SRC', _os.path.join(_A, 'assets', 'all_script.js'))

t = open(SRC, encoding='utf-8').read()
# 2026-12-26: ヒーロー最上部の日付を動的化（JSで現在JST日付に更新）＋場数プレースホルダ／main直下に日付切替ピル
t = t.replace('<p class="hero-eyebrow"><b>{{DATE_DOT}} FRI</b><i></i><span>年末開催 ・ 全15場</span></p>', '<p class="hero-eyebrow"><b id="hero-date">{{DATE_DOT_EN}}</b></p>')
# 2026-12-27 深夜: 日付切替バーは「8タブの上」へ移動（{{DAY_SWITCH}} は anchor_nav 直前に挿入。main直下は廃止）
js = open(JS, encoding='utf-8').read()

# 0) brand: {{BRAND}} プレースホルダを 競艇データバンク ペガサス に解決＋ 100%オリジナル SVGアイコン定義
BRAND = '競艇データバンク ペガサス'
t = t.replace('{{BRAND}}', BRAND)

import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pegasus_icons import IC, svg as _svg, EMOJI_MAP

# 0.5) head: favicon (pegasus emblem) + OGP/Twitter meta
head_old = '<meta name="theme-color" content="#090B10">'
assert head_old in t, 'theme-color meta not found'
head_new = head_old + '''
<link rel="icon" type="image/png" sizes="32x32" href="./assets/favicon-32.png">
<link rel="icon" type="image/png" sizes="16x16" href="./assets/favicon-16.png">
<link rel="icon" type="image/png" sizes="192x192" href="./assets/icon-192.png">
<link rel="apple-touch-icon" sizes="180x180" href="./assets/apple-touch-icon.png">
<meta property="og:type" content="website">
<meta property="og:site_name" content="競艇データバンク ペガサス">
<meta property="og:title" content="競艇データバンク ペガサス【β版】｜全国24会場の水面データ・展示前付リアルタイム検知・バーチャルベット（DBペガサス）｜本日の競艇予想 全15場180レース出走表＋厳選10R無料予想">
<meta property="og:description" content="競艇データバンク ペガサス【β版】は、全15場180Rの公式出走表と厳選10R無料予想を掲載。全国24会場の水面データ、展示前付リアルタイム検知、PGcoinのバーチャルベット（無料の仮想シミュレーション・換金なし）も。">
<meta property="og:url" content="https://boat-pegasus.pages.dev/">
<meta property="og:image" content="https://boat-pegasus.pages.dev/assets/og_boat_pegasus.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="競艇データバンク ペガサス 金箔押しエンブレム（漆黒の黒大理石×シャンパンゴールド）">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="競艇データバンク ペガサス【β版】｜展示前付リアルタイム検知・全国24会場の水面データ・バーチャルベット（DBペガサス）">
<meta name="twitter:description" content="全15場180Rの公式出走表と厳選10R無料予想。展示前付リアルタイム検知・全国24会場の水面データ・PGcoinバーチャルベット（無料の仮想シミュレーション・換金なし）も。">
<meta name="twitter:image" content="https://boat-pegasus.pages.dev/assets/og_boat_pegasus.png">
<meta name="twitter:image:alt" content="競艇データバンク ペガサス 金箔押しエンブレム（漆黒の黒大理石×シャンパンゴールド）">
'''
t = t.replace(head_old, head_new, 1)

# 2.1) 構造化データ JSON-LD（WebSite + FAQPage）: 実行スクリプトではないため CSP script-src 'unsafe-inline' 内で問題なし
import json as _json
_LD_WEBSITE = {
    "@context": "https://schema.org", "@type": "WebSite",
    "name": "競艇データバンク ペガサス",
    "alternateName": "DBペガサス",
    "url": "https://boat-pegasus.pages.dev/",
    "inLanguage": "ja",
    "description": "全国24会場の水面データ・展示前付リアルタイム検知・PGcoinバーチャルベットを備えた競艇（ボートレース）データバンク。全レースの出走表と厳選10Rの無料予想を掲載。",
}
_LD_FAQ = {
    "@context": "https://schema.org", "@type": "FAQPage",
    "mainEntity": [
        {"@type": "Question", "name": "展示前付アラートとは？",
         "acceptedAnswer": {"@type": "Answer", "text": "ボートレース公式のスタート展示で、進入が枠なり（1・2・3・4・5・6）から1艇でもズレたレースを自動で検知して「緊急前付レース」として知らせる機能です。展示の進入はレース直前の情報で、本番の進入が変わることもあります。"}},
        {"@type": "Question", "name": "水面データとは？",
         "acceptedAnswer": {"@type": "Answer", "text": "会場ごとの水面のクセを、決まり手（逃げ・まくり・差し）や1コースの強さなどの実データでまとめたデータです。全国24会場の傾向を比較して、コース取りや展開を考える参考にできます。"}},
        {"@type": "Question", "name": "バーチャルベット・PGcoinとは？",
         "acceptedAnswer": {"@type": "Answer", "text": "実際のお金は使わず、最初に配られる100万PGcoinの仮想コインで3連単の買い目や資金配分をシミュレーションできる無料の仮想ゲームです。的中すると配当に応じたPGcoinが増え、週間ランキングにも参加できます。"}},
        {"@type": "Question", "name": "現金への換金はありますか？",
         "acceptedAnswer": {"@type": "Answer", "text": "ありません。当サイトは完全な仮想ゲーム（無料シミュレーション）で、舟券の販売・購入・換金は一切行いません。PGcoinは現金や他のポイントに換金できません。"}},
        {"@type": "Question", "name": "緊急・妙味レースとは？",
         "acceptedAnswer": {"@type": "Answer", "text": "6R以降のレースから、出走表データをもとに独自に算出した予想確率が12%以上のレースを厳選し、公式オッズ30倍以上で期待値の高い妙味な買い目を「妙味2点のみ」（1点のときは2・3着折り返しで補充）で表示する機能です。的中率は追わず、あくまで2点ベットで期待値を狙うコーナーです。予想であり的中を保証するものではありません。"}},
    ],
}
# 2027-01-02: Google AdSense 確認用コード（publisher ID: pub-4036052249480953）。<head>内に1回だけ入れる。
#   広告ユニット（<ins class="adsbygoogle">）は審査通過後に別途追加する（今は確認用スクリプトのみ）。
ADSENSE_HEAD = '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-4036052249480953" crossorigin="anonymous"></script>\n'
_LD_SCRIPTS = ('<script type="application/ld+json">' + _json.dumps(_LD_WEBSITE, ensure_ascii=False, separators=(',', ':')) + '</script>\n'
               + '<script type="application/ld+json">' + _json.dumps(_LD_FAQ, ensure_ascii=False, separators=(',', ':')) + '</script>\n')
t = t.replace('</head>', _LD_SCRIPTS + ADSENSE_HEAD + '</head>', 1)

# 0.55) viewport: iPhone Safari のピンチズーム・自動ズームを禁止
vp_old = '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">'
assert vp_old in t, 'viewport meta not found'
t = t.replace(vp_old, '<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no, viewport-fit=cover">', 1)

# 0.6) header logo: pegasus emblem image (assets/pegasus_icon_128.png)
m_brand = re.search(r'<span class="brand-mark" aria-hidden="true">\s*<svg.*?</svg>\s*</span>', t, re.S)
assert m_brand, 'brand-mark not found'
t = t.replace(m_brand.group(0), '<span class="brand-mark brand-logo-wrap" aria-hidden="true"><img class="brand-logo brand-ic" src="./assets/brand_boat_pegasus.png?v=20261226" alt="" width="48" height="48"></span>')

# 0.65) header brand: 上に小さく「競艇データバンク」／下に大きく金文字「ペガサス」＋「β版」バッジ
_bs_old = '<span class="brand-name">競艇データバンク ペガサス</span>'
assert _bs_old in t, 'brand-name stack anchor not found'
_bs_new = '<span class="brand-stack"><span class="brand-top">競艇データバンク</span><span class="brand-bot"><span class="brand-name">PEGASUS</span><span class="brand-beta" aria-label="β版">β版</span></span><span class="brand-clock" id="topbar-clock" aria-label="現在の日付と時刻"><span class="bc-date" id="topbar-clock-date">—</span><span class="bc-time" id="topbar-clock-time">--:--</span></span></span>'
t = t.replace(_bs_old, _bs_new, 1)

# 0.7) sticky topbar: 残高ピル（data-pg-bal で pgRenderAll がリアルタイム更新）
old_top = '<span class="topbar-date">{{DATE_DOT}} ・ 取得 {{FETCHED}}</span>'
assert old_top in t, 'topbar-date not found'
new_top = old_top + '\n    <div class="topbar-rt"><button type="button" class="topbar-bal" id="topbar-bal" data-pg-scroll="vip" aria-label="残高を確認して VIP PEGASUS CARD へ移動"><span class="tb-k">利用可能額</span><b data-pg-bal>1,000,000</b><small>PGcoin</small></button><button type="button" class="topbar-nick" id="topbar-nick" data-topbar-nick="1" aria-label="カード名義 未設定（タップで名前を登録）"><span class="tbn-p" aria-hidden="true">VIP・</span><b id="topbar-nick-name">名前を登録</b></button></div>'
t = t.replace(old_top, new_top, 1)

t = t.replace('<meta name="description" content="2026年12月25日開催の競艇（ボートレース）', '<meta name="description" content="競艇データバンク ペガサス｜2026年12月25日開催の競艇（ボートレース）')

# 1) title / description
old_title = re.search(r'<title>.*?</title>', t, re.S).group(0)
t = t.replace(old_title, '<title>競艇データバンク ペガサス【β版】｜全国24会場の水面データ・展示前付リアルタイム検知・バーチャルベット（DBペガサス）｜本日の競艇予想 全15場180レース出走表＋厳選10R無料予想（2026年12月25日）</title>')
old_desc = re.search(r'<meta name="description" content="[^"]*">', t, re.S).group(0)
t = t.replace(old_desc, '<meta name="description" content="競艇データバンク ペガサス【β版】は、2026年12月25日開催の競艇（ボートレース）全15場・1R〜12R（全180レース）の公式出走表を、6艇横並びボートカラー表・勝率ST比較・モーター比較・今節成績でアプリ風タブUIで掲載。全国24会場の水面データ、展示前付リアルタイム検知、PGcoinのバーチャルベット（無料の仮想シミュレーション・換金なし）、厳選10レースの無料予想（王道3点＋穴・波乱2点・ヒートマップ・スリット隊形）も。">')

# 1.5) hero heading / subcopy (PREMIUM EDITION ヒーロー, 独自モデル表記) + hero image cache-bust
old_h1 = re.search(r'<h1>本日の無料競艇予想.*?</h1>', t, re.S)
assert old_h1, 'hero h1 not found'
PV_COUNTER_HTML = '''<div class="pv-counter" id="pv-counter" role="group" aria-label="アクセスカウンター（今日・累計）">
        <span class="pv-ic" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M1.8 12S5.6 5.2 12 5.2 22.2 12 22.2 12 18.4 18.8 12 18.8 1.8 12 1.8 12Z"/><circle cx="12" cy="12" r="3.1"/></svg></span>
        <span class="pv-cell"><span class="pv-k">今日</span><span class="pv-v" id="pv-today">—</span></span>
        <span class="pv-bar" aria-hidden="true"></span>
        <span class="pv-cell"><span class="pv-k">累計</span><span class="pv-v" id="pv-total">—</span></span>
      </div>'''
new_h1 = '''<p class="hero-brand"><span class="hb-main">PEGASUS DATA BANK</span><span class="hb-dash" aria-hidden="true">—</span><span class="hb-ed">PREMIUM EDITION</span></p>
    <div class="hero-title-row">
      <h1><span class="h1-seg">競艇データ ×</span><span class="h1-seg">バーチャルベット</span></h1>
    </div>
    <p class="hero-sub"><span class="hs-seg">全場データ × 無料予想 × 100万コインで<b>バーチャルベット</b>！</span><span class="hs-seg">高密度データで分析して、ランキング1位を目指せ。</span></p>'''
t = t.replace(old_h1.group(0), new_h1)
t = t.replace('url("./img/hero-boat.jpg")', 'url("./img/hero-boat.jpg?v=20261227a")')
t = t.replace('aria-label="漆黒のナイター水面を黄金の水しぶきと共に走る競艇ボート"', 'aria-label="漆黒のシルクに純金箔の光の波紋が走るラグジュアリーなVIP背景"')

# 1.6) hero watermark（100%自作インラインSVGラインアート透かし）＋金箔押し風エンブレムスタンプ
HERO_WM_BOAT = """<svg class="hero-wm-svg" viewBox="0 0 360 200" preserveAspectRatio="xMaxYMid meet" fill="none" aria-hidden="true" focusable="false">
  <g stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
    <path d="M84 106 C130 96 196 92 246 94 C286 96 318 104 338 114 C324 125 296 132 262 134 L122 134 C102 134 88 124 80 112 C79 109 81 107 84 106 Z"/>
    <path d="M92 116 C150 124 238 124 324 114"/>
    <path d="M146 101 C180 97 214 96 246 98"/>
    <path d="M174 96 L177 108 L229 108 L234 95"/>
    <path d="M60 96 C60 104 66 108 74 108 L86 108 L86 76 L70 76 C63 76 60 82 60 90 Z"/>
    <path d="M68 108 L66 128"/>
    <path d="M58 132 L80 132"/>
    <path d="M92 92 C112 86 128 84 142 84"/>
  </g>
  <g stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
    <circle cx="204" cy="77" r="11"/>
    <path d="M196 76 Q204 72 213 76"/>
    <path d="M188 100 C188 92 192 85 199 82"/>
    <path d="M210 86 C218 89 226 92 232 96"/>
    <ellipse cx="235" cy="97" rx="5.5" ry="2.6"/>
  </g>
  <g stroke="currentColor" stroke-width="1.8" stroke-linecap="round">
    <path d="M338 114 C346 106 351 94 350 80"/>
    <path d="M342 120 C352 112 358 100 359 86"/>
    <path d="M328 118 C336 110 340 100 338 90"/>
    <path d="M64 140 C42 140 20 128 8 110"/>
    <path d="M56 134 C38 128 22 114 14 96"/>
    <path d="M120 138 C146 146 182 146 208 138"/>
    <path d="M6 152 q13 -7 26 0 t26 0 t26 0 t26 0 t26 0 t26 0 t26 0 t26 0 t26 0 t26 0 t26 0 t26 0 t26 0"/>
    <path d="M26 166 q13 7 26 0 t26 0 t26 0 t26 0 t26 0 t26 0 t26 0 t26 0 t26 0 t26 0 t26 0 t26 0"/>
  </g>
  <g fill="currentColor" stroke="none">
    <circle cx="344" cy="72" r="2"/><circle cx="352" cy="66" r="1.6"/><circle cx="357" cy="76" r="1.3"/><circle cx="334" cy="70" r="1.4"/><circle cx="350" cy="90" r="1.8"/>
    <circle cx="40" cy="102" r="2.2"/><circle cx="24" cy="108" r="1.6"/><circle cx="48" cy="94" r="1.5"/><circle cx="18" cy="120" r="1.4"/><circle cx="30" cy="126" r="1.8"/><circle cx="54" cy="118" r="1.3"/>
  </g>
</svg>"""
HERO_SEAL_BOAT = """<svg class="hero-seal" viewBox="0 0 120 120" role="img" aria-label="PEGASUS DATA BANK 金箔エンブレムスタンプ">
  <defs>
    <linearGradient id="hsGradBoat" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#fff6d2"/><stop offset=".22" stop-color="#e9cb6c"/><stop offset=".46" stop-color="#b08326"/><stop offset=".68" stop-color="#f4de95"/><stop offset=".86" stop-color="#c79b34"/><stop offset="1" stop-color="#8f6a12"/>
    </linearGradient>
    <path id="hsArcTopBoat" d="M 23 61 A 37 37 0 0 1 97 61"/>
    <path id="hsArcBotBoat" d="M 23 61 A 37 37 0 0 0 97 61"/>
  </defs>
  <circle cx="60" cy="60" r="56" fill="none" stroke="url(#hsGradBoat)" stroke-width="2.6"/>
  <circle cx="60" cy="60" r="50.5" fill="none" stroke="url(#hsGradBoat)" stroke-width="1.1"/>
  <circle cx="60" cy="60" r="46.5" fill="none" stroke="url(#hsGradBoat)" stroke-width=".8" stroke-dasharray=".8 3"/>
  <text fill="url(#hsGradBoat)" font-size="8.6" font-weight="700" letter-spacing="1.2"><textPath href="#hsArcTopBoat" startOffset="50%" text-anchor="middle">KYOTEI PEGASUS</textPath></text>
  <text fill="url(#hsGradBoat)" font-size="7.5" font-weight="700" letter-spacing="1.4"><textPath href="#hsArcBotBoat" startOffset="50%" text-anchor="middle">DATA BANK</textPath></text>
  <path d="M60 42 L63.2 56.8 L78 60 L63.2 63.2 L60 78 L56.8 63.2 L42 60 L56.8 56.8 Z" fill="url(#hsGradBoat)"/>
  <path d="M27 60 l3.4 -3.4 l3.4 3.4 l-3.4 3.4 z" fill="url(#hsGradBoat)"/>
  <path d="M86 60 l3.4 -3.4 l3.4 3.4 l-3.4 3.4 z" fill="url(#hsGradBoat)"/>
</svg>"""
_wm_anchor = '<div class="hero-bg" role="img" aria-label="漆黒のシルクに純金箔の光の波紋が走るラグジュアリーなVIP背景"></div>\n  <div class="hero-in">'
assert _wm_anchor in t, 'hero wm anchor not found'
t = t.replace(_wm_anchor, '<div class="hero-bg" role="img" aria-label="漆黒のシルクに純金箔の光の波紋が走るラグジュアリーなVIP背景"></div>\n  <div class="hero-wm" aria-hidden="true">' + HERO_WM_BOAT + '</div>\n  <div class="hero-in">\n    ' + HERO_SEAL_BOAT, 1)

# 2) hero chips（高級バッジ4個: 場開催 / レース / 優勝戦 / 無料予想）
t = t.replace('      <li><b>15</b>場開催</li>\n      <li><b>{{N_YUSHO}}</b>優勝戦</li>',
              '      <li><b>15</b>場開催</li>\n      <li><b>180</b>レース</li>\n      <li><b>{{N_YUSHO}}</b>優勝戦</li>')
t = t.replace('      <li><b>10</b>R無料予想</li>\n      <li><b>15</b>場水面データ</li>', '      <li><b>10</b>R無料予想</li>')
t = t.replace('    <ul class="hero-chips">\n      <li><b>15</b>場開催</li>', '    <ul class="hero-chips">\n      <li class="hc-label">{{HC_LABEL}}</li>\n      <li><b>15</b>場開催</li>', 1)

# 2.5) 2026-12-28: スリムヒーロー化。下半分に「ペガサスの想い＋🪙 無料で競艇対戦！PGcoinバーチャルベット（所持コイン＋今すぐベット）」を1枚のコンパクトブロックに統合
# 2026-12-29: ユーザーFBで「0円で」→「無料で」、生々しい金額表現を外したキャッチコピーへ刷新
t = t.replace('<section class="hero" id="top">', '<section class="hero hero-slim" id="top">', 1)
HERO_VBET = '''    <div class="hero-vbet" id="hero-vbet" role="region" aria-label="PGcoin バーチャルベット（無料で競艇対戦）">
      <div class="hv-head">
        <span class="hv-coin" aria-hidden="true">🪙</span>
        <b class="hv-title">無料で競艇対戦！<span class="hv-ts">PGcoinバーチャルベット</span></b>
      </div>
      <p class="hv-mission"><span class="hv-m1">データで読み解き、無料で腕試し。</span><span class="hv-m2">誰もが純粋に熱くなれる、ユーザー本位の競艇支援サイト。</span></p>
      <div class="hv-info">
        <span class="hv-bal"><span class="hv-bk">所持</span><b data-pg-bal>1,000,000</b><small>PGcoin</small></span>
        <span class="hv-dot" aria-hidden="true">・</span>
        <span class="hv-note">残高0でもフリープレイで遊び放題</span>
      </div>
      <button type="button" class="hv-go" id="hv-go" data-hv-bet="1">直近のレースで今すぐバーチャルベット <i aria-hidden="true">→</i></button>
      <button type="button" class="hv-sub" id="hv-vip" data-hv-vip="1"><span class="hv-sub-ic" aria-hidden="true">💳</span>VIPカード・名前登録 / 収支 <i aria-hidden="true">→</i></button>
    </div>'''
_m_hchips = re.search(r'    <ul class="hero-chips">.*?</ul>', t, re.S)
assert _m_hchips, 'hero chips block not found'
t = t.replace(_m_hchips.group(0), _m_hchips.group(0) + '\n' + HERO_VBET, 1)

# 2.6) 2026-12-29: スリムヒーロー豪華純金ブラッシュアップ用の装飾マークアップ
#   - 四隅金箔オーナメント付きダブルフレーム（.hero-lux-frame）
#   - 見出し右横の金箔ペガサス紋章メダル（.hero-lux-crest）
_lux_bg_anchor = '</div>\n  <div class="hero-wm" aria-hidden="true">'
assert _lux_bg_anchor in t, 'hero lux bg anchor not found'
t = t.replace(_lux_bg_anchor, '</div>\n  <div class="hero-lux-frame" aria-hidden="true"><i class="hlc hlc-tl"></i><i class="hlc hlc-tr"></i><i class="hlc hlc-bl"></i><i class="hlc hlc-br"></i></div>\n  <div class="hero-wm" aria-hidden="true">', 1)
_lux_h1_anchor = '<h1><span class="h1-seg">競艇データ ×</span><span class="h1-seg">バーチャルベット</span></h1>\n    </div>'
assert _lux_h1_anchor in t, 'hero lux h1 anchor not found'
t = t.replace(_lux_h1_anchor, '<h1><span class="h1-seg">競艇データ ×</span><span class="h1-seg">バーチャルベット</span></h1>\n      <span class="hero-lux-crest" aria-hidden="true"><img src="./assets/brand_boat_pegasus.png?v=20261229" alt="" width="40" height="40" decoding="async"></span>\n    </div>', 1)

# 3) main tab bar -> 4 tabs (default: ALL / 全場データ)
old_nav = re.search(r'<div class="wrap mtab-in" role="tablist">.*?\n  </div>\n</nav>', t, re.S)
assert old_nav, 'mtab-in not found'
new_nav = '''<div class="wrap mtab-in" role="tablist" aria-label="メインメニュー">
    <button type="button" class="mtab is-active" data-maintab="all" role="tab" aria-selected="true"><i class="mtab-ic" aria-hidden="true">@@IC_FLAG@@</i>全場データ</button>
    <button type="button" class="mtab mtab-evr" data-maintab="evr" role="tab" aria-selected="false" aria-controls="panel-evr"><i class="mtab-ic mtab-ic-l" aria-hidden="true">@@IC_PATROL@@</i>緊急妙味R<i class="mtab-ic mtab-ic-r" aria-hidden="true">@@IC_PATROL@@</i></button>
    <button type="button" class="mtab mtab-mae" data-maintab="mae" role="tab" aria-selected="false" aria-controls="panel-mae"><i class="mtab-ic mtab-ic-l" aria-hidden="true">@@IC_PATROL@@</i>緊急前付R<i class="mtab-ic mtab-ic-r" aria-hidden="true">@@IC_PATROL@@</i></button>
    <button type="button" class="mtab mtab-tilt" data-maintab="tilt" role="tab" aria-selected="false" aria-controls="panel-tilt"><i class="mtab-ic mtab-ic-l" aria-hidden="true">@@IC_PATROL@@</i>緊急チルトR<i class="mtab-ic mtab-ic-r" aria-hidden="true">@@IC_PATROL@@</i></button>
    <button type="button" class="mtab" data-maintab="pick" role="tab" aria-selected="false" aria-controls="panel-pick"><i class="mtab-ic" aria-hidden="true">@@IC_STAR@@</i>ピックアップ</button>
    <button type="button" class="mtab" data-maintab="free" role="tab" aria-selected="false" aria-controls="panel-free"><i class="mtab-ic" aria-hidden="true">@@IC_TARGET@@</i>無料予想</button>
    <button type="button" class="mtab mtab-pgcoin" data-maintab="vip" role="tab" aria-selected="false" aria-controls="panel-vip" aria-label="PGcoin VIPルーム"><i class="mtab-ic" aria-hidden="true">@@IC_VIP@@</i><span class="mtab-2l"><span class="mtab-2l-top">PGcoin</span><span class="mtab-2l-bot">VIPルーム</span></span></button>
    <button type="button" class="mtab mtab-pgrank mtab-pgcoin" data-maintab="rank" role="tab" aria-selected="false" aria-controls="panel-rank" aria-label="PGcoin 収支・順位"><i class="mtab-ic" aria-hidden="true">@@IC_TROPHY@@</i><span class="mtab-2l"><span class="mtab-2l-top">PGcoin</span><span class="mtab-2l-bot">収支・順位</span></span></button>
  </div>
</nav>
  <button type="button" class="evr-banner" id="evr-banner" data-evr-banner="1" hidden aria-label="緊急・妙味レースへ今すぐ見る"><span class="evr-ban-badge"><span class="evr-banner-siren evr-ban-lamp" aria-hidden="true">@@IC_PATROL@@</span><span class="evr-ban-k">緊急</span><span class="evr-banner-siren evr-ban-lamp" aria-hidden="true">@@IC_PATROL@@</span></span><span class="evr-banner-tx"><span class="evr-ban-nm">妙味レース</span> <b id="evr-banner-n">0</b>件発生中</span><span class="evr-banner-siren evr-ban-lamp evr-ban-lamp-r" aria-hidden="true">@@IC_PATROL@@</span><span class="evr-banner-go">今すぐ見る <i aria-hidden="true">→</i></span></button>
  <button type="button" class="evr-banner mae-banner" id="mae-banner" data-mae-banner="1" hidden aria-label="緊急・前付レースへ今すぐ見る"><span class="evr-ban-badge"><span class="evr-banner-siren evr-ban-lamp" aria-hidden="true">@@IC_PATROL@@</span><span class="evr-ban-k">緊急</span><span class="evr-banner-siren evr-ban-lamp" aria-hidden="true">@@IC_PATROL@@</span></span><span class="evr-banner-tx"><span class="evr-ban-nm">前付レース</span> <b id="mae-banner-n">0</b>件発生中</span><span class="evr-banner-siren evr-ban-lamp evr-ban-lamp-r" aria-hidden="true">@@IC_PATROL@@</span><span class="evr-banner-go">今すぐ見る <i aria-hidden="true">→</i></span></button>
  <button type="button" class="evr-banner tilt-banner" id="tilt-banner" data-tilt-banner="1" hidden aria-label="緊急・チルトレースへ今すぐ見る"><span class="evr-ban-badge"><span class="evr-banner-siren evr-ban-lamp" aria-hidden="true">@@IC_PATROL@@</span><span class="evr-ban-k">緊急</span><span class="evr-banner-siren evr-ban-lamp" aria-hidden="true">@@IC_PATROL@@</span></span><span class="evr-banner-tx"><span class="evr-ban-nm">チルトR</span> <b id="tilt-banner-n">0</b>件発生中</span><span class="evr-banner-siren evr-ban-lamp evr-ban-lamp-r" aria-hidden="true">@@IC_PATROL@@</span><span class="evr-banner-go">今すぐ見る <i aria-hidden="true">→</i></span></button>'''
for _k, _ic in (('@@IC_FLAG@@', IC['flag']), ('@@IC_STAR@@', IC['star']), ('@@IC_VIP@@', IC['gem']), ('@@IC_TARGET@@', IC['target']), ('@@IC_WAVE@@', IC['wave']), ('@@IC_TROPHY@@', IC['trophy']), ('@@IC_PATROL@@', IC['patrol'])):
    new_nav = new_nav.replace(_k, _ic)
t = t.replace(old_nav.group(0), new_nav)

# 4) FREE panel -> ALL panel (default) + FREE panel (pills + stats box + free race area)
old_free = re.search(r'  <!-- ================= TAB: FREE ================= -->\n  <section class="m-panel" data-panel="free".*?\n  </section>\n', t, re.S)
assert old_free, 'free section not found'

ALL_SEC = '''  <!-- ================= TAB: ALL ================= -->
  <section class="m-panel" data-panel="all" role="tabpanel" aria-label="全場データ 全15場180レース">
    <div class="blk-head">
      <h2 class="blk-title">🏁 開催場から選ぶ<small>全24場</small></h2>
      <p class="blk-sub">タップで直近のレースへ</p>
    </div>
    <div class="vgrid" role="group" aria-label="開催場選択（全24場）">
{{VENUE_TILES}}
    </div>
    <p class="cxl-note" id="cxl-note" role="status" hidden></p>

    <div class="race-area" data-view="all" id="all-area">
      <p class="ended-note" id="all-ended" role="status" hidden><b>本日の開催は終了しました</b><span>確定結果を表示しています（明日の開催は夜に更新）</span></p>
      <div class="rnav" hidden>
        <div class="rnav-top">
          <span class="rnav-jcd"></span>
          <span class="rnav-name"></span>
          <span class="grd rnav-grd"></span>
          <span class="rnav-meet"></span>
        </div>
        <div class="r12" role="group" aria-label="1R〜6R・7R〜12R レース切替"></div>
      </div>
      <div class="rloading" hidden><b>読み込み中…</b><span>出走表データを取得しています</span></div>
      <div class="rerror" hidden>
        <b>データを読み込めませんでした</b>
        <p>通信環境をご確認のうえ、もう一度お試しください。</p>
        <button type="button" class="btn btn-gold rretry">再読み込み</button>
      </div>
      <div class="rcard-host"></div>
    </div>
  </section>
'''

PICK_SEC = '''  <!-- ================= TAB: PICK（ピックアップ） ================= -->
  <section class="m-panel" data-panel="pick" id="panel-pick" role="tabpanel" aria-label="ピックアップ（鉄板・波乱レースランキング TOP20）" data-pksub="all" hidden>
    <div class="pksub" id="pksub" role="tablist" aria-label="ピックアップの表示切替">
      <button type="button" class="pksub-btn is-active" data-pksub="all" role="tab" aria-selected="true">すべて</button>
      <button type="button" class="pksub-btn" data-pksub="katai" role="tab" aria-selected="false">鉄板</button>
      <button type="button" class="pksub-btn" data-pksub="haran" role="tab" aria-selected="false">波乱</button>
    </div>
{{PICK_PANEL}}
  </section>
'''
PICK_SEC = PICK_SEC.replace('@@IC_VIP@@', IC['gem'])

EVR_SEC = '''  <!-- ================= TAB: EVR（緊急・妙味） ================= -->
  <section class="m-panel" data-panel="evr" id="panel-evr" role="tabpanel" aria-label="緊急・妙味レース（独自モデル期待値スコアの高いレースを自動検知）" hidden>
{{EVR_PANEL}}
    <p class="evr-about" role="note">緊急・妙味レースは、6R以降のレースから、出走表データ・勝率と最新オッズの歪みを見て「予想確率12%以上・公式オッズ30倍以上・期待値の高い買い目」があるレースだけを厳選して緊急ピックアップするコーナーです。的中率は追わず、あくまで2点ベットで期待値を狙う妙味レースです（6R以降・厳選抽出）。各レースは、公式オッズ30倍以上の「妙味2点のみ」（1点のときは2・3着折り返しで補充）と5段階の「妙味期待度」で表示します。発売中（締切前）のレースがあるときは、上のメインタブ「緊急・妙味R」と直行バナーが赤く点滅してお知らせします。確定済みのレースは「本日の履歴・確定結果」を開くと確認できます。</p>
  </section>
'''

MAE_SEC = '''  <!-- ================= TAB: MAE（緊急・前付） ================= -->
  <section class="m-panel" data-panel="mae" id="panel-mae" role="tabpanel" aria-label="緊急・前付レース（展示進入が枠なりからズレたレースを自動検知）" hidden>
{{MAE_PANEL}}
    <p class="evr-about mae-about" role="note">緊急・前付レースは、開催中・締切前のレースのうち、ボートレース公式「直前情報」のスタート展示で進入が枠なり（1・2・3・4・5・6）から1艇でもズレているレース（前付発生）を自動で検知して掲載しています。発生中は上のメインタブ「🔥 緊急前付R」と青い直行バナーが青色で点滅してお知らせします。</p>
  </section>
'''

TILT_SEC = '''  <!-- ================= TAB: TILT（緊急・チルト） ================= -->
  <section class="m-panel" data-panel="tilt" id="panel-tilt" role="tabpanel" aria-label="緊急・チルトR（チルト+1.5以上の跳ね上げを自動検知）" hidden>
{{TILT_PANEL}}
    <p class="evr-about tilt-about" role="note">緊急・チルトRは、開催中・締切前のレースのうち、ボートレース公式「直前情報」の展示でチルトを +1.5 以上（+1.5 / +2.0 / +2.5 / +3.0 等）へ跳ね上げている艇があるレースを自動で検知して掲載しています。+2.0以上は「激アツ大跳ね🔥」としてさらに強調。発生中は上のメインタブ「🟢 緊急チルトR」と緑の直行バナーが緑色で点滅してお知らせします。</p>
  </section>
'''

FREE_SEC = '''  <!-- ================= TAB: FREE ================= -->
  <section class="m-panel" data-panel="free" id="panel-free" role="tabpanel" aria-label="無料予想10R" hidden>
{{STATS_BOX}}
    <div class="blk-head" id="race-pills-head">
      <h2 class="blk-title">🎯 本日の厳選10レース 即ジャンプ<small>締切順</small></h2>
      <p class="blk-sub">タップで予想表示</p>
    </div>
    <div class="rgrid" role="group" aria-label="厳選レース選択">
{{RACE_PILLS}}
    </div>
    <div class="race-area" data-view="free" id="free-area">
      <p class="ended-note" id="free-ended" role="status" hidden><b>本日の開催は終了しました</b><span>確定結果を表示しています</span></p>
      <div class="rnav" hidden>
        <div class="rnav-top">
          <span class="rnav-jcd"></span>
          <span class="rnav-name"></span>
          <span class="grd rnav-grd"></span>
          <span class="rnav-meet"></span>
        </div>
      </div>
      <div class="rloading" hidden><b>読み込み中…</b><span>予想データを取得しています</span></div>
      <div class="rerror" hidden>
        <b>データを読み込めませんでした</b>
        <p>通信環境をご確認のうえ、もう一度お試しください。</p>
        <button type="button" class="btn btn-gold rretry">再読み込み</button>
      </div>
      <div class="rcard-host"></div>
    </div>
  </section>
'''
t = t.replace(old_free.group(0), ALL_SEC + '\n' + PICK_SEC + '\n' + EVR_SEC + '\n' + MAE_SEC + '\n' + TILT_SEC + '\n' + FREE_SEC)

# 4.5) 週間PGcoinランキング tab panel（月曜0:00 JSTリセット・TOP100・TOP10プラチナVIPカード）
RANK_SEC = '''  <!-- ================= TAB: RANK ================= -->
  <section class="m-panel" data-panel="rank" id="panel-rank" role="tabpanel" aria-label="週間PGcoinランキング" hidden>
    <div class="blk-head">
      <h2 class="blk-title">@@RK_TROPHY@@ 収支・順位<small>週間 ｜ 累計資産ランキング・収支成績・ベット履歴・VIPルーム収支</small></h2>
      <p class="blk-sub">毎週月曜100万リセットの公平バトル！ 週間ランキングと累計資産ランキングは1タップ切替</p>
    </div>
    <div class="rk-subtabs" role="tablist" aria-label="収支・順位の切替">
      <button type="button" class="rk-subtab is-active" data-rk-view="rank" role="tab" aria-selected="true">@@RK_TROPHY@@ 週間ランキング</button>
      <button type="button" class="rk-subtab" data-rk-view="my" role="tab" aria-selected="false">@@RK_LIST@@ 収支成績</button>
      <button type="button" class="rk-subtab" data-rk-view="tickets" role="tab" aria-selected="false">@@RK_TICKET@@ ベット履歴</button>
      <button type="button" class="rk-subtab" data-rk-view="vip" role="tab" aria-selected="false">💎 VIPルーム収支</button>
    </div>

    <!-- ---------- サブピル: 週間ランキング（初期表示） ---------- -->
    <div class="rk-board-seg" id="rk-board-seg" role="group" aria-label="ランキングの種類（週間／累計資産）">
      <button type="button" class="rk-board-btn is-active" data-rk-board="week" aria-pressed="true">週間ランキング</button>
      <button type="button" class="rk-board-btn" data-rk-board="cum" aria-pressed="false">累計資産ランキング</button>
    </div>
    <div class="rk-view" id="rank-view-board">
    <details class="mx-acc rk-rule-acc" id="rk-rule-acc">
      <summary class="mx-acc-sum rk-rule-sum"><span class="mx-acc-tri" aria-hidden="true">▼</span><span class="mx-acc-txt">ランキングのルール・VIP特典</span><span class="rk-rule-sum-reset" id="rank-reset-sum"><span class="rr-rs-pre">リセットまで </span>あと —</span></summary>
      <div class="mx-acc-body rk-rule-body" aria-label="週間ランキングのルール">
      <ul class="rk-rule-list">
        <li class="rk-rule-item"><span class="rk-rule-ic" aria-hidden="true">@@RK_CAL@@</span><span class="rk-rule-tx"><b>毎週月曜 0:00（JST）全員1,000,000 PGcoin へ公平リセット！</b><em>今週の獲得PGcoin（今週の純増）で1位を争う公平バトル。新規も先週負けた人も毎週対等にスタート</em></span></li>
        <li class="rk-rule-item"><span class="rk-rule-ic" aria-hidden="true">@@RK_LIST@@</span><span class="rk-rule-tx"><b>勝ちも負けもすべて「累計資産」へ刻み、大富豪を目指せ！</b><em>毎週の純収支はプラスもマイナスもそのまま累計資産へ繰り越し。狙うは頂点の大富豪——もし大きくマイナスになっても、そこからは逆転の「借金返済RPG」が開幕！1タップで「週間／累計資産ランキング」を切替可能。</em></span></li>
        <li class="rk-rule-item rk-rule-vip"><span class="rk-rule-ic" aria-hidden="true">@@RK_CROWN@@</span><span class="rk-rule-tx"><b>4段階VIPランク：1位 DIAMOND／2〜5位 PLATINUM／6〜10位 GOLD／11位〜 VIP</b><em>1位＝ダイヤモンドカード、2〜5位＝白銀プラチナカード、6〜10位＝ゴールドカード、11位〜＝黒×金VIPカード。VIPルームでは上位VIPの投稿が優先表示される特典つき</em></span></li>
        <li class="rk-rule-item rk-rule-vip"><span class="rk-rule-ic" aria-hidden="true">@@RK_CAL@@</span><span class="rk-rule-tx"><b>「途中経過 LIVE」と「週間確定 FINAL」を分けて表示</b><em>今週の順位は途中経過（LIVE RANK）。日曜24:00〆の最終TOP10は翌週も確定称号（FINAL RANK）としてカードに残ります</em></span></li>
      </ul>
      <p class="rk-reset" id="rank-reset"></p>
      </div>
    </details>

    <section class="rk-me" aria-label="自分の現在順位とニックネーム設定">
      <div class="rk-me-top">
        <div class="rk-me-cell rk-me-pos-wrap"><span class="rk-k" id="rk-me-pos-k">現在の順位</span><b class="rk-me-pos" id="rank-me-pos">—</b></div>
        <div class="rk-me-cell rk-me-net-wrap"><span class="rk-k" id="rk-me-net-k">今週の獲得</span><b class="rk-me-net" id="rank-me-net">±0<small>PGcoin</small></b></div>
        <div class="rk-me-cell rk-me-nick-wrap"><span class="rk-k">カード名義</span><b class="rk-me-nick is-unset" id="rank-me-nick">未設定（要登録）</b></div>
      </div>
      <p class="rk-me-state" id="rank-me-state"></p>
      <form class="rk-nick-form" id="rank-nick-form" autocomplete="off" novalidate>
        <label class="rk-nick-lbl" for="rank-nick-input">ニックネーム設定（1〜10文字・同じ名前は使えません）</label>
        <div class="rk-nick-row">
          <input type="text" class="rk-nick-in" id="rank-nick-input" name="nickname" maxlength="10" inputmode="text" placeholder="例：ペガサス太郎" aria-describedby="rank-nick-msg">
          <button type="submit" class="rk-nick-save" id="rank-nick-save">保存する</button>
        </div>
        <p class="rk-nick-msg" id="rank-nick-msg" role="status" aria-live="polite"></p>
      </form>
    </section>

    <div class="rk-list-head">
      <div class="rk-seg" id="rk-week-seg" role="group" aria-label="表示する週">
        <button type="button" class="rk-seg-btn is-active" data-rk-week="cur" aria-pressed="true">今週（途中経過）</button>
        <button type="button" class="rk-seg-btn" data-rk-week="prev" aria-pressed="false">先週（確定）</button>
      </div>
      <span class="rk-updated" id="rank-updated"></span>
    </div>
    <div class="rk-search" role="search" aria-label="プレイヤー名でランキングを検索">
      <label class="rk-search-l" for="rank-search-input"><span class="rk-search-ic" aria-hidden="true">🔍</span>プレイヤー名で検索</label>
      <div class="rk-search-row">
        <input type="text" role="searchbox" class="rk-search-in" id="rank-search-input" name="rank-search" placeholder="例：ペガサス（全角・半角／ひらがな・カタカナOK）" maxlength="20" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" enterkeyhint="search" aria-controls="rank-list" aria-describedby="rank-search-msg">
        <button type="button" class="rk-search-clear" id="rank-search-clear" aria-label="検索をクリア" hidden>×</button>
      </div>
      <p class="rk-search-msg" id="rank-search-msg" role="status" aria-live="polite" hidden></p>
    </div>
    <p class="rk-notice" id="rank-notice" role="status" hidden></p>
    <ol class="rk-list" id="rank-list" aria-label="週間PGcoinランキング TOP100"></ol>
    <p class="rk-empty" id="rank-empty" hidden></p>
    <p class="rk-note">※毎週月曜0:00（JST）の公平バトル：利用可能額は全員1,000,000 PGcoinへリセットされ、前週までの確定純収支（残高 − 100万）は累計資産へ引き継がれてずっと積み上がります（借金返済RPG方式・マイナスも繰り越し）。<b>週間1位＝DIAMOND VIP／2〜5位＝PLATINUM VIP／6〜10位＝GOLD VIP</b>（VIPルーム投稿が優先表示）／11位〜＝VIP。週間ランキング（今週の払戻・万舟祝儀・復活ボーナス − 今週の購入）と累計資産ランキングを上のボタンで1タップ切替できます。個人情報は扱わず、ランダムID・ニックネーム・スコアのみを保存します（不正アクセス防止のため、IPアドレスを制御キーとして最大1時間のみ一時保持し自動削除します）。</p>
    </div>

    <!-- ---------- サブピル: 収支成績 ---------- -->
    <div class="rk-view" id="rank-view-my" hidden>
      <section class="my-card" aria-label="収支成績サマリー">
        <p class="my-head"><span class="my-head-k">MY RECORD</span><span class="my-head-nick is-unset" id="my-nick">未設定（要登録）</span></p>
        <dl class="vip-stats my-stats">
          <div class="vip-stat"><dt>今日の収支</dt><dd id="pg-today">±0<small>PGcoin</small></dd></div>
          <div class="vip-stat"><dt>累計的中率</dt><dd id="pg-hitrate">—</dd></div>
          <div class="vip-stat"><dt>回収率</dt><dd id="pg-roi">—</dd></div>
          <div class="vip-stat"><dt>万舟的中</dt><dd id="pg-manbari">0<small>回</small></dd></div>
        </dl>
        <div class="vip-acts my-acts">
          <a class="vip-x" id="pg-share" href="https://twitter.com/intent/tweet?text=%E7%AB%B6%E8%89%87%E3%83%9A%E3%82%AC%E3%82%B5%E3%82%B9" target="_blank" rel="noopener noreferrer"><span class="vip-xg" aria-hidden="true">𝕏</span>戦績を自慢シェア</a>
          <button type="button" class="vip-x my-plat-share" id="my-plat-share" hidden><span class="vip-xg" aria-hidden="true">𝕏</span>プラチナカードを画像でシェア</button>
          <button type="button" class="vip-revive" id="pg-revive" disabled aria-disabled="true">@@REFRESH@@<span>復活ボーナス<small>1日1回 +100,000 PGcoin（残高1,000未満で利用可）</small></span></button>
        </div>
      </section>
      <div class="vip-hist" id="pg-hist">
        <div class="vip-hist-head"><span class="vip-hist-title">@@TARGET@@ バーチャルベット 結果履歴</span><span class="vip-hist-sub">的中は 𝕏 で自慢シェア</span></div>
        <ul class="vip-hist-list" id="pg-hist-list"></ul>
        <p class="rb-empty" id="pg-hist-empty">精算済みの投票はまだありません。</p>
      </div>
      <p class="rk-note viprk-sep-note">※ここには通常のバーチャルベット分のみを表示しています（VIPルームへの予想投稿分は「💎 VIPルーム収支」タブへ独立表示）。</p>
      <p class="rk-note">※無料シミュレーション（PGcoin）です。実際のお金・公営投票とは無関係の独自コンテンツで、的中を保証するものではありません。</p>
    </div>

    <!-- ---------- サブピル: ベット履歴 ---------- -->
    <div class="rk-view" id="rank-view-tickets" hidden>
      <div class="rb-src-seg" id="rb-src-seg" role="group" aria-label="ベット履歴の種類（通常ベット／フリープレイ）">
        <button type="button" class="rb-src-btn is-active" data-rb-src="normal" aria-pressed="true"><span class="rb-src-l">🎫 通常ベット</span><span class="rb-src-n" id="rb-src-n-normal">0</span></button>
        <button type="button" class="rb-src-btn rb-src-free" data-rb-src="free" aria-pressed="false"><span class="rb-src-l">🪙 フリープレイ</span><span class="rb-src-n" id="rb-src-n-free">0</span></button>
      </div>
      <p class="rb-free-note" id="rb-free-note" hidden>🪙 フリープレイの履歴です。掛け金は1点 10,000 PGcoin（マンバリ）固定 ・ コイン消費なし・ランキング対象外（残高・収支成績・通常ベット履歴には反映されません）。払戻は参考表示です。</p>
      <section class="rb-sum" aria-label="投票の集計">
        <div class="rb-sum-cell"><span class="rk-k" id="rb-open-k">結果待ち（発券中）</span><b id="rb-open-count">0<small>件</small></b></div>
        <div class="rb-sum-cell"><span class="rk-k" id="rb-settled-k">精算済み（確定）</span><b id="rb-settled-count">0<small>件</small></b></div>
        <div class="rb-sum-cell"><span class="rk-k" id="rb-stake-k">投票合計</span><b id="rb-total-stake">0<small>PGcoin</small></b></div>
      </section>
      <div class="rb-block">
        <h3 class="rb-h">@@RK_TICKET@@ 結果待ち（発券中）の投票</h3>
        <ul class="rb-list" id="rb-open-list" aria-label="結果待ちの投票"></ul>
        <p class="rb-empty" id="rb-open-empty" hidden>結果待ちの投票はありません。</p>
      </div>
      <div class="rb-block">
        <h3 class="rb-h">@@RK_LIST@@ 精算済み（確定）の投票</h3>
        <ul class="rb-list" id="rb-settled-list" aria-label="精算済みの投票"></ul>
        <p class="rb-empty" id="rb-settled-empty" hidden>精算済みの投票はまだありません。</p>
      </div>
      <p class="rk-note">※この端末のブラウザ（localStorage）に保存されたバーチャルベットの控えを新しい順に表示しています（VIPルームへの予想投稿分は「💎 VIPルーム収支」タブに表示）。フリープレイの控えは「🪙 フリープレイ」側に分けて保存され、残高・収支成績・ランキングには反映されません。実際のお金・公営投票とは無関係です。</p>
    </div>

    <!-- ---------- サブピル: VIPルーム収支（2026-12-28 新設・VIP分を完全独立） ---------- -->
    <div class="rk-view" id="rank-view-vip" hidden>
      <section class="my-card viprk-card" aria-label="VIPルーム収支サマリー">
        <p class="my-head"><span class="my-head-k">VIP ROOM RECORD</span><span class="my-head-nick is-unset" id="viprk-nick">未設定（要登録）</span></p>
        <div class="viprk-total" aria-label="獲得ボーナス合計">
          <span class="viprk-total-k">獲得ボーナス合計</span>
          <b class="viprk-total-v is-zero" id="viprk-total">±0<small>PGcoin</small></b>
        </div>
        <dl class="vip-stats my-stats viprk-stats">
          <div class="vip-stat"><dt>投稿数</dt><dd id="viprk-posts">0<small>件</small></dd></div>
          <div class="vip-stat"><dt>確定数</dt><dd id="viprk-settled">0<small>件</small></dd></div>
          <div class="vip-stat"><dt>的中数</dt><dd id="viprk-hits">0<small>的中</small></dd></div>
          <div class="vip-stat"><dt>的中率</dt><dd id="viprk-hitrate">—</dd></div>
        </dl>
        <div class="vip-acts my-acts">
          <a class="vip-x" id="viprk-share" href="https://twitter.com/intent/tweet?text=%E7%AB%B6%E8%89%87%E3%83%9A%E3%82%AC%E3%82%B5%E3%82%B9" target="_blank" rel="noopener noreferrer"><span class="vip-xg" aria-hidden="true">𝕏</span>VIP戦績を自慢シェア</a>
        </div>
        <p class="viprk-note">※VIPルームへの予想投稿は無料。的中で1レース1回 <b>+50,000 PGcoin</b> の的中ボーナスが自動加算されます（はずれ・中止・不成立は ±0 PGcoin）。</p>
      </section>
      <div class="rb-block">
        <h3 class="rb-h">@@RK_HOURGLASS@@ 結果待ちのVIP予想</h3>
        <ul class="rb-list" id="viprk-open-list" aria-label="結果待ちのVIPルーム投稿"></ul>
        <p class="rb-empty" id="viprk-open-empty" hidden>結果待ちのVIP予想はありません。</p>
      </div>
      <div class="rb-block">
        <h3 class="rb-h">@@RK_LIST@@ 確定済みのVIP予想</h3>
        <ul class="rb-list" id="viprk-settled-list" aria-label="確定済みのVIPルーム投稿"></ul>
        <p class="rb-empty" id="viprk-settled-empty" hidden>確定済みのVIP予想はまだありません。</p>
      </div>
      <p class="rk-note">※VIPルームへの予想投稿（3連単フォーメーション／ボックス／シングル・12点以内）の戦績をこの端末（localStorage）に保存して表示しています。実際のお金・公営投票とは無関係の独自コンテンツです。</p>
    </div>
  </section>

'''
RANK_SEC = (RANK_SEC.replace('@@RK_TROPHY@@', IC['trophy']).replace('@@RK_CAL@@', IC['cal']).replace('@@RK_TICKET@@', IC['ticket'])
                    .replace('@@RK_LIST@@', IC['list']).replace('@@RK_CROWN@@', IC['crown'])
                    .replace('@@REFRESH@@', IC['refresh']).replace('@@TARGET@@', IC['target']).replace('@@RK_HOURGLASS@@', IC['hourglass']))
rank_anchor = '\n</main>'
assert rank_anchor in t, 'main end anchor not found'
t = t.replace(rank_anchor, '\n' + RANK_SEC + '</main>', 1)


# 4.6) VIPルーム（おすすめ6レース限定・みんなの予想投稿・試作版）tab panel
VIP_SEC = '''  <!-- ================= TAB: VIP ROOM ================= -->
  <section class="m-panel" data-panel="vip" id="panel-vip" role="tabpanel" aria-label="VIPルーム（ピックアップ6レース・みんなの予想投稿）" hidden>
    <div class="blk-head">
      <h2 class="blk-title">@@IC_VIP@@ VIPルーム<small>ピックアップ6レース限定・みんなの予想</small></h2>
      <p class="blk-sub">3連単フォーメーション／ボックス／シングル 12点以内・自由文なし</p>
    </div>
    <div class="vr-lead">
      <span class="vr-crest" aria-hidden="true">@@IC_VIP@@</span>
      <span class="vr-lead-k">VIP PEGASUS LOUNGE ・ MEMBERS ONLY</span>
      <span class="vr-lead-b">VIPルーム（みんなの予想投稿・試作版）</span>
      <span class="vr-lead-s">本日のピックアップ6R（鉄板ランキングTOP3＋波乱ランキングTOP3）だけの予想ルーム。各レース先頭に管理人ペガサスの公式予想（本線3点＋穴2点）を📌固定表示。買い目・定型タグ・リアクションのみで、自由文はありません。</span>
    </div>
    <div class="vr-rulebar" role="note">@@IC_CROWN@@<span><b>的中ボーナス +50,000 PGcoin</b>：自分の予想が的中で自動加算（1レース1回）。<b>投稿は1レースにつき1人1投稿まで</b>（同じレースへの再投稿・上書きは不可／<b>投稿後の変更・削除はできません</b>）。投稿できるのは<b>締切前のみ</b>（締切後・確定後・中止は受付終了）— 後出し投稿はできません。管理人ペガサス公式予想は見本として固定表示（PGcoinランキング・収支には反映されません）。</span></div>
    <div class="vr-rooms" id="vr-rooms" role="tablist" aria-label="VIPルームのレース切替（ピックアップ6レース）"></div>
    <div class="vr-room-head" id="vr-room-head"></div>
    <div class="vr-actions">
      <button type="button" class="vr-post-go" id="vr-post-go">@@IC_SEND@@ 予想を投稿する</button>
      <button type="button" class="vr-refresh" id="vr-refresh" aria-label="みんなの予想を再読み込み">@@IC_REFRESH@@ 更新</button>
    </div>
    <p class="vr-status" id="vr-status" role="status" aria-live="polite"></p>
    <div class="vr-list" id="vr-list" aria-label="管理人公式予想とみんなの予想"></div>
    <div class="vr-empty" id="vr-empty" hidden>まだユーザーの予想がありません。管理人公式予想を見本に、最初の1人目に！</div>
    <p class="vr-note">※無料シミュレーション（PGcoin）およびみんなの予想は実際のお金・公営投票とは無関係の独自コンテンツです。登録ニックネーム・予想（買い目・定型タグ）・リアクションのみを保存し、的中を保証するものではありません。PGcoinは現金・景品・他のポイント等への交換・換金は一切できません。</p>
  </section>
'''
VIP_SEC = (VIP_SEC.replace('@@IC_VIP@@', IC['gem']).replace('@@IC_SEND@@', IC['send'])
                  .replace('@@IC_REFRESH@@', IC['refresh']).replace('@@IC_CROWN@@', IC['crown']))
assert '\n</main>' in t, 'main end anchor not found'
t = t.replace('\n</main>', '\n' + VIP_SEC + '\n</main>', 1)

# 4.7) 2026-12-27 深夜: 各タブ先頭の開催日バッジ {{DAY_BADGE}} は廃止（8タブ上の日付切替バーへ1本化）
#      （以前: t = re.sub(r'(<section class="m-panel"[^>]*>)', r'\1\n{{DAY_BADGE}}', t) ）

# 5) footer source line
old_src = re.search(r'    <p class="foot-src">.*?</p>', t, re.S).group(0)
new_src = '''    <p class="foot-src">出典：ボートレース公式 出走表（全15場・1R〜12R＝180レース、{{FETCHED_RAW}}取得）／レーサー検索 期別成績（2025/11/01〜2026/04/30）・コース別成績（厳選10Rの6艇）／ボートレース場データ（最近3ヶ月 2026/09/01〜11/30）。「—」は公式データなしを示します。締切予定時刻・クラスは発表後に変更される場合があります。予想の的中率・回収率は1点100円×5点＝1R500円の平買いで集計しています。</p>'''
t = t.replace(old_src, new_src)

# 6) CSS additions (inserted before template_tab's mobile block so that our mobile block below wins)
css = '''
/* ---------- 4-tab main bar (sticky, 1 row on mobile) ---------- */
.mtab-in{grid-template-columns:1.06fr 1.24fr .9fr;gap:3px;padding:5px 0}
.mtab{height:36px;gap:2px;font-size:10.5px;letter-spacing:-.01em;padding:0 1px}
.mtab-ic{font-style:normal;font-size:1.02em;line-height:1;flex-shrink:0}
.mtab span{font-family:var(--num);font-size:.84em;font-weight:400;opacity:.85;letter-spacing:0}
@media (min-width:760px){.mtab{height:40px;font-size:13.5px;gap:4px}.mtab-in{gap:8px;padding:6px 0}}

/* ---------- all-race browser (全15場・1R〜12R 180レース対応) ---------- */
.rnav{margin-top:8px;position:relative;border-radius:13px;border:1px solid var(--line);padding:8px 8px 8px;background:linear-gradient(180deg,rgba(24,28,42,.94),rgba(12,15,23,.97));box-shadow:0 10px 26px rgba(0,0,0,.3),inset 0 1px 0 rgba(255,255,255,.04);overflow:hidden}
.rnav::before{content:"";position:absolute;left:10px;right:10px;top:0;height:1px;background:linear-gradient(90deg,transparent,rgba(245,215,127,.65),transparent)}
.rnav-top{display:flex;align-items:baseline;flex-wrap:wrap;gap:2px 6px;min-width:0}
.rnav-jcd{flex-shrink:0;font-family:var(--num);font-size:9px;letter-spacing:.04em;color:var(--gold-hi);border:1px solid var(--line-2);border-radius:6px;padding:0 5px;line-height:1.6;background:rgba(212,175,55,.06);align-self:center}
.rnav-name{font-family:var(--serif);font-weight:600;font-size:16px;letter-spacing:.04em;color:var(--ink);line-height:1.25;white-space:nowrap}
.rnav-meet{flex:1 1 120px;min-width:0;font-size:9.5px;color:var(--muted);line-height:1.45;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.r12{margin-top:6px;display:flex;flex-direction:column;gap:5px}
.r12-grp{min-width:0}
.r12-tag{display:block;font-family:var(--num);font-size:9px;letter-spacing:.07em;color:var(--muted-2);line-height:1.3;margin:0 0 2px 2px}
.r12-row{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:4px}
.r12b{position:relative;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:0;min-height:46px;border-radius:9px;border:1px solid var(--hair);background:linear-gradient(180deg,rgba(26,30,45,.92),rgba(14,17,27,.92));padding:3px 1px;min-width:0;line-height:1.15;transition:border-color .15s,background .15s}
.r12-no{font-family:var(--num);font-weight:700;font-size:16px;color:var(--ink);letter-spacing:.01em;line-height:1.05;white-space:nowrap}
.r12-t{font-family:var(--num);font-size:10px;color:var(--muted);letter-spacing:0;line-height:1.3;white-space:nowrap}
.r12b.is-feat{border-color:var(--line-2);background:linear-gradient(180deg,rgba(46,38,15,.92),rgba(20,17,10,.95))}
.r12b.is-feat .r12-no{color:var(--gold-pale)}
.r12-crown{position:absolute;top:0;right:2px;font-size:9px;line-height:1.15;pointer-events:none}
.r12b.is-active{background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 38%,#CDA637 70%,#EFD078 100%);border-color:transparent;box-shadow:0 4px 14px rgba(212,175,55,.28)}
.r12b.is-active .r12-no,.r12b.is-active .r12-t{color:#171204}
.r12b:active{transform:scale(.96)}
.rloading,.rerror{margin-top:10px;border-radius:13px;border:1px solid var(--line);background:rgba(9,11,16,.55);padding:24px 12px;text-align:center}
.rloading b,.rerror b{display:block;font-family:var(--serif);font-size:15px;color:var(--gold-pale);letter-spacing:.04em;line-height:1.5}
.rloading span,.rerror p{display:block;margin-top:3px;font-size:11px;color:var(--muted);line-height:1.6}
.rerror .btn{margin-top:10px;padding:8px 18px;font-size:12px}
.boat.xs{width:19px;height:19px;font-size:11px;border-radius:5px;vertical-align:middle;margin:0 1px}
.hm-row.is-top{border-color:rgba(245,215,127,.55);box-shadow:inset 2px 0 0 var(--gold)}
.vt-crown{font-size:9px;line-height:1;margin-left:2px;vertical-align:1px}
.ss-chip b .boat.xs{vertical-align:-4px}
.goto-all{display:flex;align-items:center;justify-content:center;gap:5px;width:100%;min-height:40px;margin-top:6px;border-radius:10px;border:1px solid var(--line-2);background:linear-gradient(135deg,rgba(245,215,127,.14),rgba(212,175,55,.04));color:var(--gold-pale);font-size:12px;font-weight:700;letter-spacing:.02em;padding:4px 8px;text-align:center;line-height:1.4}
.goto-all:active{transform:scale(.98)}
@media (min-width:640px){
  .rnav-name{font-size:18px}
  .rnav-meet{font-size:10.5px}
  .r12b{min-height:52px}
  .r12-no{font-size:18px}
  .r12-t{font-size:11.5px}
}

/* ---------- cumulative stats box (無料予想 累計的中率・平買い回収率) ---------- */
.stats-box{position:relative;margin-top:8px;border-radius:13px;border:1px solid var(--line);padding:8px 10px 8px;background:linear-gradient(180deg,rgba(34,29,14,.72),rgba(13,15,22,.96));box-shadow:0 10px 26px rgba(0,0,0,.3),inset 0 1px 0 rgba(255,255,255,.04);overflow:hidden}
.stats-box::before{content:"";position:absolute;left:10px;right:10px;top:0;height:1px;background:linear-gradient(90deg,transparent,rgba(245,215,127,.65),transparent)}
.stats-top{display:flex;align-items:baseline;justify-content:space-between;gap:4px 8px;flex-wrap:wrap}
.stats-title{font-family:var(--serif);font-weight:600;font-size:13px;letter-spacing:.04em;color:var(--gold-pale);line-height:1.3}
.stats-tag{font-size:9px;color:var(--muted);letter-spacing:.02em;white-space:nowrap}
.stats-grid{margin-top:6px;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:5px}
.stat{display:flex;flex-direction:column;min-width:0;padding:5px 6px 4px;border-radius:9px;border:1px solid var(--hair);background:rgba(10,12,18,.55)}
.stat-k{font-size:9.5px;color:var(--muted);letter-spacing:.02em;white-space:nowrap;line-height:1.4}
.stat-v{font-family:var(--num);font-size:19px;line-height:1.25;color:var(--gold-pale);letter-spacing:.01em;white-space:nowrap}
.stat-v em{font-family:var(--sans);font-style:normal;font-size:.55em;color:var(--gold-hi);margin-left:1px}
.stat-s{font-size:9px;color:var(--muted-2);white-space:nowrap;line-height:1.4}
.stats-start{margin-top:6px;font-size:10px;color:var(--ink-2);line-height:1.55;display:flex;flex-wrap:wrap;align-items:baseline;gap:1px 5px}
.stats-start b{color:var(--gold-hi);font-weight:700}
.stats-start span{color:var(--muted)}

/* ---------- water tab rankings: compact bar + big readable text (順位・場名・％・強弱バッジ) ---------- */
.wg-rank-row{display:grid;grid-template-columns:22px 88px 88px minmax(0,1fr) 80px;align-items:center;gap:8px;font-size:13px;line-height:1.45;padding:5px 7px;border-radius:9px;border:1px solid transparent}
.wg-rank-row.is-top3{border-color:rgba(212,175,55,.24);background:linear-gradient(90deg,rgba(212,175,55,.10),rgba(212,175,55,.015))}
.wg-rank-no{font-family:var(--num);font-size:13px;color:var(--muted-2);text-align:center}
.wg-rank-row.is-top3 .wg-rank-no{color:var(--gold-hi)}
.wg-rank-name{font-weight:700;font-size:15px;color:var(--ink);letter-spacing:.02em;white-space:nowrap;line-height:1.3}
.wg-rank-bar{display:block;width:88px;height:7px;border-radius:999px;background:rgba(255,255,255,.07);overflow:hidden;box-shadow:inset 0 1px 2px rgba(0,0,0,.5)}
.wg-rank-bar i{display:block;height:100%;border-radius:999px;background:linear-gradient(90deg,#7a5d18,#D4AF37 48%,#F9E7AD)}
.wg-rank-val{font-family:var(--num);font-size:17px;color:var(--gold-pale);text-align:right;white-space:nowrap;letter-spacing:.01em;line-height:1.2}
.wg-rank-val small{font-family:var(--sans);font-size:.62em;color:var(--gold-hi);margin-left:1px}
.wg-rank-lv{display:block;font-family:var(--sans);font-size:10.5px;font-weight:700;letter-spacing:.03em;padding:1px 4px;border-radius:999px;border:1px solid var(--line-2);color:var(--gold-hi);white-space:nowrap;text-align:center;line-height:1.55}
.wg-rank-lv.lv-strong{background:linear-gradient(135deg,#F7E3A1,#D4AF37);color:#171204;border-color:transparent}
.wg-rank-lv.lv-weak{color:#9fe3c0;border-color:rgba(64,196,140,.5);background:rgba(20,70,50,.35)}
.wg-rank-lv.lv-mid{color:var(--ink-2);border-color:var(--hair)}
.wg-attack-row{display:grid;grid-template-columns:22px 88px 88px minmax(0,1fr);align-items:center;gap:8px;font-size:13px;padding:5px 7px;border-radius:9px;border:1px solid transparent}
.wg-attack-row:first-child{border-color:rgba(212,175,55,.28);background:linear-gradient(90deg,rgba(212,175,55,.10),rgba(212,175,55,.015))}
.wg-attack-row .wg-attack-rank{font-family:var(--num);font-size:13px;color:var(--muted-2);text-align:center}
.wg-attack-row:first-child .wg-attack-rank{color:var(--gold-hi)}
.wg-attack-row b{font-weight:700;font-size:15px;color:var(--ink);white-space:nowrap;line-height:1.3}
.wg-attack-row .wg-prog{display:block;width:88px;height:7px}
.wg-attack-row .wg-attack-val{font-family:var(--num);font-size:17px;color:var(--gold-pale);text-align:right;white-space:nowrap;letter-spacing:.01em;line-height:1.2}
.wg-attack-title{font-size:12.5px}
.wg-attack-note{font-size:10.5px}

/* ---------- water cards: tech bars = 実%基準 (0-100%) + compact track (80-110px) + bigger text ---------- */
.wg-tech-row{grid-template-columns:62px 96px 54px;gap:6px;font-size:11.5px}
.wg-tech-row span{font-size:11.5px;font-weight:600}
.wg-tech-row b{font-size:14px;font-weight:700}
.wg-tech-row .wg-prog{height:8px}
.wg-in .wg-prog{height:8px}
@media (min-width:640px){
  .wg-tech-row{grid-template-columns:68px 110px 60px;font-size:12.5px}
  .wg-tech-row span{font-size:12.5px}
  .wg-tech-row b{font-size:15.5px}
  .wg-tech-row .wg-prog{height:9px}
}

/* ---------- official meet grade badges (SG / G1 / G2 / G3 / 一般) ---------- */
.grd{display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;font-family:var(--num);font-weight:700;font-size:9.5px;line-height:1.55;letter-spacing:.03em;padding:0 4px;border-radius:4px;white-space:nowrap;vertical-align:middle;border:1px solid transparent}
.grd-sg{color:#1a1405;background:linear-gradient(135deg,#FFF6D8 0%,#F7E3A1 26%,#D4AF37 62%,#F9E7AD 100%);border-color:#F7E3A1;box-shadow:0 1px 7px rgba(212,175,55,.5),inset 0 1px 0 rgba(255,255,255,.65)}
.grd-g1{color:#fff;background:linear-gradient(135deg,#FF5E62 0%,#D7263D 46%,#9E0A20 100%);border-color:rgba(255,150,150,.55);box-shadow:0 1px 6px rgba(215,38,61,.4),inset 0 1px 0 rgba(255,255,255,.28)}
.grd-g2{color:#fff;background:linear-gradient(135deg,#9B7BFF 0%,#6A4CE0 46%,#2F2F9E 100%);border-color:rgba(170,150,255,.55);box-shadow:0 1px 6px rgba(106,76,224,.4),inset 0 1px 0 rgba(255,255,255,.26)}
.grd-g3{color:#fff;background:linear-gradient(135deg,#54B0FA 0%,#1E7BD6 48%,#0E4F99 100%);border-color:rgba(140,200,255,.55);box-shadow:0 1px 6px rgba(30,123,214,.4),inset 0 1px 0 rgba(255,255,255,.26)}
.grd-ippan{color:#A7ADBB;background:rgba(255,255,255,.035);border-color:rgba(164,172,190,.42);font-family:var(--sans);font-weight:600;letter-spacing:.02em}
.vt-badges{display:flex;align-items:center;gap:2px;min-width:0;width:100%}
.vt-badges .vt-day{align-self:auto}
.vt-badges .grd{font-size:10px;line-height:1.55;padding:0 4px}
.vt-badges .grd-ippan{font-size:9px;padding:0 3px}
.rnav-grd{align-self:center}
.rnav-grd.grd,.rnav-grd .grd{font-size:10.5px;line-height:1.6;padding:0 5px}
.rc-ven .grd{font-size:9.5px;line-height:1.55;padding:0 4px;align-self:center;letter-spacing:.03em}
.rc-ven .grd-ippan{font-size:9px;font-family:var(--sans)}
@media (max-width:639.98px){
  .rnav-grd.grd,.rnav-grd .grd{font-size:11px;padding:0 5px}
  .rc-ven .grd{font-size:10px}
  .rc-ven .grd-ippan{font-size:9.5px}
}

/* ---------- 買い目チケット: 1点ずつ独立カード（番号バッジ＋大きめ数字）＋シャンパンゴールドのグラデーション枠 ---------- */
.route .tickets{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:7px;margin-top:8px;padding:0;list-style:none}
.tkt{position:relative;display:flex;align-items:center;gap:9px;min-width:0;padding:6px 10px 6px 9px;border-radius:12px;border:2px solid transparent;background:linear-gradient(180deg,rgba(22,26,40,.97),rgba(9,11,17,.99)) padding-box,linear-gradient(135deg,#f3dc9b,#b38728,#f3dc9b) border-box;box-shadow:0 4px 14px rgba(0,0,0,.45),0 0 0 1px rgba(243,220,155,.10),inset 0 1px 0 rgba(255,255,255,.07)}
.route-hon .tkt{background:linear-gradient(180deg,rgba(38,32,15,.97),rgba(12,12,11,.99)) padding-box,linear-gradient(135deg,#f3dc9b,#b38728,#f3dc9b) border-box}
.route-ana .tkt{background:linear-gradient(180deg,rgba(12,34,27,.97),rgba(9,13,13,.99)) padding-box,linear-gradient(135deg,#f3dc9b,#b38728,#f3dc9b) border-box}
.tkt-no{flex-shrink:0;display:inline-flex;align-items:center;justify-content:center;width:24px;height:24px;border-radius:50%;font-family:var(--num);font-weight:700;font-size:13.5px;line-height:1;color:#1b1404;background:linear-gradient(135deg,#f9e7ad 0%,#e6c766 45%,#b38728 100%);box-shadow:0 2px 8px rgba(212,175,55,.35),inset 0 1px 0 rgba(255,255,255,.65)}
.tkt-nums{display:inline-flex;align-items:center;gap:3px;min-width:0}
.tkt .tb{width:31px;height:31px;border-radius:7px;font-size:17.5px;box-shadow:inset 0 0 0 1px rgba(255,255,255,.22),0 2px 7px rgba(0,0,0,.45)}
.tkt .tb.b2{box-shadow:inset 0 0 0 1.5px rgba(245,215,127,.75),0 2px 7px rgba(0,0,0,.45)}
.tkt .t-dash{font-size:15px;line-height:1;color:var(--gold-hi);margin:0 2px;font-weight:700}
@media (min-width:640px){
  .tkt{padding:7px 11px 7px 10px;gap:10px}
  .tkt-no{width:26px;height:26px;font-size:14.5px}
  .tkt .tb{width:34px;height:34px;font-size:19px}
}

/* ---------- 今節成績・詳細スタッツ: 構造化チップ（ラベル＋値）と折り返し防止 ---------- */
.sg-chip{display:inline-flex;align-items:baseline;gap:2px;min-width:0;white-space:nowrap}
.sg-chip em{font-style:normal;color:var(--muted-2)}
.sg-series li .sg-r{font-family:var(--num);font-weight:600;color:var(--muted);white-space:nowrap}
.sg-series li .sg-c{white-space:nowrap}
.sg-series li .sg-st{white-space:nowrap;font-variant-numeric:tabular-nums}
.sg-series li b.sg-f{justify-self:end}

/* ---------- 6列出走表: 号艇カラーの右罫線（ピル行の下〜最下段カードの下端に収める）＋上品な立体感 ---------- */
.bg6{position:relative}
.bg6-body{position:relative;margin-top:2px}
.g6-cols{position:absolute;inset:0;display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:3px;pointer-events:none;z-index:1}
.g6-cols i{--gc:248,250,252;display:block;min-width:0;border-right:2px solid transparent;margin-right:-1px;filter:drop-shadow(0 0 3px rgba(var(--gc),.7))}
.g6-cols i:nth-child(1){--gc:248,250,252;border-right-color:rgba(248,250,252,.88)}
.g6-cols i:nth-child(2){--gc:148,163,184;border-right-color:rgba(148,163,184,.88)}
.g6-cols i:nth-child(3){--gc:248,113,113;border-right-color:rgba(248,113,113,.88)}
.g6-cols i:nth-child(4){--gc:96,165,250;border-right-color:rgba(96,165,250,.88)}
.g6-cols i:nth-child(5){--gc:250,204,21;border-right-color:rgba(250,204,21,.88)}
.g6-cols i:nth-child(6){--gc:74,222,128;border-right-color:rgba(74,222,128,.88)}
/* 立体感: ピル（号艇番号）・選手名カード・数値セルに上辺の淡いハイライトと底面の落とし影 */
.g6c{box-shadow:inset 0 1px 0 rgba(255,255,255,.34),inset 0 0 0 1px rgba(255,255,255,.14),inset 0 -3px 5px rgba(0,0,0,.2),0 3px 7px rgba(0,0,0,.5)}
.g6c.b2{box-shadow:inset 0 1px 0 rgba(255,255,255,.22),inset 0 0 0 1px rgba(245,215,127,.6),inset 0 -3px 5px rgba(0,0,0,.35),0 3px 7px rgba(0,0,0,.5)}
.g6-name{background:linear-gradient(180deg,rgba(255,255,255,.075) 0%,rgba(255,255,255,.022) 55%,rgba(0,0,0,.14) 100%);box-shadow:inset 0 1px 0 rgba(255,255,255,.08),0 2px 6px rgba(0,0,0,.45)}
.g6-kv{background:linear-gradient(180deg,rgba(255,255,255,.065) 0%,rgba(255,255,255,.02) 60%,rgba(0,0,0,.1) 100%);box-shadow:inset 0 1px 0 rgba(255,255,255,.06),0 2px 6px rgba(0,0,0,.45)}

/* ---------- 6艇比較 1〜3位ランキング色付け（A改1: 1位=金枠1.5px+明るめ赤グラデ／2位=銀枠1px+薄青グラデ／3位=白枠1px+薄グレーグラデ／4〜6位=完全無色）＋凡例 ---------- */
.g6-leg{display:flex;flex-wrap:wrap;align-items:center;gap:3px 6px;margin:7px 1px 4px;line-height:1.4}
.g6-leg em{font-style:normal;font-size:12px;color:var(--muted);letter-spacing:.01em}
.g6-lg{display:inline-flex;align-items:center;gap:2px;padding:1px 7px 1px 5px;border-radius:999px;font-size:12px;font-weight:700;line-height:1.55;white-space:nowrap;letter-spacing:.02em}
.g6-lg i{font-style:normal;font-size:12px;line-height:1}
.g6-lg .rk-medal{width:16px;height:16px;font-size:12px;line-height:1}
.g6-lg.r1{color:#FFD95A;background:linear-gradient(135deg,rgba(255,95,109,.30) 0%,rgba(255,118,130,.10) 65%,rgba(0,0,0,0) 100%);border:1.5px solid #FFD75E;box-shadow:0 1px 6px rgba(245,205,80,.28),inset 0 1px 0 rgba(255,255,255,.22)}
.g6-lg.r2{color:#FFF3C4;background:linear-gradient(180deg,rgba(59,130,246,.13) 0%,rgba(59,130,246,.02) 100%);border:1px solid #DCE4EF;box-shadow:0 1px 5px rgba(59,130,246,.16),inset 0 1px 0 rgba(255,255,255,.20)}
.g6-lg.r3{color:#F2F3F6;background:linear-gradient(180deg,rgba(226,232,240,.09) 0%,rgba(226,232,240,.015) 100%);border:1px solid rgba(255,255,255,.36);box-shadow:none}
.g6-kv.r1,.g6-kv.r2,.g6-kv.r3{position:relative}
/* 1〜3位セル（出走表 .bg6）: A改1（1位=金枠1.5px+明るめ赤グラデ・数字クッキリ／2位=銀枠1px+薄青グラデ／3位=白枠1px+薄グレーグラデ） */
.g6-kv.r1{background:linear-gradient(135deg,rgba(255,95,109,.30) 0%,rgba(255,118,130,.10) 65%,rgba(0,0,0,0) 100%);box-shadow:inset 0 0 0 1.5px #FFD75E,0 0 8px rgba(245,205,80,.24),0 2px 5px rgba(0,0,0,.45)}
.g6-kv.r1 small{color:#FFE3DE}
.g6-kv.r1 b,.g6-kv.r1 b.hi{color:#FFD95A;font-weight:800;text-shadow:0 1px 2px rgba(0,0,0,.65)}
.g6-kv.r2{background:linear-gradient(180deg,rgba(59,130,246,.13) 0%,rgba(59,130,246,.02) 100%);box-shadow:inset 0 0 0 1px #DCE4EF,0 2px 5px rgba(0,0,0,.45)}
.g6-kv.r2 small{color:#D6E4FF}
.g6-kv.r2 b,.g6-kv.r2 b.hi{color:#FFF3C4;font-weight:700;text-shadow:0 1px 1px rgba(0,0,0,.4)}
.g6-kv.r3{background:linear-gradient(180deg,rgba(226,232,240,.09) 0%,rgba(226,232,240,.015) 100%);box-shadow:inset 0 0 0 1px rgba(255,255,255,.36),0 2px 5px rgba(0,0,0,.45)}
.g6-kv.r3 small{color:#C8CCD4}
.g6-kv.r3 b,.g6-kv.r3 b.hi{color:#F2F3F6;font-weight:700;text-shadow:none}
/* 勝率・ST / モーター比較ヒートマップの1〜3位アクセント（A改1: 同じ配色・4〜6位は完全無色） */
.hm-cell.rk1{background:linear-gradient(135deg,rgba(255,95,109,.30) 0%,rgba(255,118,130,.10) 65%,rgba(0,0,0,0) 100%);border-color:#FFD75E;box-shadow:inset 0 0 0 1.5px #FFD75E,0 0 8px rgba(245,205,80,.22)}
.hm-cell.rk1 .hm-v{color:#FFD95A}
.hm-cell.rk2{background:linear-gradient(180deg,rgba(59,130,246,.13) 0%,rgba(59,130,246,.02) 100%);border-color:#DCE4EF;box-shadow:inset 0 0 0 1px #DCE4EF}
.hm-cell.rk2 .hm-v{color:#FFF3C4}
.hm-cell.rk3{background:linear-gradient(180deg,rgba(226,232,240,.09) 0%,rgba(226,232,240,.015) 100%);border-color:rgba(255,255,255,.36);box-shadow:inset 0 0 0 1px rgba(255,255,255,.36)}
.hm-cell.rk3 .hm-v{color:#F2F3F6}
.rk-t{font-weight:700}
.rk-t.r1{color:#FFD98A}
.rk-t.r2{color:#BFD8FF}
.rk-t.r3{color:#E5E7EB}
/* 4〜6位: 完全無色（旧ヒートマップの金・茶背景ゼロ・素の黒カード地に統一） */
.hm-cell.h0:not(.rk1):not(.rk2):not(.rk3),
.hm-cell.h1:not(.rk1):not(.rk2):not(.rk3),
.hm-cell.h2:not(.rk1):not(.rk2):not(.rk3),
.hm-cell.h3:not(.rk1):not(.rk2):not(.rk3),
.hm-cell.h4:not(.rk1):not(.rk2):not(.rk3),
.hm-cell.h5:not(.rk1):not(.rk2):not(.rk3){background:rgba(255,255,255,.022);border-color:rgba(255,255,255,.05);box-shadow:none}
.hm-cell.h4:not(.rk1):not(.rk2):not(.rk3) .hm-v,
.hm-cell.h5:not(.rk1):not(.rk2):not(.rk3) .hm-v{color:var(--ink)}

/* ---------- 厳選10R オッズ表示（買い目チップ）＋オッズ＆予算配分シミュレーター ---------- */
.tkt-odds{margin-left:auto;flex-shrink:0;display:inline-flex;align-items:baseline;gap:1px;padding:2px 7px 2px 8px;border-radius:8px;border:1px solid rgba(245,215,127,.42);background:linear-gradient(180deg,rgba(30,26,13,.92),rgba(12,12,10,.95));box-shadow:inset 0 1px 0 rgba(255,255,255,.07);font-family:var(--num);font-weight:700;font-size:14px;line-height:1.25;letter-spacing:.01em;color:var(--gold-pale);white-space:nowrap}
.tkt-odds small{font-family:var(--sans);font-size:9px;font-weight:600;color:var(--gold-hi);margin-left:1px}
@media (min-width:640px){.tkt-odds{font-size:15.5px;padding:3px 9px}.tkt-odds small{font-size:10px}}

.odds-sim{position:relative;margin-top:9px;border-radius:13px;border:1px solid var(--line-2);padding:9px 10px 10px;background:linear-gradient(180deg,rgba(30,27,15,.86),rgba(10,12,18,.97));box-shadow:0 10px 26px rgba(0,0,0,.32),inset 0 1px 0 rgba(255,255,255,.05);overflow:hidden}
.odds-sim::before{content:"";position:absolute;left:10px;right:10px;top:0;height:1px;background:linear-gradient(90deg,transparent,rgba(245,215,127,.7),transparent)}
.sim-head{display:flex;align-items:baseline;justify-content:space-between;flex-wrap:wrap;gap:1px 8px}
.sim-title{font-family:var(--serif);font-weight:600;font-size:13px;letter-spacing:.03em;color:var(--gold-pale);line-height:1.35}
.sim-upd{font-family:var(--num);font-size:9.5px;color:var(--muted);letter-spacing:.02em;white-space:nowrap}
.sim-kpi{display:flex;align-items:center;flex-wrap:wrap;gap:5px 8px;margin-top:5px}
.sim-synth{font-size:11px;color:var(--ink-2);line-height:1.2;white-space:nowrap}
.sim-synth b{font-family:var(--num);font-size:19px;font-weight:700;color:var(--gold-hi);letter-spacing:.01em;margin:0 1px}
.sim-synth small{font-size:9.5px;color:var(--gold-hi);font-family:var(--sans);margin-left:1px}
.sim-synth.is-warn b{color:#FFB454}
.sim-synth.is-bad b{color:#FF6B7A}
.sim-badge{display:inline-flex;align-items:center;gap:2px;font-size:10.5px;font-weight:700;letter-spacing:.02em;line-height:1.55;padding:1px 8px;border-radius:999px;white-space:nowrap;border:1px solid transparent}
.sim-badge.is-ok{color:#9FE3C0;background:rgba(20,70,50,.4);border-color:rgba(64,196,140,.5)}
.sim-badge.is-warn{color:#1b1300;background:linear-gradient(135deg,#FFD07A,#F0932B);border-color:rgba(255,180,90,.8);box-shadow:0 1px 8px rgba(240,147,43,.35)}
.sim-badge.is-bad{color:#fff;background:linear-gradient(135deg,#FF6B7A,#D92B3E);border-color:rgba(255,140,150,.8);box-shadow:0 1px 8px rgba(217,43,62,.4)}
.sim-ctl{display:flex;flex-direction:column;gap:5px;margin-top:7px}
.sim-budget{display:flex;align-items:center;flex-wrap:wrap;gap:4px}
.sim-lab{font-size:10px;font-weight:700;color:var(--muted);letter-spacing:.04em;margin-right:1px;white-space:nowrap}
.sim-bbtn{display:inline-flex;align-items:baseline;gap:1px;min-height:30px;padding:3px 8px;border-radius:8px;border:1px solid var(--hair);background:linear-gradient(180deg,rgba(26,30,45,.92),rgba(14,17,27,.92));color:var(--ink);font-family:var(--num);font-size:12.5px;font-weight:700;line-height:1.2;white-space:nowrap}
.sim-bbtn small{font-family:var(--sans);font-size:8.5px;font-weight:600;color:var(--muted);margin-left:1px}
.sim-bbtn.is-active{background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 38%,#CDA637 70%,#EFD078 100%);border-color:transparent;color:#171204;box-shadow:0 3px 10px rgba(212,175,55,.3)}
.sim-bbtn.is-active small{color:#3a2c06}
.sim-bin-wrap{position:relative;display:inline-flex;align-items:baseline;gap:2px;margin-left:auto;white-space:nowrap}
.sim-bin{width:74px;height:30px;border-radius:8px;border:1px solid var(--line-2);background:rgba(8,10,15,.85);color:var(--gold-pale);font-family:var(--num);font-size:14px;font-weight:700;text-align:right;padding:0 6px;letter-spacing:.01em}
.sim-bin:focus{outline:none;border-color:var(--gold);box-shadow:0 0 0 2px rgba(212,175,55,.28)}
.sim-bin-wrap small{font-size:9.5px;color:var(--muted);font-family:var(--sans)}
.sim-sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.sim-mode{display:grid;grid-template-columns:1fr 1fr;gap:4px}
.sim-mbtn{display:flex;align-items:baseline;justify-content:center;gap:3px;min-height:32px;padding:3px 4px;border-radius:8px;border:1px solid var(--hair);background:rgba(15,18,28,.85);color:var(--ink-2);font-size:11.5px;font-weight:700;letter-spacing:.01em;line-height:1.25;white-space:nowrap;min-width:0}
.sim-mbtn small{font-size:8.5px;font-weight:600;color:var(--muted);letter-spacing:0}
.sim-mbtn.is-active{border-color:var(--line-2);background:linear-gradient(135deg,rgba(245,215,127,.26),rgba(212,175,55,.08));color:var(--gold-pale);box-shadow:inset 0 1px 0 rgba(255,255,255,.08)}
.sim-mbtn.is-active small{color:var(--gold-hi)}
.sim-body{margin-top:7px}
.sim-hd,.sim-row{display:grid;grid-template-columns:15px 72px 47px 54px minmax(0,1fr);align-items:center;gap:4px}
.sim-hd{font-size:8.5px;color:var(--muted-2);letter-spacing:.02em;line-height:1.3;padding:0 2px 3px;white-space:nowrap}
.sim-hd span:last-child{text-align:right}
.sim-rows{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:3px}
.sim-row{padding:3px 2px;border-radius:8px;border:1px solid rgba(255,255,255,.055);background:rgba(255,255,255,.028);min-height:30px}
.sim-i{font-family:var(--num);font-size:10px;color:var(--muted-2);text-align:center}
.sim-tk{display:inline-flex;align-items:center;gap:1px;min-width:0}
.sim-tk .tb{width:20px;height:20px;border-radius:5px;font-size:12px;box-shadow:inset 0 0 0 1px rgba(255,255,255,.2)}
.sim-tk .t-dash{font-size:10px;margin:0;color:var(--gold-hi)}
.sim-od{font-family:var(--num);font-size:12.5px;font-weight:700;color:var(--gold-pale);white-space:nowrap;letter-spacing:-.01em}
.sim-od small{font-family:var(--sans);font-size:8.5px;font-weight:600;color:var(--gold-hi);margin-left:1px}
.sim-am{font-family:var(--num);font-size:12.5px;font-weight:700;color:#fff;white-space:nowrap;letter-spacing:-.01em}
.sim-am small{font-family:var(--sans);font-size:8.5px;font-weight:600;color:var(--muted);margin-left:1px}
.sim-am.is-zero{color:var(--muted-2)}
.sim-pay{font-family:var(--num);font-size:12.5px;font-weight:700;color:var(--gold-hi);text-align:right;white-space:nowrap;letter-spacing:-.01em}
.sim-pay small{font-family:var(--sans);font-size:8.5px;font-weight:600;color:var(--gold-hi);margin-left:1px}
.sim-total{display:flex;align-items:baseline;flex-wrap:wrap;gap:2px 10px;margin-top:6px;padding-top:5px;border-top:1px dashed rgba(245,215,127,.25);font-size:10.5px;color:var(--ink-2);line-height:1.4}
.sim-total b{font-family:var(--num);font-size:15px;color:var(--gold-pale);font-weight:700;letter-spacing:.01em}
.sim-total small{font-family:var(--sans);font-size:9px;color:var(--gold-hi);margin-left:1px}
.sim-min b{color:#9FE3C0}
.sim-mode-tag{margin-left:auto;font-size:9px;color:var(--muted);white-space:nowrap}
.sim-note{margin-top:5px;font-size:10px;line-height:1.5;color:var(--muted)}
.sim-note.is-warn{color:#FFB454}
.sim-wait{margin-top:6px;padding:8px 9px;border-radius:9px;border:1px dashed var(--line-2);background:rgba(10,12,18,.6);font-size:11.5px;color:var(--ink-2);line-height:1.5;text-align:center}
.sim-wait a{color:var(--gold-hi);text-decoration:underline;font-weight:700}
.sim-foot{margin-top:7px}
.sim-copy{display:flex;align-items:center;justify-content:center;gap:5px;width:100%;min-height:38px;border-radius:10px;border:1px solid var(--line-2);background:linear-gradient(135deg,rgba(245,215,127,.16),rgba(212,175,55,.05));color:var(--gold-pale);font-size:12px;font-weight:700;letter-spacing:.03em;padding:4px 8px}
.sim-copy i{font-style:normal;font-size:13px;line-height:1}
.sim-copy:active{transform:scale(.985)}
.sim-toast{position:fixed;left:50%;bottom:calc(18px + env(safe-area-inset-bottom,0px));transform:translate(-50%,14px);z-index:9999;padding:9px 18px;border-radius:999px;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 40%,#CDA637 100%);color:#171204;font-size:13px;font-weight:700;letter-spacing:.02em;box-shadow:0 8px 24px rgba(0,0,0,.5),0 0 0 1px rgba(245,215,127,.5);opacity:0;pointer-events:none;transition:opacity .2s,transform .2s;max-width:calc(100vw - 32px);text-align:center}
.sim-toast.is-on{opacity:1;transform:translate(-50%,0)}
@media (max-width:639.98px){
  .sim-title{font-size:14px}
  .sim-synth{font-size:12px}
  .sim-synth b{font-size:21px}
  .sim-badge{font-size:11px;padding:1px 9px}
  .sim-bbtn{min-height:34px;font-size:13.5px;padding:3px 9px}
  .sim-bin{height:34px;width:80px;font-size:15px}
  .sim-mbtn{min-height:36px;font-size:12.5px}
  .sim-hd,.sim-row{grid-template-columns:16px 76px 50px 58px minmax(0,1fr);gap:4px}
  .sim-tk .tb{width:22px;height:22px;font-size:13px}
  .sim-od,.sim-am,.sim-pay{font-size:13.5px}
  .sim-i{font-size:11px}
  .sim-row{min-height:34px;padding:4px 2px}
  .sim-total{font-size:11px}
  .sim-total b{font-size:16.5px}
  .sim-copy{min-height:42px;font-size:13px}
  .tkt-odds{font-size:15px}
  .tkt-odds small{font-size:9.5px}
}
@media (max-width:379.98px){
  .sim-hd,.sim-row{grid-template-columns:13px 68px 44px 50px minmax(0,1fr);gap:3px}
  .sim-tk .tb{width:20px;height:20px;font-size:12px}
  .sim-od,.sim-am,.sim-pay{font-size:12px}
  .sim-bin{width:70px}
}

'''
res_css = '''
/* ---------- race results: 10分おき自動反映（確定Rの1行結果バー / ピル済・🎯 / 全R終了タイル） ---------- */
.rc-result{display:flex;align-items:center;flex-wrap:nowrap;gap:5px;margin-top:5px;padding:4px 8px 4px 7px;border-radius:9px;border:1px solid rgba(212,175,55,.5);background:linear-gradient(90deg,rgba(30,24,10,.97) 0%,rgba(10,10,12,.985) 52%,rgba(30,24,10,.97) 100%);box-shadow:inset 0 1px 0 rgba(245,215,127,.14),0 4px 12px rgba(0,0,0,.35);font-size:11px;line-height:1.3;color:var(--gold-pale);white-space:nowrap;min-width:0;overflow:hidden}
.rc-result.is-hit{border-color:#F5D77F;box-shadow:inset 0 1px 0 rgba(245,215,127,.22),0 0 0 1px rgba(245,215,127,.32),0 4px 14px rgba(212,175,55,.24)}
.rc-result .rr-kon{flex-shrink:0;font-size:9.5px;font-weight:700;letter-spacing:.06em;color:#1a1405;background:linear-gradient(135deg,#F7E3A1,#D4AF37);padding:1px 6px;border-radius:999px;line-height:1.55}
.rc-result .rr-order{display:inline-flex;align-items:center;flex-shrink:0}
.rc-result .rr-dash{font-family:var(--num);font-size:11px;line-height:1;color:var(--gold-hi);margin:0 1.5px;font-weight:700}
.rc-result .rr-order .boat.xs{width:21px;height:21px;font-size:12px;border-radius:5px;margin:0}
.rc-result .rr-slash{color:var(--gold-lo);flex-shrink:0}
.rc-result .rr-g{font-size:10px;color:var(--ink-2);letter-spacing:.02em;flex-shrink:0}
.rc-result .rr-pay{font-family:var(--num);font-weight:700;font-size:14px;line-height:1.2;color:var(--gold-hi);letter-spacing:.01em;flex-shrink:0}
.rc-result .rr-pay small{font-family:var(--sans);font-size:9px;font-weight:600;margin-left:1px;color:var(--gold-hi)}
.rc-result .rr-hit{margin-left:auto;flex-shrink:0;font-size:10px;font-weight:700;letter-spacing:.03em;color:#1a1405;background:linear-gradient(135deg,#FFF6D8 0%,#F7E3A1 28%,#D4AF37 68%,#F9E7AD 100%);padding:2px 7px;border-radius:999px;line-height:1.5;box-shadow:0 1px 8px rgba(212,175,55,.5),inset 0 1px 0 rgba(255,255,255,.6)}

/* レースピル(1R〜12R)の 済 / 🎯 バッジ（サイズを変えず「1R」の右肩に小さく。厳選Rは👑と重ならないよう左に添える） */
.r12-res{display:inline-block;font-size:7.5px;font-weight:700;line-height:1.3;letter-spacing:0;padding:0 2px;border-radius:4px;color:#1a1405;background:linear-gradient(135deg,#F7E3A1,#D4AF37);vertical-align:top;margin:0 0 0 1px;position:relative;top:-1px;pointer-events:none}
.r12-res.is-hit{background:none;padding:0;font-size:10px;line-height:1;filter:drop-shadow(0 0 3px rgba(245,215,127,.7))}
.r12b.is-active .r12-res:not(.is-hit){background:#1b1404;color:#F7E3A1;box-shadow:0 0 0 1px rgba(27,20,4,.4)}

/* 厳選10レース即ジャンプのピル（12R）にも小さく 済 / 🎯 */
.rp-res{display:inline-flex;align-items:center;flex-shrink:0;font-size:8px;font-weight:700;line-height:1.5;padding:0 3px;border-radius:4px;color:#1a1405;background:linear-gradient(135deg,#F7E3A1,#D4AF37);letter-spacing:.02em}
.rp-res.is-hit{background:none;padding:0;font-size:10px;line-height:1;filter:drop-shadow(0 0 3px rgba(245,215,127,.8))}

/* 24場タイル: 12Rすべて確定した場は「全R終了」 */
.vt-done-tag{display:none;margin-top:auto;font-family:var(--sans);font-size:9px;font-weight:700;letter-spacing:.04em;color:#1a1405;background:linear-gradient(135deg,#F7E3A1,#CDA637);border-radius:5px;padding:1px 0;text-align:center;line-height:1.55;white-space:nowrap}
.vtile.is-done{border-color:rgba(212,175,55,.55);background:linear-gradient(180deg,rgba(34,29,14,.9),rgba(15,14,10,.95))}
.vtile.has-race.is-done{border-left-color:var(--gold)}
.vtile.is-done .vt-time{display:none}
.vtile.is-done .vt-done-tag{display:block}
.vtile.is-done.dl-warn,.vtile.is-done.dl-urgent{animation:none;box-shadow:none;border-color:rgba(212,175,55,.55)}

/* ---------- 中止・不成立（返還）: タイル中止バッジ / 12Rピル中止 / 中止バー / 返還表示（黒×金VIPトーン＋落ち着いたワインレッド） ---------- */
.vt-cxl{display:none;margin-top:auto;font-family:var(--sans);font-size:9px;font-weight:700;letter-spacing:.06em;color:#FFE3E6;background:linear-gradient(135deg,#8A3B48 0%,#5C2630 55%,#7C3340 100%);border:1px solid rgba(240,168,176,.42);border-radius:5px;padding:1px 0;text-align:center;line-height:1.55;white-space:nowrap;box-shadow:inset 0 1px 0 rgba(255,255,255,.12)}
.vtile.is-canceled{border-color:rgba(197,107,120,.55);background:linear-gradient(180deg,rgba(38,22,26,.92),rgba(14,11,13,.96))}
.vtile.has-race.is-canceled{border-left-color:#C56B78}
.vtile.is-canceled .vt-time{display:none}
.vtile.is-canceled .vt-done-tag{display:none}
.vtile.is-canceled .vt-cxl{display:block}
.vtile.is-canceled .vt-crown{display:none}
.vtile.is-canceled.dl-warn,.vtile.is-canceled.dl-urgent{animation:none;box-shadow:none;border-color:rgba(197,107,120,.55)}

.r12b.is-canceled{border-color:rgba(197,107,120,.5);background:linear-gradient(180deg,rgba(38,22,26,.92),rgba(14,11,13,.95))}
.r12b.is-canceled .r12-no{color:#FFC9CE}
.r12b.is-canceled .r12-t{color:#A88A8F}
.r12b.is-canceled.is-active{background:linear-gradient(135deg,#F1C3C9 0%,#D98F9B 45%,#B25E6C 100%);border-color:transparent;box-shadow:0 4px 14px rgba(197,107,120,.28)}
.r12b.is-canceled.is-active .r12-no,.r12b.is-canceled.is-active .r12-t{color:#2a0d12}
.r12-res.is-cxl{background:linear-gradient(135deg,#F1C3C9,#C56B78);color:#2a0d12}
.r12b.is-active .r12-res.is-cxl{background:#3a161d;color:#FFD9DC;box-shadow:0 0 0 1px rgba(58,22,29,.4)}

.rp-res.is-cxl{background:linear-gradient(135deg,#F1C3C9,#C56B78);color:#2a0d12}

.rc-result.is-canceled{border-color:rgba(197,107,120,.55);background:linear-gradient(90deg,rgba(56,26,32,.97) 0%,rgba(12,10,12,.985) 52%,rgba(56,26,32,.97) 100%);box-shadow:inset 0 1px 0 rgba(255,200,210,.12),0 4px 12px rgba(0,0,0,.35);color:#FFE3E6}
.rc-result.is-canceled .rr-kon{background:linear-gradient(135deg,#F5CDD2,#C56B78);color:#2a0d12}
.rc-result .rr-cxl-tx{min-width:0;flex:1 1 auto;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:11px;font-weight:700;letter-spacing:.01em;color:#FFE3E6}

.rc-close.is-canceled{border-color:rgba(197,107,120,.5);background:rgba(197,107,120,.12)}
.rc-close.is-canceled small{color:#E9B6BC}
.rc-close.is-canceled b{color:#FFD9DC}

.ab-lock.is-canceled,.ch-lock.is-canceled{background:rgba(197,107,120,.13);border:1px solid rgba(197,107,120,.4);color:#FFD9DC}
.ab-lock.is-canceled .ic,.ch-lock.is-canceled .ic{color:#E9B6BC}

.rb-item.rb-refund{border-color:rgba(197,107,120,.42);border-left:3px solid #C56B78;background:linear-gradient(90deg,rgba(197,107,120,.1),rgba(11,13,20,.88) 70%)}
.rb-tag.is-refund{color:#FFD9DC;border:1px solid rgba(220,120,130,.5);background:rgba(220,120,130,.12)}
.rb-pl.is-zero{color:var(--ink-2)}

.vip-hist-item.is-refund{border-color:rgba(197,107,120,.4);background:linear-gradient(90deg,rgba(197,107,120,.12),rgba(197,107,120,.02))}
.vip-hist-item.is-refund .vip-hist-txt b{color:#FFD9DC}

@media (max-width:639.98px){
  .rc-result{font-size:11.5px;padding:5px 8px 5px 7px;gap:5px}
  .rc-result .rr-kon{font-size:10px}
  .rc-result .rr-order .boat.xs{width:22px;height:22px;font-size:12.5px}
  .rc-result .rr-pay{font-size:15px}
  .rc-result .rr-hit{font-size:10.5px}
  .r12-res{font-size:8px}
  .r12-res.is-hit{font-size:10px}
  .vt-done-tag{font-size:9.5px}
  .vt-cxl{font-size:9.5px}
}
@media (max-width:359.98px){
  .rc-result{gap:3px;font-size:10.5px;padding:4px 6px}
  .rc-result .rr-order .boat.xs{width:19px;height:19px;font-size:11px}
  .rc-result .rr-pay{font-size:13px}
  .rc-result .rr-hit{font-size:9.5px;padding:1px 5px}
  .r12-res{font-size:7px;padding:0 1px}
  .r12-res.is-hit{font-size:9px;padding:0}
}
'''

hero_css = '''
/* ---------- HERO: PREMIUM EDITION（漆黒×シャンパンゴールド） ---------- */
.hero{padding:15px 0 13px;min-height:154px;border-bottom:1px solid rgba(212,175,55,.42)}
.hero::before{content:"";position:absolute;left:0;right:0;top:0;height:2px;z-index:3;background:linear-gradient(90deg,rgba(249,231,173,0) 0%,rgba(249,231,173,.55) 16%,#F7E6AE 50%,rgba(249,231,173,.55) 84%,rgba(249,231,173,0) 100%);box-shadow:0 0 14px rgba(245,215,127,.45)}
.hero::after{content:"";position:absolute;inset:0;z-index:0;pointer-events:none;background:
  radial-gradient(70% 110% at 96% -10%,rgba(233,199,110,.34) 0%,rgba(212,175,55,.10) 38%,transparent 66%),
  radial-gradient(60% 110% at 2% 106%,rgba(212,175,55,.16) 0%,transparent 64%),
  repeating-linear-gradient(115deg,rgba(247,226,160,.06) 0 1px,transparent 1px 9px)}
.hero-in{position:relative;z-index:1}
.hero-bg::after{background:linear-gradient(90deg,rgba(7,8,12,.92) 0%,rgba(8,10,15,.70) 46%,rgba(9,11,16,.28) 100%),linear-gradient(180deg,rgba(7,8,12,.40) 0%,rgba(7,8,12,0) 40%,rgba(7,8,12,.86) 100%)}
.hero .hero-eyebrow{display:flex;align-items:center;gap:7px;font-family:var(--num);font-size:9.5px;letter-spacing:.18em;color:var(--gold-hi);text-transform:uppercase;text-shadow:0 1px 6px rgba(0,0,0,.7)}
.hero .hero-eyebrow i{display:inline-block;width:16px;height:1px;background:linear-gradient(90deg,transparent,var(--gold),transparent)}
.hero .hero-eyebrow b{font-weight:700}
.hero-brand{display:flex;align-items:center;gap:7px;margin-top:7px;font-family:var(--num);font-size:9.5px;letter-spacing:.22em;line-height:1.2;text-transform:uppercase;white-space:nowrap;overflow:hidden}
.hero-brand .hb-main{font-weight:700;background:linear-gradient(90deg,#F9E7AD 0%,#E6C766 46%,#F7E6AE 74%,#C9A13A 100%);-webkit-background-clip:text;background-clip:text;color:transparent;-webkit-text-fill-color:transparent;filter:drop-shadow(0 1px 4px rgba(0,0,0,.6))}
.hero-brand .hb-dash{flex:0 0 auto;letter-spacing:0;color:#D4AF37}
.hero-brand .hb-ed{flex:0 0 auto;padding:2px 6px 1px;border-radius:4px;border:1px solid rgba(212,175,55,.55);font-size:8px;letter-spacing:.18em;color:#F7E6AE;background:linear-gradient(180deg,rgba(52,44,22,.72),rgba(18,16,10,.82));box-shadow:inset 0 1px 0 rgba(255,255,255,.16),0 1px 4px rgba(0,0,0,.45)}
.hero .hero-title-row{display:flex;align-items:center;justify-content:space-between;gap:6px 10px;margin-top:6px}
.hero .hero-title-row h1{margin-top:0;min-width:0;font-family:var(--serif);font-weight:600;font-size:clamp(20px,5.4vw,33px);line-height:1.22;letter-spacing:.055em;color:var(--ink);text-shadow:none}
.hero .hero-title-row h1 .h1-seg{display:inline-block;white-space:nowrap;background:linear-gradient(180deg,#FFFDF4 0%,#FBF0C8 26%,#EFD27A 52%,#C9A13A 74%,#F3DD97 100%);-webkit-background-clip:text;background-clip:text;color:transparent;-webkit-text-fill-color:transparent;filter:drop-shadow(0 3px 12px rgba(0,0,0,.7))}
.hero-sub{margin-top:6px;font-size:10.5px;letter-spacing:.04em;color:#d8cfb4;line-height:1.65;text-shadow:0 2px 10px rgba(0,0,0,.75)}
.hero-sub .hs-seg{display:inline-block;white-space:nowrap}
.hero-sub .hs-seg + .hs-seg{margin-left:.12em}
.hero .hero-chips{margin-top:10px;display:flex;flex-wrap:wrap;gap:6px 6px}
.hero .hero-chips li{position:relative;display:inline-flex;align-items:baseline;gap:4px;padding:3px 11px;border-radius:9px;border:1px solid transparent;font-size:10px;font-weight:600;letter-spacing:.06em;line-height:1.65;color:#e8dcbe;white-space:nowrap;
  background:linear-gradient(180deg,rgba(38,33,20,.92) 0%,rgba(13,14,19,.94) 50%,rgba(26,22,13,.96) 100%) padding-box,linear-gradient(140deg,rgba(252,240,196,.9) 0%,rgba(197,155,39,.5) 28%,rgba(94,74,22,.6) 54%,rgba(245,215,127,.82) 78%,rgba(140,112,36,.45) 100%) border-box;
  box-shadow:0 5px 14px rgba(0,0,0,.5),inset 0 1px 0 rgba(255,255,255,.14),inset 0 -7px 9px -7px rgba(212,175,55,.28)}
.hero .hero-chips li::before{content:"";position:absolute;left:6px;right:6px;top:0;height:1px;pointer-events:none;background:linear-gradient(90deg,transparent,rgba(252,240,196,.85) 50%,transparent)}
.hero .hero-chips b{font-family:var(--num);font-weight:700;font-size:13px;letter-spacing:0;line-height:1;background:linear-gradient(180deg,#FFF8E1 0%,#F7DF95 40%,#E2BF55 68%,#B89432 100%);-webkit-background-clip:text;background-clip:text;color:transparent;-webkit-text-fill-color:transparent}
@media (min-width:900px){
  .hero{padding:24px 0 21px;min-height:176px}
  .hero .hero-eyebrow{font-size:10px}
  .hero-brand{font-size:10.5px}
  .hero .hero-title-row{margin-top:7px;gap:10px 18px}
  .hero .hero-title-row h1{font-size:34px}
  .hero-sub{font-size:13px;letter-spacing:.05em}
  .hero .hero-chips li{font-size:11px;padding:4px 13px}
  .hero .hero-chips b{font-size:15px}
}

/* ---------- hero access counter: 漆黒ガラス × 極細シャンパンゴールド枠 (今日 / 累計) ---------- */
.hero-title-row{display:flex;align-items:center;justify-content:space-between;gap:6px 10px;margin-top:3px}
.hero-title-row h1{margin-top:0;min-width:0}
.pv-counter{position:relative;flex:0 0 auto;display:inline-flex;align-items:stretch;padding:4px 10px 4px 9px;border-radius:12px;border:1px solid transparent;
  background:linear-gradient(165deg,rgba(20,23,34,.94) 0%,rgba(7,9,14,.97) 100%) padding-box,linear-gradient(135deg,rgba(252,240,196,.95) 0%,rgba(212,175,55,.42) 24%,rgba(107,84,24,.6) 50%,rgba(245,215,127,.8) 76%,rgba(168,134,43,.36) 100%) border-box;
  box-shadow:0 8px 22px rgba(0,0,0,.55),0 0 0 1px rgba(0,0,0,.3),inset 0 1px 0 rgba(255,255,255,.09),inset 0 0 20px rgba(212,175,55,.08)}
.pv-counter::before{content:"";position:absolute;left:8px;right:8px;top:0;height:1px;background:linear-gradient(90deg,transparent,rgba(252,240,196,.9) 50%,transparent);pointer-events:none}
.pv-counter::after{content:"";position:absolute;left:8px;right:8px;bottom:0;height:1px;background:linear-gradient(90deg,transparent,rgba(212,175,55,.4) 50%,transparent);pointer-events:none}
.pv-ic{display:inline-flex;align-items:center;align-self:center;margin-right:7px;color:var(--gold-hi);opacity:.92;filter:drop-shadow(0 0 5px rgba(245,215,127,.4))}
.pv-ic svg{width:13px;height:13px;display:block}
.pv-cell{display:flex;flex-direction:column;align-items:center;justify-content:center;min-width:36px;line-height:1}
.pv-k{font-family:var(--sans);font-size:7.5px;font-weight:700;letter-spacing:.14em;line-height:1;margin-bottom:2px;color:var(--gold-hi);opacity:.82;white-space:nowrap}
.pv-v{display:block;font-family:ui-monospace,"SF Mono",Menlo,Consolas,"Courier New",monospace;font-variant-numeric:tabular-nums;font-size:14px;font-weight:600;letter-spacing:.01em;line-height:1;min-width:2.2ch;text-align:center;white-space:nowrap;
  background:linear-gradient(180deg,#FFF8E1 0%,#F7DF95 38%,#E2BF55 66%,#B89432 100%);-webkit-background-clip:text;background-clip:text;color:transparent;-webkit-text-fill-color:transparent}
.pv-v.is-on{animation:pvIn .55s ease-out both}
@keyframes pvIn{0%{opacity:0;transform:translateY(2px)}100%{opacity:1;transform:none}}
.pv-bar{flex:0 0 auto;width:1px;margin:2px 7px;background:linear-gradient(180deg,rgba(245,215,127,0),rgba(245,215,127,.65) 50%,rgba(245,215,127,0))}
@media (prefers-reduced-motion:reduce){.pv-v.is-on{animation:none}}
@media (min-width:900px){
  .hero-title-row{margin-top:4px;gap:10px 18px}
  .pv-counter{padding:5px 14px 5px 12px;border-radius:14px}
  .pv-ic{margin-right:9px}
  .pv-ic svg{width:15px;height:15px}
  .pv-cell{min-width:46px}
  .pv-k{font-size:8.5px;letter-spacing:.16em;margin-bottom:3px}
  .pv-v{font-size:19px}
  .pv-bar{margin:3px 9px}
}

/* ---------- HERO: gold watermark (original inline SVG line-art) + foil emblem stamp ---------- */
.hero-wm{position:absolute;right:0;top:0;bottom:0;width:76%;max-width:520px;z-index:0;pointer-events:none;opacity:.13;color:#f7e0a0;
  -webkit-mask-image:linear-gradient(90deg,transparent 0%,rgba(0,0,0,.45) 16%,#000 34%);mask-image:linear-gradient(90deg,transparent 0%,rgba(0,0,0,.45) 16%,#000 34%)}
.hero-wm svg{display:block;width:100%;height:100%}
.hero-seal{position:absolute;right:0;top:-6px;width:56px;height:56px;z-index:2;pointer-events:none;filter:drop-shadow(0 2px 5px rgba(0,0,0,.55)) drop-shadow(0 0 9px rgba(245,215,127,.3))}
.hero-seal text{font-family:var(--num);font-weight:700}

'''
# ---------------------------------------------------------------- icons (champagne-gold inline SVG)
icon_css = '''
/* ---------- champagne-gold inline SVG icon system (100% original vector / 絵文字なし) ---------- */
.ic{display:inline-block;width:1.05em;height:1.05em;vertical-align:-.16em;flex-shrink:0}
.mtab-ic{display:inline-flex;align-items:center;justify-content:center}
.mtab-ic svg{width:1.18em;height:1.18em;display:block}
.blk-title .ic{width:1.1em;height:1.1em;margin-right:2px;color:var(--gold-hi);vertical-align:-.18em}
.sbtn .ic{width:1.05em;height:1.05em;margin-right:2px}
.route-title .ic{width:1.1em;height:1.1em;margin-right:2px}
.sim-title .ic{width:1.08em;height:1.08em;margin-right:2px;color:var(--gold-hi)}
.sim-copy .ic{width:1.15em;height:1.15em}
.rc-cat .ic{width:1em;height:1em;margin-right:1px;vertical-align:-.14em}
.rr-hit .ic{width:1.05em;height:1.05em;vertical-align:-.16em}
.sim-badge .ic{width:1.05em;height:1.05em;vertical-align:-.16em}
.r12-res.is-hit svg,.rp-res.is-hit svg{width:11px;height:11px;display:block;color:#F5D77F}
.goto-all .ic{width:1.1em;height:1.1em;color:var(--gold-hi)}
.stars .ic{width:1.05em;height:1.05em;vertical-align:-.12em}
.star-on .ic{fill:currentColor}
.rk-medal{display:inline-flex;align-items:center;justify-content:center;width:14px;height:14px;border-radius:50%;font-family:var(--num);font-weight:700;font-size:9px;line-height:1;font-style:normal;background:rgba(0,0,0,.2);box-shadow:inset 0 0 0 1px rgba(0,0,0,.16)}
.vt-crown{display:inline-flex;align-items:center}
.vt-crown svg{width:12px;height:12px;display:block;color:var(--gold-hi);filter:drop-shadow(0 1px 4px rgba(212,175,55,.5))}
.r12-crown{display:inline-flex;align-items:center}
.r12-crown svg{width:10px;height:10px;display:block;color:var(--gold-hi)}
.vt-kind{display:inline-flex;align-items:center;color:var(--gold-hi)}
.vt-kind svg{width:12px;height:12px;display:block}
.nb-flame svg{width:19px;height:19px;display:block;color:var(--gold-hi);filter:drop-shadow(0 0 10px rgba(212,175,55,.6))}
.premium-title .ic{width:1.05em;height:1.05em;color:var(--gold-hi);vertical-align:-.12em}
.stats-title .ic{width:1.1em;height:1.1em;margin-right:3px;color:var(--gold-hi)}
.stats-start .ic{width:1.1em;height:1.1em;margin-right:2px;color:var(--gold-hi);vertical-align:-.16em}
.wg-goto .ic{width:1.05em;height:1.05em;margin-right:2px}
.brand-mark.brand-logo-wrap{width:48px;height:48px;padding:0;border:1.5px solid rgba(245,215,127,.9);background:#0a0a0c;overflow:hidden;box-shadow:0 0 0 1px rgba(0,0,0,.5),0 2px 10px rgba(0,0,0,.55),0 0 14px rgba(212,175,55,.35)}
.brand-logo{width:100%;height:100%;display:block;border-radius:50%;object-fit:cover}
@media (min-width:640px){.brand-mark.brand-logo-wrap{width:52px;height:52px}}
@media (max-width:359.98px){.mtab-ic svg{width:1.05em;height:1.05em}}
'''

# ---------------------------------------------------------------- VIP PEGASUS CARD + 無料バーチャルベット (PGcoin)
vip_css = '''
/* ---------- VIP PEGASUS CARD (漆黒×ブラッシュドゴールドのブラックカード) ---------- */
/* コンパクト時のヘッダー右「収支・順位」ショートカット（展開時は本体の大ボタンを使う） */
.vip-mini-rank{display:none;align-items:center;justify-content:center;gap:2px;min-height:28px;padding:0 7px;border-radius:999px;border:1px solid rgba(245,215,127,.6);background:linear-gradient(180deg,rgba(64,52,22,.85),rgba(24,20,10,.85));color:#FFE9A8;font-size:10px;font-weight:800;letter-spacing:.01em;white-space:nowrap;cursor:pointer;box-shadow:inset 0 1px 0 rgba(255,255,255,.18);-webkit-tap-highlight-color:transparent}
.vip-mini-rank .ic{width:1.05em;height:1.05em;color:var(--gold-hi);display:block}
.vip-mini-rank:active{transform:scale(.96)}
.vip-mini-rank:focus-visible{outline:none;box-shadow:0 0 0 2px #0b0b0c,0 0 0 4px #f5d77f}
.vipcard.is-compact .vip-mini-rank{display:inline-flex}
.viptop{margin-top:8px;margin-bottom:14px}
.vipcard{position:relative;border-radius:18px;padding:13px 12px 13px;color:#f4ecd6;overflow:hidden;
  background:linear-gradient(148deg,#242019 0%,#0c0c0d 30%,#13110c 62%,#1f1a10 100%) padding-box,
             linear-gradient(135deg,#fbeec4 0%,#c49a34 18%,#3d3113 44%,#d4af37 66%,#f7e6b0 86%,#8a6a1e 100%) border-box;
  border:1.5px solid transparent;
  box-shadow:0 10px 24px rgba(0,0,0,.62),0 2px 6px rgba(0,0,0,.4),0 0 0 1px rgba(0,0,0,.45),inset 0 1px 0 rgba(255,255,255,.14),inset 0 0 46px rgba(212,175,55,.08)}
.vipcard::before{content:"";position:absolute;inset:0;pointer-events:none;opacity:.5;
  background:repeating-linear-gradient(115deg,rgba(255,235,170,.05) 0 1px,transparent 1px 5px)}
.vipcard::after{content:"";position:absolute;right:-30%;top:-60%;width:90%;height:200%;pointer-events:none;
  background:radial-gradient(closest-side,rgba(245,215,127,.16),transparent 70%)}
.vipcard>*{position:relative;z-index:1}
.vip-head{display:flex;align-items:center;justify-content:space-between;gap:8px}
.vip-brand{display:flex;align-items:center;gap:8px;min-width:0}
.vip-emblem{width:50px;height:50px;border-radius:50%;flex-shrink:0;border:1.5px solid rgba(245,215,127,.78);object-fit:cover;background:#0b0b0c;
  box-shadow:0 0 0 3px rgba(212,175,55,.16),0 4px 16px rgba(0,0,0,.65)}
.vip-titles{min-width:0}
.vip-kicker{font-family:var(--num);font-size:9px;letter-spacing:.24em;color:var(--gold-hi);line-height:1.3;text-transform:uppercase;white-space:nowrap}
.vip-title{margin-top:2px;font-family:var(--serif);font-weight:700;font-size:15.5px;letter-spacing:.04em;line-height:1.28;
  background:linear-gradient(180deg,#FFF7DC 0%,#F3D67E 42%,#C9A43A 100%);-webkit-background-clip:text;background-clip:text;color:transparent;-webkit-text-fill-color:transparent}
/* 金色ICチップ＝カード縮小／展開トグルボタン（チップ横に極小シェブロンのヒント） */
.vip-chip{display:inline-flex;align-items:center;gap:4px;flex-shrink:0;min-height:32px;padding:0;border:0;background:none;cursor:pointer;-webkit-tap-highlight-color:transparent;font:inherit;color:inherit}
.vip-chip-face{width:38px;height:28px;border-radius:6px;border:1px solid rgba(245,215,127,.7);display:grid;place-items:center;color:#2a2008;
  background:linear-gradient(135deg,#f7e6b0,#b38728 55%,#e8c968);box-shadow:inset 0 1px 0 rgba(255,255,255,.6),0 2px 8px rgba(0,0,0,.5);
  transition:transform .12s ease,box-shadow .16s ease,filter .16s ease}
.vip-chip-face svg{width:26px;height:20px;display:block}
.vip-chip-cue{display:inline-flex;align-items:center;justify-content:center;width:17px;height:17px;flex-shrink:0;border-radius:50%;border:1px solid rgba(245,215,127,.55);color:var(--gold-hi);background:rgba(212,175,55,.14)}
.vip-chip-cue .ic{width:10px;height:10px;display:block;transition:transform .24s ease}
.vip-chip:hover .vip-chip-face{filter:brightness(1.08);box-shadow:inset 0 1px 0 rgba(255,255,255,.78),0 0 0 1.5px rgba(245,215,127,.42),0 4px 12px rgba(212,175,55,.55)}
.vip-chip:active .vip-chip-face{transform:scale(.92)}
.vip-chip:focus-visible{outline:none}
.vip-chip:focus-visible .vip-chip-face{box-shadow:0 0 0 2px #0b0b0c,0 0 0 4px #f5d77f}
.vipcard.is-compact .vip-chip-cue .ic{transform:rotate(180deg)}
.vipcard.is-compact .vip-chip-face{box-shadow:inset 0 1px 0 rgba(255,255,255,.72),0 0 0 1.5px rgba(245,215,127,.5),0 0 10px rgba(245,215,127,.5)}
@media (prefers-reduced-motion:reduce){.vipcard.is-compact .vip-chip-face{animation:none}}
.vip-points{list-style:none;margin:9px 0 0;padding:8px 11px;border-radius:11px;border:1px solid rgba(212,175,55,.26);
  background:linear-gradient(180deg,rgba(0,0,0,.32),rgba(6,6,8,.24));
  box-shadow:inset 0 1px 0 rgba(255,240,200,.08);
  display:flex;flex-direction:column;gap:5px}
.vip-points li{display:flex;align-items:center;gap:7px;font-size:12px;font-weight:700;letter-spacing:.02em;line-height:1.5;color:#F1E3BA}
.vip-points .vp-ic{display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;width:15px;height:15px;color:#F3D67E}
.vip-points .vp-ic svg{width:100%;height:100%;display:block}
.vip-points .vp-em{font-style:normal;font-weight:800;color:#FFE9A8}
@media (min-width:640px){.vip-points{padding:10px 14px;gap:6px}.vip-points li{font-size:13.5px}.vip-points .vp-ic{width:16px;height:16px}}
.vip-row{display:flex;align-items:flex-end;justify-content:space-between;gap:8px;margin-top:10px}
.vip-k{display:block;font-size:8.5px;letter-spacing:.14em;color:var(--gold-hi);opacity:.85;line-height:1.3;white-space:nowrap}
.vip-bal{min-width:0}
.vip-bal-v{display:flex;align-items:baseline;gap:4px;line-height:1.1;margin-top:1px}
.vip-bal-v b{font-family:var(--num);font-weight:700;font-size:31px;letter-spacing:.01em;color:#FFF4CD;text-shadow:0 2px 14px rgba(212,175,55,.35);white-space:nowrap}
.vip-bal-v small{font-family:var(--num);font-size:10.5px;letter-spacing:.08em;color:var(--gold-hi)}
.vip-cno{text-align:right;flex-shrink:0}
.vip-cno-v{display:block;font-family:var(--num);font-size:11.5px;letter-spacing:.1em;color:#e9dcb8;margin-top:2px;white-space:nowrap}
.vip-stats{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:5px;margin:10px 0 0}
.vip-stat{padding:5px 8px 5px;border-radius:9px;border:1px solid rgba(245,215,127,.2);background:linear-gradient(180deg,rgba(255,255,255,.055),rgba(0,0,0,.18));min-width:0}
.vip-stat dt{font-size:8.5px;letter-spacing:.08em;color:var(--muted);line-height:1.4;white-space:nowrap}
.vip-stat dd{margin:1px 0 0;font-family:var(--num);font-weight:700;font-size:16.5px;line-height:1.2;color:var(--gold-pale);white-space:nowrap;letter-spacing:.01em}
.vip-stat dd small{font-family:var(--sans);font-size:8.5px;font-weight:600;color:var(--gold-hi);margin-left:2px}
.vip-stat dd.is-plus{color:#4ADE80}
.vip-stat dd.is-minus{color:#FF6B7A}
.vip-stat dd.is-zero{color:#EDEAE2}
@media (min-width:640px){.vip-stats{grid-template-columns:repeat(4,minmax(0,1fr));gap:7px}.vip-stat dd{font-size:19px}}
.vip-acts{display:flex;flex-wrap:wrap;gap:6px;margin-top:9px}
.vip-x{display:inline-flex;align-items:center;justify-content:center;gap:5px;flex:1 1 150px;min-height:40px;padding:5px 10px;border-radius:10px;border:1px solid rgba(245,215,127,.62);color:#fff;
  background:linear-gradient(180deg,rgba(255,255,255,.09),rgba(255,255,255,.02));font-size:12px;font-weight:700;letter-spacing:.03em;white-space:nowrap;
  box-shadow:inset 0 1px 0 rgba(255,255,255,.14),0 4px 14px rgba(0,0,0,.35)}
.vip-x:active{transform:scale(.985)}
.vip-xg{font-family:var(--num);font-size:15px;line-height:1;color:#fff}
.vip-revive{display:flex;align-items:center;justify-content:center;gap:5px;flex:1 1 100%;min-height:40px;padding:4px 10px;border-radius:10px;border:1px solid transparent;cursor:pointer;
  background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 38%,#CDA637 70%,#EFD078 100%);color:#171204;font-size:12px;font-weight:700;letter-spacing:.02em;
  box-shadow:0 4px 14px rgba(212,175,55,.32),inset 0 1px 0 rgba(255,255,255,.55);text-align:left}
.vip-revive span{display:flex;flex-direction:column;line-height:1.25;min-width:0}
.vip-revive small{font-size:8.5px;font-weight:600;color:#3a2c06;white-space:nowrap}
.vip-revive .ic{width:1.5em;height:1.5em;flex-shrink:0}
.vip-revive.is-on{box-shadow:0 4px 18px rgba(245,215,127,.55),inset 0 1px 0 rgba(255,255,255,.66)}
.vip-revive[disabled]{background:rgba(255,255,255,.06);color:var(--muted-2);border-color:rgba(255,255,255,.1);box-shadow:none;cursor:default;animation:none}
.vip-revive[disabled] small{color:var(--muted-2)}
.vip-note{margin-top:8px;padding-bottom:1px;font-size:9px;line-height:1.6;color:var(--muted);letter-spacing:.01em}
.vip-banner{display:flex;align-items:center;gap:7px;margin:-2px 0 9px;padding:7px 9px;border-radius:11px;border:1px solid rgba(255,246,216,.85);color:#1a1405;
  background:linear-gradient(100deg,#FFF6D8 0%,#F7E3A1 30%,#E2BF55 60%,#F9E7AD 100%);box-shadow:0 6px 20px rgba(212,175,55,.42),inset 0 1px 0 rgba(255,255,255,.75);
  animation:vipBang .5s ease-out both}
.vip-banner-ic{display:inline-flex;flex-shrink:0;color:#1a1405}
.vip-banner-ic svg{width:22px;height:22px;display:block;fill:currentColor}
.vip-banner-tx{min-width:0;line-height:1.3;flex:1}
.vip-banner-tx b{display:block;font-family:var(--serif);font-size:14.5px;font-weight:700;letter-spacing:.03em;white-space:nowrap}
.vip-banner-tx small{display:block;font-size:10px;font-weight:600;color:#3d2f08;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.vip-banner-x{margin-left:auto;flex-shrink:0;width:26px;height:26px;border-radius:50%;background:rgba(26,20,5,.12);color:#1a1405;font-size:15px;line-height:1;display:grid;place-items:center}
@keyframes vipBang{0%{opacity:0;transform:translateY(-6px) scale(.98)}100%{opacity:1;transform:none}}
.vip-hist{margin-top:6px;border-radius:14px;border:1px solid var(--line);background:linear-gradient(180deg,rgba(22,26,39,.9),rgba(11,13,20,.94));padding:8px 9px;box-shadow:0 8px 22px rgba(0,0,0,.3)}
.vip-hist-head{display:flex;align-items:baseline;justify-content:space-between;gap:6px}
.vip-hist-title{display:inline-flex;align-items:center;gap:4px;font-family:var(--serif);font-size:12.5px;font-weight:600;color:var(--gold-pale);letter-spacing:.04em}
.vip-hist-title .ic{width:1.1em;height:1.1em;color:var(--gold-hi)}
.vip-hist-sub{font-size:9px;color:var(--muted-2);white-space:nowrap}
.vip-hist-list{display:flex;flex-direction:column;gap:4px;margin-top:6px}
.vip-hist-item{display:flex;align-items:center;gap:6px;padding:5px 7px;border-radius:9px;border:1px solid rgba(255,255,255,.06);background:rgba(255,255,255,.03);min-width:0}
.vip-hist-item.is-hit{border-color:rgba(245,215,127,.5);background:linear-gradient(90deg,rgba(212,175,55,.16),rgba(212,175,55,.03))}
.vip-hist-txt{min-width:0;flex:1;line-height:1.35}
.vip-hist-txt b{display:block;font-size:11.5px;font-weight:700;color:var(--ink);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.vip-hist-txt small{display:block;font-size:9.5px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.vip-hist-item.is-hit .vip-hist-txt b{color:var(--gold-pale)}
.vip-hist-x{flex-shrink:0;display:inline-flex;align-items:center;justify-content:center;width:30px;height:30px;border-radius:8px;border:1px solid rgba(245,215,127,.5);color:#fff;font-family:var(--num);font-size:13px;background:rgba(255,255,255,.05)}
@media (prefers-reduced-motion:reduce){.vip-banner,.vip-revive.is-on{animation:none}}

/* ---------- 無料バーチャルベット（バーチャルベット：黒×ゴールド・余白ゆとりのシンプルマークシート） ---------- */
.airbet{position:relative;margin-top:10px;border-radius:16px;border:1px solid rgba(212,175,55,.34);padding:14px 12px;overflow:hidden;
  background:linear-gradient(180deg,rgba(24,22,14,.92) 0%,rgba(8,9,12,.975) 100%);box-shadow:0 10px 26px rgba(0,0,0,.3),inset 0 1px 0 rgba(255,255,255,.05)}
.ab-head{display:flex;align-items:center;justify-content:space-between;gap:6px}
.ab-title{display:inline-flex;align-items:center;gap:5px;font-family:var(--serif);font-weight:700;font-size:15px;letter-spacing:.06em;color:var(--gold-pale)}
.ab-title .ic{width:1.15em;height:1.15em;color:var(--gold-hi)}
.ab-lock{display:flex;align-items:center;gap:5px;margin-top:8px;padding:7px 10px;border-radius:10px;background:rgba(255,255,255,.04);font-size:12px;color:var(--ink-2);line-height:1.5}
.ab-lock .ic{width:1.1em;height:1.1em;color:var(--gold-hi)}
.ab-sub2{display:flex;align-items:center;gap:5px;margin-top:12px;font-family:var(--serif);font-size:13px;font-weight:700;color:var(--gold-pale);letter-spacing:.04em;line-height:1.4}
.ab-sub2 .ic{width:1.1em;height:1.1em;color:var(--gold-hi)}
.ab-quick + .ab-form{margin-top:16px;padding-top:14px;border-top:1px solid rgba(245,215,127,.12)}
.ab-qtks{display:flex;flex-wrap:wrap;gap:5px;margin-top:8px}
.ab-qtk{display:inline-flex;align-items:center;gap:1px;padding:3px 5px;border-radius:8px;border:1px solid rgba(245,215,127,.24);background:rgba(255,255,255,.03)}
.ab-qtk .tb{width:22px;height:22px;font-size:13px;border-radius:5px}
.ab-qtk .t-dash{color:var(--gold-hi);font-size:11px;line-height:1}
.ab-qamts{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px;margin-top:10px}
.ab-qbtn{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:1px;min-height:46px;padding:3px 2px;border-radius:11px;border:1px solid rgba(245,215,127,.2);min-width:0;white-space:nowrap;cursor:pointer;
  background:rgba(255,255,255,.05);color:var(--ink);font-family:var(--num);font-weight:700;font-size:14.5px;line-height:1.15}
.ab-qbtn em{font-style:normal;font-family:var(--sans);font-size:9px;font-weight:700;color:var(--gold-hi);letter-spacing:.02em}
.ab-qbtn.is-active{background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 38%,#CDA637 70%,#EFD078 100%);border-color:transparent;color:#171204;box-shadow:0 3px 10px rgba(212,175,55,.3)}
.ab-qbtn.is-active em{color:#5a4308}
.ab-qbtn[disabled]{opacity:.4}
.ab-qsum{margin-top:9px;font-size:12px;color:var(--ink-2);line-height:1.5}
.ab-qsum b{font-family:var(--num);font-size:16px;color:var(--gold-pale);margin:0 2px}
.ab-qsum small{font-size:10px;color:var(--gold-hi)}
.ab-form .ab-tbl{margin-top:8px}
.ab-thead,.ab-trow{display:grid;grid-template-columns:30px minmax(0,1fr) 26px repeat(3,42px);column-gap:5px;align-items:center;padding:0}
.ab-thead{padding:0 0 6px;border-bottom:1px solid rgba(245,215,127,.24)}
.ab-th{font-family:var(--sans);font-size:10px;font-weight:700;letter-spacing:.03em;color:var(--gold-pale);text-align:center;white-space:nowrap;line-height:1.2}
.ab-th-info{text-align:left;font-size:9.5px;letter-spacing:.01em;padding-left:2px}
.ab-th-fl{text-align:right;padding-right:2px}
.ab-trow{min-height:44px;padding:3px 0}
.ab-trow + .ab-trow{border-top:1px solid rgba(245,215,127,.08)}
.ab-trow-all{margin-top:4px;padding-top:6px;border-top:1px solid rgba(245,215,127,.2)}
.ab-no{display:flex;align-items:center;justify-content:center;width:30px;height:38px;border-radius:8px;font-family:var(--num);font-weight:700;font-size:16px;line-height:1;box-shadow:inset 0 0 0 1px rgba(255,255,255,.14),0 1px 3px rgba(0,0,0,.35)}
.ab-info{display:flex;align-items:center;gap:5px;min-width:0;line-height:1.15}
.ab-gr{flex:0 0 auto;font-style:normal;font-family:var(--num);font-size:10.5px;font-weight:700;letter-spacing:.01em;color:var(--gold-pale);border:1px solid rgba(245,215,127,.4);border-radius:5px;padding:1px 4px;line-height:1.35;background:rgba(255,255,255,.04)}
.ab-gr.is-a{color:#1b1404;border-color:transparent;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 55%,#CDA637 100%)}
.ab-nm{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:14px;font-weight:700;letter-spacing:.01em;color:var(--ink)}
.ab-fl{display:flex;flex-direction:column;align-items:flex-end;justify-content:center;gap:1px;font-family:var(--num);font-size:11.5px;font-weight:700;line-height:1.15;white-space:nowrap}
.ab-fl em{font-style:normal;color:#FF9F43}
.ab-all-lbl{grid-column:1 / span 3;padding-left:2px;font-size:11px;font-weight:700;letter-spacing:.04em;color:var(--gold-pale);white-space:nowrap}
.ab-b{position:relative;display:flex;align-items:center;justify-content:center;height:38px;border-radius:10px;font-family:var(--num);font-weight:700;font-size:17px;line-height:1;min-width:0;cursor:pointer;opacity:1;filter:none;border:1px solid var(--ab-bd,rgba(245,215,127,.5));background:linear-gradient(180deg,#3d4760 0%,#232b3c 100%);color:var(--ab-tc,#FFF3D6);box-shadow:inset 0 1px 0 rgba(255,255,255,.24),0 1px 3px rgba(0,0,0,.45);transition:transform .1s,box-shadow .12s,border-color .12s,background .12s,color .12s}
.ab-b.b1{--ab-tc:#FFF9E8;--ab-bd:rgba(255,255,255,.62)}
.ab-b.b2{--ab-tc:#FFE9A8;--ab-bd:rgba(245,215,127,.65)}
.ab-b.b3{--ab-tc:#FFB4AD;--ab-bd:rgba(240,105,95,.78)}
.ab-b.b4{--ab-tc:#B5D4FF;--ab-bd:rgba(110,165,245,.78)}
.ab-b.b5{--ab-tc:#FFE07A;--ab-bd:rgba(240,200,60,.82)}
.ab-b.b6{--ab-tc:#A4EEC5;--ab-bd:rgba(80,200,140,.8)}
.ab-b.is-on{opacity:1;filter:none;border-color:#F5D77F;transform:translateY(-1px);box-shadow:0 0 0 1px rgba(245,215,127,.95),0 0 12px rgba(245,215,127,.55),inset 0 1px 0 rgba(255,255,255,.55)}
.ab-b.is-on.b1{background:linear-gradient(180deg,#fffdf6,#ece5cf);color:#14130f}
.ab-b.is-on.b2{background:linear-gradient(180deg,#3a3d47,#121317);color:#FFF3C8}
.ab-b.is-on.b3{background:linear-gradient(180deg,#f2544a,#c2251e);color:#fff}
.ab-b.is-on.b4{background:linear-gradient(180deg,#4c86ee,#1d4a9e);color:#fff}
.ab-b.is-on.b5{background:linear-gradient(180deg,#ffd84a,#dcab10);color:#1b1503}
.ab-b.is-on.b6{background:linear-gradient(180deg,#37b274,#17683f);color:#fff}
.ab-b:active{transform:scale(.94)}
.ab-b[disabled]{opacity:.45;filter:saturate(.35);cursor:default}
.ab-all{display:flex;align-items:center;justify-content:center;height:38px;border-radius:10px;min-width:0;cursor:pointer;border:1px solid rgba(245,215,127,.55);background:linear-gradient(180deg,#3d4760 0%,#232b3c 100%);color:#FFE9A8;font-family:var(--serif);font-weight:700;font-size:14px;line-height:1;letter-spacing:.02em;box-shadow:inset 0 1px 0 rgba(255,255,255,.24),0 1px 3px rgba(0,0,0,.45);transition:transform .1s,box-shadow .12s,background .12s,color .12s}
.ab-all.is-on{color:#171204;border-color:#F5D77F;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 38%,#CDA637 70%,#EFD078 100%);box-shadow:0 0 0 1px rgba(245,215,127,.95),0 0 12px rgba(245,215,127,.5),inset 0 1px 0 rgba(255,255,255,.55)}
.ab-all:active{transform:scale(.94)}
.ab-all[disabled]{opacity:.45;filter:saturate(.35);cursor:default}
.ab-calc{display:flex;flex-wrap:wrap;align-items:center;gap:8px 10px;margin-top:12px;font-size:12.5px;color:var(--ink-2);line-height:1.4}
.ab-c1 b,.ab-c3 b{font-family:var(--num);font-size:16px;color:var(--gold-pale);font-weight:700;margin:0 1px}
.ab-c2{display:inline-flex;align-items:center;gap:5px;white-space:nowrap}
.ab-amt-in{width:76px;height:36px;border-radius:9px;border:1px solid var(--line-2);background:rgba(8,10,15,.85);color:var(--gold-pale);font-family:var(--num);font-size:16px;font-weight:700;text-align:right;padding:0 8px}
.ab-amt-in:focus{outline:none;border-color:var(--gold);box-shadow:0 0 0 2px rgba(212,175,55,.28)}
.ab-c2 small,.ab-c3 small{font-size:10px;color:var(--gold-hi);margin-left:1px}
.ab-c3{margin-left:auto}
.ab-go{display:flex;align-items:center;justify-content:center;gap:6px;width:100%;min-height:46px;margin-top:10px;border-radius:12px;border:1px solid transparent;cursor:pointer;
  background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 38%,#CDA637 70%,#EFD078 100%);color:#171204;font-size:14px;font-weight:700;letter-spacing:.03em;box-shadow:0 4px 14px rgba(212,175,55,.3),inset 0 1px 0 rgba(255,255,255,.55)}
.ab-go .ic{width:1.15em;height:1.15em}
.ab-go:active{transform:scale(.985)}
.ab-go[disabled]{background:rgba(255,255,255,.06);color:var(--muted-2);border-color:rgba(255,255,255,.1);box-shadow:none;cursor:default}
.ab-warn{margin-top:6px;font-size:11px;color:#FFB454;line-height:1.45;display:flex;align-items:center;gap:4px}
.ab-warn .ic{width:1.05em;height:1.05em}
.ab-rcpts{margin-top:14px;display:flex;flex-direction:column;gap:8px}
.ab-rcpt{border-radius:12px;border:1px solid rgba(245,215,127,.32);padding:10px 11px 9px;background:rgba(255,255,255,.035)}
.ab-rcpt.is-hit{border-color:rgba(245,215,127,.7);background:linear-gradient(160deg,rgba(64,50,18,.5),rgba(12,12,14,.7))}
.ab-rc-head{display:flex;align-items:center;justify-content:space-between;gap:6px}
.ab-rc-tag{display:inline-flex;align-items:center;gap:4px;font-size:10.5px;font-weight:700;letter-spacing:.06em;color:var(--gold-pale)}
.ab-rc-tag .ic{width:1.05em;height:1.05em;color:var(--gold-hi)}
.ab-rc-no{font-family:var(--num);font-size:10px;letter-spacing:.04em;color:var(--gold-hi);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ab-rc-race{margin-top:4px;font-size:11.5px;font-weight:600;color:var(--ink-2);line-height:1.45}
.ab-rc-bets{display:flex;flex-wrap:wrap;gap:4px;margin-top:6px}
.ab-rc-form{font-size:11px;color:var(--gold-pale);line-height:1.45}
.ab-rc-bet{display:inline-flex;align-items:center;gap:1px;padding:1px 4px;border-radius:6px;border:1px solid rgba(255,255,255,.08);background:rgba(255,255,255,.035);font-family:var(--num);font-size:11.5px;color:var(--gold-pale)}
.ab-rc-bet .tb{width:19px;height:19px;font-size:11.5px;border-radius:4px}
.ab-rc-bet .t-dash{font-size:10px;color:var(--gold-hi);line-height:1}
.ab-rc-bet em{font-style:normal;font-family:var(--sans);font-size:9px;color:var(--muted);margin-left:2px}
.ab-rc-sum{margin-top:6px;font-size:11.5px;color:var(--ink-2);line-height:1.45}
.ab-rc-sum b{font-family:var(--num);font-size:15px;color:var(--gold-pale)}
.ab-rc-status{margin-top:4px;font-size:11.5px;font-weight:700;color:var(--gold-hi);line-height:1.5}
.ab-rcpt.is-hit .ab-rc-status{color:#FFF3C4}
.ab-rc-note{margin-top:5px;font-size:9px;color:var(--muted-2);line-height:1.5}
@media (max-width:389.98px){
  .vip-title{font-size:14.5px}
  .vip-points{padding:7px 9px;gap:4px}
  .vip-points li{font-size:11.5px;gap:6px}
  .vip-points .vp-ic{width:14px;height:14px}
  .vip-bal-v b{font-size:28px}
  .vip-cno-v{font-size:10.5px;letter-spacing:.06em}
  .ab-qbtn{font-size:13.5px}
  .ab-thead,.ab-trow{grid-template-columns:28px minmax(0,1fr) 24px repeat(3,38px);column-gap:4px}
  .ab-no{width:28px;height:36px;font-size:15px}
  .ab-nm{font-size:13.5px}
  .ab-gr{font-size:10px}
  .ab-b,.ab-all{height:36px}
  .ab-b{font-size:16px}
  .ab-all{font-size:13px}
  .ab-amt-in{width:66px}
}
@media (min-width:640px){
  .vipcard{padding:16px 18px 14px}
  .vip-emblem{width:60px;height:60px}
  .vip-title{font-size:19px}
  .vip-bal-v b{font-size:38px}
  .ab-title{font-size:16px}
  .ab-sub2{font-size:14px}
  .ab-thead,.ab-trow{grid-template-columns:34px minmax(0,1fr) 30px repeat(3,54px);column-gap:6px}
  .ab-trow{min-height:52px}
  .ab-form .ab-tbl{max-width:560px;margin-left:auto;margin-right:auto}
  .ab-form .ab-calc,.ab-form .ab-go-form,.ab-form .ab-warn{max-width:560px;margin-left:auto;margin-right:auto}
  .ab-no{width:34px;height:44px;font-size:18px}
  .ab-info{gap:6px}
  .ab-gr{font-size:12px;padding:1px 6px}
  .ab-nm{font-size:16px}
  .ab-fl{font-size:13px}
  .ab-th{font-size:11px}
  .ab-th-info{font-size:10.5px}
  .ab-th-fl{font-size:11px}
  .ab-b{height:44px;font-size:20px}
  .ab-all{height:44px;font-size:16px}
  .ab-all-lbl{font-size:12px}
  .ab-go{min-height:50px;font-size:15px}
}

/* ---------- VIPカード: バーチャルベットシミュレーション案内＋遊び方ガイド ---------- */
.vip-guidebox{margin-top:9px;padding:9px 12px 10px;border-radius:12px;border:1px solid rgba(212,175,55,.22);background:linear-gradient(180deg,rgba(0,0,0,.28),rgba(4,4,6,.38));box-shadow:inset 0 1px 0 rgba(255,240,200,.10),0 1px 0 rgba(0,0,0,.35)}
.vip-toggle{display:flex;align-items:center;justify-content:center;gap:4px;width:100%;min-height:32px;margin-top:6px;border-radius:9px;border:1px solid rgba(245,215,127,.38);background:rgba(255,255,255,.04);color:var(--gold-pale);font-size:11px;font-weight:700;letter-spacing:.03em;cursor:pointer}
.vip-toggle .vip-toggle-ic{display:inline-flex;transition:transform .18s}
.vip-toggle .vip-toggle-ic .ic{width:1.05em;height:1.05em;display:block}
.vip-toggle.is-open .vip-toggle-ic{transform:rotate(180deg)}
.vip-toggle:active{transform:scale(.99)}
.vip-details{margin-top:2px}
/* ---------- VIPカード中身の折りたたみ＋縮小1行バー（.is-compact） ---------- */
.vip-body{display:grid;grid-template-rows:1fr;transition:grid-template-rows .3s ease,opacity .24s ease;opacity:1}
.vip-body-in{min-height:0;overflow:hidden}
.vip-mini{display:none}
.vipcard.is-compact{padding:9px 10px;border-radius:16px}
.vipcard.is-compact .vip-head{gap:6px;min-height:48px}
.vipcard.is-compact .vip-brand{flex:1 1 auto;gap:7px}
.vipcard.is-compact .vip-emblem{width:46px;height:46px;box-shadow:0 0 0 2px rgba(212,175,55,.16),0 2px 10px rgba(0,0,0,.55)}
.vipcard.is-compact .vip-titles{display:flex;flex-direction:column;align-items:flex-start;gap:1px;min-width:0}
.vipcard.is-compact .vip-kicker{font-size:8.5px;letter-spacing:.16em;line-height:1.2}
.vipcard.is-compact .vip-title{display:none}
.vipcard.is-compact .vip-mini{display:flex;align-items:baseline;gap:3px;margin:0;padding:0;line-height:1.1;white-space:nowrap;font-family:var(--num);color:#FFF4CD}
.vipcard.is-compact .vip-mini b{font-weight:700;font-size:18px;letter-spacing:.01em;text-shadow:0 1px 10px rgba(212,175,55,.35)}
.vipcard.is-compact .vip-mini small{font-family:var(--num);font-size:9px;letter-spacing:.05em;color:var(--gold-hi)}
/* コンパクト時: ヘッダー右に「遊び方｜収支・順位｜チップ」の3点を1行で収める微調整 */
.vipcard.is-compact .vip-head{gap:4px}
.vipcard.is-compact .vip-brand{gap:6px}
.vipcard.is-compact .vip-emblem{width:44px;height:44px}
.vipcard.is-compact .vip-kicker{letter-spacing:.11em}
.vipcard.is-compact .vip-mini b{font-size:17px}
.vipcard.is-compact .vip-head-r{gap:4px}
.vipcard.is-compact .vip-mini-guide{padding:0 7px;min-height:28px;font-size:10.5px}
.vipcard.is-compact .vip-chip{min-height:28px}
.vipcard.is-compact .vip-chip-face{width:36px;height:27px}
.vipcard.is-compact .vip-chip-face svg{width:24px;height:18px}
@media (max-width:374.98px){
  .vipcard.is-compact .vip-head{gap:3px}
  .vipcard.is-compact .vip-brand{gap:4px}
  .vipcard.is-compact .vip-emblem{width:38px;height:38px}
  .vipcard.is-compact .vip-kicker{font-size:7.5px;letter-spacing:.06em}
  .vipcard.is-compact .vip-mini b{font-size:15px}
  .vipcard.is-compact .vip-mini-guide{padding:0 5px;font-size:10px}
  .vipcard.is-compact .vip-mini-rank{padding:0 5px;font-size:9.5px}
  .vipcard.is-compact .vip-chip-face{width:32px;height:25px}
  .vipcard.is-compact .vip-chip-cue{width:15px;height:15px}
}
.vipcard.is-compact .vip-body{grid-template-rows:0fr;opacity:0}
.vipcard.is-compact ~ .vip-hist{display:none}
@media (prefers-reduced-motion:reduce){.vip-body{transition:none}}
.air-cta{display:flex;align-items:center;justify-content:center;gap:4px;width:100%;min-height:36px;margin-top:7px;border-radius:9px;border:1px solid rgba(245,215,127,.6);background:linear-gradient(180deg,rgba(64,52,22,.92),rgba(24,20,10,.92));color:#FFE9A8;font-size:11.5px;font-weight:700;letter-spacing:.02em;cursor:pointer;box-shadow:inset 0 1px 0 rgba(255,255,255,.2)}
.air-cta .ic{width:1.1em;height:1.1em;color:var(--gold-hi)}
.air-cta:active{transform:scale(.985)}
/* ---------- 無料予想でチャレンジ！（buy ペインの1タップPGcoin発券バー） ---------- */
.chbar{position:relative;margin-top:9px;border-radius:15px;border:1px solid rgba(212,175,55,.48);padding:11px 11px 9px;overflow:hidden;
  background:linear-gradient(158deg,rgba(52,42,17,.86) 0%,rgba(20,17,10,.95) 44%,rgba(8,9,12,.975) 100%);
  box-shadow:0 10px 26px rgba(0,0,0,.34),inset 0 1px 0 rgba(255,255,255,.07)}
.chbar::before{content:"";position:absolute;left:10px;right:10px;top:0;height:1px;pointer-events:none;background:linear-gradient(90deg,transparent,rgba(245,215,127,.78),transparent)}
.ch-head{display:flex;align-items:center;justify-content:space-between;gap:6px}
.ch-title{display:inline-flex;align-items:center;gap:5px;font-family:var(--serif);font-weight:700;font-size:14.5px;letter-spacing:.05em;color:var(--gold-pale);line-height:1.3;min-width:0}
.ch-title .ic{width:1.15em;height:1.15em;color:var(--gold-hi);flex-shrink:0}
.ch-tag{flex-shrink:0;font-family:var(--num);font-size:9px;font-weight:700;letter-spacing:.08em;color:#1b1404;background:linear-gradient(135deg,#F9E7AD,#CDA637);border-radius:999px;padding:2px 8px;line-height:1.5;white-space:nowrap}
.ch-lock{display:flex;align-items:center;gap:5px;margin-top:8px;padding:6px 9px;border-radius:9px;background:rgba(255,255,255,.05);font-size:11.5px;color:var(--ink-2);line-height:1.5}
.ch-lock .ic{width:1.1em;height:1.1em;color:var(--gold-hi);flex-shrink:0}
.ch-amts{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px;margin-top:9px}
.ch-btn{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:1px;min-height:44px;padding:3px 2px;border-radius:11px;border:1px solid rgba(245,215,127,.22);min-width:0;white-space:nowrap;cursor:pointer;
  background:rgba(255,255,255,.05);color:var(--ink);font-family:var(--num);font-weight:700;font-size:14px;line-height:1.15}
.ch-btn em{font-style:normal;font-family:var(--sans);font-size:8.5px;font-weight:700;color:var(--gold-hi);letter-spacing:.02em}
.ch-btn.is-active{background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 38%,#CDA637 70%,#EFD078 100%);border-color:transparent;color:#171204;box-shadow:0 3px 10px rgba(212,175,55,.3)}
.ch-btn.is-active em{color:#5a4308}
.ch-btn[disabled]{opacity:.4;cursor:default}
.ch-sum{margin-top:8px;font-size:11.5px;color:var(--ink-2);line-height:1.45}
.ch-sum b{font-family:var(--num);font-size:15.5px;color:var(--gold-pale);margin:0 2px}
.ch-sum small{font-size:9.5px;color:var(--gold-hi)}
.ch-all{font-style:normal;margin-left:5px;font-size:9.5px;font-weight:700;color:var(--gold-hi);letter-spacing:.02em}
.ch-go{display:flex;align-items:center;justify-content:center;gap:6px;width:100%;min-height:46px;margin-top:8px;border-radius:12px;border:1px solid transparent;cursor:pointer;
  background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 38%,#CDA637 70%,#EFD078 100%);color:#171204;font-size:14px;font-weight:700;letter-spacing:.03em;
  box-shadow:0 4px 14px rgba(212,175,55,.32),inset 0 1px 0 rgba(255,255,255,.55)}
.ch-go .ic{width:1.15em;height:1.15em}
.ch-go:active{transform:scale(.985)}
.ch-go[disabled]{background:rgba(255,255,255,.06);color:var(--muted-2);border-color:rgba(255,255,255,.1);box-shadow:none;cursor:default}
.ch-warn{margin-top:5px;font-size:11px;color:#FFB454;line-height:1.45;display:flex;align-items:center;gap:4px}
.ch-warn .ic{width:1.05em;height:1.05em}
.ch-done{margin-top:9px;padding:8px 9px 8px;border-radius:12px;border:1px solid rgba(245,215,127,.58);background:linear-gradient(160deg,rgba(64,50,18,.42),rgba(12,12,14,.62))}
.ch-done-msg{display:flex;align-items:center;gap:5px;font-size:12px;font-weight:700;color:#FFF3C4;line-height:1.45}
.ch-done-msg .ic{width:1.15em;height:1.15em;color:var(--gold-hi);flex-shrink:0}
.ch-done-msg b{color:var(--gold-pale)}
.ch-done .ab-rcpt{margin-top:7px;background:rgba(0,0,0,.28)}
.ch-done-go{display:flex;align-items:center;justify-content:center;gap:4px;width:100%;min-height:34px;margin-top:7px;border-radius:9px;border:1px solid rgba(245,215,127,.5);background:rgba(255,255,255,.04);color:var(--gold-pale);font-size:11.5px;font-weight:700;letter-spacing:.02em;cursor:pointer}
.ch-done-go:active{transform:scale(.985)}
/* 下の小さな導線リンク（元の .air-cta ボタンを軽いリンク調に） */
.chbar .ch-more{min-height:32px;margin-top:6px;border:0;background:none;box-shadow:none;color:var(--gold-hi);font-size:11px;font-weight:700;letter-spacing:.02em;text-decoration:underline;text-decoration-style:dotted;text-underline-offset:3px}
.chbar .ch-more .ic{display:none}
@media (max-width:389.98px){
  .ch-title{font-size:13.5px}
  .ch-btn{font-size:13px;min-height:42px}
  .ch-go{font-size:13px}
}
@media (min-width:640px){
  .ch-title{font-size:15.5px}
  .ch-btn{min-height:46px;font-size:15px}
  .ch-go{min-height:50px;font-size:15px}
  .ch-sum{font-size:12.5px}
}
.vg-mask{position:fixed;inset:0;background:rgba(4,6,10,.8);z-index:9996}
.vg-pop{position:fixed;left:50%;bottom:calc(10px + env(safe-area-inset-bottom,0px));transform:translateX(-50%);z-index:9997;width:min(440px,calc(100vw - 16px));max-height:82vh;overflow-y:auto;border-radius:16px;padding:12px 13px 12px;color:var(--ink);
  border:1.5px solid transparent;background:linear-gradient(180deg,rgba(30,27,16,.99),rgba(10,11,16,.995)) padding-box,linear-gradient(135deg,#fbeec4,#c49a34 35%,#f3dc9b 70%,#8a6a1e) border-box;
  box-shadow:0 18px 50px rgba(0,0,0,.74),inset 0 1px 0 rgba(255,255,255,.08)}
@media (min-width:640px){.vg-pop{bottom:auto;top:50%;transform:translate(-50%,-50%);max-height:86vh}}
.vg-head{display:flex;align-items:center;gap:7px}
.vg-badge{display:inline-flex;align-items:center;justify-content:center;width:26px;height:26px;border-radius:50%;flex-shrink:0;color:#1b1404;background:linear-gradient(135deg,#F9E7AD,#CDA637)}
.vg-badge .ic{width:16px;height:16px}
.vg-kicker{display:block;font-family:var(--num);font-size:9px;letter-spacing:.14em;color:var(--gold-hi);line-height:1.3}
.vg-title{font-family:var(--serif);font-size:16px;font-weight:700;letter-spacing:.04em;color:var(--gold-pale);line-height:1.3}
.vg-x{margin-left:auto;flex-shrink:0;width:30px;height:30px;border-radius:50%;display:grid;place-items:center;border:1px solid var(--line-2);color:var(--gold-pale);background:rgba(255,255,255,.05);cursor:pointer}
.vg-x .ic{width:14px;height:14px;display:block}
.vg-steps{margin-top:9px;display:flex;flex-direction:column;gap:6px}
.vg-step{display:flex;align-items:flex-start;gap:8px;padding:7px 8px;border-radius:10px;border:1px solid rgba(245,215,127,.22);background:rgba(255,255,255,.035);list-style:none}
.vg-num{flex:0 0 22px;height:22px;display:inline-flex;align-items:center;justify-content:center;border-radius:50%;font-family:var(--num);font-size:12px;font-weight:700;color:#1b1404;background:linear-gradient(135deg,#F9E7AD,#CDA637);line-height:1}
.vg-step b{display:block;font-size:12px;font-weight:700;color:var(--gold-pale);line-height:1.45}
.vg-step p{margin-top:2px;font-size:11px;line-height:1.6;color:var(--ink-2)}
.vg-note{margin-top:8px;font-size:9px;line-height:1.5;color:var(--muted)}
@media (max-width:639.98px){
  .vg-title{font-size:17px}
  .vg-step b{font-size:12.5px}
  .vg-step p{font-size:11.5px}
}

/* ---------- sticky topbar（ペガサス紋章42px＋ブランド名21〜23px）＋残高ピル ---------- */
:root{--topbar-h:68px}
html{scroll-padding-top:calc(var(--topbar-h) + var(--archbar-h, 0px) + var(--mtabbar-h, 56px) + 4px)}
.topbar{position:sticky;top:0;z-index:70;height:var(--topbar-h);background:#090B10;border-bottom:1px solid rgba(212,175,55,.45);box-shadow:0 4px 16px rgba(0,0,0,.42)}
.topbar-in{height:var(--topbar-h);min-height:0;display:flex;align-items:center;gap:6px}
.topbar .brand{flex:0 1 auto;gap:7px;min-width:0}
.topbar .brand-mark.brand-logo-wrap{width:48px;height:48px;flex-shrink:0}
.topbar .brand-name{font-family:var(--serif);font-size:21px;font-weight:800;letter-spacing:.03em;line-height:1.1;white-space:nowrap;background:linear-gradient(180deg,#FFFFFF 0%,#FFF7DC 32%,#F3D67E 64%,#D4AF37 100%);-webkit-background-clip:text;background-clip:text;color:transparent;-webkit-text-fill-color:transparent}
.topbar-date{display:none;margin-left:auto;font-size:9px;letter-spacing:.05em;overflow:hidden;text-overflow:ellipsis}
.topbar-bal{margin-left:auto;flex:0 0 auto;display:inline-flex;align-items:center;gap:3px;height:36px;padding:0 9px;border-radius:999px;border:1px solid rgba(245,215,127,.68);background:linear-gradient(180deg,rgba(54,45,20,.94),rgba(22,19,10,.94));color:var(--gold-pale);font-family:var(--num);font-size:11px;line-height:1;white-space:nowrap;cursor:pointer;box-shadow:inset 0 1px 0 rgba(255,255,255,.22),0 2px 8px rgba(0,0,0,.42)}
.topbar-bal .tb-k{font-family:var(--sans);font-size:8.5px;font-weight:600;color:var(--muted);letter-spacing:.02em}
.topbar-bal b{font-size:13.5px;font-weight:700;color:#FFF0B8;letter-spacing:.01em}
.topbar-bal small{font-size:8px;color:var(--gold-hi)}
.topbar-bal:active{transform:scale(.97)}
.mtab-bar{top:calc(var(--topbar-h) + var(--archbar-h, 0px))}
@media (min-width:390px){
  .topbar-in{gap:8px}
  .topbar .brand{gap:8px}
  .topbar .brand-name{font-size:22px}
  .topbar-bal{gap:4px;padding:0 11px}
  .topbar-bal b{font-size:14px}
  .topbar-bal .tb-k{font-size:9px}
  .topbar-bal small{font-size:8.5px}
}
@media (min-width:760px){
  :root{--topbar-h:70px}
  .topbar-date{display:inline-block}
  .topbar .brand-name{font-size:23px;letter-spacing:.05em}
  .topbar .brand-mark.brand-logo-wrap{width:52px;height:52px}
  .topbar-bal{height:38px;padding:0 14px;gap:5px}
  .topbar-bal b{font-size:15px}
  .topbar-bal .tb-k{font-size:10px}
  .topbar-bal small{font-size:9px}
}
'''

# ---------------------------------------------------------------- ② 荒れ度バッジ + 今日の狙い目3選 / ③ なぜこの5点？ + 用語ミニ辞典
smart_css = '''
/* ---------- ② 荒れ度バッジ（イン逃げ期待度／波乱度 3段階: 鉄板期待・中穴期待・波乱期待） ---------- */
.rbg{display:flex;flex-wrap:wrap;align-items:center;gap:2px 6px;margin-top:6px;padding:4px 8px 4px 5px;border-radius:10px;border:1px solid var(--line);background:rgba(10,12,18,.62);line-height:1.25;min-width:0}
.rbg-lv{flex-shrink:0;display:inline-flex;align-items:center;justify-content:center;font-family:var(--sans);font-weight:700;font-size:9.5px;letter-spacing:.03em;padding:1px 7px;border-radius:999px;line-height:1.65;white-space:nowrap;color:#1a1405;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 45%,#CDA637 100%)}
.rbg-main{flex-shrink:0;font-size:10px;font-weight:600;letter-spacing:.02em;color:var(--ink-2);white-space:nowrap;line-height:1.3}
.rbg-main b{font-family:var(--num);font-size:14.5px;font-weight:700;letter-spacing:.01em;color:var(--gold-pale);margin-left:1px}
.rbg-main b small{font-family:var(--sans);font-size:.62em;font-weight:700;color:var(--gold-hi);margin-left:1px}
.rbg-why{min-width:0;font-size:9px;color:var(--muted);letter-spacing:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;line-height:1.35}
.rbg.rb-katai{border-color:rgba(245,215,127,.55);background:linear-gradient(90deg,rgba(212,175,55,.20),rgba(212,175,55,.04) 62%,rgba(10,12,18,.5))}
.rbg.rb-katai .rbg-main b{color:#FFF0B8}
.rbg.rb-yayakatai{border-color:rgba(120,180,240,.5);background:linear-gradient(90deg,rgba(60,130,210,.20),rgba(60,130,210,.04) 62%,rgba(10,12,18,.5))}
.rbg.rb-yayakatai .rbg-lv{color:#07131f;background:linear-gradient(135deg,#C9E8FC 0%,#7CC0F0 55%,#4A96D6 100%)}
.rbg.rb-yayakatai .rbg-main b{color:#CFE9FC}
.rbg.rb-chuana{border-color:rgba(245,150,60,.5);background:linear-gradient(90deg,rgba(230,130,40,.18),rgba(230,130,40,.03) 62%,rgba(10,12,18,.5))}
.rbg.rb-chuana .rbg-lv{color:#1b1203;background:linear-gradient(135deg,#FFD27A 0%,#F5A63C 55%,#E5821E 100%)}
.rbg.rb-chuana .rbg-main b{color:#FFC57A}
.rbg.rb-haran{border-color:rgba(255,90,110,.55);background:linear-gradient(90deg,rgba(220,50,70,.20),rgba(220,50,70,.03) 62%,rgba(10,12,18,.5))}
.rbg.rb-haran .rbg-lv{color:#fff;background:linear-gradient(135deg,#FF7A88 0%,#E84257 55%,#C21F33 100%)}
.rbg.rb-haran .rbg-main b{color:#FF9AA5}
@media (min-width:640px){
  .rbg{padding:5px 10px 5px 6px;gap:2px 8px}
  .rbg-lv{font-size:10.5px;padding:1px 9px}
  .rbg-main{font-size:11.5px}
  .rbg-main b{font-size:16px}
  .rbg-why{font-size:10.5px}
}

/* ---------- ② 今日の狙い目ピックアップ（堅い3選／荒れ3選） ---------- */
.pickpanel{position:relative;margin-top:4px;border-radius:14px;border:1px solid var(--line);padding:9px 8px 8px;background:linear-gradient(180deg,rgba(28,25,15,.82),rgba(11,13,20,.97));box-shadow:0 10px 26px rgba(0,0,0,.32),inset 0 1px 0 rgba(255,255,255,.05);overflow:hidden}
.pickpanel::before{content:"";position:absolute;left:10px;right:10px;top:0;height:1px;background:linear-gradient(90deg,transparent,rgba(245,215,127,.7),transparent)}
.pk-head{display:flex;align-items:baseline;justify-content:space-between;gap:4px 8px;flex-wrap:wrap}
.pk-title{display:inline-flex;align-items:center;gap:4px;font-family:var(--serif);font-weight:700;font-size:13.5px;letter-spacing:.05em;color:var(--gold-pale);line-height:1.35}
.pk-title .ic{width:1.1em;height:1.1em;color:var(--gold-hi);flex-shrink:0}
.pk-tag{font-family:var(--num);font-size:9px;letter-spacing:.04em;color:var(--muted);white-space:nowrap}
.pk-cols{display:grid;grid-template-columns:1fr;gap:7px;margin-top:7px}
@media (min-width:760px){.pk-cols{grid-template-columns:1fr 1fr;gap:8px}}
.pk-col{min-width:0;display:flex;flex-direction:column;gap:4px}
.pk-col-h{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.pk-h-lv{font-size:10.5px;font-weight:700;letter-spacing:.04em;padding:1px 8px;border-radius:999px;line-height:1.6;white-space:nowrap;color:#1b1404;background:linear-gradient(135deg,#F9E7AD,#D4AF37)}
.pk-h-haran{color:#fff;background:linear-gradient(135deg,#FF7A88,#D92B3E)}
.pk-h-s{font-size:9.5px;color:var(--muted);white-space:nowrap}
.pk-item{display:grid;grid-template-columns:18px minmax(0,1fr) auto auto;align-items:center;gap:2px 6px;width:100%;text-align:left;min-height:44px;padding:5px 7px 5px 5px;border-radius:10px;border:1px solid var(--hair);background:linear-gradient(180deg,rgba(26,30,45,.86),rgba(13,16,25,.92));transition:border-color .15s,transform .1s}
.pk-item:active{transform:scale(.985)}
.pk-item.pk-katai{border-color:rgba(245,215,127,.4)}
.pk-item.pk-haran{border-color:rgba(255,90,110,.36)}
.pk-rank{display:inline-flex;align-items:center;justify-content:center;width:18px;height:18px;border-radius:50%;font-family:var(--num);font-size:11px;font-weight:700;color:#1b1404;background:linear-gradient(135deg,#F9E7AD,#CDA637);line-height:1}
.pk-main{display:flex;align-items:baseline;gap:4px;min-width:0;white-space:nowrap}
.pk-ven{font-family:var(--serif);font-size:14px;font-weight:700;letter-spacing:.03em;color:var(--ink);line-height:1.3}
.pk-r{font-family:var(--num);font-size:12.5px;color:var(--gold-hi);line-height:1.3}
.pk-t{font-family:var(--num);font-size:11px;color:var(--muted);margin-left:1px}
.pk-val{font-family:var(--num);font-size:16px;font-weight:700;color:var(--gold-pale);white-space:nowrap;line-height:1.1}
.pk-val small{font-family:var(--sans);font-size:.6em;color:var(--gold-hi);margin-left:1px}
.pk-why{grid-column:2 / -1;font-size:9px;color:var(--muted);line-height:1.35;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.pk-item .rbg-lv{font-size:9px;padding:1px 6px;line-height:1.6}
.pk-item.pk-yayakatai .rbg-lv{color:#07131f;background:linear-gradient(135deg,#C9E8FC 0%,#7CC0F0 55%,#4A96D6 100%)}
.pk-item.pk-chuana .rbg-lv{color:#1b1203;background:linear-gradient(135deg,#FFD27A 0%,#F5A63C 55%,#E5821E 100%)}
.pk-item.pk-haran .rbg-lv{color:#fff;background:linear-gradient(135deg,#FF7A88 0%,#E84257 55%,#C21F33 100%)}
.pk-foot{margin-top:7px;font-size:9px;color:var(--muted-2);line-height:1.55}

/* ---------- ③ なぜこの5点？（3行解説） ---------- */
.why5{position:relative;margin-top:6px;border-radius:12px;border:1px solid rgba(245,215,127,.42);padding:8px 9px 7px;background:linear-gradient(180deg,rgba(36,31,15,.72),rgba(10,12,18,.94));box-shadow:inset 0 1px 0 rgba(255,255,255,.05),0 6px 18px rgba(0,0,0,.3);overflow:hidden}
.why5::before{content:"";position:absolute;left:10px;right:10px;top:0;height:1px;background:linear-gradient(90deg,transparent,rgba(245,215,127,.72),transparent)}
.why5-head{display:flex;align-items:baseline;justify-content:space-between;gap:4px 8px;flex-wrap:wrap}
.why5-title{display:inline-flex;align-items:center;gap:4px;font-family:var(--serif);font-weight:700;font-size:12.5px;letter-spacing:.04em;color:var(--gold-pale);line-height:1.3}
.why5-title .ic{width:1.1em;height:1.1em;color:var(--gold-hi);flex-shrink:0}
.why5-sub{font-size:9px;color:var(--muted);letter-spacing:.02em;white-space:nowrap}
.why5-list{display:flex;flex-direction:column;gap:3px;margin-top:5px}
.why5-li{display:grid;grid-template-columns:18px 34px minmax(0,1fr);align-items:start;gap:5px;padding:4px 2px 3px;border-top:1px dashed rgba(245,215,127,.16);line-height:1.55}
.why5-li:first-child{border-top:0;padding-top:1px}
.why5-n{display:inline-flex;align-items:center;justify-content:center;width:17px;height:17px;border-radius:50%;font-family:var(--num);font-size:10.5px;font-weight:700;color:#1b1404;background:linear-gradient(135deg,#F9E7AD,#CDA637);line-height:1;margin-top:1px}
.why5-kd{display:inline-flex;align-items:center;justify-content:center;height:18px;border-radius:5px;border:1px solid var(--line-2);color:var(--gold-hi);font-size:9.5px;font-weight:700;letter-spacing:.04em;background:rgba(212,175,55,.08);margin-top:1px;white-space:nowrap}
.why5-tx{font-size:10.5px;color:var(--ink-2);letter-spacing:.01em;overflow-wrap:anywhere}
@media (max-width:639.98px){
  .pk-ven{font-size:15px}
  .pk-r{font-size:13px}
  .pk-val{font-size:18px}
  .pk-why{font-size:9.5px}
  .why5-tx{font-size:11.5px;line-height:1.65}
  .why5-sub{font-size:9.5px}
}
@media (min-width:640px){
  .why5-tx{font-size:12px;line-height:1.7}
  .why5-title{font-size:14px}
  .why5-sub{font-size:10px}
  .pk-ven{font-size:15.5px}
  .pk-val{font-size:18px}
  .pk-why{font-size:10px}
  .pk-title{font-size:15px}
}

/* ---------- ③ 用語タップミニ辞典（? トリガー＋点線下線＋ボトムシート） ---------- */
.gl{padding:0;margin:0;border:0;background:none;font:inherit;letter-spacing:inherit;line-height:inherit;color:inherit;cursor:pointer;text-decoration:underline dotted rgba(245,215,127,.6);text-underline-offset:2px;text-decoration-thickness:1px;-webkit-tap-highlight-color:transparent}
.gl:active{color:var(--gold-pale)}
.gl-q{display:inline-flex;align-items:center;gap:1px;text-decoration:none;border-bottom:1px dotted rgba(245,215,127,.55);line-height:1.35;white-space:nowrap}
.gl-i{width:1.05em;height:1.05em;flex-shrink:0;color:var(--gold-hi);opacity:.92;vertical-align:-.16em}
.gl-mask{position:fixed;inset:0;background:rgba(4,6,10,.6);z-index:9998}
.gl-pop{position:fixed;left:50%;bottom:calc(10px + env(safe-area-inset-bottom,0px));transform:translateX(-50%);z-index:9999;width:min(430px,calc(100vw - 16px));border-radius:16px;padding:11px 13px 12px;color:var(--ink);
  border:1.5px solid transparent;background:linear-gradient(180deg,rgba(30,27,16,.985),rgba(10,11,16,.995)) padding-box,linear-gradient(135deg,#fbeec4,#c49a34 35%,#f3dc9b 70%,#8a6a1e) border-box;
  box-shadow:0 18px 50px rgba(0,0,0,.72),inset 0 1px 0 rgba(255,255,255,.08)}
@media (min-width:640px){.gl-pop{bottom:auto;top:50%;transform:translate(-50%,-50%)}}
.gl-head{display:flex;align-items:center;gap:7px}
.gl-badge{display:inline-flex;align-items:center;justify-content:center;width:24px;height:24px;border-radius:50%;flex-shrink:0;color:#1b1404;background:linear-gradient(135deg,#F9E7AD,#CDA637)}
.gl-badge svg{width:16px;height:16px;display:block}
.gl-kicker{display:block;font-family:var(--num);font-size:9px;letter-spacing:.14em;color:var(--gold-hi);line-height:1.3}
.gl-term{font-family:var(--serif);font-size:17px;font-weight:700;letter-spacing:.04em;color:var(--gold-pale);line-height:1.3}
.gl-x{margin-left:auto;flex-shrink:0;width:30px;height:30px;border-radius:50%;display:grid;place-items:center;border:1px solid var(--line-2);color:var(--gold-pale);background:rgba(255,255,255,.05)}
.gl-x svg{width:14px;height:14px;display:block}
.gl-def{margin-top:7px;font-size:13px;line-height:1.7;color:var(--ink);letter-spacing:.01em}
.gl-foot{margin-top:6px;font-size:9.5px;color:var(--muted);line-height:1.5}
@media (max-width:639.98px){
  .gl-def{font-size:14px;line-height:1.75}
  .gl-term{font-size:18px}
  .gl-foot{font-size:10px}
}

/* ---------- ① シミュレーターの用語リンク ---------- */
.sim-terms{display:flex;align-items:center;flex-wrap:wrap;gap:1px 8px;margin-top:3px;font-size:9.5px;color:var(--muted);line-height:1.5}
.sim-terms-k{font-size:8.5px;letter-spacing:.1em;color:var(--muted-2);border:1px solid var(--hair);border-radius:999px;padding:0 5px;line-height:1.5}
'''

nozoom_css = '''
/* ---------- iPhone Safari: 入力欄タップ時の自動ズーム・ダブルタップ拡大を抑止 ---------- */
html,body,button,a,input,select,textarea,[role="button"],.ab-btn,.ab-all{touch-action:manipulation}
input,select,textarea{font-size:16px !important}
.ab-amt-in{width:80px;height:34px;font-size:16px !important;line-height:1.2}
.sim-bin{width:84px;height:34px;font-size:16px !important;line-height:1.2}
@media (max-width:389.98px){
  .ab-amt-in{width:76px}
  .sim-bin{width:80px}
}
'''

air_css = '''
/* ---------- バーチャルベットタブ: シャンパンゴールド極細ボーダー＋微かな金箔光沢（アクティブは黒×金立体） ---------- */
.sbtn[data-tab="air"]{position:relative;border:1px solid rgba(245,215,127,.78);background:linear-gradient(180deg,rgba(66,54,23,.94) 0%,rgba(30,25,12,.96) 48%,rgba(14,13,10,.97) 100%);color:#FFE9A8;font-weight:700;letter-spacing:.02em;box-shadow:inset 0 1px 0 rgba(255,255,255,.22),inset 0 -1px 0 rgba(212,175,55,.2),0 2px 8px rgba(0,0,0,.35)}
.sbtn[data-tab="air"]::after{content:"";position:absolute;left:0;right:0;top:0;height:48%;background:linear-gradient(180deg,rgba(255,238,170,.22),rgba(255,238,170,0));pointer-events:none}
.sbtn[data-tab="air"] .ic{width:1.18em;height:1.18em;color:#FFD766;filter:drop-shadow(0 0 3px rgba(245,215,127,.55));flex-shrink:0}
.sbtn[data-tab="air"].is-active{color:#FFF3C4;border-color:#FFE08A;background:linear-gradient(180deg,#4a3d18 0%,#1c1608 44%,#080704 100%);box-shadow:0 0 0 1px rgba(255,224,138,.95),0 0 14px rgba(245,200,90,.55),inset 0 1px 0 rgba(255,240,184,.65),inset 0 -1px 0 rgba(212,175,55,.35);text-shadow:0 1px 4px rgba(0,0,0,.7)}
.sbtn[data-tab="air"].is-active::after{background:linear-gradient(180deg,rgba(255,225,130,.32),rgba(255,225,130,0) 72%)}
.sbtn[data-tab="air"].is-active .ic{color:#FFD766;filter:drop-shadow(0 0 4px rgba(255,215,102,.8))}
'''

rank_css = '''
/* ---------- 厳選10Rカード右上の「無料予想」ボタン（タップで無料予想ペインを開閉） ---------- */
.rc-feat{cursor:pointer;border:1px solid transparent;font-family:var(--sans);-webkit-tap-highlight-color:transparent;transition:opacity .15s,transform .12s,box-shadow .15s,filter .15s}
.rc-feat:not(.is-active){opacity:.62;filter:saturate(.7);color:#f3e6bf;background:linear-gradient(135deg,rgba(247,227,161,.35),rgba(212,175,55,.22));box-shadow:inset 0 1px 0 rgba(255,255,255,.25)}
.rc-feat.is-active{opacity:1;color:#1a1405;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 38%,#CDA637 70%,#EFD078 100%);box-shadow:0 3px 12px rgba(212,175,55,.35),inset 0 1px 0 rgba(255,255,255,.6)}
.rc-feat:active{transform:scale(.96)}
.rc-feat:focus-visible{outline:none;box-shadow:0 0 0 2px #090B10,0 0 0 4px #f5d77f}

/* ---------- VIPカード: カード名義＋プラチナVIPカード ---------- */
.vip-holder{display:flex;align-items:center;justify-content:space-between;gap:10px}
.vip-holder-l{min-width:0;display:flex;flex-direction:column;gap:2px;line-height:1.25}
.vip-holder .vip-k{font-size:11.5px;font-weight:600;letter-spacing:.12em;color:#D8C08A;opacity:1}
.vip-holder-n{font-size:17.5px;font-weight:800;color:#FAF5E4;letter-spacing:.02em;line-height:1.25;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;text-shadow:0 1px 6px rgba(212,175,55,.22)}
.vip-nick-edit{flex-shrink:0;min-height:36px;padding:0 14px;border-radius:10px;border:1px solid rgba(218,180,82,.55);background:rgba(18,16,12,.85);color:#F2D27A;font-size:13px;font-weight:700;letter-spacing:.04em;cursor:pointer;white-space:nowrap;box-shadow:inset 0 1px 0 rgba(255,235,170,.12),0 2px 10px rgba(0,0,0,.35);-webkit-tap-highlight-color:transparent}
.vip-nick-edit:hover{border-color:rgba(232,198,110,.8);color:#FFE6A6}
.vip-nick-edit:active{transform:scale(.97);background:rgba(30,26,16,.9)}
.vip-nick-edit:focus-visible{outline:none;box-shadow:0 0 0 2px #0b0b0c,0 0 0 4px #f5d77f}
.vip-nick-form{margin-top:8px}
.vip-nick-form .rk-nick-in{height:36px}
.vip-nick-form .rk-nick-save{height:36px;min-width:64px}
.vipcard.is-platinum{background:linear-gradient(148deg,#3b3f47 0%,#14161a 28%,#24262c 56%,#4d4737 100%) padding-box,linear-gradient(135deg,#fff9e0 0%,#cfd5de 20%,#8891a0 42%,#f1e2b4 62%,#e7d6a4 80%,#9aa3b1 100%) border-box;
  box-shadow:0 18px 46px rgba(0,0,0,.62),0 0 0 1px rgba(0,0,0,.45),inset 0 1px 0 rgba(255,255,255,.22),inset 0 0 52px rgba(226,232,240,.12)}
.vipcard.is-platinum::before{opacity:.65;background:repeating-linear-gradient(115deg,rgba(255,250,230,.08) 0 1px,transparent 1px 6px)}
.vipcard.is-platinum::after{background:radial-gradient(closest-side,rgba(226,232,240,.22),rgba(245,215,127,.10) 45%,transparent 72%)}
.vipcard.is-platinum .vip-kicker{color:#ece5cf}
.vipcard.is-platinum .vip-title{background:linear-gradient(180deg,#FFFFFF 0%,#E8ECF2 40%,#E8D6A2 100%);-webkit-background-clip:text;background-clip:text}
.vipcard.is-platinum .vip-emblem{border-color:rgba(235,240,248,.85);box-shadow:0 0 0 3px rgba(226,232,240,.18),0 4px 16px rgba(0,0,0,.65)}
.vip-platinum{margin-top:9px;border-radius:12px;padding:9px 10px 10px;border:1.5px solid transparent;
  background:linear-gradient(160deg,rgba(58,62,72,.96),rgba(22,23,27,.97)) padding-box,linear-gradient(135deg,#ffffff,#c7ced9 22%,#8d96a5 44%,#f3e3b4 66%,#d9c48b 84%,#a4adbb 100%) border-box;
  box-shadow:0 10px 26px rgba(0,0,0,.5),inset 0 1px 0 rgba(255,255,255,.25)}
.vp-head{display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap}
.vp-title{font-family:var(--num);font-size:10px;font-weight:800;letter-spacing:.18em;color:#fbf8ee;text-shadow:0 1px 6px rgba(255,255,255,.25);white-space:nowrap}
.vp-rank{font-family:var(--num);font-size:11px;font-weight:800;letter-spacing:.08em;color:#1a1405;background:linear-gradient(135deg,#fff7dc,#e8d59c 45%,#c9b274 100%);border-radius:999px;padding:2px 8px;line-height:1.5;white-space:nowrap}
.vp-row{display:flex;align-items:baseline;flex-wrap:wrap;gap:3px 6px;margin-top:7px}
.vp-gain-k,.vp-holder-k{font-size:8.5px;letter-spacing:.1em;color:#cfd5de;white-space:nowrap}
.vp-gain{font-family:var(--num);font-size:22px;font-weight:800;color:#FFF4CD;line-height:1.1;white-space:nowrap;text-shadow:0 2px 12px rgba(245,215,127,.35)}
.vp-gain-u{font-family:var(--num);font-size:9.5px;color:#e8d59c}
.vp-holder-k{margin-left:auto}
.vp-holder-v{font-size:13px;font-weight:700;color:#fff;white-space:nowrap;max-width:46vw;overflow:hidden;text-overflow:ellipsis}
.vip-plat-share{display:flex;align-items:center;justify-content:center;gap:5px;width:100%;min-height:38px;margin-top:8px;border-radius:9px;font-size:12px;font-weight:800;letter-spacing:.03em;color:#171204;background:linear-gradient(135deg,#ffffff 0%,#e8ecf2 30%,#e8d59c 70%,#f7e7b0 100%);box-shadow:0 4px 14px rgba(226,232,240,.25),inset 0 1px 0 rgba(255,255,255,.7);white-space:nowrap}
.vip-plat-share:active{transform:scale(.985)}
.vip-plat-share .vip-xg{color:#171204}
.vip-head-r{display:flex;align-items:center;gap:6px;flex-shrink:0}
.vip-mini-guide{display:inline-flex;align-items:center;justify-content:center;gap:2px;min-height:30px;padding:0 9px;border-radius:999px;border:1px solid rgba(245,215,127,.6);background:linear-gradient(180deg,rgba(64,52,22,.85),rgba(24,20,10,.85));color:#FFE9A8;font-size:11px;font-weight:700;letter-spacing:.02em;white-space:nowrap;cursor:pointer;box-shadow:inset 0 1px 0 rgba(255,255,255,.18);-webkit-tap-highlight-color:transparent}
.vip-mini-guide .ic{width:1.05em;height:1.05em;color:var(--gold-hi);display:block}
.vip-mini-guide:active{transform:scale(.96)}
.vip-go-bets{display:flex;align-items:center;justify-content:center;gap:6px;width:100%;min-height:42px;margin-top:8px;border-radius:11px;border:1px solid rgba(218,180,82,.65);font-size:12.5px;font-weight:800;letter-spacing:.08em;color:#F7DF94;background:linear-gradient(180deg,rgba(255,236,180,.10) 0%,rgba(255,236,180,.02) 38%,transparent 56%),linear-gradient(135deg,rgba(36,30,18,.95) 0%,rgba(20,17,11,.97) 48%,rgba(14,12,9,.98) 100%);box-shadow:inset 0 1px 0 rgba(255,235,170,.22),inset 0 -1px 0 rgba(0,0,0,.55),0 0 0 1px rgba(218,180,82,.16),0 6px 18px rgba(0,0,0,.45);cursor:pointer;-webkit-tap-highlight-color:transparent}
.vip-go-bets .vip-go-arrow{font-family:var(--num);font-size:14px;line-height:1;color:#F7DF94}
.vip-go-bets:hover{border-color:rgba(240,210,130,.85);color:#FFE9AE}
.vip-go-bets:hover .vip-go-arrow{color:#FFE9AE}
.vip-go-bets:active{transform:scale(.985)}
.vip-go-bets:focus-visible{outline:none;box-shadow:0 0 0 2px #0b0b0c,0 0 0 4px #f5d77f}
.vipcard.is-platinum .vip-go-bets{color:#1f1802;border-color:rgba(255,255,255,.85);background:linear-gradient(135deg,#ffffff 0%,#e8ecf2 30%,#e8d59c 70%,#f7e7b0 100%);box-shadow:0 4px 16px rgba(226,232,240,.28),inset 0 1px 0 rgba(255,255,255,.7)}
.vipcard.is-platinum .vip-go-bets .vip-go-arrow{color:#1f1802}

/* ---------- 収支・順位: サブピル（マイ戦績／投票照会／週間ランキング） ---------- */
.rk-subtabs{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:5px;margin:0 0 10px;padding:4px;border-radius:13px;border:1px solid var(--line);background:linear-gradient(180deg,rgba(22,26,39,.9),rgba(11,13,20,.94))}
.rk-subtab{height:36px;display:flex;align-items:center;justify-content:center;gap:3px;border-radius:9px;border:1px solid transparent;background:none;color:var(--ink-2);font-size:11px;font-weight:700;letter-spacing:-.01em;white-space:nowrap;min-width:0;padding:0 3px;cursor:pointer}
.rk-subtab .ic{width:1.05em;height:1.05em;flex-shrink:0}
.rk-subtab.is-active{color:#171204;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 38%,#CDA637 70%,#EFD078 100%);box-shadow:0 3px 12px rgba(212,175,55,.26),inset 0 1px 0 rgba(255,255,255,.6)}
.my-card{margin-bottom:8px;padding:11px 11px 10px;border-radius:16px;border:1.5px solid transparent;background:linear-gradient(160deg,rgba(34,30,18,.95),rgba(12,14,22,.96)) padding-box,linear-gradient(135deg,#fbeec4,#c49a34 34%,#3d3113 60%,#d4af37 100%) border-box;box-shadow:0 12px 30px rgba(0,0,0,.42)}
.my-head{display:flex;align-items:baseline;justify-content:space-between;gap:8px;margin-bottom:6px}
.my-head-k{font-family:var(--num);font-size:9px;letter-spacing:.22em;color:var(--gold-hi)}
.my-head-nick{font-size:12.5px;font-weight:700;color:var(--ink);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.my-stats{margin-top:0}
.my-acts{margin-top:8px}
.my-plat-share{color:#171204;background:linear-gradient(135deg,#ffffff 0%,#e8ecf2 30%,#e8d59c 70%,#f7e7b0 100%);border-color:rgba(255,255,255,.7)}
.my-plat-share .vip-xg{color:#171204}
#rank-view-my .vip-hist{margin-top:8px}

/* ---------- 投票照会（自分のバーチャルベット一覧） ---------- */
.rb-sum{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;margin-bottom:9px}
.rb-sum-cell{padding:7px 8px;border-radius:11px;border:1px solid rgba(245,215,127,.25);background:linear-gradient(180deg,rgba(255,255,255,.055),rgba(0,0,0,.18));min-width:0}
.rb-sum-cell b{display:block;margin-top:2px;font-family:var(--num);font-weight:700;font-size:19px;line-height:1.15;color:#FFF4CD;white-space:nowrap}
.rb-sum-cell b small{font-family:var(--sans);font-size:8.5px;font-weight:600;color:var(--gold-hi);margin-left:2px}
.rb-block{margin-bottom:10px}
.rb-h{display:flex;align-items:center;gap:4px;margin:0 0 5px;font-family:var(--serif);font-size:12.5px;font-weight:700;letter-spacing:.03em;color:var(--gold-pale)}
.rb-h .ic{width:1.05em;height:1.05em;color:var(--gold-hi)}
.rb-list{display:flex;flex-direction:column;gap:6px;list-style:none;margin:0;padding:0}
.rb-item{border-radius:12px;border:1px solid rgba(255,255,255,.08);background:linear-gradient(180deg,rgba(22,26,39,.82),rgba(11,13,20,.88));padding:8px 9px 8px;min-width:0}
.rb-item.rb-open{border-left:3px solid #F0C547}
.rb-item.rb-hit{border-color:rgba(245,215,127,.55);background:linear-gradient(90deg,rgba(212,175,55,.16),rgba(11,13,20,.88) 70%)}
.rb-item.rb-trigami{border-color:rgba(255,138,150,.42);background:linear-gradient(90deg,rgba(255,138,150,.09),rgba(11,13,20,.88) 70%)}
.rb-fin{display:flex;align-items:center;justify-content:space-between;gap:6px;margin-top:6px}
.rb-fin-tx{min-width:0;font-family:var(--num);font-size:11.5px;font-weight:700;line-height:1.4;color:var(--gold-pale);overflow-wrap:anywhere}
.rb-tag{flex-shrink:0;padding:1px 6px;border-radius:6px;font-size:9.5px;font-weight:700;letter-spacing:.02em;white-space:nowrap}
.rb-tag.is-hit{color:#9FE3C0;border:1px solid rgba(159,227,192,.45);background:rgba(159,227,192,.08)}
.rb-tag.is-trigami{color:#FF8A96;border:1px solid rgba(255,138,150,.5);background:rgba(255,138,150,.1)}
.rb-tag.is-miss{color:var(--muted);border:1px solid rgba(255,255,255,.14);background:rgba(255,255,255,.04)}
.rb-head{display:flex;align-items:center;justify-content:space-between;gap:8px}
.rb-race{min-width:0;display:flex;align-items:baseline;gap:5px;font-size:13px;line-height:1.3;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.rb-race b{font-family:var(--serif);font-weight:700;color:var(--ink)}
.rb-race em{font-style:normal;font-size:10px;color:var(--muted);letter-spacing:.02em}
.rb-stake{flex-shrink:0;font-family:var(--num);font-size:13px;font-weight:700;color:var(--gold-pale);white-space:nowrap}
.rb-stake small{font-family:var(--sans);font-size:8.5px;color:var(--gold-hi);margin-left:2px}
.rb-pl{flex-shrink:0;font-family:var(--num);font-size:14px;font-weight:800;white-space:nowrap}
.rb-pl.is-plus{color:#4ADE80}
.rb-pl.is-minus{color:#FF6B7A}
.rb-pl.is-zero{color:#EDEAE2}
.rb-bets{display:flex;flex-wrap:wrap;gap:4px;margin-top:6px}
.rb-bet{display:inline-flex;align-items:center;gap:2px;padding:2px 5px;border-radius:7px;border:1px solid rgba(255,255,255,.1);background:rgba(255,255,255,.04);font-family:var(--num);font-size:10.5px;color:var(--ink-2);white-space:nowrap}
.rb-bet .tb{width:18px;height:18px;font-size:11px;border-radius:5px}
.rb-bet em{font-style:normal;margin-left:3px;font-size:10.5px;font-weight:700;color:var(--gold-pale)}
.rb-bet-form{display:block;width:100%;font-size:10.5px;line-height:1.5;color:var(--ink-2)}
.rb-foot{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:6px;padding-top:6px;border-top:1px dashed rgba(255,255,255,.1)}
.rb-date{min-width:0;font-size:9.5px;line-height:1.45;color:var(--muted);white-space:normal;overflow-wrap:anywhere}
.rb-jump{flex-shrink:0;min-height:30px;padding:0 10px;border-radius:8px;border:1px solid rgba(245,215,127,.6);background:linear-gradient(180deg,rgba(64,52,22,.92),rgba(24,20,10,.92));color:#FFE9A8;font-size:11px;font-weight:700;letter-spacing:.02em;white-space:nowrap;cursor:pointer}
.rb-jump:active{transform:scale(.97)}
.rb-empty{padding:10px 8px;text-align:center;font-size:11px;color:var(--muted);border:1px dashed var(--line);border-radius:10px}
#rank-view-my .rb-empty{margin-top:6px}

/* ---------- 週間PGcoinランキング ---------- */
.rk-rule{margin-bottom:10px;padding:10px 11px;border-radius:14px;border:1px solid rgba(245,215,127,.32);background:linear-gradient(180deg,rgba(30,27,16,.85),rgba(12,14,20,.9));box-shadow:0 8px 22px rgba(0,0,0,.28)}
.rk-rule-list{display:flex;flex-direction:column;gap:6px;list-style:none;margin:0;padding:0}
.rk-rule-item{display:flex;align-items:flex-start;gap:7px;font-size:11.5px;line-height:1.55;color:var(--ink-2)}
.rk-rule-ic{flex-shrink:0;display:inline-flex;align-items:center;justify-content:center;width:26px;height:26px;border-radius:8px;border:1px solid rgba(245,215,127,.5);color:var(--gold-hi);background:rgba(212,175,55,.1)}
.rk-rule-ic svg{width:15px;height:15px;display:block}
.rk-rule-tx{min-width:0}
.rk-rule-tx b{display:block;font-size:12.5px;font-weight:800;color:var(--gold-pale);letter-spacing:.02em;line-height:1.45}
.rk-rule-tx em{font-style:normal;display:block;color:var(--ink-2)}
.rk-rule-vip .rk-rule-tx b{color:#FFF3C4}
.rk-reset{margin-top:7px;padding-top:6px;border-top:1px dashed rgba(245,215,127,.25);font-family:var(--num);font-size:11px;color:var(--gold-hi);letter-spacing:.02em}
.rk-me{margin-bottom:10px;padding:11px 11px 10px;border-radius:16px;border:1.5px solid transparent;
  background:linear-gradient(160deg,rgba(34,30,18,.95),rgba(12,14,22,.96)) padding-box,linear-gradient(135deg,#fbeec4,#c49a34 34%,#3d3113 60%,#d4af37 100%) border-box;
  box-shadow:0 12px 30px rgba(0,0,0,.42)}
.rk-me-top{display:grid;grid-template-columns:auto minmax(0,1.05fr) minmax(0,.95fr);gap:8px;align-items:end}
.rk-me-pos-wrap{min-width:70px}
.rk-me-cell{min-width:0}
.rk-k{display:block;font-size:8.5px;letter-spacing:.12em;color:var(--gold-hi);opacity:.85;line-height:1.3;white-space:nowrap}
.rk-me-pos{display:block;font-family:var(--num);font-weight:800;font-size:26px;line-height:1.15;color:#FFF4CD;white-space:nowrap}
.rk-me-pos small{font-family:var(--sans);font-size:9px;font-weight:600;color:var(--muted);margin-left:2px}
.rk-me-net{display:block;font-family:var(--num);font-weight:700;font-size:18px;line-height:1.25;color:var(--gold-pale);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.rk-me-net small{font-family:var(--sans);font-size:8.5px;color:var(--gold-hi);margin-left:2px}
.rk-me-net.is-plus{color:#4ADE80}
.rk-me-net.is-minus{color:#FF6B7A}
.rk-me-net.is-zero{color:#EDEAE2}
.rk-me-nick{display:block;font-size:13px;font-weight:700;color:var(--ink);line-height:1.3;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.rk-me-state{margin-top:6px;font-size:10.5px;font-weight:600;color:var(--gold-pale);line-height:1.5}
.rk-nick-form{margin-top:8px}
.rk-nick-lbl{display:block;font-size:9.5px;letter-spacing:.04em;color:var(--muted);line-height:1.4;margin-bottom:4px}
.rk-nick-row{display:flex;gap:5px;align-items:stretch}
.rk-nick-in{flex:1 1 auto;min-width:0;height:40px;border-radius:9px;border:1px solid var(--line-2);background:rgba(9,11,16,.85);color:var(--ink);padding:0 10px;font-size:16px !important;line-height:1.2;letter-spacing:.02em}
.rk-nick-in::placeholder{color:var(--muted-2)}
.rk-nick-in:focus{outline:none;border-color:var(--gold-hi);box-shadow:0 0 0 2px rgba(245,215,127,.25)}
.rk-nick-save{flex:0 0 auto;min-width:86px;height:40px;padding:0 12px;border-radius:9px;border:1px solid transparent;font-size:12px;font-weight:800;letter-spacing:.02em;color:#171204;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 38%,#CDA637 70%,#EFD078 100%);box-shadow:0 3px 12px rgba(212,175,55,.3),inset 0 1px 0 rgba(255,255,255,.6);cursor:pointer;white-space:nowrap}
.rk-nick-save:active{transform:scale(.97)}
.rk-nick-msg{min-height:1.1em;margin-top:4px;font-size:10.5px;font-weight:600;line-height:1.45;color:var(--muted)}
.rk-nick-msg.is-ok{color:#9FE3C0}
.rk-nick-msg.is-err{color:#FF8A96}
.rk-list-head{display:flex;align-items:center;justify-content:space-between;gap:8px;margin:2px 0 7px}
.rk-seg{display:inline-flex;border-radius:9px;border:1px solid var(--line-2);overflow:hidden;background:rgba(255,255,255,.03)}
.rk-seg-btn{min-width:64px;height:30px;padding:0 12px;font-size:11.5px;font-weight:700;color:var(--ink-2);background:none;border:0;cursor:pointer}
.rk-seg-btn.is-active{color:#171204;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 38%,#CDA637 70%,#EFD078 100%)}
.rk-updated{font-family:var(--num);font-size:10px;color:var(--muted);letter-spacing:.02em;white-space:nowrap}
.rk-notice{margin-bottom:7px;padding:7px 9px;border-radius:10px;border:1px dashed rgba(245,215,127,.45);background:rgba(212,175,55,.08);font-size:11px;line-height:1.55;color:var(--gold-pale)}
.rk-list{display:flex;flex-direction:column;gap:4px;list-style:none;margin:0;padding:0}
.rk-row{display:flex;align-items:center;gap:8px;min-height:40px;padding:5px 8px;border-radius:10px;border:1px solid rgba(255,255,255,.07);background:linear-gradient(180deg,rgba(22,26,39,.8),rgba(11,13,20,.86))}
.rk-row.rk-vip10{border-color:rgba(226,232,240,.4);background:linear-gradient(90deg,rgba(210,218,228,.16),rgba(245,215,127,.07) 55%,rgba(11,13,20,.86))}
.rk-row.rk-p1{border-color:rgba(247,215,116,.75);background:linear-gradient(90deg,rgba(212,175,55,.28),rgba(212,175,55,.05) 70%)}
.rk-row.rk-p2{border-color:rgba(223,229,238,.65);background:linear-gradient(90deg,rgba(210,218,228,.22),rgba(210,218,228,.04) 70%)}
.rk-row.rk-p3{border-color:rgba(120,183,255,.6);background:linear-gradient(90deg,rgba(90,150,230,.2),rgba(90,150,230,.04) 70%)}
.rk-row.is-me{border-color:var(--gold-hi);box-shadow:inset 0 0 0 1px rgba(245,215,127,.4),0 4px 14px rgba(212,175,55,.18)}
.rk-no{flex-shrink:0;width:30px;height:30px;display:inline-flex;align-items:center;justify-content:center;font-family:var(--num);font-weight:700;font-size:13px;color:var(--ink-2);border-radius:8px;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.08)}
.rk-medal{flex-shrink:0;width:32px;height:32px;display:inline-flex;align-items:center;justify-content:center;border-radius:50%;border:1px solid transparent}
.rk-medal svg{width:19px;height:19px;display:block}
.rk-medal-1{color:#3a2a05;background:radial-gradient(circle at 32% 28%,#FFF4C2,#F0C547 45%,#B8860B 100%);border-color:#FFE9A8;box-shadow:0 2px 10px rgba(240,197,71,.45)}
.rk-medal-2{color:#2c3440;background:radial-gradient(circle at 32% 28%,#FFFFFF,#D7DEE8 45%,#8E99A8 100%);border-color:#F1F4F8;box-shadow:0 2px 10px rgba(215,222,232,.4)}
.rk-medal-3{color:#0d2a4a;background:radial-gradient(circle at 32% 28%,#D6EBFF,#5AA2F0 45%,#2363B8 100%);border-color:#BFDFFF;box-shadow:0 2px 10px rgba(90,162,240,.4)}
.rk-name{flex:1 1 auto;min-width:0;display:flex;align-items:center;gap:5px;font-size:13px;color:var(--ink);line-height:1.3;overflow:hidden}
.rk-name b{font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.rk-you{flex-shrink:0;font-style:normal;font-family:var(--sans);font-size:8.5px;font-weight:800;letter-spacing:.04em;color:#171204;background:linear-gradient(135deg,#F9E7AD,#CDA637);border-radius:999px;padding:1px 6px;line-height:1.5}
.rk-vip-tag{flex-shrink:0;display:inline-flex;align-items:center;gap:2px;font-family:var(--num);font-size:8px;font-weight:800;letter-spacing:.06em;color:#e9e2c9;border:1px solid rgba(226,232,240,.55);border-radius:999px;padding:1px 5px;line-height:1.45;background:linear-gradient(135deg,rgba(226,232,240,.2),rgba(245,215,127,.12))}
.rk-vip-tag .ic{width:.95em;height:.95em;color:#f0d584}
.rk-net{flex-shrink:0;font-family:var(--num);font-weight:700;font-size:13.5px;letter-spacing:.01em;color:var(--gold-pale);white-space:nowrap;text-align:right}
.rk-net small{font-family:var(--sans);font-size:8px;font-weight:600;color:var(--gold-hi);margin-left:2px}
.rk-net.is-plus{color:#4ADE80}
.rk-net.is-minus{color:#FF6B7A}
.rk-net.is-zero{color:#EDEAE2}
.rk-empty{padding:12px 10px;text-align:center;font-size:11.5px;color:var(--muted);border:1px dashed var(--line);border-radius:10px}
.rk-note{margin-top:8px;font-size:9.5px;line-height:1.6;color:var(--muted)}
'''

nk_css = '''
/* ---------- カード名義 未登録表示＋金色アウトライン ---------- */
.vip-holder.is-unset .vip-holder-n,.vip-holder-n.is-unset{color:#FFD766;text-shadow:0 1px 8px rgba(245,200,90,.4)}
.vip-nick-edit.is-unset{border:2px solid #f7df94;background:linear-gradient(180deg,rgba(96,76,26,.96),rgba(34,27,10,.98));color:#FFF3C4;letter-spacing:.05em;box-shadow:0 0 0 1px rgba(245,215,127,.5),0 0 16px rgba(245,200,90,.55),inset 0 1px 0 rgba(255,245,200,.4)}
@media (prefers-reduced-motion:reduce){.vip-nick-edit.is-unset{animation:none}}
.my-head-nick.is-unset,.rk-me-nick.is-unset{color:#FFD766}
@media (max-width:389.98px){.vip-holder.is-unset .vip-holder-n{font-size:15.5px}.vip-nick-edit.is-unset{padding:0 10px;font-size:12.5px}}

/* ---------- ニックネーム登録ゲートモーダル（黒×ゴールド） ---------- */
.nk-mask{position:fixed;inset:0;background:rgba(4,6,10,.84);z-index:9996}
.nk-pop{position:fixed;left:50%;bottom:calc(10px + env(safe-area-inset-bottom,0px));transform:translateX(-50%);z-index:9997;width:min(440px,calc(100vw - 16px));max-height:86vh;overflow-y:auto;border-radius:16px;padding:13px 14px 12px;color:var(--ink);
  border:1.5px solid transparent;background:linear-gradient(180deg,rgba(30,27,16,.99),rgba(10,11,16,.995)) padding-box,linear-gradient(135deg,#fbeec4,#c49a34 35%,#f3dc9b 70%,#8a6a1e) border-box;
  box-shadow:0 18px 50px rgba(0,0,0,.78),inset 0 1px 0 rgba(255,255,255,.08)}
@media (min-width:640px){.nk-pop{bottom:auto;top:50%;transform:translate(-50%,-50%);max-height:88vh}}
.nk-head{display:flex;align-items:center;gap:8px}
.nk-badge{display:inline-flex;align-items:center;justify-content:center;width:30px;height:30px;border-radius:50%;flex-shrink:0;color:#1b1404;background:linear-gradient(135deg,#F9E7AD,#CDA637);box-shadow:0 0 12px rgba(212,175,55,.4)}
.nk-badge .ic{width:17px;height:17px}
.nk-head-t{min-width:0}
.nk-kicker{display:block;font-family:var(--num);font-size:9px;letter-spacing:.16em;color:var(--gold-hi);line-height:1.3}
.nk-title{font-family:var(--serif);font-size:16.5px;font-weight:700;letter-spacing:.03em;color:var(--gold-pale);line-height:1.35}
.nk-x{margin-left:auto;flex-shrink:0;width:32px;height:32px;border-radius:50%;display:grid;place-items:center;border:1px solid var(--line-2);color:var(--gold-pale);background:rgba(255,255,255,.05);cursor:pointer}
.nk-x .ic{width:14px;height:14px;display:block}
.nk-lead{margin-top:9px;font-size:12px;line-height:1.65;color:var(--ink-2)}
.nk-lead b{color:var(--gold-pale);font-weight:700}
.nk-safe{margin-top:8px;padding:6px 9px;border-radius:9px;border:1px solid rgba(245,215,127,.4);background:linear-gradient(135deg,rgba(245,215,127,.14),rgba(212,175,55,.04));font-size:11px;font-weight:700;line-height:1.55;letter-spacing:.01em;color:#FFE9A8;box-shadow:inset 0 1px 0 rgba(255,240,190,.12)}
.nk-pend{margin-top:8px;padding:7px 9px;border-radius:10px;border:1px solid rgba(245,215,127,.3);background:linear-gradient(180deg,rgba(245,215,127,.1),rgba(0,0,0,.2));font-family:var(--num);font-size:11.5px;font-weight:700;line-height:1.5;color:#FFE9A8}
.nk-form{margin-top:9px}
.nk-lbl{display:block;font-size:11px;font-weight:700;letter-spacing:.03em;color:#D8C08A;line-height:1.4}
.nk-in{display:block;width:100%;height:46px;margin-top:5px;padding:0 12px;border-radius:11px;border:1.5px solid rgba(218,180,82,.65);background:rgba(10,11,16,.9);color:#FAF5E4;font-size:16px !important;font-weight:700;letter-spacing:.02em;line-height:1.2;box-shadow:inset 0 1px 0 rgba(255,235,170,.08),0 2px 10px rgba(0,0,0,.35);outline:none}
.nk-in::placeholder{color:#7d7a70;font-weight:500}
.nk-in:focus{border-color:#f5d77f;box-shadow:0 0 0 2px rgba(245,215,127,.22),inset 0 1px 0 rgba(255,235,170,.12)}
.nk-msg{min-height:16px;margin-top:4px;font-size:11px;line-height:1.45;color:var(--muted)}
.nk-msg.is-err{color:#FF9AA5}
.nk-msg.is-ok{color:#9FE3C0}
.nk-go{display:flex;align-items:center;justify-content:center;gap:6px;width:100%;min-height:48px;margin-top:6px;border-radius:12px;border:1px solid transparent;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 34%,#CDA637 68%,#EFD078 100%);color:#171204;font-size:14px;font-weight:800;letter-spacing:.03em;cursor:pointer;box-shadow:0 6px 18px rgba(212,175,55,.32),inset 0 1px 0 rgba(255,255,255,.65);-webkit-tap-highlight-color:transparent}
.nk-go:active{transform:scale(.985)}
.nk-go:disabled{opacity:.55;filter:saturate(.5);cursor:default}
.nk-go-arrow{font-family:var(--num);font-size:15px;line-height:1}
.nk-cancel{display:block;width:100%;min-height:40px;margin-top:6px;border-radius:10px;border:1px solid rgba(255,255,255,.12);background:rgba(255,255,255,.04);color:var(--muted);font-size:12px;font-weight:600;letter-spacing:.02em;cursor:pointer}
.nk-note{margin-top:8px;font-size:9.5px;line-height:1.5;color:var(--muted)}
html.nk-lock,html.nk-lock body{overflow:hidden}
@media (max-width:389.98px){.nk-title{font-size:15.5px}.nk-lead{font-size:11.5px}}
'''

plat_css = '''
/* ---------- プラチナVIPカード（本格白銀メタリック）＋名前入りカード画像シェアモーダル ---------- */
.vipcard.is-platinum{color:#14161a;
  background:
    linear-gradient(112deg,rgba(255,255,255,0) 0%,rgba(255,255,255,.78) 14%,rgba(255,255,255,0) 30%,rgba(255,255,255,.42) 46%,rgba(255,255,255,0) 60%,rgba(255,255,255,.5) 78%,rgba(255,255,255,0) 100%),
    linear-gradient(148deg,#fbfcfe 0%,#d3d9e3 14%,#f5f7fb 28%,#bcc5d3 44%,#e6eaf1 58%,#ffffff 70%,#c6cdd9 86%,#a7b1c1 100%) padding-box,
    linear-gradient(135deg,#ffffff 0%,#cdd5e2 16%,#d9b95a 34%,#fbf3d5 48%,#b7c1d1 64%,#d9b95a 82%,#ffffff 100%) border-box;
  border:1.5px solid transparent;
  box-shadow:0 18px 46px rgba(0,0,0,.55),0 0 0 1px rgba(46,54,70,.35),0 0 30px rgba(226,235,250,.3),inset 0 1px 0 rgba(255,255,255,.98),inset 0 -1px 0 rgba(96,108,128,.35)}
.vipcard.is-platinum::before{opacity:.85;background:repeating-linear-gradient(115deg,rgba(255,255,255,.55) 0 1px,transparent 1px 6px),repeating-linear-gradient(25deg,rgba(84,96,116,.07) 0 1px,transparent 1px 8px)}
.vipcard.is-platinum::after{background:radial-gradient(closest-side,rgba(150,190,255,.32),rgba(255,208,160,.16) 46%,transparent 72%)}
.vipcard.is-platinum .vip-kicker{color:#2c313a;font-weight:800;text-shadow:0 1px 0 rgba(255,255,255,.8)}
.vipcard.is-platinum .vip-title{background:linear-gradient(180deg,#3a4050 0%,#14161a 55%,#6b5312 100%);-webkit-background-clip:text;background-clip:text}
.vipcard.is-platinum .vip-emblem{border-color:rgba(186,146,40,.9);box-shadow:0 0 0 3px rgba(255,255,255,.55),0 0 0 4.5px rgba(176,140,40,.35),0 4px 14px rgba(60,72,92,.4)}
.vipcard.is-platinum .vip-points{background:linear-gradient(180deg,rgba(255,255,255,.78),rgba(226,232,242,.62));border-color:rgba(120,132,152,.4);box-shadow:inset 0 1px 0 rgba(255,255,255,.9)}
.vipcard.is-platinum .vip-points li{color:#1b2029}
.vipcard.is-platinum .vip-points .vp-ic{color:#8a6a12}
.vipcard.is-platinum .vip-points .vp-em{color:#6d520c}
.vipcard.is-platinum .vip-k{color:#475262;opacity:1}
.vipcard.is-platinum .vip-bal-v b{color:#14161a;text-shadow:0 1px 0 rgba(255,255,255,.85)}
.vipcard.is-platinum .vip-bal-v small{color:#3f4a5c}
.vipcard.is-platinum .vip-cno-v{color:#2c313a}
.vipcard.is-platinum .vip-guidebox{background:linear-gradient(180deg,rgba(255,255,255,.76),rgba(224,230,240,.6));border-color:rgba(120,132,152,.4);box-shadow:inset 0 1px 0 rgba(255,255,255,.9)}
.vipcard.is-platinum .vip-holder .vip-k{color:#475262}
.vipcard.is-platinum .vip-holder-n{color:#14161a;text-shadow:none}
.vipcard.is-platinum .vip-holder-n.is-unset,.vipcard.is-platinum .vip-holder.is-unset .vip-holder-n{color:#8a4f00;text-shadow:none}
.vipcard.is-platinum .vip-nick-edit{border:1px solid rgba(84,96,116,.55);background:linear-gradient(180deg,#ffffff,#dde3ec);color:#1e2530;box-shadow:inset 0 1px 0 #fff,0 2px 8px rgba(40,52,72,.18)}
.vipcard.is-platinum .vip-nick-edit.is-unset{border:2px solid #b8860b;background:linear-gradient(180deg,#fff8e1,#f1dc9a);color:#3a2b05;box-shadow:0 0 0 1px rgba(184,134,11,.35),0 0 12px rgba(210,160,40,.5),inset 0 1px 0 rgba(255,255,255,.8);animation:none}
.vipcard.is-platinum .vip-note{color:#4f5a6b}
.vipcard.is-platinum .vip-go-bets{color:#f7e7b0;border-color:rgba(20,24,32,.55);background:linear-gradient(135deg,#20242c 0%,#14161a 55%,#2c313a 100%);box-shadow:inset 0 1px 0 rgba(255,255,255,.18),0 6px 18px rgba(20,28,42,.35)}
.vipcard.is-platinum .vip-go-bets .vip-go-arrow{color:#f7e7b0}
.vipcard.is-platinum .vip-mini-guide{border-color:rgba(84,96,116,.5);background:linear-gradient(180deg,#ffffff,#e2e7ef);color:#1e2530;box-shadow:inset 0 1px 0 #fff,0 2px 8px rgba(40,52,72,.16)}
.vipcard.is-platinum .vip-mini-guide .ic{color:#7a5c12}
.vipcard.is-platinum .vip-mini-rank{border-color:rgba(84,96,116,.5);background:linear-gradient(180deg,#ffffff,#e2e7ef);color:#1e2530;box-shadow:inset 0 1px 0 #fff,0 2px 8px rgba(40,52,72,.16)}
.vipcard.is-platinum .vip-mini-rank .ic{color:#7a5c12}
.vipcard.is-platinum .vip-mini b{color:#14161a;text-shadow:0 1px 0 rgba(255,255,255,.85)}
.vipcard.is-platinum .vip-mini small{color:#3f4a5c}
.vipcard.is-platinum .vip-chip-face{border-color:rgba(140,104,20,.75);box-shadow:inset 0 1px 0 rgba(255,255,255,.8),0 2px 8px rgba(60,52,20,.35)}
.vipcard.is-platinum .vip-chip-cue{border-color:rgba(84,96,116,.55);color:#2c313a;background:rgba(255,255,255,.6)}
.vipcard.is-platinum .vip-chip:focus-visible .vip-chip-face{box-shadow:0 0 0 2px #f5f7fb,0 0 0 4px #b8860b}
.vip-platinum{position:relative;margin:0 0 9px;border-radius:14px;padding:11px 12px 12px;border:1.5px solid transparent;color:#14161a;
  background:
    linear-gradient(115deg,rgba(255,255,255,.85) 0%,rgba(255,255,255,0) 26%,rgba(255,255,255,.6) 44%,rgba(255,255,255,0) 62%,rgba(255,255,255,.45) 100%) padding-box,
    linear-gradient(160deg,#ffffff 0%,#f1f4f9 36%,#dfe5ee 62%,#fbfcfe 100%) padding-box,
    linear-gradient(135deg,#b98f2a 0%,#f7e7b0 18%,#ffffff 38%,#c9d2e0 60%,#d9b95a 80%,#8a6a18 100%) border-box;
  box-shadow:0 10px 24px rgba(40,50,70,.28),inset 0 1px 0 rgba(255,255,255,.95)}
.vp-top{display:flex;align-items:center;gap:8px}
.vp-seal{flex-shrink:0;width:34px;height:34px;border-radius:50%;display:grid;place-items:center;color:#3a2b05;background:radial-gradient(circle at 32% 28%,#fff6cf,#f0cf62 46%,#b98f2a 100%);border:1.5px solid #fff;box-shadow:0 2px 8px rgba(140,105,20,.4),inset 0 1px 0 rgba(255,255,255,.7)}
.vp-seal .ic{width:19px;height:19px;display:block}
.vp-headline{min-width:0;flex:1 1 auto;display:flex;flex-direction:column;gap:1px;line-height:1.2}
.vp-cert{font-family:var(--sans);font-size:8.5px;font-weight:800;letter-spacing:.1em;color:#6a5210;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.vp-rankline{display:flex;align-items:baseline;flex-wrap:wrap;gap:0 2px;min-width:0}
.vp-rank{font-family:var(--num);font-size:20px;font-weight:800;letter-spacing:.02em;color:#14161a;line-height:1.15;white-space:nowrap}
.vp-rank-sub{font-size:11px;font-weight:800;color:#2c313a;white-space:nowrap}
.vp-mode{flex-shrink:0;align-self:flex-start;font-size:9px;font-weight:800;letter-spacing:.06em;border-radius:999px;padding:3px 8px;line-height:1.3;white-space:nowrap;border:1px solid transparent}
.vp-mode.is-live{color:#fff3c4;background:linear-gradient(135deg,#20242c,#0c0e12);border-color:rgba(255,255,255,.3)}
.vp-mode.is-final{color:#2a1f02;background:linear-gradient(135deg,#fff3c4 0%,#f0cf62 45%,#c99d2e 100%);border-color:#fff;box-shadow:0 2px 8px rgba(180,140,30,.4)}
.vp-modes{display:flex;gap:5px;margin-top:8px}
.vp-mode-btn{flex:1 1 0;min-height:30px;border-radius:8px;border:1px solid rgba(84,96,116,.4);background:rgba(255,255,255,.55);color:#2c313a;font-size:10.5px;font-weight:800;letter-spacing:.02em;cursor:pointer;white-space:nowrap;min-width:0;padding:0 4px}
.vp-mode-btn.is-active{color:#fff3c4;background:linear-gradient(135deg,#20242c,#0c0e12);border-color:#20242c}
.vp-mode-btn:active{transform:scale(.98)}
.vp-row{display:flex;align-items:flex-end;justify-content:space-between;gap:8px;margin-top:8px}
.vp-cell{min-width:0;display:flex;flex-direction:column;gap:1px}
.vp-cell-holder{text-align:right;align-items:flex-end}
.vp-gain-k,.vp-holder-k{font-size:8.5px;font-weight:700;letter-spacing:.1em;color:#55606f;white-space:nowrap}
.vp-gain-v{display:flex;align-items:baseline;gap:3px;min-width:0}
.vp-gain{font-family:var(--num);font-size:21px;font-weight:800;color:#14161a;line-height:1.1;white-space:nowrap;text-shadow:0 1px 0 rgba(255,255,255,.9)}
.vp-gain-u{font-family:var(--num);font-size:9px;font-weight:700;color:#6a5210;white-space:nowrap}
.vp-holder-v{font-size:14px;font-weight:800;color:#14161a;white-space:nowrap;max-width:46vw;overflow:hidden;text-overflow:ellipsis}
.vp-holder-v.is-unset{color:#8a4f00}
.vip-plat-share{display:flex;align-items:center;justify-content:center;gap:5px;width:100%;min-height:40px;margin-top:9px;border-radius:10px;border:1px solid rgba(255,255,255,.35);font-family:var(--sans);font-size:12.5px;font-weight:800;letter-spacing:.03em;color:#fff3c4;background:linear-gradient(135deg,#20242c 0%,#0c0e12 60%,#1b1e25 100%);box-shadow:0 5px 16px rgba(16,22,34,.35),inset 0 1px 0 rgba(255,255,255,.2);white-space:nowrap;cursor:pointer;-webkit-tap-highlight-color:transparent}
.vip-plat-share .vip-xg{color:#fff3c4}
.vip-plat-share:active{transform:scale(.985)}
.vip-plat-share:focus-visible{outline:none;box-shadow:0 0 0 2px #f5f7fb,0 0 0 4px #b8860b}
.vipcard.is-platinum .my-plat-share,.my-plat-share{color:#171204;background:linear-gradient(135deg,#ffffff 0%,#e8ecf2 30%,#e8d59c 70%,#f7e7b0 100%);border-color:rgba(255,255,255,.7)}
.rk-seg-btn{font-size:11px;padding:0 9px;min-width:0}
/* カード画像シェア プレビューモーダル */
.pl-mask{position:fixed;inset:0;background:rgba(4,6,10,.88);z-index:9998}
.pl-pop{position:fixed;left:50%;bottom:calc(8px + env(safe-area-inset-bottom,0px));transform:translateX(-50%);z-index:9999;width:min(560px,calc(100vw - 16px));max-height:92vh;overflow-y:auto;border-radius:18px;padding:13px 13px 12px;color:var(--ink);
  border:1.5px solid transparent;background:linear-gradient(180deg,rgba(30,27,16,.995),rgba(10,11,16,.998)) padding-box,linear-gradient(135deg,#fbeec4,#c49a34 35%,#f3dc9b 70%,#8a6a1e) border-box;
  box-shadow:0 22px 60px rgba(0,0,0,.82),inset 0 1px 0 rgba(255,255,255,.1)}
@media (min-width:640px){.pl-pop{bottom:auto;top:50%;transform:translate(-50%,-50%)}}
.pl-head{display:flex;align-items:center;gap:8px}
.pl-badge{display:inline-flex;align-items:center;justify-content:center;width:30px;height:30px;border-radius:50%;flex-shrink:0;color:#1b1404;background:linear-gradient(135deg,#F9E7AD,#CDA637);box-shadow:0 0 12px rgba(212,175,55,.4)}
.pl-badge .ic{width:17px;height:17px}
.pl-head-t{min-width:0}
.pl-kicker{display:block;font-family:var(--num);font-size:9px;letter-spacing:.16em;color:var(--gold-hi);line-height:1.3}
.pl-title{font-family:var(--serif);font-size:16.5px;font-weight:700;letter-spacing:.03em;color:var(--gold-pale);line-height:1.35}
.pl-x{margin-left:auto;flex-shrink:0;width:32px;height:32px;border-radius:50%;display:grid;place-items:center;border:1px solid var(--line-2);color:var(--gold-pale);background:rgba(255,255,255,.05);cursor:pointer}
.pl-x .ic{width:14px;height:14px;display:block}
.pl-prev-wrap{position:relative;margin-top:10px;border-radius:12px;overflow:hidden;background:#0b0d12;border:1px solid rgba(226,232,240,.35);aspect-ratio:16/9}
.pl-prev-img{display:block;width:100%;height:100%;object-fit:contain;background:#0b0d12}
.pl-prev-load{position:absolute;inset:0;display:grid;place-items:center;font-size:12px;color:#e9e2c9;background:rgba(8,10,15,.85)}
.pl-prev-load[hidden]{display:none}
.pl-status{min-height:1.2em;margin-top:7px;font-size:11px;font-weight:700;line-height:1.5;color:#9FE3C0}
.pl-status.is-err{color:#FF8A96}
.pl-status.is-info{color:var(--gold-pale)}
.pl-text{margin:7px 0 0;padding:8px 10px;border-radius:10px;border:1px solid rgba(245,215,127,.25);background:rgba(255,255,255,.04);white-space:pre-wrap;word-break:break-word;font-family:var(--sans);font-size:11px;line-height:1.6;color:var(--ink-2)}
.pl-acts{display:grid;grid-template-columns:1fr;gap:6px;margin-top:9px}
@media (min-width:440px){.pl-acts{grid-template-columns:1fr 1fr}.pl-btn-x{grid-column:1 / -1}}
.pl-btn{display:flex;align-items:center;justify-content:center;gap:5px;min-height:44px;border-radius:11px;font-size:13px;font-weight:800;letter-spacing:.02em;cursor:pointer;border:1px solid transparent;white-space:nowrap;-webkit-tap-highlight-color:transparent}
.pl-btn:active{transform:scale(.985)}
.pl-btn-x{color:#fff;background:linear-gradient(135deg,#20242c 0%,#0b0d12 100%);border-color:rgba(255,255,255,.28);box-shadow:0 4px 14px rgba(0,0,0,.4),inset 0 1px 0 rgba(255,255,255,.16)}
.pl-btn-x .vip-xg{color:#fff}
.pl-btn-save{color:#171204;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 38%,#CDA637 70%,#EFD078 100%);box-shadow:0 3px 12px rgba(212,175,55,.3),inset 0 1px 0 rgba(255,255,255,.6)}
.pl-btn-text{color:var(--gold-pale);background:rgba(255,255,255,.05);border-color:rgba(245,215,127,.45)}
.pl-hint{margin-top:8px;font-size:10px;line-height:1.6;color:var(--muted)}
@media (max-width:389.98px){.vp-rank{font-size:18px}.vp-rank-sub{font-size:10.5px}.vp-seal{width:30px;height:30px}.vp-seal .ic{width:17px;height:17px}.vp-gain{font-size:19px}.vip-plat-share{font-size:12px}}
'''

free_css = '''
/* ---------- 無料予想: サブタブ（無料予想 10R ｜ おすすめレース） ---------- */
.fsub{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin:0 0 8px;padding:4px;border-radius:13px;border:1px solid var(--line);background:linear-gradient(180deg,rgba(22,26,39,.9),rgba(11,13,20,.94));box-shadow:inset 0 1px 0 rgba(255,255,255,.05)}
.fsub-btn{display:flex;align-items:center;justify-content:center;gap:5px;min-height:40px;border-radius:10px;border:1px solid transparent;background:none;color:var(--ink-2);font-family:var(--sans);font-size:12.5px;font-weight:700;letter-spacing:.01em;white-space:nowrap;min-width:0;padding:0 4px;cursor:pointer;-webkit-tap-highlight-color:transparent}
.fsub-btn .fsub-ic{display:inline-flex;width:1.15em;height:1.15em;flex-shrink:0;color:var(--gold-hi)}
.fsub-btn .fsub-ic .ic,.fsub-btn .fsub-ic svg{width:100%;height:100%;display:block}
.fsub-btn.is-active{color:#171204;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 38%,#CDA637 70%,#EFD078 100%);box-shadow:0 3px 12px rgba(212,175,55,.28),inset 0 1px 0 rgba(255,255,255,.6)}
.fsub-btn.is-active .fsub-ic{color:#171204}
.fsub-btn:focus-visible{outline:none;box-shadow:0 0 0 2px #0b0b0c,0 0 0 4px #f5d77f}
.fsub-pane[hidden]{display:none}

/* ---------- 無料予想: 今日の結果／累計成績／日別の結果一覧 ---------- */
.stats-duo{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px;margin-top:7px}
.scard{min-width:0;padding:7px 8px 8px;border-radius:11px;border:1px solid var(--hair);background:linear-gradient(180deg,rgba(26,30,45,.86),rgba(13,16,25,.92))}
.scard-today{border-color:rgba(245,215,127,.5);background:linear-gradient(180deg,rgba(46,38,15,.78),rgba(13,16,25,.95));box-shadow:inset 0 1px 0 rgba(255,255,255,.06)}
.sc-head{display:flex;align-items:center;justify-content:space-between;gap:3px 5px;flex-wrap:wrap;min-height:22px}
.sc-k{font-size:11.5px;font-weight:700;letter-spacing:.03em;color:var(--gold-pale);white-space:nowrap}
.sc-badge{font-size:10px;font-weight:700;line-height:1.55;padding:0 6px;border-radius:999px;color:#1b1404;background:linear-gradient(135deg,#F9E7AD,#CDA637);white-space:nowrap;font-family:var(--num)}
.sc-badge.is-wait{color:var(--muted);background:rgba(255,255,255,.06);border:1px solid var(--hair);font-family:var(--sans)}
.scard-total .sc-badge{color:var(--ink-2);background:rgba(255,255,255,.06);border:1px solid var(--hair)}
.sc-main{display:flex;align-items:baseline;gap:3px;margin-top:3px;line-height:1.1;flex-wrap:nowrap}
.sc-big{font-family:var(--num);font-size:24px;font-weight:700;color:var(--gold-pale);letter-spacing:.01em;white-space:nowrap;text-shadow:0 2px 12px rgba(212,175,55,.25)}
.sc-main small{font-size:10px;color:var(--gold-hi);font-weight:700;white-space:nowrap}
.sc-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:3px 5px;margin-top:4px}
.sc-grid>div{min-width:0}
.sc-grid dt{font-size:10px;color:var(--muted);line-height:1.3;white-space:nowrap}
.sc-grid dd{font-family:var(--num);font-size:13px;font-weight:700;color:var(--ink);line-height:1.3;white-space:nowrap}
.sc-grid dd small{font-family:var(--sans);font-size:10px;color:var(--muted);margin-left:1px;font-weight:600}
.sc-note{margin-top:5px;font-size:10px;color:var(--muted);line-height:1.45;overflow-wrap:anywhere}
.sc-note b{font-family:var(--num);color:var(--gold-pale)}
.sc-note b.is-plus{color:#4ADE80}
.sc-note b.is-minus{color:#FF6B7A}
.sc-note b.is-zero{color:#EDEAE2}
.sc-note .ic{width:1.05em;height:1.05em;color:var(--gold-hi);vertical-align:-.14em;margin-right:2px}
.sdays{margin-top:7px;border-top:1px dashed var(--hair);padding-top:6px}
.sdays-sum{display:flex;align-items:center;gap:5px;cursor:pointer;list-style:none;font-size:12px;font-weight:700;color:var(--gold-pale);letter-spacing:.03em;line-height:1.5;-webkit-tap-highlight-color:transparent}
.sdays-sum::-webkit-details-marker{display:none}
.sdays-sum .ic{width:1.1em;height:1.1em;color:var(--gold-hi);flex-shrink:0}
.sdays-cnt{margin-left:auto;font-family:var(--num);font-size:10px;font-weight:600;color:var(--muted);white-space:nowrap}
.sdays-chev{display:inline-flex;width:1em;height:1em;color:var(--gold-hi);transition:transform .2s;flex-shrink:0}
.sdays-chev .ic{width:100%;height:100%}
.sdays[open] .sdays-chev{transform:rotate(180deg)}
.sdays-list{display:flex;flex-direction:column;gap:5px;margin-top:6px}
.sday{padding:6px 8px 5px;border-radius:10px;border:1px solid var(--hair);background:rgba(10,12,18,.5)}
.sday-l1{display:flex;align-items:baseline;gap:4px 7px;flex-wrap:wrap}
.sday-date{font-family:var(--num);font-size:12.5px;font-weight:700;color:var(--ink);letter-spacing:.02em}
.sday-res{font-size:10.5px;color:var(--ink-2);white-space:nowrap}
.sday-roi{margin-left:auto;font-family:var(--num);font-size:15px;font-weight:700;color:var(--gold-pale);white-space:nowrap}
.sday-roi small{font-family:var(--sans);font-size:10px;color:var(--gold-hi);margin-left:1px}
.sday-l2{display:flex;flex-wrap:wrap;gap:1px 8px;margin-top:2px;font-size:10px;color:var(--muted);line-height:1.45}
.sday-net{font-weight:700;color:var(--ink-2)}
.sday-net.is-plus{color:#4ADE80}
.sday-net.is-minus{color:#FF6B7A}
.sday-net.is-zero{color:var(--ink-2)}
.sday-empty{font-size:11px;color:var(--muted);padding:4px 2px}
@media (max-width:359.98px){
  .stats-duo{grid-template-columns:1fr}
}

/* ---------- 的中バッジ＆的中枠: シャンパンゴールド豪華仕様（glow＋光沢＋自作SVG） ---------- */
.hit-badge{position:relative;display:inline-flex;align-items:center;gap:3px;overflow:hidden;color:#1a1405!important;background:linear-gradient(115deg,#FFF6D8 0%,#F7E3A1 22%,#D4AF37 46%,#FFF0BC 62%,#CDA637 82%,#F9E7AD 100%)!important;border:1px solid rgba(255,245,205,.92)!important;text-shadow:0 1px 0 rgba(255,255,255,.6);box-shadow:0 0 12px rgba(245,200,90,.62),0 2px 8px rgba(0,0,0,.4),inset 0 1px 0 rgba(255,255,255,.85)!important}
.hit-badge::after{content:"";position:absolute;inset:0;pointer-events:none;background:linear-gradient(110deg,transparent 30%,rgba(255,255,255,.8) 48%,transparent 62%);background-size:240% 100%}
.hit-badge .ic{width:1.15em;height:1.15em;display:block;flex-shrink:0;filter:drop-shadow(0 0 2px rgba(255,255,255,.75))}
.rc-result.is-hit{border:1.5px solid transparent;background:linear-gradient(180deg,rgba(68,52,18,.94),rgba(22,18,9,.97)) padding-box,linear-gradient(120deg,#FFF6D8 0%,#E6C766 26%,#B88A20 50%,#F9E7AD 74%,#D4AF37 100%) border-box;box-shadow:0 0 0 1px rgba(245,215,127,.25),0 0 18px rgba(245,200,90,.4),inset 0 1px 0 rgba(255,255,255,.22)}
.rc-result .rr-hit{font-size:10px;font-weight:800;letter-spacing:.04em;padding:2px 8px 2px 6px;line-height:1.55;border-radius:999px;animation:none}
.rc-result .rr-hit .ic{width:1.2em;height:1.2em}
.rp-res.is-hit{background:none;padding:0;border:0!important;overflow:visible;filter:drop-shadow(0 0 4px rgba(245,215,127,.9))}
.rp-res.is-hit::after{display:none}
.rp-res.is-hit .ic{width:14px;height:14px;display:block;color:#FFE08A;fill:currentColor}
.r12-res.is-hit{background:none;padding:0;font-size:10px;line-height:1;filter:drop-shadow(0 0 4px rgba(245,215,127,.9))}
.vip-hist-item.is-hit{border:1.5px solid transparent;background:linear-gradient(90deg,rgba(72,55,18,.9),rgba(28,22,10,.92)) padding-box,linear-gradient(120deg,#FFF6D8,#D4AF37 40%,#F9E7AD 70%,#B88A20 100%) border-box;box-shadow:0 0 14px rgba(245,200,90,.3),inset 0 1px 0 rgba(255,255,255,.18)}
.ab-rcpt.is-hit{border:1.5px solid transparent;background:linear-gradient(160deg,rgba(72,55,18,.62),rgba(14,13,11,.82)) padding-box,linear-gradient(120deg,#FFF6D8,#D4AF37 40%,#F9E7AD 70%,#B88A20 100%) border-box;box-shadow:0 0 16px rgba(245,200,90,.3),inset 0 1px 0 rgba(255,255,255,.18)}
.rb-item.rb-hit{border:1.5px solid transparent;background:linear-gradient(90deg,rgba(66,51,17,.7),rgba(13,15,22,.9) 72%) padding-box,linear-gradient(120deg,#FFF6D8,#D4AF37 38%,#F9E7AD 66%,#B88A20 100%) border-box;box-shadow:0 0 16px rgba(245,200,90,.32),inset 0 1px 0 rgba(255,255,255,.16)}
.rb-tag.is-hit{position:relative;display:inline-flex;align-items:center;gap:2px;overflow:hidden;color:#1a1405!important;border:1px solid rgba(255,245,205,.92)!important;background:linear-gradient(115deg,#FFF6D8 0%,#F7E3A1 22%,#D4AF37 48%,#FFF0BC 64%,#CDA637 84%,#F9E7AD 100%)!important;box-shadow:0 0 10px rgba(245,200,90,.6),inset 0 1px 0 rgba(255,255,255,.8)!important;padding:2px 7px 2px 5px}
.rb-tag.is-hit::after{content:"";position:absolute;inset:0;pointer-events:none;background:linear-gradient(110deg,transparent 30%,rgba(255,255,255,.8) 48%,transparent 62%);background-size:240% 100%}
.rb-tag.is-hit .ic{width:1.15em;height:1.15em;display:block;flex-shrink:0}
.rb-tag.is-trigami{display:inline-flex;align-items:center;gap:2px}
@media (prefers-reduced-motion:reduce){
  .hit-badge::after,.rb-tag.is-hit::after,.rc-result.is-hit{animation:none}
}

/* ---------- VIPルーム収支（2026-12-28: 収支・順位の4つ目のサブタブ・VIP分を完全独立） ---------- */
.viprk-total{display:flex;align-items:center;justify-content:space-between;gap:8px;margin:4px 0 8px;padding:8px 11px;border-radius:12px;border:1.5px solid transparent;background:linear-gradient(120deg,rgba(72,55,18,.92),rgba(20,16,8,.96)) padding-box,linear-gradient(120deg,#FFF6D8,#D4AF37 40%,#F9E7AD 70%,#B88A20 100%) border-box;box-shadow:0 0 16px rgba(245,200,90,.25),inset 0 1px 0 rgba(255,255,255,.15)}
.viprk-total-k{font-size:11.5px;font-weight:700;color:#FFE9A8;letter-spacing:.04em;white-space:nowrap}
.viprk-total-v{font-family:var(--num);font-size:24px;font-weight:900;line-height:1.1;color:#FFE9A8;white-space:nowrap;letter-spacing:.01em;text-shadow:0 0 12px rgba(245,200,90,.35)}
.viprk-total-v small{font-family:var(--sans);font-size:10.5px;font-weight:700;color:#F5D77F;margin-left:3px}
.viprk-total-v.is-zero{color:#EDEAE2;text-shadow:none}
.viprk-total-v.is-zero small{color:var(--muted)}
.viprk-note{margin:8px 0 0;font-size:11.5px;line-height:1.55;color:var(--muted)}
.viprk-note b{color:var(--gold-pale)}
.rb-tag.is-wait{color:#FFF0B8;border:1px solid rgba(245,215,127,.5);background:rgba(245,215,127,.1)}
.viprk-hitbar{display:flex;align-items:center;justify-content:space-between;gap:8px;margin:-1px -1px 8px;padding:8px 10px;border-radius:10px;color:#1b1404;background:linear-gradient(135deg,#FFF1BE 0%,#F5D77F 38%,#D4AF37 72%,#F9E9B8 100%);box-shadow:0 4px 14px rgba(245,200,90,.38)}
.viprk-hitbar .viprk-hit-tag{display:inline-flex;align-items:center;gap:3px;font-family:var(--serif);font-size:16px;font-weight:800;letter-spacing:.06em;line-height:1.2;white-space:nowrap}
.viprk-hitbar .viprk-hit-tag .ic{width:1.15em;height:1.15em;display:block;flex-shrink:0}
.viprk-hitbar .viprk-hit-amt{font-family:var(--num);font-size:21px;font-weight:900;line-height:1.05;white-space:nowrap;letter-spacing:.01em;color:#1b1404;text-shadow:0 1px 0 rgba(255,255,255,.45)}
.viprk-hitbar .viprk-hit-amt small{font-family:var(--sans);font-size:10.5px;font-weight:800;margin-left:2px}
.rb-bet.is-win{border-color:rgba(245,215,127,.7);background:linear-gradient(180deg,rgba(212,175,55,.25),rgba(212,175,55,.08))}
.viprk-x{width:34px;height:34px;margin-left:auto}
@media (max-width:389.98px){.viprk-hitbar .viprk-hit-tag{font-size:15px}.viprk-hitbar .viprk-hit-amt{font-size:19px}.viprk-total-v{font-size:22px}}
'''

rank_mobile_css = '''
/* ---------- 2行表示のメインタブバー（2026-12-26: 横スクロール＋左端sticky → 1画面に全部見える2行グリッドへ。上部stickyはそのまま） ---------- */
.mtab-in{display:flex;flex-wrap:wrap;white-space:normal;gap:5px;width:100%;max-width:var(--wrap);margin-inline:auto;padding:5px 12px;overflow:visible}
.mtab{flex:1 1 calc((100% - 10px) / 3);min-width:0;height:34px;padding:0 5px;gap:4px;font-size:12.5px;letter-spacing:0;line-height:1.1;border-radius:9px;scroll-snap-align:none}
.mtab-ic{font-size:1em}
.mtab-ic svg{width:1.06em;height:1.06em}
.mtab span{font-size:.86em;letter-spacing:0}
@media (min-width:760px){.mtab{height:40px;font-size:14px;padding:0 12px}.mtab-in{gap:7px;padding:6px 16px}}
/* レース内サブタブ（無料予想／バーチャルベット／ヒートマップ…）も横スクロールに */
.sgrid{display:flex;flex-wrap:nowrap;white-space:nowrap;gap:5px;overflow-x:auto;-webkit-overflow-scrolling:touch;scrollbar-width:none;scroll-snap-type:x proximity;padding-bottom:2px}
.sgrid::-webkit-scrollbar{display:none}
.sgrid .sbtn{flex:0 0 auto;min-width:max-content;padding:0 12px;white-space:nowrap;scroll-snap-align:start}
/* 週間ランキングのサブピル・切替: 4つ（週間ランキング／収支成績／ベット履歴／💎VIPルーム収支）を
   スマホ 390px・360px でも綺麗に収める 2×2 グリッド（横スクロール不要・はみ出しゼロ） */
@media (max-width:639.98px){
  .rk-subtabs{grid-template-columns:repeat(2,minmax(0,1fr));overflow:visible}
  .rk-subtab{min-width:0;padding:0 4px}
}
@media (max-width:639.98px){
  .rk-me-pos{font-size:24px}
  .rk-name{font-size:12.5px}
  .rk-net{font-size:12.5px}
  .vp-title{font-size:9px;letter-spacing:.12em}
}
'''

vr_css = '''
/* ---------- VIPルーム（おすすめ6レース限定・みんなの予想投稿・試作版） ---------- */
.pk-vipcta{margin-top:9px}
.pk-vipbtn{width:100%;display:flex;align-items:center;justify-content:center;gap:6px;flex-wrap:wrap;min-height:48px;padding:8px 12px;border-radius:12px;font-size:14px;font-weight:700;letter-spacing:.02em;color:#1b1404;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 40%,#CDA637 75%,#EFD078 100%);box-shadow:0 6px 18px rgba(212,175,55,.28),inset 0 1px 0 rgba(255,255,255,.6);touch-action:manipulation}
.pk-vipbtn .ic{width:1.15em;height:1.15em;flex-shrink:0}
.pk-vipbtn em{font-style:normal;font-weight:700;font-size:12px;color:#4a3a10;background:rgba(0,0,0,.12);border-radius:999px;padding:1px 8px;white-space:nowrap}
.vr-lead{display:flex;flex-direction:column;gap:2px;margin:0 0 8px;padding:9px 11px 9px 13px;border-radius:12px;border:1px solid var(--line);background:linear-gradient(135deg,rgba(40,32,12,.72),rgba(14,16,24,.94));position:relative;overflow:hidden}
.vr-lead::before{content:"";position:absolute;left:0;top:0;bottom:0;width:3px;background:linear-gradient(180deg,#F9E7AD,#CDA637)}
.vr-lead-b{font-family:var(--serif);font-weight:700;font-size:15px;color:var(--gold-pale);letter-spacing:.04em;line-height:1.4}
.vr-lead-s{font-size:13px;color:var(--muted);line-height:1.55}
.vr-rooms{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;margin-bottom:9px}
.vr-room{display:flex;flex-direction:column;gap:2px;min-width:0;padding:6px 7px;border-radius:11px;border:1px solid var(--hair);background:linear-gradient(180deg,rgba(26,30,45,.86),rgba(13,16,25,.94));text-align:left;transition:border-color .15s,background .15s,transform .1s;touch-action:manipulation}
.vr-room:active{transform:scale(.985)}
.vr-room.is-active{border-color:var(--gold-hi);background:linear-gradient(180deg,rgba(62,50,20,.9),rgba(18,15,8,.97));box-shadow:0 0 0 1px rgba(255,224,138,.55),0 4px 14px rgba(212,175,55,.22)}
.vr-room-top{display:flex;align-items:center;justify-content:space-between;gap:4px;min-width:0}
.vr-kind{display:inline-flex;align-items:center;font-family:var(--sans);font-weight:700;font-size:12px;line-height:1.65;padding:0 7px;border-radius:999px;color:#1b1404;background:linear-gradient(135deg,#F9E7AD,#D4AF37);white-space:nowrap;letter-spacing:.02em}
.vr-kind.is-haran{color:#fff;background:linear-gradient(135deg,#FF7A88,#D92B3E)}
.vr-room-time{font-family:var(--num);font-size:13px;color:var(--muted);white-space:nowrap}
.vr-room-bot{display:flex;align-items:baseline;gap:4px;min-width:0;white-space:nowrap}
.vr-room-ven{font-family:var(--serif);font-size:15px;font-weight:700;color:var(--ink);line-height:1.3;overflow:hidden;text-overflow:ellipsis}
.vr-room.is-active .vr-room-ven{color:#FFF3C4}
.vr-room-r{font-family:var(--num);font-size:13.5px;color:var(--gold-hi)}
@media (max-width:359.98px){.vr-rooms{grid-template-columns:repeat(2,minmax(0,1fr))}}
.vr-room-head{display:flex;align-items:center;justify-content:space-between;gap:6px 8px;flex-wrap:wrap;margin:2px 0 8px;padding:9px 11px;border-radius:12px;border:1px solid var(--line-2);background:linear-gradient(180deg,rgba(24,22,14,.92),rgba(11,13,20,.97))}
.vr-head-main{display:flex;flex-direction:column;gap:2px;min-width:0}
.vr-head-top{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.vr-head-title{font-family:var(--serif);font-size:18px;font-weight:700;color:var(--ink);letter-spacing:.03em;line-height:1.3}
.vr-head-title span{font-family:var(--num);color:var(--gold-hi)}
.vr-head-sub{font-size:13px;color:var(--muted);line-height:1.5}
.vr-head-sub .vr-num{font-family:var(--num);font-size:15px;color:var(--gold-pale)}
.vr-head-res{display:inline-flex;align-items:center;gap:2px;font-size:13px;color:var(--gold-pale);padding:4px 8px;border-radius:999px;border:1px solid var(--line);background:rgba(0,0,0,.28);white-space:nowrap}
.vr-head-res .ic{width:1.1em;height:1.1em;color:var(--gold-hi);margin-right:2px;flex-shrink:0}
.vr-head-res b{font-family:var(--num);font-size:13.5px;margin-left:5px}
.vr-head-res i{font-style:normal;color:var(--muted);line-height:1}
.vr-actions{display:flex;gap:6px;align-items:stretch;margin-bottom:8px}
.vr-post-go{flex:1 1 auto;min-width:0;min-height:46px;display:inline-flex;align-items:center;justify-content:center;gap:6px;padding:8px 12px;border-radius:12px;font-size:14.5px;font-weight:700;letter-spacing:.02em;color:#1b1404;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 40%,#CDA637 75%,#EFD078 100%);box-shadow:0 6px 18px rgba(212,175,55,.28),inset 0 1px 0 rgba(255,255,255,.6);touch-action:manipulation}
.vr-post-go .ic{width:1.15em;height:1.15em;flex-shrink:0}
.vr-post-go:disabled{opacity:.55;box-shadow:none;filter:grayscale(.25)}
.vr-post-go.is-done{color:var(--gold-pale);background:rgba(212,175,55,.12);border:1px solid var(--line-2);opacity:1;filter:none}
.vr-refresh{flex:0 0 auto;display:inline-flex;align-items:center;gap:4px;min-height:46px;padding:8px 11px;border-radius:12px;border:1px solid var(--line);background:rgba(20,22,32,.9);color:var(--gold-pale);font-size:13px;font-weight:600;touch-action:manipulation}
.vr-refresh .ic{width:1.1em;height:1.1em}
.vr-status{font-size:13px;color:var(--muted);margin:0 0 6px;line-height:1.5}
.vr-status:empty{display:none}
.vr-status.is-err{color:#FF8A96}
.vr-list{display:flex;flex-direction:column;gap:9px}
.vr-card{position:relative;border-radius:14px;border:1px solid var(--hair);padding:9px 10px 10px;background:linear-gradient(180deg,rgba(24,28,42,.88),rgba(12,14,22,.96));box-shadow:0 6px 18px rgba(0,0,0,.3);overflow:hidden}
.vr-card.is-mine{border-color:rgba(245,215,127,.45)}
.vr-card.is-hit{border-color:#FFD766;background:linear-gradient(180deg,rgba(52,41,14,.95),rgba(16,14,9,.98));box-shadow:0 0 0 1px rgba(255,224,138,.65),0 0 22px rgba(245,200,90,.35),0 6px 18px rgba(0,0,0,.35)}
.vr-card.is-hit::after{content:"";position:absolute;inset:0;border-radius:14px;pointer-events:none;background:radial-gradient(120% 70% at 50% 0%,rgba(255,224,138,.18),transparent 60%)}
.vr-hit{position:relative;z-index:1;display:flex;align-items:center;gap:5px;margin:-1px -1px 7px;padding:6px 9px;border-radius:10px;font-size:13.5px;font-weight:700;color:#1b1404;background:linear-gradient(135deg,#FFF1BE 0%,#F5D77F 38%,#D4AF37 72%,#F9E9B8 100%);box-shadow:0 4px 14px rgba(245,200,90,.38)}
.vr-hit .ic{width:1.2em;height:1.2em;flex-shrink:0}
.vr-hit b{font-family:var(--serif);font-size:16px;letter-spacing:.06em}
.vr-hit span{font-family:var(--num);font-size:13px;font-weight:700;margin-left:auto;white-space:nowrap}
.vr-card-head{display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:6px;position:relative;z-index:1}
.vr-badge{display:inline-flex;align-items:center;gap:3px;font-size:12.5px;font-weight:700;line-height:1.7;padding:1px 8px;border-radius:999px;white-space:nowrap;color:#FFE9A8;border:1px solid rgba(245,215,127,.55);background:linear-gradient(180deg,rgba(70,56,22,.85),rgba(28,22,10,.95))}
.vr-badge .ic{width:1.05em;height:1.05em;color:#FFD766;flex-shrink:0}
.vr-badge.is-plat{color:#171204;border-color:#FFF3C4;background:linear-gradient(135deg,#FFFFFF 0%,#E8EDF4 34%,#C6CEDA 62%,#FFFFFF 100%);box-shadow:0 2px 8px rgba(210,220,235,.35)}
.vr-badge.is-plat .ic{color:#8a6d1f}
.vr-nick{font-size:15.5px;font-weight:700;color:var(--ink);letter-spacing:.02em;max-width:100%;overflow-wrap:anywhere}
.vr-mine-tag{font-size:12px;font-weight:700;color:#1b1404;background:linear-gradient(135deg,#F9E7AD,#D4AF37);padding:1px 7px;border-radius:999px;line-height:1.7;white-space:nowrap}
.vr-post-time{font-family:var(--num);font-size:13px;color:var(--muted);margin-left:auto;white-space:nowrap}
.vr-form{display:flex;flex-direction:column;gap:4px;padding:7px 8px;border-radius:10px;border:1px solid var(--hair);background:rgba(0,0,0,.24);margin-bottom:6px;position:relative;z-index:1}
.vr-frow{display:flex;align-items:center;gap:5px;min-width:0}
.vr-fpos{flex:0 0 2.6em;font-size:13px;font-weight:700;color:var(--gold-hi);white-space:nowrap}
.vr-fboats{display:flex;align-items:center;gap:3px;flex-wrap:wrap;min-width:0}
.vr-fboats .boat{width:25px;height:25px;font-size:14.5px;border-radius:6px}
.vr-fcnt{margin-left:auto;font-size:13px;color:var(--muted);white-space:nowrap}
.vr-fcnt b{font-family:var(--num);font-size:15.5px;color:var(--gold-pale)}
.vr-cmbs{display:flex;flex-wrap:wrap;gap:4px 5px;margin:2px 0 6px;position:relative;z-index:1}
.vr-cmb{display:inline-flex;align-items:center;gap:1px;padding:2px 4px;border-radius:7px;border:1px solid var(--hair);background:rgba(0,0,0,.22)}
.vr-cmb .tb{width:19px;height:19px;font-size:12.5px;border-radius:4px}
.vr-cmb i{font-style:normal;color:var(--muted-2);font-size:12px;line-height:1}
.vr-card.is-hit .vr-cmb{border-color:rgba(245,215,127,.4)}
.vr-tagrow{display:flex;flex-wrap:wrap;gap:4px;margin-bottom:7px;position:relative;z-index:1}
.vr-tag{display:inline-flex;align-items:center;font-size:12.5px;font-weight:600;line-height:1.7;padding:1px 8px;border-radius:999px;border:1px solid var(--line);color:var(--gold-pale);background:rgba(212,175,55,.08);white-space:nowrap}
.vr-miss{margin:0 0 6px;font-size:12.5px;color:var(--muted);position:relative;z-index:1}
.vr-reactrow{display:flex;gap:6px;align-items:stretch;flex-wrap:wrap;position:relative;z-index:1}
.vr-react,.vr-bet{display:inline-flex;align-items:center;justify-content:center;gap:4px;min-height:42px;padding:6px 10px;border-radius:11px;font-size:13.5px;font-weight:700;white-space:nowrap;touch-action:manipulation;transition:border-color .15s,background .15s,transform .1s}
.vr-react:active,.vr-bet:active{transform:scale(.97)}
.vr-react .ic,.vr-bet .ic{width:1.2em;height:1.2em;flex-shrink:0}
.vr-react b{font-family:var(--num);font-size:15.5px;line-height:1}
.vr-react-hot{flex:1 1 0;color:#FFD766;border:1px solid rgba(245,175,80,.5);background:linear-gradient(180deg,rgba(70,34,12,.7),rgba(24,12,8,.94))}
.vr-react-hot[aria-pressed="true"]{color:#fff3d0;border-color:#FFB454;background:linear-gradient(180deg,#a33a14,#5d1e08);box-shadow:0 0 14px rgba(255,140,60,.4),inset 0 1px 0 rgba(255,220,170,.45)}
.vr-react-ride{flex:1 1 0;color:#FFE9A8;border:1px solid rgba(245,215,127,.5);background:linear-gradient(180deg,rgba(44,36,16,.78),rgba(14,13,9,.95))}
.vr-react-ride[aria-pressed="true"]{color:#171204;border-color:#FFF3C4;background:linear-gradient(135deg,#F9E7AD,#D4AF37);box-shadow:0 4px 14px rgba(212,175,55,.32)}
.vr-bet{flex:0 0 auto;width:100%;color:#171204;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 40%,#CDA637 75%,#EFD078 100%);box-shadow:0 4px 14px rgba(212,175,55,.25),inset 0 1px 0 rgba(255,255,255,.55)}
.vr-empty{padding:18px 12px;text-align:center;font-size:14px;color:var(--muted);border:1px dashed var(--line);border-radius:12px;background:rgba(0,0,0,.16)}
.vr-note{margin-top:10px;font-size:12px;color:var(--muted-2);line-height:1.6}
/* 投稿モーダル（自由文なし・3連単フォーメーション12点以内＋定型タグ最大3個） */
.vr-mask{position:fixed;inset:0;z-index:90;background:rgba(0,0,0,.8)}
.vr-pop{position:fixed;left:50%;top:50%;transform:translate(-50%,-50%);z-index:95;width:min(94vw,460px);max-height:90vh;display:flex;flex-direction:column;border-radius:16px;border:1px solid rgba(245,215,127,.55);background:linear-gradient(180deg,#1b160c 0%,#0c0e16 46%,#090b11 100%);box-shadow:0 24px 60px rgba(0,0,0,.7),inset 0 1px 0 rgba(255,255,255,.08);overflow:hidden}
.vr-pop-head{display:flex;align-items:center;gap:8px;padding:11px 12px 8px;border-bottom:1px solid var(--line);flex:0 0 auto}
.vr-pop-head-t{flex:1 1 auto;min-width:0}
.vr-kicker{display:block;font-family:var(--num);font-size:12px;letter-spacing:.14em;color:var(--gold-hi)}
.vr-pop-title{font-family:var(--serif);font-size:18px;font-weight:700;color:var(--gold-pale);letter-spacing:.05em;line-height:1.3}
.vr-x{flex:0 0 auto;width:40px;height:40px;display:inline-flex;align-items:center;justify-content:center;border-radius:10px;border:1px solid var(--line);color:var(--gold-pale);background:rgba(0,0,0,.3);touch-action:manipulation}
.vr-x .ic{width:1.15em;height:1.15em}
.vr-pop-race{margin:0;padding:8px 12px 0;font-size:14.5px;font-weight:700;color:var(--ink);letter-spacing:.02em;flex:0 0 auto}
.vr-pop-body{flex:1 1 auto;overflow-y:auto;-webkit-overflow-scrolling:touch;padding:8px 12px 10px}
.vr-sec-h{display:flex;align-items:baseline;gap:6px;flex-wrap:wrap;font-size:14px;font-weight:700;color:var(--gold-pale);letter-spacing:.03em;margin:4px 0 5px}
.vr-sec-h small{font-size:12px;font-weight:400;color:var(--muted)}
.vr-tbl{display:flex;flex-direction:column}
.vr-tr{display:grid;grid-template-columns:30px minmax(0,1fr) repeat(3,38px);align-items:center;gap:4px}
.vr-tr-h{font-size:12px;color:var(--muted);padding-bottom:3px}
.vr-tr-h span{text-align:center}
.vr-tr-h span:nth-child(1),.vr-tr-h span:nth-child(2){text-align:left}
.vr-trow{display:grid;grid-template-columns:30px minmax(0,1fr) repeat(3,38px);align-items:center;gap:4px;padding:3px 0;border-top:1px solid var(--hair)}
.vr-tinfo{display:flex;align-items:center;gap:4px;min-width:0;white-space:nowrap}
.vr-tgr{font-style:normal;font-size:12px;font-weight:700;color:var(--gold-hi);flex-shrink:0}
.vr-tgr.is-a{color:#FFB454}
.vr-tinfo b{font-size:14px;font-weight:600;color:var(--ink);overflow:hidden;text-overflow:ellipsis}
.vr-tb{width:38px;height:40px;border-radius:9px;border:1px solid rgba(255,255,255,.18);font-family:var(--num);font-size:17px;font-weight:700;color:rgba(255,255,255,.72);background:rgba(255,255,255,.04);touch-action:manipulation}
.vr-tb:active{transform:scale(.95)}
.vr-tb.is-on{color:#fff;border-color:#FFF3C4;box-shadow:0 2px 8px rgba(0,0,0,.4),inset 0 1px 0 rgba(255,255,255,.35)}
.vr-tb.is-on.b1{background:linear-gradient(180deg,#fffdf6,#ece5cf);color:#14130f}
.vr-tb.is-on.b2{background:linear-gradient(180deg,#3a3d47,#121317);color:#FFF3C8;border-color:#F5D77F}
.vr-tb.is-on.b3{background:linear-gradient(180deg,#f2544a,#c2251e);color:#fff;border-color:#ffb3ac}
.vr-tb.is-on.b4{background:linear-gradient(180deg,#4c86ee,#1d4a9e);color:#fff;border-color:#a9c8ff}
.vr-tb.is-on.b5{background:linear-gradient(180deg,#ffd84a,#dcab10);color:#1b1503;border-color:#fff0a8}
.vr-tb.is-on.b6{background:linear-gradient(180deg,#37b274,#17683f);color:#fff;border-color:#a8efc9}
.vr-count{display:flex;align-items:baseline;gap:4px;margin:9px 0 0;font-size:14px;font-weight:700;color:var(--gold-pale)}
.vr-count b{font-family:var(--num);font-size:22px;line-height:1}
.vr-count.is-over{color:#FF6B7A}
.vr-count.is-over b{color:#FF6B7A}
.vr-warn{margin:4px 0 0;font-size:13.5px;font-weight:700;color:#FF8A96;line-height:1.5}
.vr-warn .ic{width:1.05em;height:1.05em;vertical-align:-2px;margin-right:2px}
.vr-tags{display:flex;flex-wrap:wrap;gap:5px}
.vr-tagbtn{min-height:38px;padding:5px 10px;border-radius:999px;border:1px solid var(--line);background:rgba(212,175,55,.06);color:var(--gold-pale);font-size:13.5px;font-weight:600;white-space:nowrap;touch-action:manipulation}
.vr-tagbtn.is-on{color:#171204;border-color:#FFF3C4;background:linear-gradient(135deg,#F9E7AD,#D4AF37);box-shadow:0 2px 10px rgba(212,175,55,.3)}
.vr-pop-msg{margin:7px 0 0;font-size:13.5px;font-weight:600;min-height:0;line-height:1.5}
.vr-pop-msg:empty{display:none}
.vr-pop-msg.is-err{color:#FF8A96}
.vr-pop-msg.is-ok{color:#FFE08A}
.vr-pop-foot{flex:0 0 auto;padding:9px 12px calc(10px + env(safe-area-inset-bottom,0px));border-top:1px solid var(--line);background:rgba(8,9,14,.9)}
.vr-pop-note{margin:0 0 7px;font-size:12.5px;color:var(--muted);line-height:1.5}
.vr-submit{width:100%;min-height:48px;display:inline-flex;align-items:center;justify-content:center;gap:6px;border-radius:12px;font-size:15.5px;font-weight:800;letter-spacing:.03em;color:#1b1404;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 40%,#CDA637 75%,#EFD078 100%);box-shadow:0 6px 18px rgba(212,175,55,.3),inset 0 1px 0 rgba(255,255,255,.6);touch-action:manipulation}
.vr-submit:disabled{opacity:.5;box-shadow:none;filter:grayscale(.3)}
html.vr-lock,html.vr-lock body{overflow:hidden}
@keyframes vrFlash{0%,100%{box-shadow:0 0 0 1px rgba(255,224,138,0)}35%{box-shadow:0 0 0 2px rgba(255,224,138,.9),0 0 26px rgba(245,200,90,.6)}}
.airbet.vr-flash{animation:vrFlash 1.1s ease-in-out 2}

/* ================= 2026-12-26 追加: 日付切替・開催日バッジ・鉄板・波乱レースランキング・VIPルーム締切ロック ================= */
.dayswitch{position:static;display:flex;align-items:center;gap:5px;margin:2px -4px 6px;padding:6px 4px;background:linear-gradient(180deg,#090B10 0%,#0B0D14 100%);border-bottom:1px solid rgba(212,175,55,.28);box-shadow:0 6px 14px rgba(0,0,0,.28)}
.ds-k{font-size:12px;font-weight:700;color:var(--muted);letter-spacing:.04em;white-space:nowrap;flex-shrink:0}
.ds-pill{flex:1 1 0;min-width:0;display:flex;align-items:center;justify-content:center;gap:4px;min-height:44px;padding:4px 6px;border-radius:12px;border:1px solid var(--line);background:linear-gradient(180deg,rgba(26,29,42,.9),rgba(12,14,21,.95));color:var(--ink-2);text-decoration:none;line-height:1.2;white-space:nowrap}
.ds-pill .ds-date{font-family:var(--num);font-size:14px;font-weight:700;letter-spacing:.01em}
.ds-pill .ds-tag{font-size:12px;font-weight:700;padding:1px 6px;border-radius:999px;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.16);color:var(--ink-2)}
.ds-pill.is-active{border-color:transparent;background:linear-gradient(180deg,rgba(62,50,20,.96),rgba(18,15,9,.98)) padding-box,linear-gradient(135deg,#FFF6D8,#D4AF37 45%,#F5D77F 75%,#8a6d1f) border-box;color:#FFF3C8;box-shadow:0 4px 14px rgba(212,175,55,.25),inset 0 1px 0 rgba(255,240,184,.35)}
.ds-pill.is-active .ds-tag{background:linear-gradient(135deg,#F9E7AD,#D4AF37);color:#1b1404;border-color:#FFF3C4}
.ds-pill.is-active .ds-tag.ds-result{background:linear-gradient(135deg,#E8ECF2,#9AA3B1);color:#141820;border-color:#fff}
/* ---------- レースカード先頭のスリム固定バー（レース名＋締切＋バーチャルベット）: mtab-bar 直下に sticky ---------- */
.rc-stickybar{position:sticky;top:calc(var(--topbar-h) + var(--archbar-h, 0px) + var(--mtabbar-h, 56px));z-index:50;display:flex;align-items:center;justify-content:space-between;gap:6px;min-height:42px;margin:0 0 7px;padding:4px 5px 4px 9px;border-radius:11px;border:1px solid rgba(245,215,127,.6);background:linear-gradient(180deg,rgba(26,22,12,.985),rgba(10,12,18,.992));box-shadow:0 4px 14px rgba(0,0,0,.5),inset 0 1px 0 rgba(255,240,184,.18)}
.rc-stickybar .rcsb-l{display:flex;align-items:baseline;gap:4px;min-width:0;flex:1 1 auto;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.rcsb-jcd{flex-shrink:0;font-family:var(--num);font-size:12px;font-weight:700;color:var(--gold-hi);border:1px solid rgba(245,215,127,.5);border-radius:4px;padding:0 3px;line-height:1.3;align-self:center}
.rcsb-ven{font-family:var(--serif);font-size:14px;font-weight:700;color:#FFF6D8;letter-spacing:.01em;line-height:1.25;flex-shrink:0}
.rcsb-r{font-family:var(--num);font-size:14px;font-weight:800;color:#FFE08A;line-height:1.2;flex-shrink:0}
.rcsb-time{font-family:var(--num);font-size:12.5px;font-weight:700;color:var(--ink);line-height:1.2;flex-shrink:0}
.rcsb-dl{font-size:12px;font-weight:800;color:#FFC46B;line-height:1.2;flex-shrink:0}
.rc-stickybar.dl-warn{border-color:#EF4444}
.rc-stickybar.dl-warn .rcsb-dl{color:#FF9AA4}
.rc-stickybar.dl-urgent{border-color:#FF4D5E}
.rc-stickybar.dl-urgent .rcsb-dl{color:#FF8E7E}
.rcsb-go{flex-shrink:0;display:inline-flex;align-items:center;justify-content:center;gap:3px;min-height:34px;padding:4px 7px;border-radius:9px;border:1px solid #FFD75E;background:linear-gradient(135deg,rgba(245,215,127,.24),rgba(212,175,55,.08));color:#FFE9A8;font-size:12px;font-weight:800;letter-spacing:.01em;line-height:1.2;white-space:nowrap;cursor:pointer;touch-action:manipulation}
.rcsb-go .ic{width:13px;height:13px;flex-shrink:0;color:#FFD766}
.rcsb-go.is-on{color:#1b1404;background:linear-gradient(135deg,#FFF1BE 0%,#F5D77F 45%,#D4AF37 100%);border-color:#FFF3C4}
.rcsb-go.is-on .ic{color:#1b1404}
@media (max-width:389.98px){
  .rc-stickybar{padding:4px 4px 4px 6px;gap:4px}
  .rc-stickybar .rcsb-l{gap:3px}
  .rcsb-ven,.rcsb-r{font-size:13.5px}
  .rcsb-time{font-size:12px}
  .rcsb-dl{font-size:12px}
  .rcsb-go{font-size:12px;padding:4px 6px}
}
.daybadge{display:flex;align-items:center;gap:6px;margin:0 0 8px;padding:7px 10px;border-radius:12px;border:1px solid rgba(245,215,127,.42);background:linear-gradient(180deg,rgba(44,36,14,.9),rgba(13,13,18,.96));color:var(--ink);box-shadow:inset 0 1px 0 rgba(255,255,255,.08)}
.daybadge .db-ic{display:inline-flex;color:#FFD766}
.daybadge .db-ic .ic{width:1.25em;height:1.25em}
.daybadge .db-k{font-size:12px;color:var(--muted);letter-spacing:.04em}
.daybadge .db-date{font-family:var(--num);font-size:18px;font-weight:700;color:#FFF3C8;letter-spacing:.02em;line-height:1.2}
.daybadge .db-tag{font-size:12.5px;font-weight:800;padding:2px 9px;border-radius:999px;color:#1b1404;background:linear-gradient(135deg,#F9E7AD,#D4AF37);white-space:nowrap;margin-left:auto}
.daybadge .db-tag.db-result{background:linear-gradient(135deg,#EDF1F7,#9AA3B1);color:#141820}
/* ---- おすすめ: 鉄板・波乱レースランキング ---- */
.rrwrap{margin-top:10px}
.rr-ctrl{display:flex;flex-direction:column;gap:6px;margin:0 0 10px;padding:8px;border-radius:14px;border:1px solid var(--line);background:rgba(12,14,21,.7)}
.rr-seg{display:grid;grid-template-columns:1fr 1fr;gap:4px}
.rr-filt{display:grid;grid-template-columns:repeat(4,1fr);gap:4px}
.rr-seg-btn,.rr-filt-btn{display:inline-flex;align-items:center;justify-content:center;gap:3px;min-height:38px;padding:0 4px;border-radius:10px;border:1px solid var(--line);background:rgba(255,255,255,.04);color:var(--ink-2);font-size:13px;font-weight:700;white-space:nowrap;touch-action:manipulation}
.rr-seg-btn .ic{width:1.1em;height:1.1em}
.rr-seg-btn.is-active{color:#1b1404;border-color:#FFF3C4;background:linear-gradient(135deg,#F9E7AD,#D4AF37);box-shadow:0 2px 10px rgba(212,175,55,.28)}
.rr-filt-btn.is-active{color:#FFE9A8;border-color:#F5D77F;background:linear-gradient(180deg,rgba(64,50,16,.96),rgba(22,17,7,.98));box-shadow:0 0 8px rgba(245,215,127,.35)}
.rr-count{margin:2px 0 0;font-size:12.5px;color:var(--muted);line-height:1.5}
.rr-count:empty{display:none}
.rr-block{margin-top:10px;border-radius:14px;border:1px solid var(--line);padding:9px 8px 8px;background:linear-gradient(180deg,rgba(28,25,15,.82),rgba(11,13,20,.97));box-shadow:0 10px 26px rgba(0,0,0,.32)}
.rr-block-haran{background:linear-gradient(180deg,rgba(38,18,22,.82),rgba(11,13,20,.97))}
.rr-head{display:flex;flex-direction:column;gap:2px;margin-bottom:7px}
.rr-title{display:flex;align-items:center;gap:5px;flex-wrap:wrap;font-family:var(--serif);font-size:15.5px;font-weight:700;letter-spacing:.03em;color:var(--gold-pale);line-height:1.35}
.rr-title small{font-family:var(--num);font-size:12px;font-weight:700;color:#1b1404;background:linear-gradient(135deg,#F9E7AD,#D4AF37);border-radius:999px;padding:1px 8px;letter-spacing:.04em}
.rr-tic{display:inline-flex;color:#FFD766}
.rr-tic .ic{width:1.15em;height:1.15em}
.rr-sub{margin:0;font-size:12.5px;color:var(--muted);line-height:1.5}
.rr-sub strong{color:#FFE08A}
.rr-list{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:5px}
.rr-item{display:grid;grid-template-columns:30px minmax(0,1fr) auto;align-items:center;gap:2px 6px;padding:6px 6px 6px 4px;border-radius:11px;border:1px solid var(--hair);background:linear-gradient(180deg,rgba(26,30,45,.86),rgba(13,16,25,.92));cursor:pointer;touch-action:manipulation}
.rr-item:active{transform:scale(.99)}
.rr-item.is-pick{border-color:rgba(245,215,127,.55);box-shadow:inset 0 0 0 1px rgba(245,215,127,.14)}
.rr-block-haran .rr-item.is-pick{border-color:rgba(255,120,136,.55);box-shadow:inset 0 0 0 1px rgba(255,120,136,.14)}
.rr-no{display:flex;align-items:center;justify-content:center}
.rr-plain{display:inline-flex;align-items:center;justify-content:center;width:26px;height:26px;border-radius:50%;border:1px solid var(--line);font-family:var(--num);font-size:13px;font-weight:700;color:var(--ink-2)}
.rr-no .rk-medal{width:26px;height:26px;font-size:13px}
.rr-main{display:flex;flex-direction:column;gap:1px;min-width:0}
.rr-l1{display:flex;align-items:baseline;gap:4px;flex-wrap:wrap;min-width:0}
.rr-ven{font-family:var(--serif);font-size:15px;font-weight:700;letter-spacing:.02em;color:var(--ink);line-height:1.3}
.rr-r{font-family:var(--num);font-size:13px;font-weight:700;color:var(--gold-hi)}
.rr-t{font-family:var(--num);font-size:12.5px;color:var(--muted)}
.rr-why{font-size:12px;color:var(--muted);line-height:1.4;overflow-wrap:anywhere}
.rr-res{display:flex;align-items:center;gap:4px;flex-wrap:wrap;font-size:12.5px;line-height:1.4}
.rr-res:empty{display:none}
.rr-res .rr-hit{display:inline-flex;align-items:center;gap:2px;padding:0 7px;border-radius:999px;font-weight:800;color:#1b1404;background:linear-gradient(135deg,#FFF6D8,#F5D77F 45%,#D4AF37);border:1px solid #fff3c4;box-shadow:0 0 8px rgba(245,215,127,.5)}
.rr-res .rr-miss{display:inline-flex;align-items:center;padding:0 7px;border-radius:999px;font-weight:700;color:#C9CCD6;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.2)}
.rr-res .rr-cxl{display:inline-flex;align-items:center;padding:0 7px;border-radius:999px;font-weight:700;color:#FFC9CE;background:linear-gradient(135deg,#8A3B48,#5C2630);border:1px solid rgba(240,168,176,.42)}
.rr-res .rr-ord{font-family:var(--num);font-weight:700;color:var(--ink)}
.rr-res .rr-pay{font-family:var(--num);font-weight:700;color:#FFE08A}
.rr-res.is-manbari .rr-pay{color:#FFD24A;text-shadow:0 0 8px rgba(255,200,60,.65);font-size:14px}
.rr-res .rr-wait{color:var(--muted-2)}
.rr-side{display:flex;flex-direction:column;align-items:flex-end;gap:3px}
.rr-val{font-family:var(--num);font-size:19px;font-weight:700;color:var(--gold-pale);line-height:1.05;white-space:nowrap}
.rr-val small{font-family:var(--sans);font-size:12px;color:var(--gold-hi);margin-left:1px}
.rr-block-haran .rr-val{color:#FFB3BD}
.rr-vip{display:inline-flex;align-items:center;gap:2px;min-height:28px;padding:0 7px;border-radius:999px;border:1px solid #F5D77F;background:linear-gradient(180deg,rgba(70,56,22,.95),rgba(24,19,9,.98));color:#FFE9A8;font-size:12px;font-weight:800;white-space:nowrap;touch-action:manipulation}
.rr-vip:active{transform:scale(.96)}
.rr-empty{margin:6px 0 0;font-size:13px;color:var(--muted)}
.rr-note{margin:9px 0 0;font-size:12px;color:var(--muted-2);line-height:1.6}
.pk-vipgo{grid-column:2 / -1;grid-row:3;justify-self:end;align-self:center;display:inline-flex;align-items:center;gap:2px;min-height:28px;margin-top:2px;padding:0 11px;border-radius:999px;border:1px solid #D4AF37;background:linear-gradient(180deg,rgba(22,18,10,.98),rgba(7,7,6,.99));color:#F5D77F;font-size:11px;font-weight:800;white-space:nowrap;touch-action:manipulation}
.pk-item .pk-why{grid-column:2 / -1;grid-row:2}
.rc-vipgo{display:inline-flex;align-items:center;gap:3px;min-height:32px;padding:0 9px;border-radius:999px;border:1px solid #F5D77F;background:linear-gradient(180deg,rgba(70,56,22,.95),rgba(24,19,9,.98));color:#FFE9A8;font-size:12.5px;font-weight:800;white-space:nowrap;touch-action:manipulation}
.rc-vipgo .ic{width:1.05em;height:1.05em;color:#FFD766}
.rc-vipgo:active{transform:scale(.96)}
.vr-hit{flex-wrap:wrap}
.vr-hit .vr-hit-bonus{margin-left:0}
.vr-hit .vr-hit-bonus .ic{width:1.1em;height:1.1em}
.pk-item{cursor:pointer}
/* ---- VIPルーム: プラチナバッジ文字色・フォーメーションボタン未選択・締切ロック・的中ボーナス ---- */
.vr-badge.is-plat{color:#141820 !important;text-shadow:0 1px 0 rgba(255,255,255,.55);font-weight:800}
.vr-badge.is-plat .ic{color:#5a4712}
.vr-tb.b1,.vr-tb.b2,.vr-tb.b3,.vr-tb.b4,.vr-tb.b5,.vr-tb.b6{background:rgba(255,255,255,.04);border-color:rgba(255,255,255,.18);color:rgba(255,255,255,.72);box-shadow:none}
.vr-rulebar{display:flex;align-items:flex-start;gap:6px;margin:0 0 8px;padding:8px 10px;border-radius:12px;border:1px solid rgba(245,215,127,.45);background:linear-gradient(180deg,rgba(56,44,16,.9),rgba(16,14,10,.96));color:#FFE9A8;font-size:13px;font-weight:600;line-height:1.55}
.vr-rulebar b{color:#FFF3C8}
.vr-rulebar .ic{width:1.2em;height:1.2em;color:#FFD766;flex-shrink:0;margin-top:1px}
.vr-hit-bonus{display:inline-flex;align-items:center;gap:2px;padding:0 7px;border-radius:999px;background:rgba(27,20,4,.88);color:#FFE08A;font-size:12px;font-weight:800;white-space:nowrap}
.vr-post-go.is-locked,.vr-post-go.is-locked:disabled{background:linear-gradient(180deg,#3a3d47,#1a1c22);color:#C9CCD6;border:1px solid rgba(255,255,255,.22);box-shadow:none;opacity:.92}
.vr-bet.is-locked{opacity:.55;filter:grayscale(.5);pointer-events:none}
/* ---- VIPカード縮小時: ？遊び方 と 収支・順位 を上下2段に（左のタイトル・コイン数と被らない） ---- */
.vipcard.is-compact .vip-head{align-items:center}
.vipcard.is-compact .vip-head-r{display:grid;grid-template-columns:auto auto;grid-template-areas:"guide chip" "rank chip";gap:3px 4px;align-items:center;flex-shrink:0}
.vipcard.is-compact .vip-mini-guide{grid-area:guide;min-height:26px;padding:0 8px;font-size:12px}
.vipcard.is-compact .vip-mini-rank{grid-area:rank;min-height:26px;padding:0 8px;font-size:12px;justify-self:stretch;width:100%}
.vipcard.is-compact .vip-chip{grid-area:chip}
.vipcard.is-compact .vip-brand{flex:1 1 auto;min-width:0;overflow:hidden}
.vipcard.is-compact .vip-titles{min-width:0;overflow:hidden;flex:1 1 auto}
.vipcard.is-compact .vip-kicker{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:100%}

'''

anchor = '/* ---------- mobile readability boost (<=639px) ---------- */'
assert anchor in t
t = t.replace(anchor, hero_css + css + res_css + icon_css + vip_css + smart_css + nozoom_css + air_css + rank_css + nk_css + plat_css + free_css + vr_css + anchor)

mobile = '''
/* ---------- deadline countdown highlight: 2026-12-28 確定仕様 15〜10分前=赤枠(dl-warn)＋あと何分表記が緩やかに点滅 / 9〜0分前=赤枠がじわっと発光点滅(dl-urgent)＋表記も点滅 ---------- */
.vt-time .vt-dl{display:block;font-family:var(--sans);font-size:9px;font-weight:700;letter-spacing:.01em;line-height:1.3;margin-top:1px;color:var(--muted)}
.vt-time .vt-dl:empty{display:none}
@keyframes dlTextPulse{0%,100%{opacity:1}50%{opacity:.38}}
@keyframes dlRedPulse{0%,100%{border-color:#FF4D5E;box-shadow:inset 0 0 0 1.5px rgba(255,77,94,.82),0 0 4px 0 rgba(239,68,68,.28)}
  50%{border-color:#FF7A86;box-shadow:inset 0 0 0 1.5px rgba(255,122,134,.95),0 0 18px 4px rgba(239,68,68,.72),0 4px 20px rgba(255,77,94,.55)}}
@keyframes dlRedPulseSoft{0%,100%{border-color:#EF4444;box-shadow:inset 0 0 0 1.5px rgba(239,68,68,.7),0 0 2px 0 rgba(239,68,68,.2)}
  50%{border-color:#FF8A93;box-shadow:inset 0 0 0 1.5px rgba(255,118,128,.95),0 0 12px 2px rgba(239,68,68,.5)}}
/* 残り15〜10分（dl-warn）: くっきりした赤枠（静止）＋あと何分表記が緩やかに点滅 */
.vtile.dl-warn{border-color:#EF4444;box-shadow:inset 0 0 0 1.5px rgba(239,68,68,.78),0 4px 14px rgba(239,68,68,.28)}
.vtile.has-race.dl-warn{border-left-color:#EF4444}
.vtile.dl-warn .vt-time,.vtile.dl-warn .vt-time b,.vtile.dl-warn .vt-r{color:#FFB3B8}
.vtile.dl-warn .vt-time .vt-dl{color:#FF9AA4;animation:dlTextPulse 1.5s ease-in-out infinite}
/* 残り9〜0分（dl-urgent）: 赤い枠がじわっと光って点滅＋あと何分表記も緩やかに点滅 */
.vtile.dl-urgent{border-color:#FF4D5E;box-shadow:inset 0 0 0 1.5px rgba(255,77,94,.85),0 4px 18px rgba(255,77,94,.4);animation:dlRedPulse 1.15s ease-in-out infinite}
.vtile.has-race.dl-urgent{border-left-color:#FF4D5E}
.vtile.dl-urgent .vt-time,.vtile.dl-urgent .vt-time b,.vtile.dl-urgent .vt-r{color:#FF6B7A}
.vtile.dl-urgent .vt-time .vt-dl{color:#FFC2C8;animation:dlTextPulse 1.15s ease-in-out infinite}
.rc-close{border-radius:9px;border:1px solid transparent;padding:2px 5px;transition:border-color .2s,background .2s}
.rc-close .rc-dl{display:none;font-family:var(--sans);font-size:10px;font-weight:700;letter-spacing:.02em;line-height:1.3;margin-top:1px;white-space:nowrap}
.rc-close.dl-warn{border-color:#EF4444;background:rgba(239,68,68,.14);box-shadow:0 0 0 1px rgba(239,68,68,.5) inset}
.rc-close.dl-warn small{color:#FFB3B8}
.rc-close.dl-warn b,.rc-close.dl-warn .rc-dl{color:#FFB3B8}
.rc-close.dl-warn .rc-dl{animation:dlTextPulse 1.5s ease-in-out infinite}
.rc-close.dl-urgent{border-color:#FF4D5E;background:rgba(255,77,94,.16);box-shadow:0 0 0 1.5px rgba(255,77,94,.75) inset,0 0 14px rgba(255,77,94,.35);animation:dlRedPulseSoft 1.15s ease-in-out infinite}
.rc-close.dl-urgent small{color:#FF8A96}
.rc-close.dl-urgent b,.rc-close.dl-urgent .rc-dl{color:#FF6B7A}
.rc-close.dl-urgent .rc-dl{animation:dlTextPulse 1.15s ease-in-out infinite}
.rc-close.dl-warn .rc-dl,.rc-close.dl-urgent .rc-dl{display:block}
.rc-stickybar.dl-warn{border-color:#EF4444;box-shadow:0 4px 14px rgba(0,0,0,.5),inset 0 0 0 1px rgba(239,68,68,.55)}
.rc-stickybar.dl-urgent{border-color:#FF4D5E;animation:dlRedPulse 1.15s ease-in-out infinite}
.rc-stickybar.dl-warn .rcsb-dl{color:#FF9AA4;animation:dlTextPulse 1.5s ease-in-out infinite}
.rc-stickybar.dl-urgent .rcsb-dl{color:#FFB3B8;animation:dlTextPulse 1.15s ease-in-out infinite}
@media (max-width:639.98px){
  .vt-time .vt-dl{font-size:9.5px}
  .rc-close .rc-dl{font-size:11px}
}
/* 全R終了・中止・過去日アーカイブでは締切強調（発光・点滅）を止める */
.vtile.is-done.dl-warn,.vtile.is-done.dl-urgent,.vtile.is-canceled.dl-warn,.vtile.is-canceled.dl-urgent{animation:none}
.vtile.is-done .vt-time .vt-dl,.vtile.is-canceled .vt-time .vt-dl{animation:none}
html.is-archive .vtile.dl-warn,html.is-archive .vtile.dl-urgent{animation:none}
html.is-archive .vt-time .vt-dl{animation:none}
@media (prefers-reduced-motion:reduce){.vtile.dl-urgent,.rc-close.dl-urgent,.rc-stickybar.dl-urgent,.vt-time .vt-dl,.rc-close .rc-dl,.rcsb-dl{animation:none}}

/* ---------- 4-tab bar + all-race browser mobile boost (最大級の読みやすさ) ---------- */
@media (max-width:639.98px){
  .mtab{font-size:11px;height:38px;letter-spacing:-.02em}
  .mtab-ic{font-size:1em}
  .rnav-name{font-size:19px}
  .rnav-meet{font-size:11px}
  .r12-tag{font-size:9.5px}
  .r12b{min-height:54px}
  .r12-no{font-size:20px}
  .r12-t{font-size:12px}
  .r12-crown{font-size:11px;top:1px;right:3px}
  .sbtn{font-size:13px;height:44px}
  .goto-all{font-size:12.5px;min-height:42px}
  .stats-title{font-size:14px}
  .stats-tag{font-size:9.5px}
  .stat-k{font-size:10px}
  .stat-v{font-size:21px}
  .stat-s{font-size:9.5px}
  .stats-start{font-size:10.5px}
  .rc-ven b{font-size:22px}
  .rc-ven span{font-size:17px}
  .rc-meet{font-size:11px}
  .rc-close b{font-size:20px}
  .rc-meta2{font-size:11px}
  .rc-cat{font-size:11px}
  .rc-jcd{font-size:10.5px}
  .g6c{height:30px;font-size:20px}
  .g6-is{height:20px;font-size:12px}
  .g6-g{font-size:9.5px}
  .g6-name{height:96px}
  .g6-name span{font-size:14.5px}
  .g6-kv{padding:4px 1px 5px}
  .g6-kv b{font-size:14px}
  .spane-head h4{font-size:15.5px}
  .mx-tag{font-size:12px}
  .mx-note{font-size:12.5px;line-height:1.7}
  .pick{padding:9px 10px}
  .pick-label{font-size:11.5px;width:5.4em}
  .pick-name{font-size:15px}
  .pick-grade{font-size:10px}
  .pick-branch{font-size:10.5px}
  .pick-stats{font-size:12px;line-height:1.65}
  .boat{width:30px;height:30px;font-size:15px}
  .boat.sm{width:25px;height:25px;font-size:13px}
  .boat.xs{width:20px;height:20px;font-size:12px}
  .rc-comment{font-size:13px;line-height:1.85;padding:9px 11px}
  .rc-comment-label{font-size:11px}
  .ticket{padding:3px 5px}
  .tb{width:26px;height:26px;font-size:15px}
  .t-dash{font-size:13px}
  .tkt{padding:6px 9px 6px 8px;gap:8px}
  .tkt-no{width:25px;height:25px;font-size:14px}
  .tkt .tb{width:32px;height:32px;font-size:18px}
  .tkt .t-dash{font-size:15px}
  .route .tickets{gap:7px;margin-top:8px}
  .route{padding:10px 11px}
  .route-title{font-size:14.5px}
  .route-pts{font-size:12px}
  .route-desc{font-size:11.5px;line-height:1.65}
  .hm-row{padding:7px 8px}
  .hm-name{font-size:13.5px}
  .hm-meta{font-size:10.5px}
  .hm-k{font-size:9.5px}
  .hm-v{font-size:15px}
  .hm-sub{font-size:10.5px}
  .ss-chip{font-size:10.5px}
  .slit-row{grid-template-columns:28px 22px minmax(0,1fr) 60px;gap:4px}
  .slit-c{font-size:10px}
  .slit-badge,.slit-boat{width:22px;height:17px;font-size:11px}
  .slit-track{height:23px}
  .slit-info b{font-size:12px}
  .slit-info em{font-size:9px}
  .slit-foot{font-size:10.5px}
  .sg-card{padding:6px 7px}
  .sg-name{font-size:13px}
  .sg-grade{font-size:9px}
  .sg-chips{font-size:10px}
  .sg-series li{font-size:10px;grid-template-columns:26px 24px 32px 1fr}
  .sg-empty{font-size:10px}
  .rc-foot-note{font-size:10.5px}
  .rloading b,.rerror b{font-size:16px}
  .rloading span,.rerror p{font-size:12px}
  /* water rankings: compact bar + big text */
  .wg-rank-row{grid-template-columns:22px 76px 70px minmax(0,1fr) 68px;gap:6px;padding:6px 7px}
  .wg-rank-no{font-size:13.5px}
  .wg-rank-name{font-size:17px}
  .wg-rank-bar{width:70px;height:8px}
  .wg-rank-val{font-size:19px}
  .wg-rank-lv{font-size:11.5px;padding:2px 3px}
  .wg-attack-row{grid-template-columns:22px 76px 70px minmax(0,1fr);gap:6px;padding:6px 7px}
  .wg-attack-row .wg-attack-rank{font-size:13.5px;text-align:center}
  .wg-attack-row b{font-size:17px}
  .wg-attack-row .wg-prog{width:70px;height:8px}
  .wg-attack-row .wg-attack-val{font-size:19px}
  .wg-attack-title{font-size:13.5px}
  .wg-attack-note{font-size:11.5px}
  .wg-attack-rows{gap:3px}
  .wg-rank-list{gap:3px}
  /* water cards: tech bars = actual % (0-100%) on compact 88px track + bigger text */
  .wg-tech{gap:5px}
  .wg-tech-row{grid-template-columns:60px 88px 54px;gap:6px;font-size:12.5px}
  .wg-tech-row span{font-size:12.5px;font-weight:600}
  .wg-tech-row b{font-size:16px;font-weight:700}
  .wg-tech-row .wg-prog{height:9px}
  .wg-in-head span{font-size:11.5px}
  .wg-in-head strong{font-size:24px}
  .wg-in-head strong small{font-size:10px}
  .wg-in-foot{font-size:10px}
  .wg-courses-title{font-size:10.5px}
  .wg-advice{font-size:11px}
}
@media (max-width:389.98px){
  .mtab{font-size:10.2px;letter-spacing:-.03em;gap:1px}
  .mtab span{font-size:.8em}
  .mtab-ic{font-size:.96em}
  .pv-counter{padding:3px 7px 3px 6px;border-radius:10px}
  .pv-ic{margin-right:5px}
  .pv-ic svg{width:11px;height:11px}
  .pv-cell{min-width:30px}
  .pv-k{font-size:7px;letter-spacing:.1em}
  .pv-v{font-size:12.5px}
  .pv-bar{margin:2px 5px}
}
@media (max-width:339.98px){
  .hero h1{font-size:18px}
}
@media (max-width:374.98px){
  .sbtn{font-size:12.5px}
  .g6-is{font-size:11.5px}
  .g6-name span{font-size:14px}
  .wg-rank-row{grid-template-columns:20px 70px 64px minmax(0,1fr) 64px;gap:5px}
  .wg-attack-row{grid-template-columns:20px 70px 64px minmax(0,1fr);gap:5px}
  .wg-rank-bar,.wg-attack-row .wg-prog{width:64px}
  .wg-rank-name,.wg-attack-row b{font-size:16px}
  .wg-rank-val,.wg-attack-row .wg-attack-val{font-size:18px}
  .wg-tech-row{grid-template-columns:54px 78px 48px;gap:5px;font-size:11.5px}
  .wg-tech-row span{font-size:11.5px}
  .wg-tech-row b{font-size:14.5px}
  .stat-v{font-size:19px}
}

/* ---------- スマホ: 6列出走表の文字最大化＋号艇カラー右罫線（390px幅で読める最大サイズ） ---------- */
@media (max-width:639.98px){
  .wrap{width:min(100% - 8px,var(--wrap))}
  .rcard{padding:8px 5px 8px;border-radius:13px}
  .bg6{padding:3px 2px 4px;border-radius:10px}
  .g6-row{gap:2px}
  .g6-row + .g6-row{margin-top:2px}
  .g6-cols{inset:0;gap:2px}
  .g6-cols i{border-right-width:2px;margin-right:-1px;filter:drop-shadow(0 0 3px rgba(var(--gc),.75))}
  .g6c{height:32px;font-size:22px;border-radius:8px 8px 4px 4px}
  .g6-is{height:23px;font-size:13px;gap:3px}
  .g6-is .g6-g{font-size:10.5px;padding:0 3px;line-height:1.45}
  .g6-name{height:106px}
  .g6-name span{font-size:16.5px;font-weight:700;letter-spacing:.08em;color:#FFFFFF}
  .g6-kv{padding:3.5px 0 4px;border-radius:5px}
  .g6-kv small{font-size:10px;line-height:1.25;letter-spacing:-.045em;color:#BCC0CE}
  .g6-kv b{font-size:16px;font-weight:700;line-height:1.22;letter-spacing:-.01em;color:#FBFAF4}
  .g6-kv b.hi{color:#FFE08A}
  .g6-kv b.lo{color:var(--ink-2)}
}
@media (max-width:389.98px){
  .g6-kv small{font-size:9.3px;letter-spacing:-.04em}
  .g6-kv b{font-size:15px}
  .g6-is{font-size:12.5px}
  .g6-name span{font-size:16px}
}

/* ---------- スマホ: 今節成績・詳細スタッツ（1列カード・ST折り返し0・文字拡大） ---------- */
@media (max-width:639.98px){
  .sg6{grid-template-columns:minmax(0,1fr);gap:9px}
  .sg-card{padding:10px 10px 9px;border-radius:12px;background:linear-gradient(180deg,rgba(16,20,31,.9),rgba(9,11,16,.62))}
  .sg-head{gap:7px;padding-bottom:7px;border-bottom:1px solid var(--hair)}
  .sg-head .boat.sm{width:30px;height:30px;font-size:16px;border-radius:8px}
  .sg-name{font-size:17px;font-weight:700;letter-spacing:.02em}
  .sg-grade{font-size:11px;padding:0 6px;border-radius:4px;line-height:1.6}
  .sg-chips{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:5px;margin-top:8px;font-size:13px;line-height:1.25}
  .sg-chip{display:flex;flex-direction:column;align-items:flex-start;justify-content:center;gap:1px;padding:5px 8px 6px;border-radius:9px;border:1px solid rgba(255,255,255,.07);background:rgba(255,255,255,.03);min-width:0;white-space:nowrap}
  .sg-chip em{display:block;font-style:normal;font-size:11px;color:var(--muted);letter-spacing:.02em;line-height:1.3}
  .sg-chip b{display:block;font-family:var(--num);font-size:19px;font-weight:700;color:var(--ink);line-height:1.2;letter-spacing:.01em}
  .sg-chip.is-key{border-color:rgba(212,175,55,.34);background:linear-gradient(180deg,rgba(212,175,55,.14),rgba(212,175,55,.035))}
  .sg-chip.is-key b{color:var(--gold-hi)}
  .sg-chip.is-sub b{color:var(--ink-2)}
  .sg-series{margin-top:9px;padding-top:5px;gap:0}
  .sg-series li{grid-template-columns:44px 40px minmax(0,1fr) 58px;gap:4px;font-size:14px;line-height:1.9;padding:2px 4px;border-radius:6px}
  .sg-series li:nth-child(even){background:rgba(255,255,255,.03)}
  .sg-series li .sg-r{font-family:var(--num);font-weight:700;font-size:14.5px;color:var(--ink)}
  .sg-series li .sg-c{font-family:var(--num);font-weight:600;font-size:14.5px;color:var(--muted)}
  .sg-series li .sg-st{font-family:var(--num);font-size:12px;color:var(--muted);white-space:nowrap}
  .sg-series li .sg-st b{font-family:var(--num);font-size:15.5px;font-weight:700;color:var(--ink)}
  .sg-series li b.sg-f{justify-self:end;font-family:var(--num);font-size:14.5px;font-weight:700;line-height:1.75;white-space:nowrap;color:var(--muted)}
  .sg-series li b.f-top3{color:var(--ink)}
  .sg-series li b.f-win{color:#1a1405;background:linear-gradient(135deg,#F9E7AD,#D4AF37);border-radius:6px;padding:0 8px;line-height:1.55;box-shadow:0 2px 8px rgba(212,175,55,.32)}
  .sg-empty{font-size:13px;padding:8px 0;text-align:center}
}

/* ---------- スマホ: 勝率・ST / モーター比較の文字サイズ拡大 ---------- */
@media (max-width:639.98px){
  .hm-row{padding:8px 8px 9px;gap:6px}
  .hm-boat{gap:7px}
  .hm-boat .boat.sm{width:28px;height:28px;font-size:14px;border-radius:7px}
  .hm-name{font-size:16px;font-weight:700;letter-spacing:.02em}
  .hm-meta{font-size:11.5px}
  .hm-cells{gap:4px}
  .hm-cell{padding:4px 5px 5px;border-radius:8px}
  .hm-k{font-size:11px;letter-spacing:-.02em;color:#B3B7C6;line-height:1.3}
  .hm-v{font-size:17px;font-weight:700;line-height:1.2}
  .hm-bar{height:3px;margin-top:3px}
  .hm-sub{font-size:12px;gap:1px 8px;line-height:1.6;color:var(--muted)}
  .hm-sub b{color:var(--ink-2)}
}

/* ---------- 24場タイル: 何R・締切時刻を大きく見やすく＋デフォルト高を唐津サイズ(94px)に統一 ---------- */
.vtile{min-height:94px;padding-bottom:18px}
.vtile.has-race{padding-bottom:18px}
.vtile.is-off{padding-bottom:5px}
.vtile.is-done{padding-bottom:5px}
.vtile.is-done .vt-crown{display:none}
.vtile.is-canceled{padding-bottom:5px}
.vtile.is-canceled .vt-crown{display:none}
.vt-time{display:flex;align-items:center;gap:3px;width:100%;min-height:18px}
.vt-r{flex:0 0 auto;display:inline-flex;align-items:center;justify-content:center;padding:1px 3px;border-radius:5px;font-family:var(--num);font-weight:700;font-size:12.5px;line-height:1.3;letter-spacing:0;color:#1a1405;background:linear-gradient(135deg,#FFF6D8 0%,#F7E3A1 30%,#D4AF37 68%,#F1D27C 100%);box-shadow:0 1px 6px rgba(212,175,55,.35),inset 0 1px 0 rgba(255,255,255,.65);white-space:nowrap}
.vt-time b{flex:0 1 auto;min-width:0;font-family:var(--num);font-weight:700;font-size:14.5px;line-height:1.15;letter-spacing:-.01em;color:#FFF7E2;text-shadow:0 1px 6px rgba(0,0,0,.55);white-space:nowrap;font-variant-numeric:tabular-nums}
.vt-time .vt-dl{position:absolute;left:4px;bottom:4px;right:18px;margin-top:0;font-size:9.5px;font-weight:700;line-height:1.3;letter-spacing:-.04em;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;text-align:left}
.vt-crown{position:absolute;right:4px;bottom:4px;margin:0;font-size:10.5px;line-height:1;vertical-align:0}
.vtile.dl-warn .vt-time .vt-r{color:#fff;background:linear-gradient(135deg,#FF9AA5 0%,#FF5E6E 42%,#D92B3E 100%);box-shadow:0 1px 6px rgba(239,68,68,.45),inset 0 1px 0 rgba(255,255,255,.35)}
.vtile.dl-urgent .vt-time .vt-r{color:#fff;background:linear-gradient(135deg,#FF9AA5 0%,#FF5E6E 42%,#D92B3E 100%);box-shadow:0 1px 6px rgba(255,77,94,.45),inset 0 1px 0 rgba(255,255,255,.35)}
@media (max-width:389.98px){
  .vt-time b{font-size:14px}
  .vt-r{font-size:12px;padding:1px 2.5px}
  .vt-crown{font-size:10px;right:3px}
  .vt-time .vt-dl{right:17px;left:4px}
}
@media (min-width:640px){
  .vtile{min-height:96px;padding-bottom:19px}
  .vtile.has-race{padding-bottom:19px}
  .vtile.is-off,.vtile.is-done,.vtile.is-canceled{padding-bottom:6px}
  .vt-time{min-height:20px;gap:4px}
  .vt-r{font-size:13.5px;padding:1px 4px;border-radius:5px}
  .vt-time b{font-size:16px}
  .vt-time .vt-dl{left:6px;bottom:5px;right:20px;font-size:9px}
  .vt-crown{right:6px;bottom:5px;font-size:12px}
}
'''
mobile += rank_mobile_css
mobile += '''
/* ---------- VIPカード見出し: 文節単位の改行（「操る」途中改行の防止） ---------- */
.vip-title{word-break:keep-all;overflow-wrap:normal}
.vip-title .vt-seg{display:inline-block;white-space:nowrap}
@media (max-width:479.98px){.vip-title{font-size:14.5px}}
@media (max-width:359.98px){.hero .hero-title-row h1{font-size:18.5px}}
'''
anchor2 = '@media (prefers-reduced-motion:reduce)'
assert anchor2 in t
# 最後の reduced-motion ブロックの直前に挿入（hero_css 内の reduced-motion を誤ってアンカーにしない）
idx2 = t.rfind(anchor2)
t = t[:idx2] + mobile + t[idx2:]

# 7) script replacement（先頭にスコアJSON（ビルド時計算の全180R分）を差し込む）
m = re.search(r'<script>.*?</script>', t, re.S)
assert m
t = t[:m.start()] + '<script type="application/json" id="pg-score-json">{{SCORE_JSON}}</script>\n<script>\n' + js + '</script>' + t[m.end():]

# 7.5) 用語タップミニ辞典（ボトムシート／モーダル）
GLOSS_HTML = '''
<div class="gl-mask" id="gl-mask" hidden></div>
<div class="gl-pop" id="gl-pop" role="dialog" aria-modal="true" aria-labelledby="gl-term" hidden>
  <div class="gl-head">
    <span class="gl-badge" aria-hidden="true">@@GLHELP@@</span>
    <div>
      <span class="gl-kicker">競艇用語ミニ辞典</span>
      <h3 class="gl-term" id="gl-term"></h3>
    </div>
    <button type="button" class="gl-x" id="gl-close" aria-label="用語辞典を閉じる">@@GLCLOSE@@</button>
  </div>
  <p class="gl-def" id="gl-def"></p>
  <p class="gl-foot">※用語の横の ? や点線の下線をタップすると、ここで1行解説が出ます。</p>
</div>
'''
GLOSS_HTML = (GLOSS_HTML.replace('@@GLHELP@@', IC['help']).replace('@@GLCLOSE@@', _svg('<path d="M5.5 5.5l13 13M18.5 5.5l-13 13"/>')))
_gl_anchor = '<script type="application/json" id="pg-score-json">'
assert _gl_anchor in t, 'score-json script not found'
t = t.replace(_gl_anchor, '<script type="application/json" id="pg-day-json">{{DAY_JSON}}</script>\n' + _gl_anchor, 1)
t = t.replace(_gl_anchor, GLOSS_HTML + '\n' + _gl_anchor, 1)

# 7.6) バーチャルベット時のニックネーム登録ゲート（黒×ゴールドモーダル）
NICKGATE_HTML = '''
<div class="nk-mask" id="nick-gate-mask" hidden></div>
<div class="nk-pop" id="nick-gate" role="dialog" aria-modal="true" aria-labelledby="nick-gate-title" hidden>
  <div class="nk-head">
    <span class="nk-badge" aria-hidden="true">@@CROWN@@</span>
    <div class="nk-head-t">
      <span class="nk-kicker">VIP PEGASUS CARD</span>
      <h3 class="nk-title" id="nick-gate-title">カード名義を登録して発券</h3>
    </div>
    <button type="button" class="nk-x" id="nick-gate-close" aria-label="ニックネーム登録を閉じる">@@CLOSE@@</button>
  </div>
  <p class="nk-lead" id="nick-gate-lead">バーチャルベットの発券には<b>カード名義（ニックネーム）</b>の登録が必要です。登録すると、そのまま発券が完了します。</p>
  <p class="nk-safe" role="note">※ 無料の仮想コイン（PGcoin）専用です。課金・個人情報の入力は一切ありませんので安心してお楽しみください。</p>
  <p class="nk-pend" id="nick-gate-pend" hidden></p>
  <form class="nk-form" id="nick-gate-form" autocomplete="off" novalidate>
    <label class="nk-lbl" for="nick-gate-input">ニックネーム（1〜10文字・同じ名前は使えません）</label>
    <input type="text" class="nk-in" id="nick-gate-input" name="nickname" maxlength="10" inputmode="text" placeholder="例：ペガサス太郎" aria-describedby="nick-gate-msg">
    <p class="nk-msg" id="nick-gate-msg" role="status" aria-live="polite"></p>
    <button type="submit" class="nk-go" id="nick-gate-submit"><span class="nk-go-tx">登録してバーチャルベットする</span><span class="nk-go-arrow" aria-hidden="true">→</span></button>
    <button type="button" class="nk-cancel" id="nick-gate-cancel">キャンセル（ベットしない）</button>
  </form>
  <p class="nk-note">※登録したカード名義はVIPカードと週間ランキングに表示されます。あとからVIPカードの「名前を変更」で変更できます。</p>
</div>
'''
NICKGATE_HTML = (NICKGATE_HTML.replace('@@CROWN@@', IC['crown'])
                            .replace('@@CLOSE@@', _svg('<path d="M5.5 5.5l13 13M18.5 5.5l-13 13"/>')))
assert _gl_anchor in t
t = t.replace(_gl_anchor, NICKGATE_HTML + '\n' + _gl_anchor, 1)

# 7.7) VIPルーム 予想投稿モーダル（自由文なし・3連単フォーメーション12点以内＋定型タグ最大3個）
VR_TAGS = ['イン逃げ鉄板', '差し・まくり', '穴狙い', '展示◎', 'モーター注目', '自信あり', '波乱警戒']
VR_TAGS_HTML = '\n      '.join(
    '<button type="button" class="vr-tagbtn" data-vr-tag="%s" aria-pressed="false">%s</button>' % (t_, t_) for t_ in VR_TAGS)
VR_POP_HTML = '''
<div class="vr-mask" id="vr-mask" hidden></div>
<div class="vr-pop" id="vr-pop" role="dialog" aria-modal="true" aria-labelledby="vr-pop-title" hidden>
  <div class="vr-pop-head">
    <div class="vr-pop-head-t">
      <span class="vr-kicker">VIP ROOM PREDICTION</span>
      <h3 class="vr-pop-title" id="vr-pop-title">予想を投稿する</h3>
    </div>
    <button type="button" class="vr-x" id="vr-pop-close" aria-label="投稿画面を閉じる">@@CLOSE@@</button>
  </div>
  <p class="vr-pop-race" id="vr-pop-race"></p>
  <div class="vr-pop-body">
    <div class="rt-p10-slot" id="vr-pop-p10" data-rt-p10="vr" data-p10-key="" aria-live="polite" hidden></div>
    <div class="vr-mode" role="group" aria-label="買い方の切替（フォーメーション｜ボックス｜シングル）">
      <button type="button" class="vr-mode-b is-active" data-vr-mode="form" aria-pressed="true">フォーメーション</button>
      <button type="button" class="vr-mode-b" data-vr-mode="box" aria-pressed="false">ボックス</button>
      <button type="button" class="vr-mode-b" data-vr-mode="single" aria-pressed="false">シングル</button>
    </div>
    <div class="vr-sec-h"><span id="vr-form-title">3連単フォーメーション</span><small id="vr-form-sub">1着・2着・3着の艇番をタップ（12点まで）</small></div>
    <div class="vr-tbl" id="vr-pop-tbl" role="group" aria-label="3連単フォーメーション 艇番選択">
      <div class="vr-tr vr-tr-h" id="vr-pop-thead" aria-hidden="true"><span>艇</span><span>選手</span><span>1着</span><span>2着</span><span>3着</span></div>
      <div id="vr-pop-rows"></div>
    </div>
    <div class="vr-allrow" id="vr-allrow"><button type="button" class="vr-allbtn" id="vr-select-all">全選択（全・全・全）</button><span class="vr-all-hint">12点を超える場合は投稿不可</span></div>
    <div class="vr-single" id="vr-single" hidden>
      <button type="button" class="vr-single-add" id="vr-single-add" disabled>＋ 買い目に追加</button>
      <p class="vr-single-limit" id="vr-single-limit" hidden>追加できる買い目は12点までです</p>
      <div class="vr-cart" id="vr-cart"></div>
    </div>
    <p class="vr-count" id="vr-count" role="status" aria-live="polite">有効 <b>0</b> 点 ／ 12点まで</p>
    <p class="vr-warn" id="vr-count-warn" hidden>@@WARN@@ 12点を超えています。12点までにしてください</p>
    <div class="vr-sec-h">定型タグ<small>最大3個・自由入力なし</small></div>
    <div class="vr-tags" id="vr-pop-tags" role="group" aria-label="定型タグを選択（最大3個）">
      @@TAGS@@
    </div>
    <div class="rt-odds" id="vr-pop-odds" data-rt-odds="vr" aria-label="リアルタイム公式オッズ" hidden></div>
    <p class="vr-pop-msg" id="vr-pop-msg" role="status" aria-live="polite"></p>
  </div>
  <div class="vr-pop-foot">
    <p class="vr-pop-note">自由文なし・1レースにつき1人1投稿まで（投稿後の変更・削除はできません）・投稿時の週間ランキング順位が肩書きバッジになります。</p>
    <button type="button" class="vr-submit" id="vr-submit" disabled>この予想を投稿する</button>
  </div>
</div>
'''
VR_POP_HTML = (VR_POP_HTML.replace('@@CLOSE@@', _svg('<path d="M5.5 5.5l13 13M18.5 5.5l-13 13"/>'))
                          .replace('@@WARN@@', IC['warn']).replace('@@TAGS@@', VR_TAGS_HTML))
assert _gl_anchor in t
t = t.replace(_gl_anchor, VR_POP_HTML + '\n' + _gl_anchor, 1)

# 7.75) バーチャルベット＆VIPルーム投稿の確認モーダル（黒×ゴールド）＋連打防止ロック
CONFIRM_HTML = '''
<div class="cf-mask" id="cf-mask" hidden></div>
<div class="cf-pop" id="confirm-modal" role="dialog" aria-modal="true" aria-labelledby="cf-title" hidden>
  <div class="cf-head">
    <span class="cf-badge" aria-hidden="true">@@CROWN@@</span>
    <div class="cf-head-t">
      <span class="cf-kicker" id="cf-kicker">BET FINAL CONFIRM</span>
      <h3 class="cf-title" id="cf-title">この内容でバーチャルベットしますか？</h3>
    </div>
    <button type="button" class="cf-x" id="cf-close" aria-label="確認を閉じる">@@CLOSE@@</button>
  </div>
  <div class="cf-body" id="cf-body"></div>
  <div class="cf-actions">
    <button type="button" class="cf-cancel" id="cf-cancel">キャンセル</button>
    <button type="button" class="cf-ok" id="cf-ok" aria-busy="false">確定してベット</button>
  </div>
  <p class="cf-note">※無料シミュレーション（PGcoin）です。実際のお金・公営投票とは無関係です。PGcoinは現金・景品・他のポイント等への交換・換金は一切できません。</p>
</div>
'''
CONFIRM_HTML = (CONFIRM_HTML.replace('@@CROWN@@', IC['crown'])
                            .replace('@@CLOSE@@', _svg('<path d="M5.5 5.5l13 13M18.5 5.5l-13 13"/>')))
assert _gl_anchor in t
t = t.replace(_gl_anchor, CONFIRM_HTML + '\n' + _gl_anchor, 1)

# 7.8) 戻るピル（おすすめ／無料予想／VIPルームからレースへジャンプした時だけ表示。別タブへ手動切替で自動的に消える）
BACKNAV_HTML = '''
<button type="button" class="back-pill" id="back-pill" hidden aria-label="元のタブに戻る">@@ARROW@@<span class="bp-tx">戻る</span></button>
'''
BACKNAV_HTML = BACKNAV_HTML.replace('@@ARROW@@', _svg('<path d="M19 12H5"/><path d="M11.5 5.5 5 12l6.5 6.5"/>'))
assert _gl_anchor in t
t = t.replace(_gl_anchor, BACKNAV_HTML + '\n' + _gl_anchor, 1)

# 8) VIP PEGASUS CARD widget（ページ上部・メインタブバーの直前）＋キャッチコピー
VIP_HTML = '''
<div class="wrap viptop" id="viptop">
<section class="vipcard vipfx-a" id="vip-card" aria-label="VIP PEGASUS CARD 利用可能額・今週収支・累計資産（無料シミュレーション）">
  <div class="vip-banner" id="pg-banner" role="status" hidden>
    <span class="vip-banner-ic" aria-hidden="true">@@STAR@@</span>
    <span class="vip-banner-tx"><b>万舟祝儀 +100,000 PGcoin</b><small id="pg-banner-sub"></small></span>
    <button type="button" class="vip-banner-x" id="pg-banner-x" aria-label="お祝いバナーを閉じる">×</button>
  </div>
  <div class="vc-card">
    <span class="vc-guil" aria-hidden="true"></span>
    <span class="vc-wm" aria-hidden="true"></span>
    <span class="vc-gem" aria-hidden="true"></span>
    <span class="vc-shine" aria-hidden="true"></span>
    <span class="vc-frame" aria-hidden="true"></span>
    <span class="vc-prism" aria-hidden="true"></span>
    <i class="vc-cnr vc-cnr-tl" aria-hidden="true"></i><i class="vc-cnr vc-cnr-tr" aria-hidden="true"></i><i class="vc-cnr vc-cnr-bl" aria-hidden="true"></i><i class="vc-cnr vc-cnr-br" aria-hidden="true"></i>
    @@VCJWL@@
    <div class="vc-head">
<span class="vc-gemstar vc-gemstar-vip" aria-hidden="true"><svg viewBox="0 0 48 48" fill="none" focusable="false"><defs><radialGradient id="gvipSheen" cx="0.30" cy="0.22" r="0.95"><stop offset="0" stop-color="#FFFFFF" stop-opacity=".55"/><stop offset=".22" stop-color="#FFFFFF" stop-opacity=".14"/><stop offset=".46" stop-color="#FFFFFF" stop-opacity="0"/><stop offset="1" stop-color="#000018" stop-opacity=".42"/></radialGradient><linearGradient id="gvipEdge" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFFFFF" stop-opacity=".95"/><stop offset=".5" stop-color="#FFFFFF" stop-opacity=".25"/><stop offset="1" stop-color="#000014" stop-opacity=".55"/></linearGradient><linearGradient id="gvipTable" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFFFFF"/><stop offset=".45" stop-color="#E9EEF5"/><stop offset="1" stop-color="#9AA6B8"/></linearGradient><radialGradient id="gvipBase" cx="0.38" cy="0.3" r="0.85"><stop offset="0" stop-color="#A8B2C2"/><stop offset="1" stop-color="#2C3442"/></radialGradient><linearGradient id="gvipPrism" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFFFFF"/><stop offset=".25" stop-color="#FFFFFF"/><stop offset=".5" stop-color="#D8E4FF"/><stop offset=".75" stop-color="#FFF1C4"/><stop offset="1" stop-color="#FFFFFF"/></linearGradient></defs><polygon points="24.00,2.70 32.15,4.32 39.06,8.94 43.68,15.85 45.30,24.00 43.68,32.15 39.06,39.06 32.15,43.68 24.00,45.30 15.85,43.68 8.94,39.06 4.32,32.15 2.70,24.00 4.32,15.85 8.94,8.94 15.85,4.32" fill="url(#gvipBase)"/><path d="M29.63,10.42L24.00,2.70L32.15,4.32Z" fill="#FFFFFF"/><path d="M29.63,10.42L32.15,4.32L39.06,8.94Z" fill="#CED5E0"/><path d="M37.58,18.37L39.06,8.94L43.68,15.85Z" fill="#A8B2C2"/><path d="M37.58,18.37L43.68,15.85L45.30,24.00Z" fill="#5A6577"/><path d="M37.58,29.63L45.30,24.00L43.68,32.15Z" fill="#5A6577"/><path d="M37.58,29.63L43.68,32.15L39.06,39.06Z" fill="#242C39"/><path d="M29.63,37.58L39.06,39.06L32.15,43.68Z" fill="#5A6577"/><path d="M29.63,37.58L32.15,43.68L24.00,45.30Z" fill="#3D4757"/><path d="M18.37,37.58L24.00,45.30L15.85,43.68Z" fill="#7E8A9C"/><path d="M18.37,37.58L15.85,43.68L8.94,39.06Z" fill="#7E8A9C"/><path d="M10.42,29.63L8.94,39.06L4.32,32.15Z" fill="#EEF1F6"/><path d="M10.42,29.63L4.32,32.15L2.70,24.00Z" fill="#CED5E0"/><path d="M10.42,18.37L2.70,24.00L4.32,15.85Z" fill="#FFFFFF"/><path d="M10.42,18.37L4.32,15.85L8.94,8.94Z" fill="#EEF1F6"/><path d="M18.37,10.42L8.94,8.94L15.85,4.32Z" fill="#FFFFFF"/><path d="M18.37,10.42L15.85,4.32L24.00,2.70Z" fill="#EEF1F6"/><path d="M24.00,13.60L18.37,10.42L24.00,2.70L29.63,10.42Z" fill="#FFFFFF"/><path d="M31.35,16.65L29.63,10.42L39.06,8.94L37.58,18.37Z" fill="#CED5E0"/><path d="M34.40,24.00L37.58,18.37L45.30,24.00L37.58,29.63Z" fill="#5A6577"/><path d="M31.35,31.35L37.58,29.63L39.06,39.06L29.63,37.58Z" fill="#242C39"/><path d="M24.00,34.40L29.63,37.58L24.00,45.30L18.37,37.58Z" fill="#5A6577"/><path d="M16.65,31.35L18.37,37.58L8.94,39.06L10.42,29.63Z" fill="#CED5E0"/><path d="M13.60,24.00L10.42,29.63L2.70,24.00L10.42,18.37Z" fill="#FFFFFF"/><path d="M16.65,16.65L10.42,18.37L8.94,8.94L18.37,10.42Z" fill="#FFFFFF"/><path d="M24.00,13.60L31.35,16.65L29.63,10.42Z" fill="#EEF1F6"/><path d="M31.35,16.65L34.40,24.00L37.58,18.37Z" fill="#A8B2C2"/><path d="M34.40,24.00L31.35,31.35L37.58,29.63Z" fill="#5A6577"/><path d="M31.35,31.35L24.00,34.40L29.63,37.58Z" fill="#5A6577"/><path d="M24.00,34.40L16.65,31.35L18.37,37.58Z" fill="#A8B2C2"/><path d="M16.65,31.35L13.60,24.00L10.42,29.63Z" fill="#EEF1F6"/><path d="M13.60,24.00L16.65,16.65L10.42,18.37Z" fill="#FFFFFF"/><path d="M16.65,16.65L24.00,13.60L18.37,10.42Z" fill="#FFFFFF"/><polygon points="24.00,13.60 31.35,16.65 34.40,24.00 31.35,31.35 24.00,34.40 16.65,31.35 13.60,24.00 16.65,16.65" fill="url(#gvipTable)"/><polygon points="16.65,31.35 13.60,24.00 16.65,16.65 24.00,13.60" fill="#FFFFFF" fill-opacity=".34"/><polygon points="34.40,24.00 31.35,31.35 24.00,34.40" fill="#000018" fill-opacity=".10"/><path d="M24.00,13.60L29.63,10.42M24.00,13.60L18.37,10.42M29.63,10.42L24.00,2.70M29.63,10.42L32.15,4.32M29.63,10.42L39.06,8.94M31.35,16.65L37.58,18.37M31.35,16.65L29.63,10.42M37.58,18.37L39.06,8.94M37.58,18.37L43.68,15.85M37.58,18.37L45.30,24.00M34.40,24.00L37.58,29.63M34.40,24.00L37.58,18.37M37.58,29.63L45.30,24.00M37.58,29.63L43.68,32.15M37.58,29.63L39.06,39.06M31.35,31.35L29.63,37.58M31.35,31.35L37.58,29.63M29.63,37.58L39.06,39.06M29.63,37.58L32.15,43.68M29.63,37.58L24.00,45.30M24.00,34.40L18.37,37.58M24.00,34.40L29.63,37.58M18.37,37.58L24.00,45.30M18.37,37.58L15.85,43.68M18.37,37.58L8.94,39.06M16.65,31.35L10.42,29.63M16.65,31.35L18.37,37.58M10.42,29.63L8.94,39.06M10.42,29.63L4.32,32.15M10.42,29.63L2.70,24.00M13.60,24.00L10.42,18.37M13.60,24.00L10.42,29.63M10.42,18.37L2.70,24.00M10.42,18.37L4.32,15.85M10.42,18.37L8.94,8.94M16.65,16.65L18.37,10.42M16.65,16.65L10.42,18.37M18.37,10.42L8.94,8.94M18.37,10.42L15.85,4.32M18.37,10.42L24.00,2.70" stroke="#FFFFFF" stroke-opacity=".38" stroke-width=".45" stroke-linejoin="round"/><polygon points="24.00,2.70 32.15,4.32 39.06,8.94 43.68,15.85 45.30,24.00 43.68,32.15 39.06,39.06 32.15,43.68 24.00,45.30 15.85,43.68 8.94,39.06 4.32,32.15 2.70,24.00 4.32,15.85 8.94,8.94 15.85,4.32" fill="none" stroke="#F4F7FC" stroke-width=".95" stroke-opacity=".95" stroke-linejoin="round"/><polygon points="24.00,2.70 32.15,4.32 39.06,8.94 43.68,15.85 45.30,24.00 43.68,32.15 39.06,39.06 32.15,43.68 24.00,45.30 15.85,43.68 8.94,39.06 4.32,32.15 2.70,24.00 4.32,15.85 8.94,8.94 15.85,4.32" fill="none" stroke="#000018" stroke-opacity=".35" stroke-width="1.5" stroke-linejoin="round" transform="translate(.25 .35)"/><polygon points="24.00,2.70 32.15,4.32 39.06,8.94 43.68,15.85 45.30,24.00 43.68,32.15 39.06,39.06 32.15,43.68 24.00,45.30 15.85,43.68 8.94,39.06 4.32,32.15 2.70,24.00 4.32,15.85 8.94,8.94 15.85,4.32" fill="url(#gvipSheen)"/><path d="M40.91,25.78L42.74,29.37L37.78,27.44Z" fill="url(#gvipPrism)" fill-opacity=".74"/><path d="M14.47,39.86L10.22,38.77L14.97,35.98Z" fill="#D8E4FF" fill-opacity=".45"/><path d="M11.50,24.00L8.65,26.16L7.81,23.43Z" fill="#FFFFFF" fill-opacity=".9"/><path d="M24.43,32.19L22.93,32.73L23.82,34.60Z" fill="#FFFFFF" fill-opacity=".88"/><path d="M45.00,8.60L40.03,9.23L39.40,14.20L38.77,9.23L33.80,8.60L38.77,7.97L39.40,3.00L40.03,7.97Z" fill="#FFFFFF"/><path d="M12.10,12.40L9.17,12.77L8.80,15.70L8.43,12.77L5.50,12.40L8.43,12.03L8.80,9.10L9.17,12.03Z" fill="#FFFFFF" fill-opacity=".95"/><path d="M43.80,34.60L41.49,34.89L41.20,37.20L40.91,34.89L38.60,34.60L40.91,34.31L41.20,32.00L41.49,34.31Z" fill="#FFFFFF" fill-opacity=".9"/><path d="M41.60,8.60L39.74,8.94L39.40,10.80L39.06,8.94L37.20,8.60L39.06,8.26L39.40,6.40L39.74,8.26Z" fill="#DCE6FF" fill-opacity=".9"/></svg></span>
      <span class="vc-gemstar vc-gemstar-gold" aria-hidden="true"><svg viewBox="0 0 48 48" fill="none" focusable="false"><defs><radialGradient id="ggoldSheen" cx="0.30" cy="0.22" r="0.95"><stop offset="0" stop-color="#FFFFFF" stop-opacity=".55"/><stop offset=".22" stop-color="#FFFFFF" stop-opacity=".14"/><stop offset=".46" stop-color="#FFFFFF" stop-opacity="0"/><stop offset="1" stop-color="#000018" stop-opacity=".42"/></radialGradient><linearGradient id="ggoldEdge" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFFFFF" stop-opacity=".95"/><stop offset=".5" stop-color="#FFFFFF" stop-opacity=".25"/><stop offset="1" stop-color="#000014" stop-opacity=".55"/></linearGradient><linearGradient id="ggoldTable" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFFDF2"/><stop offset=".45" stop-color="#FFE98E"/><stop offset="1" stop-color="#F2B93A"/></linearGradient><radialGradient id="ggoldBase" cx="0.38" cy="0.3" r="0.85"><stop offset="0" stop-color="#FFE784"/><stop offset="1" stop-color="#B26A0A"/></radialGradient><linearGradient id="ggoldPrism" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFFFFF"/><stop offset=".25" stop-color="#FFF6C2"/><stop offset=".5" stop-color="#FF9E3D"/><stop offset=".75" stop-color="#FFE680"/><stop offset="1" stop-color="#FFFFFF"/></linearGradient></defs><polygon points="24.00,2.70 32.15,4.32 39.06,8.94 43.68,15.85 45.30,24.00 43.68,32.15 39.06,39.06 32.15,43.68 24.00,45.30 15.85,43.68 8.94,39.06 4.32,32.15 2.70,24.00 4.32,15.85 8.94,8.94 15.85,4.32" fill="url(#ggoldBase)"/><path d="M29.63,10.42L24.00,2.70L32.15,4.32Z" fill="#FFFDF2"/><path d="M29.63,10.42L32.15,4.32L39.06,8.94Z" fill="#FFE784"/><path d="M37.58,18.37L39.06,8.94L43.68,15.85Z" fill="#FFD24A"/><path d="M37.58,18.37L43.68,15.85L45.30,24.00Z" fill="#D58412"/><path d="M37.58,29.63L45.30,24.00L43.68,32.15Z" fill="#D58412"/><path d="M37.58,29.63L43.68,32.15L39.06,39.06Z" fill="#6B3D04"/><path d="M29.63,37.58L39.06,39.06L32.15,43.68Z" fill="#D58412"/><path d="M29.63,37.58L32.15,43.68L24.00,45.30Z" fill="#9E5E08"/><path d="M18.37,37.58L24.00,45.30L15.85,43.68Z" fill="#F2A924"/><path d="M18.37,37.58L15.85,43.68L8.94,39.06Z" fill="#F2A924"/><path d="M10.42,29.63L8.94,39.06L4.32,32.15Z" fill="#FFF6C2"/><path d="M10.42,29.63L4.32,32.15L2.70,24.00Z" fill="#FFE784"/><path d="M10.42,18.37L2.70,24.00L4.32,15.85Z" fill="#FFFDF2"/><path d="M10.42,18.37L4.32,15.85L8.94,8.94Z" fill="#FFF6C2"/><path d="M18.37,10.42L8.94,8.94L15.85,4.32Z" fill="#FFFDF2"/><path d="M18.37,10.42L15.85,4.32L24.00,2.70Z" fill="#FFF6C2"/><path d="M24.00,13.60L18.37,10.42L24.00,2.70L29.63,10.42Z" fill="#FFFDF2"/><path d="M31.35,16.65L29.63,10.42L39.06,8.94L37.58,18.37Z" fill="#FFE784"/><path d="M34.40,24.00L37.58,18.37L45.30,24.00L37.58,29.63Z" fill="#D58412"/><path d="M31.35,31.35L37.58,29.63L39.06,39.06L29.63,37.58Z" fill="#6B3D04"/><path d="M24.00,34.40L29.63,37.58L24.00,45.30L18.37,37.58Z" fill="#D58412"/><path d="M16.65,31.35L18.37,37.58L8.94,39.06L10.42,29.63Z" fill="#FFE784"/><path d="M13.60,24.00L10.42,29.63L2.70,24.00L10.42,18.37Z" fill="#FFFDF2"/><path d="M16.65,16.65L10.42,18.37L8.94,8.94L18.37,10.42Z" fill="#FFFDF2"/><path d="M24.00,13.60L31.35,16.65L29.63,10.42Z" fill="#FFF6C2"/><path d="M31.35,16.65L34.40,24.00L37.58,18.37Z" fill="#FFD24A"/><path d="M34.40,24.00L31.35,31.35L37.58,29.63Z" fill="#D58412"/><path d="M31.35,31.35L24.00,34.40L29.63,37.58Z" fill="#D58412"/><path d="M24.00,34.40L16.65,31.35L18.37,37.58Z" fill="#FFD24A"/><path d="M16.65,31.35L13.60,24.00L10.42,29.63Z" fill="#FFF6C2"/><path d="M13.60,24.00L16.65,16.65L10.42,18.37Z" fill="#FFFDF2"/><path d="M16.65,16.65L24.00,13.60L18.37,10.42Z" fill="#FFFDF2"/><polygon points="24.00,13.60 31.35,16.65 34.40,24.00 31.35,31.35 24.00,34.40 16.65,31.35 13.60,24.00 16.65,16.65" fill="url(#ggoldTable)"/><polygon points="16.65,31.35 13.60,24.00 16.65,16.65 24.00,13.60" fill="#FFFFFF" fill-opacity=".34"/><polygon points="34.40,24.00 31.35,31.35 24.00,34.40" fill="#000018" fill-opacity=".10"/><path d="M24.00,13.60L29.63,10.42M24.00,13.60L18.37,10.42M29.63,10.42L24.00,2.70M29.63,10.42L32.15,4.32M29.63,10.42L39.06,8.94M31.35,16.65L37.58,18.37M31.35,16.65L29.63,10.42M37.58,18.37L39.06,8.94M37.58,18.37L43.68,15.85M37.58,18.37L45.30,24.00M34.40,24.00L37.58,29.63M34.40,24.00L37.58,18.37M37.58,29.63L45.30,24.00M37.58,29.63L43.68,32.15M37.58,29.63L39.06,39.06M31.35,31.35L29.63,37.58M31.35,31.35L37.58,29.63M29.63,37.58L39.06,39.06M29.63,37.58L32.15,43.68M29.63,37.58L24.00,45.30M24.00,34.40L18.37,37.58M24.00,34.40L29.63,37.58M18.37,37.58L24.00,45.30M18.37,37.58L15.85,43.68M18.37,37.58L8.94,39.06M16.65,31.35L10.42,29.63M16.65,31.35L18.37,37.58M10.42,29.63L8.94,39.06M10.42,29.63L4.32,32.15M10.42,29.63L2.70,24.00M13.60,24.00L10.42,18.37M13.60,24.00L10.42,29.63M10.42,18.37L2.70,24.00M10.42,18.37L4.32,15.85M10.42,18.37L8.94,8.94M16.65,16.65L18.37,10.42M16.65,16.65L10.42,18.37M18.37,10.42L8.94,8.94M18.37,10.42L15.85,4.32M18.37,10.42L24.00,2.70" stroke="#FFFFFF" stroke-opacity=".38" stroke-width=".45" stroke-linejoin="round"/><polygon points="24.00,2.70 32.15,4.32 39.06,8.94 43.68,15.85 45.30,24.00 43.68,32.15 39.06,39.06 32.15,43.68 24.00,45.30 15.85,43.68 8.94,39.06 4.32,32.15 2.70,24.00 4.32,15.85 8.94,8.94 15.85,4.32" fill="none" stroke="#FFF6C8" stroke-width=".95" stroke-opacity=".95" stroke-linejoin="round"/><polygon points="24.00,2.70 32.15,4.32 39.06,8.94 43.68,15.85 45.30,24.00 43.68,32.15 39.06,39.06 32.15,43.68 24.00,45.30 15.85,43.68 8.94,39.06 4.32,32.15 2.70,24.00 4.32,15.85 8.94,8.94 15.85,4.32" fill="none" stroke="#000018" stroke-opacity=".35" stroke-width="1.5" stroke-linejoin="round" transform="translate(.25 .35)"/><polygon points="24.00,2.70 32.15,4.32 39.06,8.94 43.68,15.85 45.30,24.00 43.68,32.15 39.06,39.06 32.15,43.68 24.00,45.30 15.85,43.68 8.94,39.06 4.32,32.15 2.70,24.00 4.32,15.85 8.94,8.94 15.85,4.32" fill="url(#ggoldSheen)"/><path d="M40.91,25.78L42.74,29.37L37.78,27.44Z" fill="url(#ggoldPrism)" fill-opacity=".74"/><path d="M14.47,39.86L10.22,38.77L14.97,35.98Z" fill="#FF9E3D" fill-opacity=".45"/><path d="M11.50,24.00L8.65,26.16L7.81,23.43Z" fill="#FFFFFF" fill-opacity=".9"/><path d="M24.43,32.19L22.93,32.73L23.82,34.60Z" fill="#FFFFFF" fill-opacity=".88"/><path d="M45.00,8.60L40.03,9.23L39.40,14.20L38.77,9.23L33.80,8.60L38.77,7.97L39.40,3.00L40.03,7.97Z" fill="#FFFBE6"/><path d="M12.10,12.40L9.17,12.77L8.80,15.70L8.43,12.77L5.50,12.40L8.43,12.03L8.80,9.10L9.17,12.03Z" fill="#FFFBE6" fill-opacity=".95"/><path d="M43.80,34.60L41.49,34.89L41.20,37.20L40.91,34.89L38.60,34.60L40.91,34.31L41.20,32.00L41.49,34.31Z" fill="#FFFBE6" fill-opacity=".9"/><path d="M41.60,8.60L39.74,8.94L39.40,10.80L39.06,8.94L37.20,8.60L39.06,8.26L39.40,6.40L39.74,8.26Z" fill="#FFD95E" fill-opacity=".9"/></svg></span>
      <span class="vc-gemstar vc-gemstar-platinum" aria-hidden="true"><svg viewBox="0 0 48 48" fill="none" focusable="false"><defs><radialGradient id="gplatSheen" cx="0.30" cy="0.22" r="0.95"><stop offset="0" stop-color="#FFFFFF" stop-opacity=".55"/><stop offset=".22" stop-color="#FFFFFF" stop-opacity=".14"/><stop offset=".46" stop-color="#FFFFFF" stop-opacity="0"/><stop offset="1" stop-color="#000018" stop-opacity=".42"/></radialGradient><linearGradient id="gplatEdge" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFFFFF" stop-opacity=".95"/><stop offset=".5" stop-color="#FFFFFF" stop-opacity=".25"/><stop offset="1" stop-color="#000014" stop-opacity=".55"/></linearGradient><linearGradient id="gplatTable" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFFFFF"/><stop offset=".45" stop-color="#EEF3FA"/><stop offset="1" stop-color="#B9C7DB"/></linearGradient><radialGradient id="gplatBase" cx="0.38" cy="0.3" r="0.85"><stop offset="0" stop-color="#DCE5F2"/><stop offset="1" stop-color="#63738E"/></radialGradient><linearGradient id="gplatPrism" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFFFFF"/><stop offset=".25" stop-color="#FFFFFF"/><stop offset=".5" stop-color="#D6E8FF"/><stop offset=".75" stop-color="#FFE9F4"/><stop offset="1" stop-color="#FFFFFF"/></linearGradient></defs><polygon points="24.00,2.70 32.15,4.32 39.06,8.94 43.68,15.85 45.30,24.00 43.68,32.15 39.06,39.06 32.15,43.68 24.00,45.30 15.85,43.68 8.94,39.06 4.32,32.15 2.70,24.00 4.32,15.85 8.94,8.94 15.85,4.32" fill="url(#gplatBase)"/><path d="M29.63,10.42L24.00,2.70L32.15,4.32Z" fill="#FFFFFF"/><path d="M29.63,10.42L32.15,4.32L39.06,8.94Z" fill="#E2E9F3"/><path d="M37.58,18.37L39.06,8.94L43.68,15.85Z" fill="#C7D2E2"/><path d="M37.58,18.37L43.68,15.85L45.30,24.00Z" fill="#7E8EA8"/><path d="M37.58,29.63L45.30,24.00L43.68,32.15Z" fill="#7E8EA8"/><path d="M37.58,29.63L43.68,32.15L39.06,39.06Z" fill="#44536B"/><path d="M29.63,37.58L39.06,39.06L32.15,43.68Z" fill="#7E8EA8"/><path d="M29.63,37.58L32.15,43.68L24.00,45.30Z" fill="#5E6E88"/><path d="M18.37,37.58L24.00,45.30L15.85,43.68Z" fill="#A3B2C8"/><path d="M18.37,37.58L15.85,43.68L8.94,39.06Z" fill="#A3B2C8"/><path d="M10.42,29.63L8.94,39.06L4.32,32.15Z" fill="#F7FAFF"/><path d="M10.42,29.63L4.32,32.15L2.70,24.00Z" fill="#E2E9F3"/><path d="M10.42,18.37L2.70,24.00L4.32,15.85Z" fill="#FFFFFF"/><path d="M10.42,18.37L4.32,15.85L8.94,8.94Z" fill="#F7FAFF"/><path d="M18.37,10.42L8.94,8.94L15.85,4.32Z" fill="#FFFFFF"/><path d="M18.37,10.42L15.85,4.32L24.00,2.70Z" fill="#F7FAFF"/><path d="M24.00,13.60L18.37,10.42L24.00,2.70L29.63,10.42Z" fill="#FFFFFF"/><path d="M31.35,16.65L29.63,10.42L39.06,8.94L37.58,18.37Z" fill="#E2E9F3"/><path d="M34.40,24.00L37.58,18.37L45.30,24.00L37.58,29.63Z" fill="#7E8EA8"/><path d="M31.35,31.35L37.58,29.63L39.06,39.06L29.63,37.58Z" fill="#44536B"/><path d="M24.00,34.40L29.63,37.58L24.00,45.30L18.37,37.58Z" fill="#7E8EA8"/><path d="M16.65,31.35L18.37,37.58L8.94,39.06L10.42,29.63Z" fill="#E2E9F3"/><path d="M13.60,24.00L10.42,29.63L2.70,24.00L10.42,18.37Z" fill="#FFFFFF"/><path d="M16.65,16.65L10.42,18.37L8.94,8.94L18.37,10.42Z" fill="#FFFFFF"/><path d="M24.00,13.60L31.35,16.65L29.63,10.42Z" fill="#F7FAFF"/><path d="M31.35,16.65L34.40,24.00L37.58,18.37Z" fill="#C7D2E2"/><path d="M34.40,24.00L31.35,31.35L37.58,29.63Z" fill="#7E8EA8"/><path d="M31.35,31.35L24.00,34.40L29.63,37.58Z" fill="#7E8EA8"/><path d="M24.00,34.40L16.65,31.35L18.37,37.58Z" fill="#C7D2E2"/><path d="M16.65,31.35L13.60,24.00L10.42,29.63Z" fill="#F7FAFF"/><path d="M13.60,24.00L16.65,16.65L10.42,18.37Z" fill="#FFFFFF"/><path d="M16.65,16.65L24.00,13.60L18.37,10.42Z" fill="#FFFFFF"/><polygon points="24.00,13.60 31.35,16.65 34.40,24.00 31.35,31.35 24.00,34.40 16.65,31.35 13.60,24.00 16.65,16.65" fill="url(#gplatTable)"/><polygon points="16.65,31.35 13.60,24.00 16.65,16.65 24.00,13.60" fill="#FFFFFF" fill-opacity=".34"/><polygon points="34.40,24.00 31.35,31.35 24.00,34.40" fill="#000018" fill-opacity=".10"/><path d="M24.00,13.60L29.63,10.42M24.00,13.60L18.37,10.42M29.63,10.42L24.00,2.70M29.63,10.42L32.15,4.32M29.63,10.42L39.06,8.94M31.35,16.65L37.58,18.37M31.35,16.65L29.63,10.42M37.58,18.37L39.06,8.94M37.58,18.37L43.68,15.85M37.58,18.37L45.30,24.00M34.40,24.00L37.58,29.63M34.40,24.00L37.58,18.37M37.58,29.63L45.30,24.00M37.58,29.63L43.68,32.15M37.58,29.63L39.06,39.06M31.35,31.35L29.63,37.58M31.35,31.35L37.58,29.63M29.63,37.58L39.06,39.06M29.63,37.58L32.15,43.68M29.63,37.58L24.00,45.30M24.00,34.40L18.37,37.58M24.00,34.40L29.63,37.58M18.37,37.58L24.00,45.30M18.37,37.58L15.85,43.68M18.37,37.58L8.94,39.06M16.65,31.35L10.42,29.63M16.65,31.35L18.37,37.58M10.42,29.63L8.94,39.06M10.42,29.63L4.32,32.15M10.42,29.63L2.70,24.00M13.60,24.00L10.42,18.37M13.60,24.00L10.42,29.63M10.42,18.37L2.70,24.00M10.42,18.37L4.32,15.85M10.42,18.37L8.94,8.94M16.65,16.65L18.37,10.42M16.65,16.65L10.42,18.37M18.37,10.42L8.94,8.94M18.37,10.42L15.85,4.32M18.37,10.42L24.00,2.70" stroke="#FFFFFF" stroke-opacity=".38" stroke-width=".45" stroke-linejoin="round"/><polygon points="24.00,2.70 32.15,4.32 39.06,8.94 43.68,15.85 45.30,24.00 43.68,32.15 39.06,39.06 32.15,43.68 24.00,45.30 15.85,43.68 8.94,39.06 4.32,32.15 2.70,24.00 4.32,15.85 8.94,8.94 15.85,4.32" fill="none" stroke="#FFFFFF" stroke-width=".95" stroke-opacity=".95" stroke-linejoin="round"/><polygon points="24.00,2.70 32.15,4.32 39.06,8.94 43.68,15.85 45.30,24.00 43.68,32.15 39.06,39.06 32.15,43.68 24.00,45.30 15.85,43.68 8.94,39.06 4.32,32.15 2.70,24.00 4.32,15.85 8.94,8.94 15.85,4.32" fill="none" stroke="#000018" stroke-opacity=".35" stroke-width="1.5" stroke-linejoin="round" transform="translate(.25 .35)"/><polygon points="24.00,2.70 32.15,4.32 39.06,8.94 43.68,15.85 45.30,24.00 43.68,32.15 39.06,39.06 32.15,43.68 24.00,45.30 15.85,43.68 8.94,39.06 4.32,32.15 2.70,24.00 4.32,15.85 8.94,8.94 15.85,4.32" fill="url(#gplatSheen)"/><path d="M40.91,25.78L42.74,29.37L37.78,27.44Z" fill="url(#gplatPrism)" fill-opacity=".74"/><path d="M14.47,39.86L10.22,38.77L14.97,35.98Z" fill="#D6E8FF" fill-opacity=".45"/><path d="M11.50,24.00L8.65,26.16L7.81,23.43Z" fill="#FFFFFF" fill-opacity=".9"/><path d="M24.43,32.19L22.93,32.73L23.82,34.60Z" fill="#FFFFFF" fill-opacity=".88"/><path d="M45.00,8.60L40.03,9.23L39.40,14.20L38.77,9.23L33.80,8.60L38.77,7.97L39.40,3.00L40.03,7.97Z" fill="#FFFFFF"/><path d="M12.10,12.40L9.17,12.77L8.80,15.70L8.43,12.77L5.50,12.40L8.43,12.03L8.80,9.10L9.17,12.03Z" fill="#FFFFFF" fill-opacity=".95"/><path d="M43.80,34.60L41.49,34.89L41.20,37.20L40.91,34.89L38.60,34.60L40.91,34.31L41.20,32.00L41.49,34.31Z" fill="#FFFFFF" fill-opacity=".9"/><path d="M41.60,8.60L39.74,8.94L39.40,10.80L39.06,8.94L37.20,8.60L39.06,8.26L39.40,6.40L39.74,8.26Z" fill="#DCE9FF" fill-opacity=".9"/></svg></span>
      <span class="vc-gemstar vc-gemstar-diamond" aria-hidden="true"><svg viewBox="0 0 48 48" fill="none" focusable="false"><defs><radialGradient id="gdiaSheen" cx="0.30" cy="0.22" r="0.95"><stop offset="0" stop-color="#FFFFFF" stop-opacity=".55"/><stop offset=".22" stop-color="#FFFFFF" stop-opacity=".14"/><stop offset=".46" stop-color="#FFFFFF" stop-opacity="0"/><stop offset="1" stop-color="#000018" stop-opacity=".42"/></radialGradient><linearGradient id="gdiaEdge" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFFFFF" stop-opacity=".95"/><stop offset=".5" stop-color="#FFFFFF" stop-opacity=".25"/><stop offset="1" stop-color="#000014" stop-opacity=".55"/></linearGradient><linearGradient id="gdiaTable" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFFFFF"/><stop offset=".45" stop-color="#D6F4FF"/><stop offset="1" stop-color="#7FD0F8"/></linearGradient><radialGradient id="gdiaBase" cx="0.38" cy="0.3" r="0.85"><stop offset="0" stop-color="#7FD4FF"/><stop offset="1" stop-color="#1B62AB"/></radialGradient><linearGradient id="gdiaPrism" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFFFFF"/><stop offset=".25" stop-color="#7DF9FF"/><stop offset=".5" stop-color="#FF8AD8"/><stop offset=".75" stop-color="#FFE680"/><stop offset="1" stop-color="#FFFFFF"/></linearGradient></defs><polygon points="24.00,2.70 32.15,4.32 39.06,8.94 43.68,15.85 45.30,24.00 43.68,32.15 39.06,39.06 32.15,43.68 24.00,45.30 15.85,43.68 8.94,39.06 4.32,32.15 2.70,24.00 4.32,15.85 8.94,8.94 15.85,4.32" fill="url(#gdiaBase)"/><path d="M29.63,10.42L24.00,2.70L32.15,4.32Z" fill="#FFFFFF"/><path d="M29.63,10.42L32.15,4.32L39.06,8.94Z" fill="#BDEBFF"/><path d="M37.58,18.37L39.06,8.94L43.68,15.85Z" fill="#7FD4FF"/><path d="M37.58,18.37L43.68,15.85L45.30,24.00Z" fill="#2A86D8"/><path d="M37.58,29.63L45.30,24.00L43.68,32.15Z" fill="#2A86D8"/><path d="M37.58,29.63L43.68,32.15L39.06,39.06Z" fill="#0F3F7C"/><path d="M29.63,37.58L39.06,39.06L32.15,43.68Z" fill="#2A86D8"/><path d="M29.63,37.58L32.15,43.68L24.00,45.30Z" fill="#1A5FA8"/><path d="M18.37,37.58L24.00,45.30L15.85,43.68Z" fill="#46B1F2"/><path d="M18.37,37.58L15.85,43.68L8.94,39.06Z" fill="#46B1F2"/><path d="M10.42,29.63L8.94,39.06L4.32,32.15Z" fill="#EAF9FF"/><path d="M10.42,29.63L4.32,32.15L2.70,24.00Z" fill="#BDEBFF"/><path d="M10.42,18.37L2.70,24.00L4.32,15.85Z" fill="#FFFFFF"/><path d="M10.42,18.37L4.32,15.85L8.94,8.94Z" fill="#EAF9FF"/><path d="M18.37,10.42L8.94,8.94L15.85,4.32Z" fill="#FFFFFF"/><path d="M18.37,10.42L15.85,4.32L24.00,2.70Z" fill="#EAF9FF"/><path d="M24.00,13.60L18.37,10.42L24.00,2.70L29.63,10.42Z" fill="#FFFFFF"/><path d="M31.35,16.65L29.63,10.42L39.06,8.94L37.58,18.37Z" fill="#BDEBFF"/><path d="M34.40,24.00L37.58,18.37L45.30,24.00L37.58,29.63Z" fill="#2A86D8"/><path d="M31.35,31.35L37.58,29.63L39.06,39.06L29.63,37.58Z" fill="#0F3F7C"/><path d="M24.00,34.40L29.63,37.58L24.00,45.30L18.37,37.58Z" fill="#2A86D8"/><path d="M16.65,31.35L18.37,37.58L8.94,39.06L10.42,29.63Z" fill="#BDEBFF"/><path d="M13.60,24.00L10.42,29.63L2.70,24.00L10.42,18.37Z" fill="#FFFFFF"/><path d="M16.65,16.65L10.42,18.37L8.94,8.94L18.37,10.42Z" fill="#FFFFFF"/><path d="M24.00,13.60L31.35,16.65L29.63,10.42Z" fill="#EAF9FF"/><path d="M31.35,16.65L34.40,24.00L37.58,18.37Z" fill="#7FD4FF"/><path d="M34.40,24.00L31.35,31.35L37.58,29.63Z" fill="#2A86D8"/><path d="M31.35,31.35L24.00,34.40L29.63,37.58Z" fill="#2A86D8"/><path d="M24.00,34.40L16.65,31.35L18.37,37.58Z" fill="#7FD4FF"/><path d="M16.65,31.35L13.60,24.00L10.42,29.63Z" fill="#EAF9FF"/><path d="M13.60,24.00L16.65,16.65L10.42,18.37Z" fill="#FFFFFF"/><path d="M16.65,16.65L24.00,13.60L18.37,10.42Z" fill="#FFFFFF"/><polygon points="24.00,13.60 31.35,16.65 34.40,24.00 31.35,31.35 24.00,34.40 16.65,31.35 13.60,24.00 16.65,16.65" fill="url(#gdiaTable)"/><polygon points="16.65,31.35 13.60,24.00 16.65,16.65 24.00,13.60" fill="#FFFFFF" fill-opacity=".34"/><polygon points="34.40,24.00 31.35,31.35 24.00,34.40" fill="#000018" fill-opacity=".10"/><path d="M24.00,13.60L29.63,10.42M24.00,13.60L18.37,10.42M29.63,10.42L24.00,2.70M29.63,10.42L32.15,4.32M29.63,10.42L39.06,8.94M31.35,16.65L37.58,18.37M31.35,16.65L29.63,10.42M37.58,18.37L39.06,8.94M37.58,18.37L43.68,15.85M37.58,18.37L45.30,24.00M34.40,24.00L37.58,29.63M34.40,24.00L37.58,18.37M37.58,29.63L45.30,24.00M37.58,29.63L43.68,32.15M37.58,29.63L39.06,39.06M31.35,31.35L29.63,37.58M31.35,31.35L37.58,29.63M29.63,37.58L39.06,39.06M29.63,37.58L32.15,43.68M29.63,37.58L24.00,45.30M24.00,34.40L18.37,37.58M24.00,34.40L29.63,37.58M18.37,37.58L24.00,45.30M18.37,37.58L15.85,43.68M18.37,37.58L8.94,39.06M16.65,31.35L10.42,29.63M16.65,31.35L18.37,37.58M10.42,29.63L8.94,39.06M10.42,29.63L4.32,32.15M10.42,29.63L2.70,24.00M13.60,24.00L10.42,18.37M13.60,24.00L10.42,29.63M10.42,18.37L2.70,24.00M10.42,18.37L4.32,15.85M10.42,18.37L8.94,8.94M16.65,16.65L18.37,10.42M16.65,16.65L10.42,18.37M18.37,10.42L8.94,8.94M18.37,10.42L15.85,4.32M18.37,10.42L24.00,2.70" stroke="#FFFFFF" stroke-opacity=".38" stroke-width=".45" stroke-linejoin="round"/><polygon points="24.00,2.70 32.15,4.32 39.06,8.94 43.68,15.85 45.30,24.00 43.68,32.15 39.06,39.06 32.15,43.68 24.00,45.30 15.85,43.68 8.94,39.06 4.32,32.15 2.70,24.00 4.32,15.85 8.94,8.94 15.85,4.32" fill="none" stroke="#EAF9FF" stroke-width=".95" stroke-opacity=".95" stroke-linejoin="round"/><polygon points="24.00,2.70 32.15,4.32 39.06,8.94 43.68,15.85 45.30,24.00 43.68,32.15 39.06,39.06 32.15,43.68 24.00,45.30 15.85,43.68 8.94,39.06 4.32,32.15 2.70,24.00 4.32,15.85 8.94,8.94 15.85,4.32" fill="none" stroke="#000018" stroke-opacity=".35" stroke-width="1.5" stroke-linejoin="round" transform="translate(.25 .35)"/><polygon points="24.00,2.70 32.15,4.32 39.06,8.94 43.68,15.85 45.30,24.00 43.68,32.15 39.06,39.06 32.15,43.68 24.00,45.30 15.85,43.68 8.94,39.06 4.32,32.15 2.70,24.00 4.32,15.85 8.94,8.94 15.85,4.32" fill="url(#gdiaSheen)"/><path d="M40.91,25.78L42.74,29.37L37.78,27.44Z" fill="url(#gdiaPrism)" fill-opacity=".74"/><path d="M14.47,39.86L10.22,38.77L14.97,35.98Z" fill="#FF8AD8" fill-opacity=".45"/><path d="M11.50,24.00L8.65,26.16L7.81,23.43Z" fill="#FFFFFF" fill-opacity=".9"/><path d="M24.43,32.19L22.93,32.73L23.82,34.60Z" fill="#FFFFFF" fill-opacity=".88"/><path d="M45.00,8.60L40.03,9.23L39.40,14.20L38.77,9.23L33.80,8.60L38.77,7.97L39.40,3.00L40.03,7.97Z" fill="#FFFFFF"/><path d="M12.10,12.40L9.17,12.77L8.80,15.70L8.43,12.77L5.50,12.40L8.43,12.03L8.80,9.10L9.17,12.03Z" fill="#FFFFFF" fill-opacity=".95"/><path d="M43.80,34.60L41.49,34.89L41.20,37.20L40.91,34.89L38.60,34.60L40.91,34.31L41.20,32.00L41.49,34.31Z" fill="#FFFFFF" fill-opacity=".9"/><path d="M41.60,8.60L39.74,8.94L39.40,10.80L39.06,8.94L37.20,8.60L39.06,8.26L39.40,6.40L39.74,8.26Z" fill="#9BE4FF" fill-opacity=".9"/></svg></span>
      <div class="vc-titles">
        <p class="vc-cert">PEGASUS MEMBER</p>
        <p class="vip-kicker vc-kicker" id="vip-kicker">VIP PEGASUS CARD</p>
      </div>
      <button type="button" class="vc-chipbox vc-chipbtn" id="vc-chip-rank" aria-label="順位確認：収支・順位の週間ランキングを見る" aria-controls="panel-rank">
        <span class="vc-chip-lbl" aria-hidden="true"><i class="vc-chip-tf">@@TROPHY@@</i>順位確認</span>
        <span class="vc-chip" aria-hidden="true">@@VCCHIP@@</span>
        <span class="vc-tier" id="vc-tier-label">VIP</span>
      </button>
    </div>
    <div class="vc-body">
      <div class="vc-l">
        <div class="vc-rankrow"><span class="vc-crown" aria-hidden="true">@@CROWN@@</span><p class="vc-rank" id="vip-live-rank">VIP RANK —</p></div>
        <div class="vc-plate">
          <p class="vc-holder"><span class="vc-k">カード名義</span><b id="vip-holder-name" class="is-unset">未設定（要登録）</b></p>
          <p class="vc-cno"><span class="vc-k">カード番号</span><b id="vc-cno">PGX 1000 •••• •••• 1000</b></p>
          <p class="vc-since">MEMBER SINCE <b id="vc-since">—</b></p>
        </div>
      </div>
      <div class="vc-r">
        <div class="vc-cell vc-main"><span class="vc-k">利用可能額</span><span class="vc-v"><b id="pg-balance">1,000,000</b><small>PGcoin</small></span></div>
        <div class="vc-cell"><span class="vc-k">今週収支</span><span class="vc-v"><b id="pg-week-net">±0</b><small>PGcoin</small></span></div>
        <div class="vc-cell"><span class="vc-k">累計資産</span><span class="vc-v"><b id="pg-cum">±0</b><small>PGcoin</small></span></div>
      </div>
    </div>
  </div>
  <div class="vc-acts">
    <button type="button" class="vip-act" id="vip-mini-guide" aria-haspopup="dialog" aria-controls="vip-guide" aria-label="ペガコイン(PGcoin)とバーチャルベットの遊び方ガイドを開く">@@HELP@@<span>遊び方</span></button>
    <button type="button" class="vip-act vip-nick-edit is-unset" id="vip-nick-edit" aria-expanded="false" aria-controls="vip-nick-form" aria-label="カード名義（ニックネーム）を登録（未登録）">名前を登録</button>
    <button type="button" class="vip-act vip-act-x" id="vip-card-share" aria-label="VIPカードを画像付きで𝕏にシェア"><span class="vip-xg" aria-hidden="true">𝕏</span> カードをシェア</button>
  </div>
  <form class="vip-nick-form" id="vip-nick-form" autocomplete="off" novalidate hidden>
    <div class="rk-nick-row">
      <input type="text" class="rk-nick-in" id="vip-nick-input" maxlength="10" inputmode="text" placeholder="ニックネーム（1〜10文字）" aria-label="ニックネーム（1〜10文字・同じ名前は使えません）" aria-describedby="vip-nick-msg">
      <button type="submit" class="rk-nick-save" id="vip-nick-save">保存</button>
    </div>
    <p class="rk-nick-msg" id="vip-nick-msg" role="status" aria-live="polite"></p>
  </form>
</section>
<div class="vip-notes" id="vip-notes" aria-label="PGcoin・β版に関する注意事項">
  <p class="vip-note">※PGcoinは無料の仮想ゲームであり、実際のお金・公営投票とは一切関係ありません。毎週月曜0:00（JST）に利用可能額は全員1,000,000 PGcoinへ公平リセット。確定した純収支は累計資産としてずっと積み上がります。</p>
  <p class="vip-note vip-cash-note">※PGcoinは現金・景品・他のポイント等への交換・換金は一切できません。</p>
</div>
</div>

<div class="vg-mask" id="vip-guide-mask" hidden></div>
<div class="vg-pop" id="vip-guide" role="dialog" aria-modal="true" aria-labelledby="vip-guide-title" hidden>
  <div class="vg-head">
    <span class="vg-badge" aria-hidden="true">@@TICKET@@</span>
    <div>
      <span class="vg-kicker">VIP PEGASUS CARD</span>
      <h3 class="vg-title" id="vip-guide-title">遊び方・バーチャルベットガイド</h3>
    </div>
    <button type="button" class="vg-x" id="vip-guide-close" aria-label="遊び方ガイドを閉じる">@@CLOSE@@</button>
  </div>
  <ol class="vg-steps">
    <li class="vg-step"><span class="vg-num">1</span><div><b>締切前のレースを開く</b><p>「全場データ」や「無料予想」から、まだ締切前のレースカードをタップ。カード下部に「無料バーチャルベット」が表示されます。</p></div></li>
    <li class="vg-step"><span class="vg-num">2</span><div><b>ペガコイン(PGcoin)で無料バーチャルベット</b><p>「厳選5点」ワンタップ、または「フォーメーション」で1着・2着・3着の艇番を選び（「シングル」は1着・2着・3着を1艇ずつ選んで「＋ 買い目に追加」→まとめて確定）、1点あたり100 PGcoin〜残高の範囲内で上限なし！ 金額を入力して「バーチャルベットする」で発券。</p></div></li>
    <li class="vg-step"><span class="vg-num">3</span><div><b>結果確定で自動精算＋万舟祝儀</b><p>レース結果確定後に10分おきの自動照合で配当がPGcoinに反映。3連単10,000円以上（万舟）的中時は万舟祝儀 +100,000 PGcoinが加算されます。</p></div></li>
    <li class="vg-step"><span class="vg-num">4</span><div><b>残高1,000未満で復活ボーナス</b><p>残高が1,000 PGcoinを下回ったら、1日1回「復活ボーナス」で +100,000 PGcoinを受け取れます。</p></div></li>
    <li class="vg-step"><span class="vg-num">5</span><div><b>VIPルームで予想を投稿して的中したら +50,000 ペガコイン(PGcoin)プレゼント</b><p>VIPルーム（ピックアップ6レース）に3連単フォーメーション／ボックス／シングル（12点以内）＋定型タグで予想を投稿。そのレースが確定して的中すると、1投稿につき +50,000 PGcoin を自動でプレゼントします（締切後の投稿は受付終了なので後出しは不可）。</p></div></li><li class="vg-step vg-step-rank"><span class="vg-num">6</span><div><b>毎週月曜0:00リセットの公平バトル＆借金返済RPG級の累計資産、VIPランク3段階</b><p><b>利用可能額</b>は毎週月曜0:00（JST）に全員 <b>1,000,000 PGcoin</b> へ公平リセット。新規も古参も毎週ガチで1位を狙えます。前週までの確定純収支（残高 − 100万）は <b>累計資産</b> へ引き継がれ、借金返済RPGのようにずっと積み上がる通算資産になります（マイナスもそのまま繰り越し。嫌になったらアカウントリセットも可）。週間ランキング <b>1位＝DIAMOND VIP</b>／<b>2〜5位＝PLATINUM VIP</b>（白銀プラチナカード）／<b>6〜10位＝GOLD VIP</b>（ゴールドカード）／11位〜＝VIP。VIPルームでは上位VIPの投稿が優先表示され、収支・順位タブでは <b>週間ランキング ｜ 累計資産ランキング</b> を1タップで切り替えられます。</p></div></li>
  </ol>
  <p class="vg-note">※無料シミュレーション（PGcoin）です。実際のお金・公営投票とは無関係の独自コンテンツで、的中を保証するものではありません。</p>
  <p class="vg-note">※PGcoinは現金・景品・他のポイント等への交換・換金は一切できません。</p>
</div>
'''
VC_CHIP = (
    '<svg viewBox="0 0 40 30" fill="none" aria-hidden="true" focusable="false">'
    '<defs>'
    '<linearGradient id="vcChipGd" x1="0" y1="0" x2="1" y2="1">'
    '<stop offset="0" stop-color="#FFF8D8"/><stop offset=".22" stop-color="#F2D275"/>'
    '<stop offset=".48" stop-color="#B9882A"/><stop offset=".72" stop-color="#EBC45E"/><stop offset="1" stop-color="#8C6415"/>'
    '</linearGradient>'
    '<linearGradient id="vcChipHi" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#fff" stop-opacity=".8"/><stop offset=".5" stop-color="#fff" stop-opacity="0"/>'
    '</linearGradient>'
    '</defs>'
    '<rect x="1" y="1" width="38" height="28" rx="5.5" fill="url(#vcChipGd)" stroke="#6b4b0e" stroke-width="1"/>'
    '<path d="M13.5 1.4v27.2M26.5 1.4v27.2M1.4 10h37.2M1.4 20h37.2" stroke="#6b4b0e" stroke-opacity=".62" stroke-width="1"/>'
    '<rect x="15" y="8.5" width="10" height="13" rx="2.6" fill="#FFF6DA" fill-opacity=".55" stroke="#6b4b0e" stroke-opacity=".7" stroke-width=".9"/>'
    '<rect x="1.5" y="1.5" width="37" height="27" rx="5" fill="url(#vcChipHi)" opacity=".35"/>'
    '</svg>'
)
def _jstar(cx, cy, r):
    """4点ダイヤの煌めき（凹4辺の✦）パス。"""
    k1, k2 = 0.16, 0.42
    return (f'M{cx:.1f} {cy-r:.1f} C{cx+r*k1:.1f} {cy-r*k2:.1f} {cx+r*k2:.1f} {cy-r*k1:.1f} {cx+r:.1f} {cy:.1f} '
            f'C{cx+r*k2:.1f} {cy+r*k1:.1f} {cx+r*k1:.1f} {cy+r*k2:.1f} {cx:.1f} {cy+r:.1f} '
            f'C{cx-r*k1:.1f} {cy+r*k2:.1f} {cx-r*k2:.1f} {cy+r*k1:.1f} {cx-r:.1f} {cy:.1f} '
            f'C{cx-r*k2:.1f} {cy-r*k1:.1f} {cx-r*k1:.1f} {cy-r*k2:.1f} {cx:.1f} {cy-r:.1f}Z')


_VC_CORNER = (
    '<svg class="jq-c jq-@@C@@" viewBox="0 0 46 46" aria-hidden="true" focusable="false">'
    '<path d="M2 45V17.5A15.5 15.5 0 0 1 17.5 2H45" fill="none" stroke="url(#jqGd)" stroke-width="2.4" stroke-linecap="round"/>'
    '<path d="M5.6 41.4V18.5A12.9 12.9 0 0 1 18.5 5.6H41.4" fill="none" stroke="#fff8dc" stroke-width=".85" stroke-opacity=".8"/>'
    '<path d="M16.5 3.4C20.5 1.6 24.6 2.2 26.8 4.8C28.2 6.5 27 9.2 24.6 9C22.9 8.8 22.4 7 23.8 6.2C24.8 5.6 25.9 6.3 25.7 7.4" fill="none" stroke="url(#jqGd)" stroke-width="1.3" stroke-linecap="round"/>'
    '<path d="M3.4 16.5C1.6 20.5 2.2 24.6 4.8 26.8C6.5 28.2 9.2 27 9 24.6C8.8 22.9 7 22.4 6.2 23.8C5.6 24.8 6.3 25.9 7.4 25.7" fill="none" stroke="url(#jqGd)" stroke-width="1.3" stroke-linecap="round"/>'
    '<path d="M28.6 4c1.9-.5 3.8.1 5 1.5-1.8.4-3.3 1.3-4.4 2.7-.7-1.3-.9-2.8-.6-4.2z" fill="url(#jqGd)" opacity=".9"/>'
    '<path d="M4 28.6c-.5 1.9.1 3.8 1.5 5 .4-1.8 1.3-3.3 2.7-4.4-1.3-.7-2.8-.9-4.2-.6z" fill="url(#jqGd)" opacity=".9"/>'
    '<g transform="translate(12.2 12.2)">'
    '<polygon points="0,-6.4 4.5,-4.5 6.4,0 4.5,4.5 0,6.4 -4.5,4.5 -6.4,0 -4.5,-4.5" fill="url(#jqGem)" stroke="#fffbe6" stroke-width=".9"/>'
    '<polygon points="0,-2.9 2.05,-2.05 2.9,0 2.05,2.05 0,2.9 -2.05,2.05 -2.9,0 -2.05,-2.05" fill="#ffffff" fill-opacity=".85"/>'
    '<path d="M0-6.4 0-2.9M4.5-4.5 2.05-2.05M6.4 0H2.9M4.5 4.5 2.05 2.05M0 6.4V2.9M-4.5 4.5-2.05 2.05M-6.4 0H-2.9M-4.5-4.5-2.05-2.05" fill="none" stroke="#fff" stroke-opacity=".82" stroke-width=".5"/>'
    '<path d="M0-6.4 2.9 0H0z" fill="#fff" fill-opacity=".4"/>'
    '</g>'
    '<path d="' + _jstar(20.5, 4.8, 2.0) + '" fill="#fff"/>'
    '<path d="' + _jstar(4.8, 20.5, 2.0) + '" fill="#fff"/>'
    '</svg>'
)
VC_JWL = (
    '<span class="vc-jwl" aria-hidden="true">'
    '<svg class="jq-defs" width="0" height="0" aria-hidden="true" focusable="false"><defs>'
    '<linearGradient id="jqGd" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fffbe8"/><stop offset=".28" stop-color="#f9e4a0"/><stop offset=".52" stop-color="#c9972e"/><stop offset=".74" stop-color="#ffeaa8"/><stop offset="1" stop-color="#a1721a"/></linearGradient>'
    '<radialGradient id="jqGem" cx=".38" cy=".32" r=".8"><stop offset="0" stop-color="#ffffff"/><stop offset=".32" stop-color="#e6f4ff"/><stop offset=".6" stop-color="#a9cff2"/><stop offset=".82" stop-color="#ffeeb0"/><stop offset="1" stop-color="#c9972e"/></radialGradient>'
    '</defs></svg>'
    + _VC_CORNER.replace('@@C@@', 'tl') + _VC_CORNER.replace('@@C@@', 'tr')
    + _VC_CORNER.replace('@@C@@', 'bl') + _VC_CORNER.replace('@@C@@', 'br')
    + ''.join(f'<i class="jq-s jq-s{i}"></i>' for i in range(1, 9))
    + ''.join(f'<i class="jq-g jq-g{i}"></i>' for i in range(1, 13))
    + '</span>'
)
VIP_HTML = (VIP_HTML.replace('@@VCCHIP@@', VC_CHIP)
                    .replace('@@VCJWL@@', VC_JWL)
                    .replace('@@STAR@@', IC['star'])
                    .replace('@@REFRESH@@', IC['refresh'])
                    .replace('@@TARGET@@', IC['target'])
                    .replace('@@TICKET@@', IC['ticket'])
                    .replace('@@HELP@@', IC['help'])
                    .replace('@@TROPHY@@', IC['trophy'])
                    .replace('@@CROWN@@', IC['crown'])
                    .replace('@@VPCHECK@@', _svg('<circle cx="12" cy="12" r="9" opacity=".4"/><path d="m7.6 12.4 3 3 5.8-6.2"/>', 'ic'))
                    .replace('@@CHIPCHEV@@', _svg('<path d="m6 15 6-6 6 6"/>', 'ic'))
                    .replace('@@CHEVRON@@', _svg('<path d="m6 9 6 6 6-6"/>'))
                    .replace('@@CLOSE@@', _svg('<path d="M5.5 5.5l13 13M18.5 5.5l-13 13"/>')))

# 8.5) プラチナVIPカード画像シェアのプレビューモーダル
PLAT_SHARE_HTML = '''
<div class="pl-mask" id="plat-share-mask" hidden></div>
<div class="pl-pop" id="plat-share" role="dialog" aria-modal="true" aria-labelledby="plat-share-title" hidden>
  <div class="pl-head">
    <span class="pl-badge" aria-hidden="true">@@CROWN@@</span>
    <div class="pl-head-t">
      <span class="pl-kicker">PLATINUM VIP PEGASUS CARD</span>
      <h3 class="pl-title" id="plat-share-title">プラチナカードを𝕏でシェア</h3>
    </div>
    <button type="button" class="pl-x" id="plat-share-close" aria-label="シェア画面を閉じる">@@CLOSE@@</button>
  </div>
  <div class="pl-prev-wrap">
    <img id="plat-prev-img" class="pl-prev-img" alt="名前入りプラチナVIPカード画像のプレビュー" width="1200" height="675">
    <span class="pl-prev-load" id="plat-prev-load">カード画像を生成中…</span>
  </div>
  <p class="pl-status" id="plat-status" role="status" aria-live="polite"></p>
  <pre class="pl-text" id="plat-prev-text"></pre>
  <div class="pl-acts">
    <button type="button" class="pl-btn pl-btn-x" id="plat-share-native"><span class="vip-xg" aria-hidden="true">𝕏</span><span id="plat-share-native-tx">画像付きで𝕏にシェア</span></button>
    <button type="button" class="pl-btn pl-btn-save" id="plat-save-img">画像を保存（PNG）</button>
    <button type="button" class="pl-btn pl-btn-text" id="plat-open-x">テキストだけで𝕏を開く</button>
  </div>
  <p class="pl-hint" id="plat-hint">iPhoneは共有シートから𝕏を選ぶと、カード画像＋文面がそのまま投稿画面に入ります。PCは「画像付きで𝕏にシェア」で画像を保存し投稿画面を開きます。</p>
</div>
'''
PLAT_SHARE_HTML = (PLAT_SHARE_HTML.replace('@@CROWN@@', IC['crown'])
                                    .replace('@@CLOSE@@', _svg('<path d="M5.5 5.5l13 13M18.5 5.5l-13 13"/>')))
anchor_nav = '<nav class="mtab-bar" aria-label="メインメニュー">'
assert anchor_nav in t, 'main tab bar not found'
# 2026-12-27 深夜: 8タブの直上に「過去日シルバーブルー追従ヘッダー用 {{ARCH_BAR}}」→「日付切替バー {{DAY_SWITCH}}」→ 8タブ の順で並べる
t = t.replace(anchor_nav, VIP_HTML + '\n' + PLAT_SHARE_HTML + '\n' + '{{ARCH_BAR}}\n{{DAY_SWITCH}}\n' + anchor_nav, 1)

# 4.55) 2026-12-28: VIP PEGASUS CARD（#viptop）をヒーロー直下から「収支・順位」タブの先頭へ移設。
#   1画面目を「ヘッダー → スリムヒーロー（想い＋バーチャルベット導線）→ 8タブ → 本編」に短縮するため。
#   （ID #vip-card / #viptop はそのままなので既存JS・シェア機能は無変更で動く）
_vs = t.find('<div class="wrap viptop" id="viptop">')
_ve = t.find('<div class="vg-mask" id="vip-guide-mask"')
assert _vs > 0 and _ve > _vs, 'viptop block not found'
_vip_block = t[_vs:_ve].rstrip() + '\n'
assert 'id="vip-card"' in _vip_block and _vip_block.count('id="vip-card"') == 1, 'vip block mismatch'
t = t[:_vs] + t[_ve:]
_rk_anchor = '<div class="rk-subtabs" role="tablist" aria-label="収支・順位の切替">'
assert _rk_anchor in t, 'rank subtabs anchor not found'
t = t.replace(_rk_anchor, _vip_block + _rk_anchor, 1)

# 9) footer note: 無料シミュレーション（PGcoin）注記を明記
m_disc = re.search(r'<p class="foot-disc">.*?</p>', t, re.S)
assert m_disc, 'foot-disc not found'
t = t.replace(m_disc.group(0), '<p class="foot-disc">※無料シミュレーション（PGcoin）および予想表示は実際のお金・公営投票とは無関係の独自コンテンツであり、的中を保証するものではありません。当サイトはデータ閲覧と無料の仮想ゲームのみで、舟券の販売・購入・換金は一切行いません。</p>')

# 9.0) 非提携（商標）ディスクレーマーを1行追加（BOAT RACE公式・主催者等との関係を否定。権利者目線の定番）
NON_AFFIL = '※当サイトはBOAT RACE公式・主催者等とは一切関係のない非公式の独自サイトです。'
m_disc1 = re.search(r'<p class="foot-disc">.*?</p>', t, re.S)
assert m_disc1, 'foot-disc not found (non-affiliation)'
if NON_AFFIL not in t:
    t = t.replace(m_disc1.group(0), m_disc1.group(0) + '\n    <p class="foot-disc foot-nonaffil">' + NON_AFFIL + '</p>', 1)

# 9.0b) 2026-12-29: 運営者と公式X（問い合わせ先）をフッターに明記（免責注記と並べる）
FOOT_OP_HTML = ('    <p class="foot-op">運営：<b>競艇データバンク ペガサス</b><span class="foot-op-sep" aria-hidden="true">｜</span>'
                '公式X：<a class="foot-op-x" href="https://x.com/pegasus_boat" target="_blank" rel="noopener noreferrer" aria-label="公式X @pegasus_boat（新しいタブで開く）">@pegasus_boat</a>'
                '（https://x.com/pegasus_boat）</p>')
_m_footcopy = re.search(r'<p class="foot-copy">.*?</p>', t, re.S)
assert _m_footcopy, 'foot-copy not found'
if 'class="foot-op"' not in t:
    t = t.replace(_m_footcopy.group(0), FOOT_OP_HTML + '\n    ' + _m_footcopy.group(0), 1)

# 9.0c) 2027-01-02: サイト情報4ページ（運営者情報／利用規約・免責事項／プライバシーポリシー／お問い合わせ）へのフッター導線（AdSense審査準備）
FOOT_PAGES_HTML = ('    <nav class="foot-pages" aria-label="サイト情報">'
                   '<a href="./about">運営者情報</a>'
                   '<a href="./terms">利用規約・免責事項</a>'
                   '<a href="./privacy">プライバシーポリシー</a>'
                   '<a href="./contact">お問い合わせ</a></nav>')
if 'class="foot-pages"' not in t:
    t = t.replace(_m_footcopy.group(0), FOOT_PAGES_HTML + '\n    ' + _m_footcopy.group(0), 1)


# 9.5) β版リセット注記（VIPカード下部注釈 + ランキングルール折りたたみ内）
BETA_NOTE = '※現在β版のため、正式版リリース時にランキング・累計資産等はリセットされる場合があります。'
_vip_note_old = '<p class="vip-note">※PGcoinは無料の仮想ゲームであり、実際のお金・公営投票とは一切関係ありません。毎週月曜0:00（JST）に利用可能額は全員1,000,000 PGcoinへ公平リセット。確定した純収支は累計資産としてずっと積み上がります。</p>'
assert _vip_note_old in t, 'vip-note not found'
t = t.replace(_vip_note_old, _vip_note_old + '\n  <p class="vip-beta-note">' + BETA_NOTE + '</p>', 1)
_rk_reset_old = '<p class="rk-reset" id="rank-reset"></p>'
assert _rk_reset_old in t, 'rank-reset not found'
t = t.replace(_rk_reset_old, _rk_reset_old + '\n      <p class="rk-beta-note">' + BETA_NOTE + '</p>', 1)

# 9.6) フッターに「公式SNS」5媒体リンク列＋「💬 ご意見・バグ報告」ボタン（匿名β版フィードバック）
FB_CHAT_INNER = '<path d="M5 4.6h14a2 2 0 0 1 2 2v8.2a2 2 0 0 1-2 2h-7.2L7 20.4v-3.6H5a2 2 0 0 1-2-2V6.6a2 2 0 0 1 2-2z"/><path d="M7.6 8.6h8.8M7.6 12h5.8"/>'
FB_CHAT_IC = _svg(FB_CHAT_INNER)

# 2026-12-27 夜: 公式SNS 5媒体（X / note / YouTube / Instagram / TikTok）。すべて別タブ・noopener noreferrer。
# アイコンはサイト内の他アイコンと同じ自作インラインSVG（外部画像・絵文字なし。CSP img-src 'self' に抵触しない）。
def _sns_svg(inner, sw='1.8'):
    return ('<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="' + sw + '" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">' + inner + '</svg>')
SNS_IC = {
    'x': _sns_svg('<path d="M4.4 4.2l15.2 15.6M19.6 4.2 4.4 19.8"/>', '2.3'),
    'note': _sns_svg('<rect x="3.6" y="3.6" width="16.8" height="16.8" rx="5"/><path d="M8.6 16V8.4l6.8 7.6V8.4"/>'),
    'yt': _sns_svg('<rect x="2.8" y="5.4" width="18.4" height="13.2" rx="4.2"/><path d="M10 9.2l5.2 2.8-5.2 2.8z" fill="currentColor" stroke="none"/>'),
    'ig': _sns_svg('<rect x="3.6" y="3.6" width="16.8" height="16.8" rx="5"/><circle cx="12" cy="12" r="3.8"/><circle cx="17.2" cy="6.8" r="1.1" fill="currentColor" stroke="none"/>'),
    'tt': _sns_svg('<path d="M14.2 3.6v10.6a3.6 3.6 0 1 1-3.6-3.6"/><path d="M14.2 3.6c.5 2.6 2.2 4.1 4.8 4.4"/>'),
}
SNS_LINKS = [
    ('x', 'X', 'https://x.com/pegasus_boat', 'X（旧Twitter）公式アカウント @pegasus_boat'),
    ('note', 'note', 'https://note.com/pegasus_boat', 'note公式アカウント「競艇データバンク ペガサス」'),
    ('yt', 'YouTube', 'https://www.youtube.com/@pegasus_boat', 'YouTube公式チャンネル @pegasus_boat'),
    ('ig', 'Instagram', 'https://www.instagram.com/pegasus_boat/', 'Instagram公式アカウント @pegasus_boat'),
    ('tt', 'TikTok', 'https://www.tiktok.com/@databankpegasus', 'TikTok公式アカウント @databankpegasus'),
]
_sns_items = ''.join(
    f'<li><a class="sns-a sns-{k}" href="{url}" target="_blank" rel="noopener noreferrer" aria-label="{aria}">'
    f'<span class="sns-ic" aria-hidden="true">{SNS_IC[k]}</span><span class="sns-nm">{label}</span></a></li>'
    for k, label, url, aria in SNS_LINKS)
SNS_FOOT_HTML = ('    <section class="sns-foot" aria-label="公式SNS">\n'
                 '      <p class="sns-head"><span class="sns-line" aria-hidden="true"></span>'
                 '<span class="sns-title">公式SNS</span><span class="sns-sub">OFFICIAL</span>'
                 '<span class="sns-line" aria-hidden="true"></span></p>\n'
                 '      <ul class="sns-list">' + _sns_items + '</ul>\n'
                 '      <p class="sns-lead">各媒体で最新の予想・データを配信中。フォローお待ちしています。</p>\n'
                 '    </section>\n')
_foot_anchor = '<footer class="site-footer">\n  <div class="wrap">\n'
assert _foot_anchor in t, 'footer anchor not found'
_foot_btn = _foot_anchor + SNS_FOOT_HTML + '    <div class="fb-foot"><button type="button" class="fb-open" id="fb-open" aria-haspopup="dialog" aria-controls="fb-pop">' + FB_CHAT_IC + '<span>ご意見・バグ報告</span><em>匿名OK</em></button></div>\n'
t = t.replace(_foot_anchor, _foot_btn, 1)

# 9.7) ご意見・バグ報告モーダル（匿名β版フィードバック）
FEEDBACK_HTML = '''
<div class="fb-mask" id="fb-mask" hidden></div>
<div class="fb-pop" id="fb-pop" role="dialog" aria-modal="true" aria-labelledby="fb-title" hidden>
  <div class="fb-head">
    <span class="fb-badge" aria-hidden="true">@@FBCHAT@@</span>
    <div class="fb-head-t">
      <span class="fb-kicker">β版 FEEDBACK</span>
      <h3 class="fb-title" id="fb-title">ご意見・バグ報告</h3>
    </div>
    <button type="button" class="fb-x" id="fb-close" aria-label="ご意見・バグ報告を閉じる">@@FBCLOSE@@</button>
  </div>
  <p class="fb-lead">サイトの不具合や「こうしてほしい」というご意見をお寄せください。いただいた内容は今後の改善に活かします。</p>
  <p class="fb-safe">※ 匿名で送信OK。メールアドレス等の個人情報の入力は一切不要です（お返事はできません）。</p>
  <p class="fb-who" id="fb-who"></p>
  <div class="fb-type" role="radiogroup" aria-label="ご意見の種別">
    <button type="button" class="fb-type-b is-active" data-fb-type="bug" role="radio" aria-checked="true">バグ報告</button>
    <button type="button" class="fb-type-b" data-fb-type="feature" role="radio" aria-checked="false">機能・改善要望</button>
    <button type="button" class="fb-type-b" data-fb-type="other" role="radio" aria-checked="false">その他</button>
  </div>
  <label class="fb-lbl" for="fb-msg">投稿内容<span id="fb-count">0 / 500</span></label>
  <textarea class="fb-ta" id="fb-msg" maxlength="500" rows="5" placeholder="例：〇〇の画面で△△が見切れます／△△の機能がほしい など"></textarea>
  <p class="fb-res" id="fb-res" role="status" aria-live="polite"></p>
  <button type="button" class="fb-send" id="fb-send">送信する</button>
  <p class="fb-note">※ 送信するのは種別・本文・（登録済みの場合のみ）カード名義だけです。連絡先などの個人情報は入力しないでください。</p>
</div>
'''
FEEDBACK_HTML = (FEEDBACK_HTML.replace('@@FBCHAT@@', FB_CHAT_IC).replace('@@FBCLOSE@@', _svg('<path d="M5.5 5.5l13 13M18.5 5.5l-13 13"/>')))
assert _gl_anchor in t
t = t.replace(_gl_anchor, FEEDBACK_HTML + '\n' + _gl_anchor, 1)

# 10) remaining generic emoji -> original champagne-gold SVG icons
t = t.replace('\ufe0f', '')
for _e, _s in EMOJI_MAP.items():
    t = t.replace(_e, _s)
_emoji_left = re.findall(r'[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\u2300-\u23FF]', t)
print('emoji left in template_all.html:', len(_emoji_left), ''.join(sorted(set(_emoji_left))))

# 11) スマホでの文字サイズ全体底上げ（本文14px前後・最小補助ラベルでも11〜12px以上）
#   - 9px未満の極小文字を 11px 〜 に、11〜14px 台は一段上へ。15.5px以上は据え置き。
FONT_BUMP = [
    (8.4, 11.0), (9.4, 11.5), (10.4, 12.0), (11.4, 12.5),
    (12.4, 13.0), (13.4, 14.0), (14.4, 14.5), (15.4, 15.5),
]

def _bump_font(m):
    v = float(m.group(1))
    nv = v
    for hi, to in FONT_BUMP:
        if v <= hi + 1e-6:
            nv = to
            break
    s = ('%d' % nv) if abs(nv - round(nv)) < 1e-6 else ('%.1f' % nv)
    return 'font-size:' + s + 'px'

t, _n_bump = re.subn(r'font-size\s*:\s*([0-9]+(?:\.[0-9]+)?)px', _bump_font, t)
print('font-size bumped:', _n_bump)

# 11.5) 文字底上げ後の 390px/360px はみ出し調整（ここは bump 後の実サイズで直接指定）
post_css = '''
/* ---------- font-boost follow-up: はみ出し調整 ---------- */
@media (max-width:389.98px){
  .vip-kicker{letter-spacing:.05em;font-size:11px}
}
@media (max-width:374.98px){
  .rk-me-nick{font-size:12.5px}
  .rpill{padding:4px 5px;gap:3px}
  .rpill .rp-name{gap:2px;font-size:13px}
  .rp-badge{padding:0 4px;font-size:10.5px}
  .rpill .rp-time{font-size:12px}
  .rpill .rp-r{font-size:12px}
}
@media (min-width:640px){
  .pick-label{width:5.4em}
}
/* ?（遊び方）ボタンのタップ判定拡大（44px以上・透明ヒットエリア＋前面化） */
.vip-mini-guide{position:relative;z-index:4;touch-action:manipulation}
.vip-mini-guide::after{content:"";position:absolute;left:-4px;right:-4px;top:-7px;bottom:-7px;border-radius:999px}
.vip-mini-rank,.vip-chip,.topbar-bal{position:relative;z-index:3;touch-action:manipulation}
/* 水面データ: 文字底上げ後のラベル列幅調整 */
.wg-tech-row{grid-template-columns:76px minmax(0,1fr) 46px}
/* ヒーロー金箔スタンプと重ならないよう、狭幅ではブランド行を少し詰める */
@media (max-width:429.98px){.hero .hero-brand{font-size:9px;letter-spacing:.04em}}

/* ---------- 確定結果バー（確定 1-3-4 ／ 3連単 750円）: どの払戻金額・決まり手でも常に1行・同じ高さ（390px幅） ---------- */
.rc-result{flex-wrap:nowrap;gap:2px;row-gap:0;padding:5px 6px;border-radius:11px;font-size:12px;min-height:38px}
.rc-result .rr-kon{font-size:10.5px;padding:2px 5px;letter-spacing:.04em;line-height:1.5}
.rc-result .rr-order .boat.xs{width:24px;height:24px;font-size:15px;border-radius:6px}
.rc-result .rr-dash{font-size:12px;margin:0 1px}
.rc-result .rr-slash{font-size:12px}
.rc-result .rr-g{font-size:10.5px}
.rc-result .rr-pay{font-size:15.5px;line-height:1.15}
.rc-result .rr-pay small{font-size:10.5px}
.rc-result .rr-hit{display:inline-flex;align-items:center;justify-content:center;gap:2px;font-size:11px;padding:2px 5px;line-height:1.4;white-space:nowrap}
.rc-result .rr-hit .ic{width:1.15em;height:1.15em}
.rc-result .rr-kimari{font-size:9px;padding:1px 3px}
.rc-result .rr-cxl-tx{font-size:12px}
/* 金額が極端に長い時（7桁超など）だけ一段詰める（JS: rcFitBars が scrollWidth>clientWidth の時 .is-tight を付与。高さは min-height で同じ） */
.rc-result.is-tight{gap:1px;padding:4px 4px}
.rc-result.is-tight .rr-kon{font-size:9.5px;padding:1px 4px}
.rc-result.is-tight .rr-order .boat.xs{width:22px;height:22px;font-size:13.5px}
.rc-result.is-tight .rr-dash{font-size:11px;margin:0 .5px}
.rc-result.is-tight .rr-slash{font-size:11px}
.rc-result.is-tight .rr-g{font-size:9.5px}
.rc-result.is-tight .rr-pay{font-size:13.5px}
.rc-result.is-tight .rr-pay small{font-size:9.5px}
.rc-result.is-tight .rr-hit{font-size:10px;padding:1px 5px 1px 4px;gap:1px}
.rc-result.is-tight .rr-kimari{font-size:8px;padding:1px 3px}
@media (max-width:389.98px){
  .rc-result{gap:2px;padding:4px 5px;min-height:36px}
  .rc-result .rr-kon{font-size:10px;padding:2px 4px}
  .rc-result .rr-order .boat.xs{width:23px;height:23px;font-size:14px;border-radius:6px}
  .rc-result .rr-dash{font-size:11px;margin:0 .5px}
  .rc-result .rr-slash{font-size:11px}
  .rc-result .rr-g{font-size:10px}
  .rc-result .rr-pay{font-size:14.5px}
  .rc-result .rr-pay small{font-size:10px}
  .rc-result .rr-hit{font-size:10.5px;padding:2px 4px;gap:1px}
  .rc-result .rr-hit .ic{width:1.1em;height:1.1em}
  .rc-result .rr-kimari{font-size:8.5px;padding:1px 3px}
  .rc-result .rr-cxl-tx{font-size:11.5px}
  .rc-result.is-tight{gap:1px;padding:4px 4px}
  .rc-result.is-tight .rr-kon{font-size:9px;padding:1px 3px}
  .rc-result.is-tight .rr-order .boat.xs{width:21px;height:21px;font-size:13px}
  .rc-result.is-tight .rr-pay{font-size:13px}
  .rc-result.is-tight .rr-hit{font-size:9.5px;padding:1px 4px}
  .rc-result.is-tight .rr-g,.rc-result.is-tight .rr-slash,.rc-result.is-tight .rr-dash{font-size:10px}
}
@media (min-width:640px){
  .rc-result{gap:6px;padding:6px 10px;min-height:44px;font-size:13px}
  .rc-result .rr-kon{font-size:13px;padding:2px 9px}
  .rc-result .rr-order .boat.xs{width:30px;height:30px;font-size:18px;border-radius:7px}
  .rc-result .rr-dash{font-size:15px;margin:0 2px}
  .rc-result .rr-slash{font-size:14px}
  .rc-result .rr-g{font-size:13px}
  .rc-result .rr-pay{font-size:20px}
  .rc-result .rr-pay small{font-size:13px}
  .rc-result .rr-hit{font-size:13.5px;padding:3px 9px}
  .rc-result .rr-hit .ic{width:1.25em;height:1.25em}
  .rc-result .rr-kimari{font-size:11px;padding:1px 7px}
  .rc-result .rr-cxl-tx{font-size:13px}
}

/* ---------- ピルの結果バッジ: 的中（金文字のピル）／不的中（控えめなグレー）／中止 ---------- */
/* 厳選10レース即ジャンプ（.rpill）: バッジは右端の時刻のすぐ左・右寄せで縦一列に揃える */
.rpill{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:center;column-gap:5px;row-gap:0;min-height:54px;align-content:center}
.rpill .rp-main{grid-column:1;grid-row:1;min-width:0}
.rpill .rp-time{grid-column:2;grid-row:1 / span 2;align-self:center}
.rpill .rp-res{grid-column:1;grid-row:2;justify-self:end;display:inline-flex;align-items:center;justify-content:center;min-height:19px;padding:0 8px;margin-top:1px;border-radius:999px;font-family:var(--sans);font-size:12px;font-weight:700;line-height:1.55;letter-spacing:.03em;white-space:nowrap;pointer-events:none;background:none;border:0}
.rpill .rp-res.is-wait{background:none;border:0;padding:0}
.rpill .rp-res.is-hit{color:#FFE08A;background:linear-gradient(180deg,rgba(64,50,16,.96),rgba(22,17,7,.98));border:1px solid #F5D77F;box-shadow:0 0 9px rgba(245,215,127,.55),inset 0 1px 0 rgba(255,240,184,.35);text-shadow:0 1px 3px rgba(0,0,0,.5)}
.rpill .rp-res.is-miss{color:#C9CCD6;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.2)}
.rpill .rp-res.is-cxl{color:#FFC9CE;background:linear-gradient(135deg,#8A3B48 0%,#5C2630 55%,#7C3340 100%);border:1px solid rgba(240,168,176,.42)}
.rpill.is-active .rp-res.is-hit{color:#1a1405;background:linear-gradient(135deg,#FFF6D8,#F5D77F);border-color:#8a6d1f;box-shadow:none;text-shadow:none}
.rpill.is-active .rp-res.is-miss{color:#C9CCD6;background:rgba(255,255,255,.08);border-color:rgba(255,255,255,.24)}
/* 1R〜12Rピル（.r12b）: 確定Rは時刻の代わりに2行目へ「的中／不的中／中止」を表示 */
.r12b .r12-res{display:inline-flex;align-items:center;justify-content:center;min-height:18px;padding:0 5px;margin:1px 0 0;border-radius:999px;font-family:var(--sans);font-size:12px;font-weight:700;line-height:1.5;letter-spacing:.02em;white-space:nowrap;pointer-events:none;position:static;top:auto;vertical-align:baseline;filter:none}
.r12b .r12-res.is-hit{color:#FFE08A;background:linear-gradient(180deg,rgba(64,50,16,.96),rgba(22,17,7,.98));border:1px solid #F5D77F;box-shadow:0 0 8px rgba(245,215,127,.5),inset 0 1px 0 rgba(255,240,184,.32);filter:none}
.r12b .r12-res.is-miss{color:#C9CCD6;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.2);filter:none}
.r12b .r12-res.is-cxl{color:#FFC9CE;background:linear-gradient(135deg,#8A3B48 0%,#5C2630 55%,#7C3340 100%);border:1px solid rgba(240,168,176,.42);filter:none}
.r12b.is-active .r12-res.is-hit{color:#1a1405;background:linear-gradient(135deg,#FFF6D8,#F5D77F);border-color:#8a6d1f;box-shadow:none;text-shadow:none}
.r12b.is-active .r12-res.is-miss{color:#1b1404;background:rgba(27,20,4,.14);border-color:rgba(27,20,4,.36)}
.r12b.is-active .r12-res.is-cxl{color:#2a0d12;background:linear-gradient(135deg,#F5CDD2,#D98F9B);border-color:rgba(42,13,18,.25)}
.r12b .r12-res.is-hit{font-weight:800}

/* ---------- 戻るピル（おすすめ／無料予想／VIPルームへワンタップで戻る） ---------- */
.back-pill{position:fixed;left:12px;bottom:calc(16px + env(safe-area-inset-bottom,0px));z-index:85;display:inline-flex;align-items:center;gap:6px;min-height:46px;padding:8px 15px 8px 11px;border-radius:999px;border:1px solid rgba(245,215,127,.78);background:linear-gradient(180deg,rgba(48,40,17,.97),rgba(12,11,8,.98));color:#FFE9A8;font-family:var(--sans);font-size:14px;font-weight:700;letter-spacing:.02em;box-shadow:0 10px 26px rgba(0,0,0,.6),0 0 18px rgba(212,175,55,.28),inset 0 1px 0 rgba(255,240,184,.28);white-space:nowrap;touch-action:manipulation;max-width:calc(100vw - 24px)}
.back-pill .ic{width:1.25em;height:1.25em;color:#FFD766;flex-shrink:0}
.back-pill:active{transform:scale(.97)}
@media (min-width:760px){.back-pill{left:24px;bottom:24px}}
/* VIPルーム: レースデータを見るボタン */
.vr-see{display:inline-flex;align-items:center;gap:4px;min-height:34px;margin-top:3px;padding:3px 10px;border-radius:999px;border:1px solid var(--line-2);background:rgba(212,175,55,.08);color:var(--gold-pale);font-size:13px;font-weight:700;white-space:nowrap;touch-action:manipulation;align-self:flex-start}
.vr-see .ic{width:1.15em;height:1.15em;color:#FFD766;flex-shrink:0}

/* ================================================================ */
/* VIPルームをラグジュアリーラウンジ化（漆黒×シャンパンゴールド）            */
/* ラジアルグロー・斜めヘアライン・極細金枠・白銀光沢バッジ・ラウンジ風バナー */
/* ================================================================ */
#panel-vip{position:relative;isolation:isolate;padding-bottom:14px}
#panel-vip::before{content:"";position:absolute;left:-4px;right:-4px;top:-8px;bottom:-12px;z-index:-2;pointer-events:none;border-radius:20px;
  background:
    radial-gradient(420px 230px at 8% -6%, rgba(245,215,127,.18), transparent 62%),
    radial-gradient(520px 320px at 106% 4%, rgba(212,175,55,.13), transparent 60%),
    radial-gradient(460px 380px at 50% 108%, rgba(212,175,55,.09), transparent 65%),
    linear-gradient(180deg,#0b0c12 0%,#07080c 52%,#0a0a0d 100%);
  box-shadow:0 0 0 1px rgba(212,175,55,.22),0 18px 44px rgba(0,0,0,.45)}
#panel-vip::after{content:"";position:absolute;left:-4px;right:-4px;top:-8px;bottom:-12px;z-index:-1;pointer-events:none;border-radius:20px;opacity:.55;
  background-image:repeating-linear-gradient(135deg, rgba(245,215,127,.085) 0 1px, transparent 1px 9px);
  -webkit-mask-image:radial-gradient(115% 82% at 50% 0%, #000 0%, rgba(0,0,0,.35) 55%, transparent 92%);
  mask-image:radial-gradient(115% 82% at 50% 0%, #000 0%, rgba(0,0,0,.35) 55%, transparent 92%)}
#panel-vip .blk-head,#panel-vip .vr-rooms,#panel-vip .vr-room-head,#panel-vip .vr-actions,#panel-vip .vr-status,#panel-vip .vr-list,#panel-vip .vr-empty,#panel-vip .vr-note{position:relative;z-index:1}
#panel-vip .blk-title{letter-spacing:.06em}

/* 高級ラウンジ風ヘッダーバナー */
.vr-lead{padding:13px 14px 13px 62px;border:1px solid transparent;border-radius:16px;gap:1px;
  background:linear-gradient(180deg,rgba(26,22,12,.97),rgba(9,9,13,.985)) padding-box,linear-gradient(135deg,#FFF3C4 0%,#D4AF37 24%,#6B5418 50%,#F5D77F 76%,#D4AF37 100%) border-box;
  box-shadow:0 12px 30px rgba(0,0,0,.5),0 0 26px rgba(212,175,55,.16),inset 0 1px 0 rgba(255,240,184,.16);overflow:hidden;position:relative}
.vr-lead::before{display:none}
.vr-lead::after{content:"";position:absolute;inset:0;pointer-events:none;
  background:radial-gradient(240px 130px at 0% 0%, rgba(245,215,127,.22), transparent 66%),repeating-linear-gradient(135deg, rgba(245,215,127,.08) 0 1px, transparent 1px 10px)}
.vr-lead > *{position:relative;z-index:1}
.vr-crest{position:absolute !important;left:13px;top:50%;transform:translateY(-50%);width:38px;height:38px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;color:#FFE08A;
  background:radial-gradient(circle at 35% 30%,#2e2613 0%,#0b0a08 72%);box-shadow:0 0 0 1px #D4AF37,0 0 0 3px rgba(212,175,55,.22),0 0 16px rgba(245,200,90,.38),inset 0 1px 0 rgba(255,240,184,.3);z-index:2}
.vr-crest .ic{width:20px;height:20px;color:#FFD766;filter:drop-shadow(0 0 4px rgba(245,215,127,.6))}
.vr-lead-k{display:block;font-family:var(--num);font-size:12px;letter-spacing:.18em;color:#E6C766;line-height:1.5;text-shadow:0 0 10px rgba(245,200,90,.35)}
.vr-lead-b{font-size:15.5px;letter-spacing:.05em;background:linear-gradient(180deg,#FFF6D8 0%,#F5D77F 48%,#CDA637 100%);-webkit-background-clip:text;background-clip:text;color:transparent}
.vr-lead-s{color:#C9C3B2;font-size:13px;line-height:1.6}

/* 部屋切替チップ: 漆黒ラッカー＋斜めヘアライン＋極細金枠 */
.vr-room{position:relative;border:1px solid transparent;border-radius:12px;overflow:hidden;
  background:linear-gradient(180deg,rgba(24,22,16,.94),rgba(8,9,13,.97)) padding-box,linear-gradient(135deg,rgba(212,175,55,.48),rgba(255,255,255,.07) 45%,rgba(212,175,55,.32)) border-box;
  box-shadow:0 4px 12px rgba(0,0,0,.35),inset 0 1px 0 rgba(255,240,184,.07)}
.vr-room::after{content:"";position:absolute;inset:0;pointer-events:none;background:repeating-linear-gradient(135deg,rgba(245,215,127,.06) 0 1px,transparent 1px 8px)}
.vr-room > *{position:relative;z-index:1}
.vr-room.is-active{border-color:transparent;background:linear-gradient(180deg,rgba(60,48,18,.95),rgba(14,12,8,.985)) padding-box,linear-gradient(135deg,#FFF6D8,#D4AF37 45%,#F5D77F 75%,#8a6d1f) border-box;box-shadow:0 0 0 1px rgba(255,224,138,.3),0 6px 20px rgba(212,175,55,.28),0 0 18px rgba(245,200,90,.2),inset 0 1px 0 rgba(255,240,184,.35)}

/* ルームヘッダー: 極細金グラデ枠＋ラジアルグロー */
.vr-room-head{position:relative;border:1px solid transparent;border-radius:16px;padding:11px 12px 10px;overflow:hidden;
  background:linear-gradient(180deg,rgba(22,20,13,.96),rgba(9,10,14,.985)) padding-box,linear-gradient(135deg,rgba(245,215,127,.9),rgba(107,84,24,.5) 40%,rgba(245,215,127,.78) 72%,rgba(107,84,24,.55)) border-box;
  box-shadow:0 10px 26px rgba(0,0,0,.45),0 0 22px rgba(212,175,55,.12),inset 0 1px 0 rgba(255,240,184,.12)}
.vr-room-head::after{content:"";position:absolute;inset:0;pointer-events:none;background:radial-gradient(280px 130px at 100% 0%,rgba(245,215,127,.14),transparent 65%),repeating-linear-gradient(135deg,rgba(245,215,127,.055) 0 1px,transparent 1px 9px)}
.vr-room-head > *{position:relative;z-index:1}
.vr-head-title b{background:linear-gradient(180deg,#FFF8E2 0%,#F5D77F 52%,#CDA637 100%);-webkit-background-clip:text;background-clip:text;color:transparent}
.vr-head-title span{text-shadow:0 0 12px rgba(245,200,90,.35)}
.vr-see{border:1px solid transparent;background:linear-gradient(180deg,rgba(36,30,14,.9),rgba(12,11,8,.95)) padding-box,linear-gradient(135deg,rgba(245,215,127,.8),rgba(107,84,24,.5) 50%,rgba(245,215,127,.65)) border-box;box-shadow:0 3px 10px rgba(0,0,0,.35),inset 0 1px 0 rgba(255,240,184,.12)}

/* 投稿カード: 極細金枠＋斜めヘアライン＋グロー、的中はシャンパンゴールドの輝き */
.vr-card{position:relative;border:1px solid transparent;border-radius:16px;
  background:linear-gradient(180deg,rgba(21,20,17,.96),rgba(8,9,13,.985)) padding-box,linear-gradient(135deg,rgba(245,215,127,.55),rgba(107,84,24,.38) 40%,rgba(212,175,55,.3) 70%,rgba(245,215,127,.46)) border-box;
  box-shadow:0 10px 26px rgba(0,0,0,.46),0 0 18px rgba(212,175,55,.07),inset 0 1px 0 rgba(255,240,184,.09)}
.vr-card::before{content:"";position:absolute;inset:0;pointer-events:none;border-radius:15px;background:repeating-linear-gradient(135deg,rgba(245,215,127,.05) 0 1px,transparent 1px 10px);-webkit-mask-image:linear-gradient(180deg,#000 0%,transparent 72%);mask-image:linear-gradient(180deg,#000 0%,transparent 72%)}
.vr-card.is-mine{border-color:transparent;background:linear-gradient(180deg,rgba(26,23,14,.96),rgba(9,9,13,.985)) padding-box,linear-gradient(135deg,rgba(251,231,173,.85),rgba(138,109,31,.55) 50%,rgba(245,215,127,.75)) border-box}
.vr-card.is-hit{border:1.5px solid transparent;background:linear-gradient(180deg,rgba(58,45,16,.97),rgba(13,11,8,.985)) padding-box,linear-gradient(120deg,#FFF6D8 0%,#E6C766 26%,#B88A20 50%,#F9E7AD 74%,#D4AF37 100%) border-box;box-shadow:0 0 0 1px rgba(245,215,127,.25),0 0 24px rgba(245,200,90,.42),0 10px 26px rgba(0,0,0,.4),inset 0 1px 0 rgba(255,255,255,.2)}
.vr-hit{background:linear-gradient(115deg,#FFF6D8 0%,#F7E3A1 22%,#D4AF37 46%,#FFF0BC 62%,#CDA637 82%,#F9E7AD 100%);overflow:hidden}
.vr-hit::after{content:"";position:absolute;inset:0;pointer-events:none;background:linear-gradient(110deg,transparent 30%,rgba(255,255,255,.75) 48%,transparent 62%);background-size:240% 100%}
.vr-hit > *{position:relative;z-index:1}

/* TOP10プラチナ投稿者の白銀光沢バッジ */
.vr-badge.is-plat{position:relative;overflow:hidden;color:#12151c;border:1px solid #FFFFFF;
  background:linear-gradient(115deg,#FFFFFF 0%,#EEF2F8 20%,#B9C2D0 44%,#FFFFFF 58%,#C6CEDA 80%,#F4F7FB 100%);
  box-shadow:0 0 12px rgba(220,230,245,.55),0 2px 8px rgba(0,0,0,.4),inset 0 1px 0 #FFFFFF,inset 0 -1px 0 rgba(120,130,150,.35)}
.vr-badge.is-plat::after{content:"";position:absolute;inset:0;pointer-events:none;background:linear-gradient(110deg,transparent 30%,rgba(255,255,255,.95) 48%,transparent 62%);background-size:240% 100%}
.vr-badge.is-plat .ic{position:relative;z-index:1;color:#7a5f17}
.vr-badge.is-plat{font-weight:800;text-shadow:0 1px 0 rgba(255,255,255,.7)}

/* 投稿ボタン・バッジの上品な輝き */
.vr-post-go{background:linear-gradient(115deg,#FFF1BE 0%,#F5D77F 24%,#D4AF37 48%,#FFF0BC 64%,#CDA637 84%,#F9E7AD 100%);position:relative;overflow:hidden}
.vr-empty{border:1px solid transparent;border-radius:16px;background:linear-gradient(180deg,rgba(16,15,12,.9),rgba(8,9,13,.95)) padding-box,linear-gradient(135deg,rgba(245,215,127,.5),rgba(107,84,24,.35) 50%,rgba(245,215,127,.42)) border-box;box-shadow:0 8px 22px rgba(0,0,0,.35),inset 0 0 26px rgba(212,175,55,.06)}
.vr-empty{font-family:var(--serif);letter-spacing:.05em;color:#E6C766}
@media (prefers-reduced-motion:reduce){.vr-card.is-hit,.vr-hit::after,.vr-badge.is-plat::after{animation:none}}
/* 投稿モーダルも極細金グラデ枠＋斜めヘアラインのラグジュアリー仕様に */
.vr-pop{border:1px solid transparent;background:linear-gradient(180deg,#1b160c 0%,#0b0c13 46%,#08090d 100%) padding-box,linear-gradient(135deg,#FFF3C4 0%,#D4AF37 28%,#6B5418 52%,#F5D77F 76%,#D4AF37 100%) border-box;box-shadow:0 24px 60px rgba(0,0,0,.72),0 0 34px rgba(212,175,55,.18),inset 0 1px 0 rgba(255,240,184,.12)}
.vr-pop::before{content:"";position:absolute;inset:0;pointer-events:none;border-radius:16px;background:radial-gradient(240px 140px at 100% 0%,rgba(245,215,127,.14),transparent 65%),repeating-linear-gradient(135deg,rgba(245,215,127,.05) 0 1px,transparent 1px 10px);-webkit-mask-image:linear-gradient(180deg,#000,transparent 55%);mask-image:linear-gradient(180deg,#000,transparent 55%)}
.vr-pop > *{position:relative;z-index:1}
.vr-pop-head{border-bottom:1px solid transparent;border-image:linear-gradient(90deg,transparent,rgba(245,215,127,.75) 20%,rgba(245,215,127,.75) 80%,transparent) 1}
.vr-pop-title{background:linear-gradient(180deg,#FFF6D8 0%,#F5D77F 52%,#CDA637 100%);-webkit-background-clip:text;background-clip:text;color:transparent}
.vr-pop-foot{border-top:1px solid transparent;border-image:linear-gradient(90deg,transparent,rgba(245,215,127,.6) 18%,rgba(245,215,127,.6) 82%,transparent) 1}
.vr-submit{background:linear-gradient(115deg,#FFF1BE 0%,#F5D77F 24%,#D4AF37 48%,#FFF0BC 64%,#CDA637 84%,#F9E7AD 100%)}
.vr-count b{text-shadow:0 0 10px rgba(245,200,90,.35)}
.vr-sec-h::before{content:"";width:5px;height:5px;border-radius:1px;transform:rotate(45deg);background:linear-gradient(135deg,#FFF6D8,#D4AF37);box-shadow:0 0 6px rgba(245,200,90,.6);flex-shrink:0;align-self:center}
'''
post_css += '''
/* ---------- メインタブ「PGcoin 収支・順位」: 1行で横に伸ばさず、タブ内で上下2段（上段=小さめゴールドのPGcoin／下段=収支・順位） ---------- */
.mtab.mtab-pgrank{gap:5px}
.mtab .mtab-2l{display:inline-flex;flex-direction:column;align-items:flex-start;justify-content:center;gap:1px;line-height:1;font-family:inherit;letter-spacing:0;white-space:nowrap;opacity:1}
.mtab .mtab-2l-top{font-family:var(--num);font-size:9.5px;font-weight:700;line-height:1;letter-spacing:.05em;color:#E8C766;opacity:1;text-shadow:0 0 6px rgba(245,200,90,.35)}
.mtab .mtab-2l-bot{font-size:12px;font-weight:700;line-height:1;letter-spacing:0;opacity:1}
.mtab.is-active .mtab-2l-top{color:#4a3708;text-shadow:none}
.mtab.is-active .mtab-2l-bot{color:#171204}
@media (max-width:389.98px){.mtab .mtab-2l-top{font-size:9px}.mtab .mtab-2l-bot{font-size:11.5px}}
@media (min-width:760px){.mtab .mtab-2l-top{font-size:10.5px}.mtab .mtab-2l-bot{font-size:14px}}
'''
post_css += '''
/* ---------- 軽量化（2026-12-26）: 画面外の重いリストは描画を遅延（content-visibility 非対応ブラウザは無視） ---------- */
.m-panel[data-panel="water"] > .wg-card{content-visibility:auto;contain-intrinsic-size:auto 620px}
.m-panel[data-panel="pick"] > .rr-block{content-visibility:auto;contain-intrinsic-size:auto 1400px}
'''

# ---------- 🚨 緊急・妙味レース（黒×赤ゴールドの緊急アラート枠・独自モデル期待値スコア200%超を自動検知） ----------
# 無限アニメ・backdrop-filter は使わない（2026-12-26 軽量化の基準を維持）
post_css += '''
.evr{position:relative;margin-top:6px;border-radius:14px;border:1px solid rgba(255,96,64,.55);padding:9px 8px 8px;background:radial-gradient(120% 100% at 50% -25%,rgba(255,86,60,.22),rgba(255,86,60,0) 62%),linear-gradient(180deg,rgba(38,12,10,.94),rgba(9,10,14,.98));box-shadow:0 10px 26px rgba(0,0,0,.42),inset 0 1px 0 rgba(255,190,150,.14);overflow:hidden}
.evr::before{content:"";position:absolute;left:0;right:0;top:0;height:2px;background:linear-gradient(90deg,transparent,#FF5A3C 18%,#F5D77F 50%,#FF5A3C 82%,transparent)}
.evr[hidden]{display:none}
.evr-head{display:flex;align-items:center;gap:7px;min-width:0}
.evr-siren{flex-shrink:0;display:inline-flex;align-items:center;justify-content:center;width:32px;height:32px;border-radius:10px;color:#FFF0DC;background:linear-gradient(160deg,#D93A22,#7C150B);box-shadow:0 0 0 1px rgba(255,190,150,.45),0 3px 12px rgba(217,58,34,.5)}
.evr-siren .ic{width:21px;height:21px}
.evr-ht{flex:1;min-width:0;display:flex;flex-direction:column;gap:0}
.evr-title{margin:0;font-family:var(--serif);font-weight:800;font-size:16.5px;line-height:1.25;letter-spacing:.06em;color:#FFE9BE;text-shadow:0 0 14px rgba(255,90,60,.55),0 1px 0 rgba(0,0,0,.6);white-space:nowrap}
.evr-kicker{font-size:11px;line-height:1.4;color:#FFC7A8;letter-spacing:.01em}
.evr-live{flex-shrink:0;font-family:var(--num);font-size:10.5px;font-weight:700;letter-spacing:.1em;color:#2A0B05;background:linear-gradient(135deg,#FFE9B0,#F5C766 45%,#EE5A2A);border-radius:5px;padding:1px 5px;line-height:1.5}
.evr-live[hidden]{display:none}
.evr-body{margin-top:7px}
.evr-wait,.evr-none{display:flex;align-items:flex-start;gap:7px;margin:0;padding:9px 9px;border-radius:10px;border:1px dashed rgba(255,140,100,.4);background:rgba(16,10,10,.62);color:#FFE0C8;font-size:12.5px;line-height:1.6}
.evr-wait b,.evr-none b{color:#FFE9BE}
.evr-wait-ic{flex-shrink:0;display:inline-flex;width:20px;height:20px;color:#FFB38A;margin-top:1px}
.evr-wait-ic .ic,.evr-none .ic{width:20px;height:20px}
.evr-none .ic{flex-shrink:0;color:#FFB38A;margin-top:1px}
.evr-list{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:7px}
.evr-card{position:relative;border-radius:12px;border:1px solid rgba(255,110,80,.42);background:linear-gradient(180deg,rgba(48,17,13,.9),rgba(12,12,16,.96));padding:7px 8px 8px;box-shadow:inset 0 1px 0 rgba(255,205,170,.08)}
.evr-card.is-closed{border-color:rgba(212,175,55,.3);background:linear-gradient(180deg,rgba(30,26,18,.9),rgba(10,11,15,.96))}
.evr-top{display:flex;align-items:baseline;gap:5px;flex-wrap:wrap;min-width:0}
.evr-no{flex-shrink:0;display:inline-flex;align-items:center;justify-content:center;min-width:20px;height:20px;padding:0 4px;border-radius:6px;font-family:var(--num);font-weight:700;font-size:12.5px;color:#2A0B05;background:linear-gradient(135deg,#FFE9B0,#F5C766 45%,#EE5A2A);align-self:center}
.evr-ven{font-family:var(--serif);font-weight:700;font-size:17px;line-height:1.2;color:#FFF3DA;letter-spacing:.03em}
.evr-r{font-family:var(--num);font-weight:700;font-size:16px;line-height:1.2;color:#FFE0A6}
.evr-time{display:inline-flex;align-items:center;gap:3px;font-family:var(--num);font-size:12.5px;color:#FFC9A6}
.evr-time .ic{width:13px;height:13px}
.evr-closed{margin-left:auto;font-size:11px;color:#B9B3A6;border:1px solid rgba(212,175,55,.35);border-radius:5px;padding:0 5px;line-height:1.6;white-space:nowrap}
.evr-main{display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-top:6px;min-width:0}
.evr-tklbl{font-size:12px;color:#FFB38A;letter-spacing:.02em;white-space:nowrap}
.evr-tk{display:inline-flex;align-items:center;gap:1px}
.evr-tk .tb{width:24px;height:24px;border-radius:6px;font-size:15px;box-shadow:inset 0 0 0 1px rgba(255,255,255,.22),0 2px 6px rgba(0,0,0,.45)}
.evr-dash{color:#FFB38A;font-weight:700;margin:0 1px}
.evr-evb{margin-left:auto;display:inline-flex;align-items:center;gap:4px;padding:3px 8px;border-radius:9px;background:linear-gradient(180deg,rgba(44,30,12,.92),rgba(16,12,8,.96));border:1px solid rgba(245,215,127,.55);color:#FFE9BE;box-shadow:0 2px 10px rgba(0,0,0,.3)}
.evr-evb em{font-style:normal;font-size:11.5px;font-weight:700;letter-spacing:.02em;white-space:nowrap;color:#FFD9A0}
.evr-stars{display:inline-flex;align-items:center;gap:0;line-height:1;white-space:nowrap}
.evr-st-on{color:#FFD766;font-size:15px;line-height:1;letter-spacing:.01em;text-shadow:0 0 8px rgba(255,215,102,.45)}
.evr-st-off{color:#8A8578;font-size:15px;line-height:1;letter-spacing:.01em}
.evr-meta{display:flex;flex-wrap:wrap;gap:4px 10px;margin-top:4px;font-size:12px;color:#FFD9C2;line-height:1.45}
.evr-meta b{font-family:var(--num);font-size:15px;color:#FFF3DA}
.evr-meta small{font-size:11px;margin-left:1px}
.evr-od b{color:#FFE9BE}
.evr-sub{margin-top:3px;font-size:11.5px;color:#FFC9A6;line-height:1.6}
.evr-sub em{font-style:normal;font-family:var(--num);font-weight:700;color:#FFE9BE}
.evr-sub .tb{width:19px;height:19px;font-size:12.5px;border-radius:5px}
.evr-res{display:flex;flex-wrap:wrap;align-items:center;gap:4px 8px;margin-top:6px}
.evr-res:empty{display:none}
.evr-res-badge{font-weight:800;font-size:12.5px;letter-spacing:.03em;padding:1px 7px;border-radius:6px;line-height:1.6}
.evr-res.is-hit .evr-res-badge{color:#1B1204;background:linear-gradient(115deg,#FFF1BE 0%,#F5D77F 30%,#D4AF37 55%,#FFF0BC 72%,#E0B84A 100%)}
.evr-res.is-miss .evr-res-badge{color:#D8D5CC;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.16)}
.evr-res.is-cxl .evr-res-badge{color:#FFB38A;background:rgba(255,120,80,.14);border:1px solid rgba(255,120,80,.4)}
.evr-res-ord{font-size:12px;color:#FFE9BE;display:inline-flex;align-items:center;gap:3px}
.evr-res-ord .tb{width:20px;height:20px;font-size:13px;border-radius:5px}
.evr-res-pay{font-size:12px;color:#FFE9BE}
.evr-res-pay b{font-family:var(--num);font-size:15px;color:#F5D77F}
.evr-res-pay small{font-size:11px}
.evr-res.is-manbari{padding:5px 6px;border-radius:9px;border:1px solid rgba(245,215,127,.65);background:linear-gradient(115deg,rgba(249,231,173,.2),rgba(212,175,55,.06))}
.evr-res.is-manbari .evr-res-badge{color:#1B1204;background:linear-gradient(115deg,#FFF6D8 0%,#F7E3A1 22%,#D4AF37 46%,#FFF0BC 62%,#CDA637 82%,#F9E7AD 100%)}
.evr-res.is-manbari .evr-res-pay b{color:#FFF1BE}
.evr-btns{display:grid;grid-template-columns:1fr;gap:5px;margin-top:7px}
.evr-btn{display:inline-flex;align-items:center;justify-content:center;gap:5px;width:100%;min-height:40px;border-radius:10px;padding:4px 8px;font-size:12.5px;font-weight:700;letter-spacing:.02em;line-height:1.3;text-align:center}
.evr-btn .ic{width:16px;height:16px;flex-shrink:0}
.evr-gobtn{border:1px solid rgba(245,215,127,.5);background:linear-gradient(135deg,rgba(245,215,127,.16),rgba(212,175,55,.04));color:#F9E9B8}
.evr-betbtn{border:1px solid transparent;color:#1B1204;background:linear-gradient(115deg,#FFF1BE 0%,#F5D77F 26%,#D4AF37 50%,#FFF0BC 66%,#E3BB50 86%,#F9E7AD 100%);box-shadow:0 3px 12px rgba(212,175,55,.28)}
.evr-btn:active{transform:scale(.985)}
.evr-btn[hidden]{display:none}
.evr-foot{margin:6px 0 0;font-size:11px;color:#C8A18E;line-height:1.5}
.evr-foot:empty{display:none}
.evr-note{margin:3px 0 0;font-size:11px;color:#9C8C86;line-height:1.6}
/* ---------- 2026-12-27 夜: 妙味目（30倍以上）＋本命（5点）＋妙味期待度プレート（★3〜★5）＋確定履歴の折りたたみ ---------- */
/* 2027-01-02: 妙味Rは「妙味2点のみ」（6R以降・予想確率12%以上の厳選レース）へ。本命5点（王道・穴・波乱）は廃止。 */
.evr-routes{margin-top:7px;gap:6px}
.evr .route{padding:7px 8px 8px;border-radius:11px}
.evr .route-head{display:flex;align-items:center;gap:5px;flex-wrap:wrap;min-width:0}
.evr .route-title{display:inline-flex;align-items:center;gap:3px;font-family:var(--serif);font-weight:700;font-size:13.5px;letter-spacing:.03em;color:var(--gold-pale);white-space:nowrap}
.evr .route-title .ic{width:15px;height:15px;flex-shrink:0}
.evr .route-pts{font-family:var(--num);font-size:11px;color:var(--gold-hi);margin-left:auto;white-space:nowrap}
.evr .route-desc{font-size:11px;color:var(--muted);line-height:1.5;margin:2px 0 0}
.route-miyo{border-color:rgba(255,120,80,.5);background:linear-gradient(180deg,rgba(64,22,14,.55),rgba(16,12,12,.82))}
.route-miyo .route-title{color:#FFE3C4}
.route-miyo .route-title .ic{color:#FF8A5B}
.evr .route-miyo .route-pts{color:#FFB38A;margin-left:0}
.route-miyo .tkt{background:linear-gradient(180deg,rgba(44,22,12,.97),rgba(12,11,11,.99)) padding-box,linear-gradient(135deg,#f3dc9b,#e0824a,#f3dc9b) border-box}
.evr .route-ana .tkt-odds{border-color:rgba(88,190,150,.45);color:#c9f5e2}
.evr .route-ana .tkt-odds small{color:#8fe3c0}
/* 妙味期待度プレート: VIPカードの LIVE RANK と同じ金属金枠＋ヘアライン＋斜めシマー光沢。右端固定（margin-left:auto） */
.evr-route-ev,.evr-tk-ev{position:relative;display:inline-flex;align-items:center;gap:3px;flex-shrink:0;margin-left:auto;overflow:hidden;white-space:nowrap;border-radius:7px;border:1px solid rgba(245,215,127,.92);background:repeating-linear-gradient(0deg,rgba(255,255,255,.055) 0 .6px,rgba(0,0,0,.17) .6px 1.8px),linear-gradient(180deg,#3b3323 0%,#191509 46%,#0a0906 100%);box-shadow:inset 0 1px 0 rgba(255,244,200,.5),inset 0 -1px 0 rgba(0,0,0,.8),0 1px 4px rgba(0,0,0,.55),0 0 9px rgba(245,205,80,.2);line-height:1.1}
.evr-route-ev{padding:2px 7px 2px 6px}
.evr-route-ev::after,.evr-tk-ev::after{content:"";position:absolute;top:-40%;bottom:-40%;left:-45%;width:34%;pointer-events:none;background:linear-gradient(105deg,rgba(255,255,255,0) 0%,rgba(255,240,180,.3) 40%,rgba(255,255,255,.8) 50%,rgba(255,240,180,.3) 60%,rgba(255,255,255,0) 100%);transform:skewX(-18deg);animation:evrPlateShine 4.8s ease-in-out infinite}
@keyframes evrPlateShine{0%,66%{transform:translateX(-160%) skewX(-18deg);opacity:0}70%{opacity:1}94%{opacity:.9}100%{transform:translateX(440%) skewX(-18deg);opacity:0}}
@media (prefers-reduced-motion:reduce){.evr-route-ev::after,.evr-tk-ev::after{animation:none;opacity:0}}
.evr-route-ev em,.evr-tk-ev em{font-style:normal;font-weight:800;letter-spacing:.03em;line-height:1.15;background:linear-gradient(180deg,#fffbe2 0%,#ffe9a0 30%,#f5d77f 54%,#d4a93c 74%,#fff0b8 100%);-webkit-background-clip:text;background-clip:text;color:#FFE9A0;-webkit-text-fill-color:transparent;filter:drop-shadow(0 1px 0 rgba(10,6,0,.92))}
.evr-route-ev em{font-size:11px}
.evr-route-ev .evr-st-on,.evr-route-ev .evr-st-off{font-size:14px}
.evr-route-ev .evr-st-on{color:#FFE08A;text-shadow:0 1px 1px rgba(0,0,0,.9),0 0 6px rgba(255,215,102,.35)}
.evr-route-ev .evr-st-off{color:rgba(255,236,196,.3)}
.evr-tk-ev .evr-st-on{color:#FFE08A;text-shadow:0 1px 1px rgba(0,0,0,.9)}
.evr-tk-ev .evr-st-off{color:rgba(255,236,196,.3)}
.evr .route .tickets{display:grid;grid-template-columns:1fr;gap:5px;margin-top:6px;padding:0;list-style:none}
.evr-tkt{flex-wrap:wrap;row-gap:3px;padding:6px 8px 6px 7px;gap:7px;cursor:default}
.evr-tkt .tkt-nums{gap:2px}
.evr-tkt .t-dash{font-size:13px;margin:0 1px}
.evr-tkt .tb{width:27px;height:27px;font-size:15px;border-radius:6px}
.evr-tkt .tkt-no{width:22px;height:22px;font-size:12.5px}
.evr-tkt .tkt-odds{font-size:14px;padding:1px 6px 1px 7px}
.evr-tkt .tkt-odds small{font-size:9.5px}
.evr-tkt-meta{flex:1 0 100%;display:flex;flex-wrap:wrap;align-items:center;gap:2px 6px;min-width:0;font-size:11.5px;color:#FFD9C2;line-height:1.4}
.evr-tk-pr{white-space:nowrap}
.evr-tk-pr b{font-family:var(--num);font-size:13px;color:#FFF3DA}
.evr-tk-ev{gap:3px;padding:1px 6px 1px 5px;border-radius:6px}
.evr-tk-ev em{font-size:10px}
.evr-tk-ev .evr-st-on,.evr-tk-ev .evr-st-off{font-size:12px}
.evr-rev{font-size:10.5px;font-weight:800;color:#2A0B05;background:linear-gradient(135deg,#FFE9B0,#F5C766);border-radius:4px;padding:0 4px;line-height:1.6;white-space:nowrap}
button.evr-hon-i{font-family:inherit;color:inherit;text-align:left;width:100%;appearance:none;-webkit-appearance:none;cursor:pointer;touch-action:manipulation}
button.evr-hon-i:active{transform:scale(.985)}
.evr-hon-i.is-static,.evr-hon-i.is-disabled,.evr-hon-i[disabled]{cursor:default;opacity:.92}
.evr-res-badge{display:inline-flex;align-items:center;gap:3px}
.evr-res-badge .ic{width:14px;height:14px;flex-shrink:0}
.evr-res.is-oudou .evr-res-badge{color:#1B1204;background:linear-gradient(115deg,#FFF6D8 0%,#F7E3A1 24%,#D4AF37 50%,#FFF0BC 70%,#E0B84A 100%)}
.evr-res.is-ana .evr-res-badge{color:#06210F;background:linear-gradient(115deg,#E9FFF0 0%,#A7F3C0 30%,#34D07A 55%,#B8F7CE 75%,#22A85E 100%)}
.evr-res.is-ana .evr-res-ord,.evr-res.is-ana .evr-res-pay{color:#C9F5D8}
.evr-res.is-ana .evr-res-pay b{color:#7DF0AA}
.evr-res.is-oudou.is-manbari .evr-res-badge{color:#1B1204;background:linear-gradient(115deg,#FFF6D8 0%,#F7E3A1 24%,#D4AF37 50%,#FFF0BC 70%,#E0B84A 100%)}
.evr-res.is-ana.is-manbari .evr-res-badge{color:#06210F;background:linear-gradient(115deg,#E9FFF0 0%,#A7F3C0 30%,#34D07A 55%,#B8F7CE 75%,#22A85E 100%)}
.evr-res.is-hit.is-manbari .evr-res-badge{color:#1B1204;background:linear-gradient(115deg,#FFF6D8 0%,#F7E3A1 22%,#D4AF37 46%,#FFF0BC 62%,#CDA637 82%,#F9E7AD 100%)}
.evr-res-mb{font-size:11px;font-weight:800;color:#1B1204;background:linear-gradient(115deg,#FFF1BE,#F5D77F 40%,#D4AF37);border-radius:5px;padding:1px 6px;line-height:1.6}
.evr-hist-btn{display:flex;align-items:center;gap:6px;width:100%;min-height:46px;padding:8px 10px;border-radius:11px;border:1px solid rgba(212,175,55,.45);background:linear-gradient(180deg,rgba(34,28,14,.92),rgba(12,12,16,.96));color:#F2DFAE;font-family:inherit;font-size:13px;font-weight:800;letter-spacing:.02em;line-height:1.3;text-align:left;cursor:pointer;touch-action:manipulation}
.evr-hist-btn:active{transform:scale(.99)}
.evr-hist-btn .evr-hist-ic .ic{width:17px;height:17px;display:block;color:#FFD766}
.evr-hist-btn .evr-hist-t{flex:1 1 auto;min-width:0}
.evr-hist-btn .evr-hist-t b{font-family:var(--num);font-size:15.5px;font-weight:800;color:#FFD75E;margin:0 2px}
.evr-hist-tri{flex-shrink:0;display:inline-flex;align-items:center;justify-content:center;width:22px;height:22px;color:#FFD766;transition:transform .16s ease}
.evr-hist-tri .ic{width:16px;height:16px;display:block}
.evr-hist-btn.is-open{border-color:rgba(245,215,127,.7);background:linear-gradient(180deg,rgba(48,38,16,.94),rgba(14,14,18,.98))}
.evr-hist-btn.is-open .evr-hist-tri{transform:rotate(180deg)}
.evr-hist-panel{margin-top:6px}
.evr-hist-panel[hidden]{display:none}
@media (min-width:640px){.evr-title{font-size:19px}.evr-ven{font-size:19px}.evr-btns{grid-template-columns:1fr 1fr}}
'''


# ---------- 2026-12-26: リアルタイム公式オッズ・6艇比較テーブル・公式外部リンク・投票照会の的中カード・確認モーダル ----------
# ※無限アニメ・backdrop-filter は使わない（軽量化の基準を維持）
post_css += r"""
/* ---------- レースカード ヘッダー直下の公式外部リンク（ライブを見る／展示・直前情報） ---------- */
.rc-extbar{display:grid;grid-template-columns:1fr 1fr;gap:5px;margin-top:6px}
.rc-xlink{display:inline-flex;align-items:center;justify-content:center;gap:5px;min-height:36px;padding:3px 6px;border-radius:9px;border:1px solid rgba(245,215,127,.42);background:linear-gradient(180deg,rgba(40,34,16,.86),rgba(14,15,22,.95));color:#FFE9A8;font-size:11.5px;font-weight:700;letter-spacing:.02em;line-height:1.3;white-space:nowrap;text-decoration:none;box-shadow:inset 0 1px 0 rgba(255,255,255,.08),0 2px 8px rgba(0,0,0,.3)}
.rc-xlink .ic{width:15px;height:15px;flex-shrink:0;color:#FFD766}
.rc-xlink .rc-extar{font-family:var(--num);font-size:11px;font-weight:700;color:var(--gold-hi);line-height:1}
.rc-xlink:active{transform:scale(.985)}
.rc-xlink.rc-xlive{border-color:rgba(255,138,110,.55);background:linear-gradient(180deg,rgba(62,28,20,.86),rgba(18,13,14,.95));color:#FFE1C8}
.rc-xlink.rc-xlive .ic{color:#FF8A6B}
@media (max-width:389.98px){.rc-xlink{font-size:11px;gap:4px;padding:3px 4px}}
@media (min-width:640px){.rc-extbar{max-width:420px}.rc-xlink{min-height:40px;font-size:13px}}

/* ---------- リアルタイム公式オッズ（/api/odds）: バーチャルベットの air パネル・VIPルーム投稿モーダル・確認モーダル ---------- */
/* 2026-12-26: ユーザー「ちっさすぎて滅」→ 買い目チップ一覧は1列・13.5px以上、倍率14.5px・見込コイン13px・注記12px以上に拡大 */
.rt-odds{margin-top:7px;border-radius:11px;border:1px solid rgba(245,215,127,.34);padding:8px 9px 9px;background:linear-gradient(180deg,rgba(28,25,14,.86),rgba(10,12,18,.95));box-shadow:inset 0 1px 0 rgba(255,255,255,.06),0 4px 12px rgba(0,0,0,.3);min-width:0}
.rt-odds[hidden]{display:none}
.rt-head{display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap}
.rt-title{display:inline-flex;align-items:center;gap:5px;font-size:13.5px;font-weight:700;color:var(--gold-pale);letter-spacing:.02em;line-height:1.3;min-width:0}
.rt-title .ic{width:15px;height:15px;flex-shrink:0;color:#FFD766}
.rt-upd{display:inline-flex;align-items:center;gap:2px;margin-left:4px;font-family:var(--num);font-size:12px;font-weight:600;color:var(--muted);white-space:nowrap}
.rt-upd .ic{width:12px;height:12px}
.rt-refresh{flex-shrink:0;display:inline-flex;align-items:center;gap:4px;min-height:36px;padding:4px 10px;border-radius:8px;border:1px solid rgba(245,215,127,.55);background:linear-gradient(135deg,rgba(245,215,127,.2),rgba(212,175,55,.06));color:#FFE9A8;font-size:12.5px;font-weight:700;line-height:1.25;white-space:nowrap;cursor:pointer}
.rt-refresh .ic{width:14px;height:14px;flex-shrink:0}
.rt-refresh:disabled,.rt-refresh.is-cool{opacity:.55;filter:saturate(.5);cursor:default}
.rt-hint{margin:3px 0 0;font-size:12px;color:var(--muted);line-height:1.5}
.rt-body{margin-top:6px;min-width:0}
.rt-msg{margin:0;font-size:13px;line-height:1.55;color:var(--ink-2);font-weight:600}
.rt-msg.is-err{color:#FF9AA5}
.rt-msg.is-pre{color:#FFD9A0}
.rt-msg.is-note{font-size:12px;font-weight:500;color:var(--muted);margin-top:4px}
.rt-msg .ic{width:15px;height:15px;vertical-align:-2px;margin-right:2px}
.rt-one,.rt-multi{display:flex;align-items:baseline;flex-wrap:wrap;gap:2px 5px;font-size:13px;line-height:1.5;color:var(--ink-2)}
.rt-k{color:var(--muted);font-size:12.5px;font-weight:700}
.rt-oddsv{font-family:var(--num);font-size:21px;font-weight:800;color:var(--gold-hi);letter-spacing:.01em;line-height:1.1}
.rt-pay{font-family:var(--num);font-size:18px;font-weight:800;color:#FFE9A8;line-height:1.1}
.rt-one small,.rt-multi small{font-family:var(--sans);font-size:12px;font-weight:700;color:var(--gold-hi);margin-left:1px}
.rt-arrow{margin:0 1px;color:var(--gold-hi);font-weight:700}
.rt-sep{margin:0 1px;color:var(--muted)}
.rt-amt{font-style:normal;font-size:12px;color:var(--muted);margin-left:2px;line-height:1.5}
.rt-list{display:grid;grid-template-columns:minmax(0,1fr);gap:4px;margin-top:6px}
.rt-li{display:flex;align-items:center;gap:6px;min-width:0;padding:5px 8px;border-radius:8px;border:1px solid rgba(255,255,255,.12);background:rgba(255,255,255,.045);font-family:var(--num);font-size:13.5px;line-height:1.25;color:var(--ink-2);white-space:nowrap}
.rt-li .tb{width:23px;height:23px;font-size:13px;border-radius:5px;flex-shrink:0}
.rt-li .rt-cmb{display:inline-flex;align-items:center;flex-shrink:0}
.rt-li .rt-cmb i{font-style:normal;color:var(--gold-hi);margin:0 1px;font-size:12.5px}
.rt-li .rt-o{font-weight:700;color:var(--gold-pale);font-size:14.5px;margin-left:auto;flex-shrink:0}
.rt-li em{font-style:normal;color:var(--ink-2);font-size:13px;font-weight:600;min-width:78px;text-align:right;flex-shrink:0}
.rt-more{font-size:12.5px;color:var(--muted);align-self:center}
@media (max-width:389.98px){.rt-title{font-size:13px}.rt-refresh{font-size:12px;padding:4px 8px}.rt-oddsv{font-size:20px}.rt-pay{font-size:17px}.rt-li{font-size:13px;padding:5px 6px}.rt-li em{font-size:13px;min-width:76px}}

/* ---------- 6艇比較テーブル（ヒートマップ〜今節成績: 1〜6号艇が縦6行で揃う出走表型の比較表） ---------- */
/* 2026-12-26: ユーザー「もじちっさいのあかんぞ」→ スマホ390pxで12px未満を作らない（ラベル・数値は13〜15px以上、サブでも12px以上） */
.cmp6-sec{display:flex;align-items:center;gap:5px;margin:9px 0 2px;font-size:13px;font-weight:700;color:var(--gold-pale);letter-spacing:.03em;line-height:1.35}
.cmp6-sec::before{content:"";width:5px;height:5px;border-radius:1px;transform:rotate(45deg);background:linear-gradient(135deg,#FFF6D8,#D4AF37);box-shadow:0 0 6px rgba(245,200,90,.6);flex-shrink:0}
.cmp6-wrap{margin-top:3px;border-radius:11px;border:1px solid rgba(245,215,127,.24);background:linear-gradient(180deg,rgba(18,22,34,.9),rgba(10,12,18,.95));box-shadow:0 4px 14px rgba(0,0,0,.32),inset 0 1px 0 rgba(255,255,255,.05);overflow-x:auto;-webkit-overflow-scrolling:touch;padding:2px}
.cmp6{width:100%;border-collapse:separate;border-spacing:2px 2px;table-layout:fixed}
.cmp6 col.cmp6-cb{width:100px}
.cmp6.kim-cmp col.cmp6-cb{width:100px}
.cmp6.is-wide{min-width:470px}
.cmp6 thead th{padding:5px 1px 3px;font-family:var(--sans);font-size:12px;font-weight:700;letter-spacing:-.01em;line-height:1.25;color:#D8C08A;text-align:center;white-space:normal;overflow-wrap:anywhere;word-break:break-word;background:transparent}
.cmp6 thead th.cmp6-hb{text-align:left;padding-left:4px;font-size:12px;color:var(--muted)}
.cmp6 tbody th{position:sticky;left:0;z-index:2;width:100px;text-align:left;padding:3px 2px 3px 2px;border-radius:8px;background:linear-gradient(90deg,rgba(13,15,23,.99),rgba(18,21,32,.96));box-shadow:inset 0 1px 0 rgba(255,255,255,.07),0 2px 6px rgba(0,0,0,.4)}
.cmp6-bwrap{display:flex;align-items:center;gap:4px;min-width:0}
.cmp6-btx{display:flex;flex-direction:column;min-width:0;flex:1}
.cmp6-b{flex-shrink:0;display:inline-flex;align-items:center;justify-content:center;width:26px;height:26px;border-radius:7px;font-family:var(--num);font-weight:800;font-size:15px;line-height:1;box-shadow:inset 0 1px 0 rgba(255,255,255,.34),inset 0 0 0 1px rgba(255,255,255,.14),inset 0 -3px 5px rgba(0,0,0,.2),0 2px 5px rgba(0,0,0,.45)}
.cmp6-b.b2{box-shadow:inset 0 1px 0 rgba(255,255,255,.22),inset 0 0 0 1px rgba(245,215,127,.6),inset 0 -3px 5px rgba(0,0,0,.3),0 2px 5px rgba(0,0,0,.45)}
.cmp6-nm{display:block;font-size:13px;font-weight:700;color:#F7F3E6;letter-spacing:.01em;line-height:1.25;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cmp6-sub{display:block;font-size:12px;color:var(--muted);line-height:1.3;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cmp6 td.cmp6-v{padding:5px 1px 5px;border-radius:6px;text-align:center;background:linear-gradient(180deg,rgba(255,255,255,.06) 0%,rgba(255,255,255,.018) 60%,rgba(0,0,0,.1) 100%);box-shadow:inset 0 1px 0 rgba(255,255,255,.06),0 2px 5px rgba(0,0,0,.38);min-width:0}
.cmp6 td.cmp6-v b{display:block;font-family:var(--num);font-weight:700;font-size:15px;line-height:1.25;letter-spacing:-.02em;color:#FBFAF4;white-space:nowrap}
.cmp6 td.cmp6-v.is-na{opacity:.5}
.cmp6 td.cmp6-v.is-na b{color:var(--muted-2)}
/* 4〜6位: 完全無色（旧ヒートマップの金・茶背景を消して黒カード地に統一。色を持つのは1〜3位のランキング色だけ） */
.cmp6 td.cmp6-v.h0:not(.r1):not(.r2):not(.r3),
.cmp6 td.cmp6-v.h1:not(.r1):not(.r2):not(.r3),
.cmp6 td.cmp6-v.h2:not(.r1):not(.r2):not(.r3),
.cmp6 td.cmp6-v.h3:not(.r1):not(.r2):not(.r3),
.cmp6 td.cmp6-v.h4:not(.r1):not(.r2):not(.r3),
.cmp6 td.cmp6-v.h5:not(.r1):not(.r2):not(.r3){background:linear-gradient(180deg,rgba(255,255,255,.06) 0%,rgba(255,255,255,.018) 60%,rgba(0,0,0,.1) 100%);box-shadow:inset 0 1px 0 rgba(255,255,255,.06),0 2px 5px rgba(0,0,0,.38)}
/* 1〜3位ハイライト（A改1: 1位=金枠1.5px+明るめ赤グラデ・数字クッキリ／2位=銀枠1px+薄青グラデ／3位=白枠1px+薄グレーグラデ・4〜6位=完全無色） */
.cmp6 td.cmp6-v.r1{background:linear-gradient(135deg,rgba(255,95,109,.30) 0%,rgba(255,118,130,.10) 65%,rgba(0,0,0,0) 100%);box-shadow:inset 0 0 0 1.5px #FFD75E,0 0 8px rgba(245,205,80,.24),0 2px 5px rgba(0,0,0,.45)}
.cmp6 td.cmp6-v.r1 b{color:#FFD95A;font-weight:800;text-shadow:0 1px 2px rgba(0,0,0,.65)}
.cmp6 td.cmp6-v.r2{background:linear-gradient(180deg,rgba(59,130,246,.13) 0%,rgba(59,130,246,.02) 100%);box-shadow:inset 0 0 0 1px #DCE4EF,0 2px 5px rgba(0,0,0,.45)}
.cmp6 td.cmp6-v.r2 b{color:#FFF3C4;font-weight:700;text-shadow:0 1px 1px rgba(0,0,0,.4)}
.cmp6 td.cmp6-v.r3{background:linear-gradient(180deg,rgba(226,232,240,.09) 0%,rgba(226,232,240,.015) 100%);box-shadow:inset 0 0 0 1px rgba(255,255,255,.36),0 2px 5px rgba(0,0,0,.45)}
.cmp6 td.cmp6-v.r3 b{color:#F2F3F6;font-weight:700;text-shadow:none}
/* 上位3位以外のセルは落ち着かせて、1位＞2位＞3位の階段を際立たせる */
.cmp6 td.cmp6-v:not(.r1):not(.r2):not(.r3):not(.is-na) b{color:#F2F0E8;font-weight:700}
/* 今節レース成績（6行のまま各行に結果チップを並べる） */
.cmp6-sr{margin-top:3px;display:flex;flex-direction:column;gap:2px}
.cmp6-srrow{display:grid;grid-template-columns:100px minmax(0,1fr);gap:4px;align-items:start;padding:3px 2px;border-radius:9px;border:1px solid rgba(255,255,255,.06);background:linear-gradient(180deg,rgba(20,24,36,.8),rgba(10,12,18,.9))}
.cmp6-srb{display:flex;align-items:center;gap:4px;min-width:0;padding-top:1px}
.cmp6-srnm{font-size:13px;font-weight:700;color:#F7F3E6;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cmp6-srlist{display:flex;flex-wrap:wrap;gap:2px 3px;min-width:0}
.cmp6-srchip{display:inline-flex;align-items:center;gap:2px;padding:2px 5px;border-radius:6px;border:1px solid rgba(255,255,255,.09);background:rgba(255,255,255,.04);font-family:var(--num);font-size:12.5px;line-height:1.45;color:var(--ink-2);white-space:nowrap}
.cmp6-srchip em{font-style:normal;font-size:12px;color:var(--muted)}
.cmp6-srchip small{font-size:12px;color:var(--muted)}
.cmp6-srchip i{font-style:normal;font-weight:700;color:var(--ink)}
.cmp6-srchip.is-top3{border-color:rgba(245,215,127,.38)}
.cmp6-srchip.is-top3 i{color:var(--gold-pale)}
.cmp6-srchip.is-win{border-color:rgba(245,215,127,.66);background:linear-gradient(135deg,rgba(245,215,127,.24),rgba(212,175,55,.08))}
.cmp6-srchip.is-win i{color:#FFE08A}
.cmp6-sr-none{font-size:12px;color:var(--muted)}
@media (max-width:389.98px){
  .cmp6 col.cmp6-cb,.cmp6 tbody th{width:96px}
  .cmp6.kim-cmp col.cmp6-cb,.cmp6.kim-cmp tbody th{width:98px}
  .cmp6 tbody th{padding:3px 1px 3px 1px}
  .cmp6-bwrap{gap:3px}
  .cmp6-b{width:24px;height:24px;font-size:14px}
  .cmp6-nm{font-size:13px}
  .cmp6-sub{font-size:12px}
  .cmp6 td.cmp6-v b{font-size:14px}
  .cmp6 thead th{font-size:12px}
  .cmp6-srrow{grid-template-columns:96px minmax(0,1fr)}
  .cmp6-srchip{font-size:12px;padding:2px 4px}
}
@media (min-width:640px){
  .cmp6 col.cmp6-cb,.cmp6 tbody th{width:112px}
  .cmp6 thead th{font-size:12.5px}
  .cmp6-nm{font-size:13.5px}
  .cmp6-sub{font-size:12px}
  .cmp6 td.cmp6-v b{font-size:16.5px}
  .cmp6-srrow{grid-template-columns:112px minmax(0,1fr)}
  .cmp6-srnm{font-size:13px}
  .cmp6-srchip{font-size:12.5px}
}

/* ---------- コース別決まり手: 1コース（イン）専用サマリカード ---------- */
.kim-c1{position:relative;margin-top:4px;border-radius:14px;padding:10px 10px 9px;border:1.5px solid transparent;background:linear-gradient(165deg,rgba(52,42,16,.95) 0%,rgba(22,19,11,.97) 44%,rgba(10,12,18,.99) 100%) padding-box,linear-gradient(135deg,#FFF6D8 0%,#E6C766 26%,#A8862B 52%,#F5D77F 76%,#D4AF37 100%) border-box;box-shadow:0 0 20px rgba(212,175,55,.22),inset 0 1px 0 rgba(255,240,184,.18),0 6px 18px rgba(0,0,0,.45);overflow:hidden}
.kim-c1::before{content:"";position:absolute;inset:0;pointer-events:none;background:radial-gradient(180px 110px at 100% 0%,rgba(245,215,127,.20),transparent 70%)}
.kim-c1 > *{position:relative;z-index:1}
.kim-c1-head{display:flex;align-items:center;gap:7px;min-width:0}
.kim-c1-hinfo{display:flex;flex-direction:column;min-width:0;flex:1}
.kim-c1-nm{font-family:var(--serif);font-size:18px;font-weight:700;color:#FFF6D8;letter-spacing:.02em;line-height:1.25;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;text-shadow:0 1px 3px rgba(0,0,0,.6)}
.kim-c1-sub{font-size:12.5px;font-weight:700;color:var(--gold-pale);line-height:1.35;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.kim-c1-pill{flex-shrink:0;display:inline-flex;align-items:center;justify-content:center;padding:3px 9px;border-radius:999px;font-family:var(--num);font-size:13px;font-weight:800;letter-spacing:.04em;color:#1b1404;background:linear-gradient(135deg,#FFF1BE 0%,#F5D77F 45%,#D4AF37 100%);box-shadow:0 2px 8px rgba(212,175,55,.35),inset 0 1px 0 rgba(255,255,255,.5)}
.kim-c1-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:5px;margin-top:9px}
.kim-c1-cell{display:flex;flex-direction:column;align-items:flex-start;gap:2px;padding:7px 9px 8px;border-radius:10px;border:1px solid rgba(245,215,127,.22);background:linear-gradient(180deg,rgba(255,255,255,.075) 0%,rgba(255,255,255,.02) 100%);box-shadow:inset 0 1px 0 rgba(255,255,255,.08),0 2px 5px rgba(0,0,0,.32);min-width:0}
.kim-c1-cell em{font-style:normal;font-size:12.5px;font-weight:700;color:var(--gold-pale);line-height:1.3;white-space:nowrap}
.kim-c1-cell b{font-family:var(--num);font-size:22px;font-weight:800;color:#FBFAF4;line-height:1.1;letter-spacing:-.01em;white-space:nowrap}
.kim-c1-cell b small{font-family:var(--sans);font-size:12.5px;font-weight:700;color:var(--gold-hi);margin-left:1px}
.kim-c1-cell.is-key{border-color:rgba(245,215,127,.62);background:linear-gradient(135deg,rgba(245,215,127,.20) 0%,rgba(212,175,55,.05) 100%);box-shadow:inset 0 0 0 1px rgba(255,243,196,.22),0 0 10px rgba(245,205,80,.14)}
.kim-c1-cell.is-key b{color:#FFE08A;text-shadow:0 1px 2px rgba(0,0,0,.55)}
.kim-c1-foot{margin:7px 1px 0;font-size:12px;line-height:1.55;color:var(--ink-2);font-weight:600}
.kim-c1-empty{margin:8px 1px 0;font-size:13px;line-height:1.6;color:var(--muted)}
.kim-c1.is-empty{padding-bottom:10px}
@media (min-width:430px){
  .kim-c1-grid{grid-template-columns:repeat(3,minmax(0,1fr))}
}

/* ---------- 投票照会: 的中カード刷新（VIPルームの的中カードと同じ漆黒×金）＋確定結果・確定オッズ強調ボックス ---------- */
.rb-item.rb-hitlux{position:relative;overflow:hidden;border:1.5px solid transparent;background:linear-gradient(180deg,rgba(52,41,14,.95),rgba(16,14,9,.98)) padding-box,linear-gradient(120deg,#FFF6D8 0%,#E6C766 26%,#B88A20 50%,#F9E7AD 74%,#D4AF37 100%) border-box;box-shadow:0 0 0 1px rgba(255,224,138,.35),0 0 22px rgba(245,200,90,.34),0 6px 18px rgba(0,0,0,.35)}
.rb-item.rb-hitlux::after{content:"";position:absolute;inset:0;pointer-events:none;background:radial-gradient(120% 70% at 50% 0%,rgba(255,224,138,.18),transparent 60%)}
.rb-item.rb-hitlux > *{position:relative;z-index:1}
.rb-hitbar{display:flex;align-items:center;justify-content:space-between;gap:6px;margin:-1px -1px 7px;padding:6px 9px;border-radius:10px;font-weight:700;color:#1b1404;background:linear-gradient(135deg,#FFF1BE 0%,#F5D77F 38%,#D4AF37 72%,#F9E9B8 100%);box-shadow:0 4px 14px rgba(245,200,90,.38)}
.rb-hitbar .rb-tag.is-hit{display:inline-flex;align-items:center;gap:3px;padding:0;border:0!important;background:none!important;box-shadow:none!important;color:#1b1404!important;font-family:var(--serif);font-size:16px;font-weight:800;letter-spacing:.06em;line-height:1.2;white-space:nowrap;overflow:visible}
.rb-hitbar .rb-tag.is-hit::after{display:none}
.rb-hitbar .rb-tag.is-hit .ic{width:1.15em;height:1.15em;display:block;flex-shrink:0}
.rb-hitbar .rb-pl{font-size:15px}
.rb-hitbar .rb-pl.is-plus{color:#10331e}
.rb-item.rb-trigami.rb-hitlux{border-color:rgba(255,138,150,.55);background:linear-gradient(180deg,rgba(46,22,26,.95),rgba(14,12,16,.98));box-shadow:0 0 0 1px rgba(255,138,150,.28),0 0 16px rgba(255,120,130,.2),0 6px 18px rgba(0,0,0,.35)}
.rb-item.rb-trigami.rb-hitlux::after{background:radial-gradient(120% 70% at 50% 0%,rgba(255,138,150,.14),transparent 60%)}
.rb-item.rb-trigami .rb-hitbar{color:#FFE4E6;background:linear-gradient(135deg,rgba(120,40,48,.9),rgba(52,22,28,.95));box-shadow:none;border:1px solid rgba(255,138,150,.45)}
.rb-item.rb-trigami .rb-hitbar .rb-tag.is-trigami{display:inline-flex;align-items:center;gap:3px;padding:0;border:0!important;background:none!important;box-shadow:none!important;color:#FFD9DC!important;font-family:var(--serif);font-size:14.5px;font-weight:800;letter-spacing:.04em;line-height:1.2;white-space:nowrap;overflow:visible}
.rb-item.rb-trigami .rb-hitbar .rb-tag.is-trigami::after{display:none}
.rb-item.rb-trigami .rb-hitbar .rb-tag.is-trigami .ic{width:1.15em;height:1.15em;display:block;flex-shrink:0;color:#FFB3BA}
.rb-item.rb-trigami .rb-hitbar .rb-pl.is-minus{color:#FF6B7A}
.rb-resbox{display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap;margin-top:7px;padding:7px 9px;border-radius:11px;border:1px solid rgba(245,215,127,.45);background:linear-gradient(180deg,rgba(30,26,14,.92),rgba(10,11,16,.95));box-shadow:inset 0 1px 0 rgba(255,255,255,.08),0 3px 10px rgba(0,0,0,.35)}
.rb-resbox.is-hitres{border-color:rgba(245,215,127,.7);box-shadow:inset 0 1px 0 rgba(255,245,205,.2),0 0 14px rgba(245,200,90,.2)}
.rb-resbox.is-trigami{border-color:rgba(255,138,150,.5)}
.rb-resbox.is-missres{border-color:rgba(255,255,255,.14);background:linear-gradient(180deg,rgba(20,23,34,.9),rgba(10,11,16,.95))}
.rb-res-l{display:flex;align-items:center;gap:6px;flex-wrap:wrap;min-width:0}
.rb-res-r{display:flex;align-items:baseline;gap:3px;flex-wrap:wrap;min-width:0}
.rb-res-k{display:inline-flex;align-items:baseline;gap:3px;font-size:10px;font-weight:700;letter-spacing:.05em;color:#D8C08A;line-height:1.2;white-space:nowrap}
.rb-res-k .rb-res-sub{font-size:9px;font-weight:600;letter-spacing:.02em;color:var(--muted);margin-left:2px}
.rb-res-ord{display:inline-flex;align-items:center;gap:1px}
.rb-res-ord .tb{width:27px;height:27px;border-radius:7px;font-family:var(--num);font-size:16.5px;font-weight:800;line-height:1;box-shadow:inset 0 0 0 1px rgba(255,255,255,.22),0 2px 6px rgba(0,0,0,.45)}
.rb-res-ord .t-dash{font-style:normal;font-family:var(--num);font-weight:700;font-size:13px;color:var(--gold-hi);margin:0 1px}
.rb-res-none{font-size:14px;color:var(--muted)}
.rb-res-ov{display:inline-flex;align-items:baseline;gap:1px;font-family:var(--num);line-height:1.15}
.rb-res-ov b{font-size:19px;font-weight:800;color:#FFE08A;letter-spacing:.01em}
.rb-res-ov small{font-family:var(--sans);font-size:10px;font-weight:700;color:var(--gold-hi);margin-left:1px}
.rb-res-ov.rb-res-yen b{color:#FFF3C4}
.rb-res-sl{font-family:var(--num);font-size:12px;color:var(--muted);margin:0 2px}
.rb-item.rb-hitlux .rb-fin{margin-top:6px}
.rb-foot.rb-foot-hit{justify-content:flex-end}
@media (max-width:389.98px){.rb-res-ord .tb{width:25px;height:25px;font-size:15px}.rb-res-ov b{font-size:17.5px}.rb-hitbar .rb-tag.is-hit{font-size:15px}.rb-resbox{padding:6px 7px}}

/* ---------- 確認モーダル（黒×ゴールド）: バーチャルベット・VIPルーム投稿の最終確認＋連打防止ロック ---------- */
.cf-mask{position:fixed;inset:0;background:rgba(4,6,10,.86);z-index:9980}
.cf-pop{position:fixed;left:50%;bottom:calc(10px + env(safe-area-inset-bottom,0px));transform:translateX(-50%);z-index:9981;width:min(440px,calc(100vw - 16px));max-height:86vh;overflow-y:auto;border-radius:16px;padding:13px 14px 12px;color:var(--ink);border:1.5px solid transparent;background:linear-gradient(180deg,rgba(30,27,16,.99),rgba(10,11,16,.995)) padding-box,linear-gradient(135deg,#fbeec4,#c49a34 35%,#f3dc9b 70%,#8a6a1e) border-box;box-shadow:0 18px 50px rgba(0,0,0,.78),inset 0 1px 0 rgba(255,255,255,.08)}
@media (min-width:640px){.cf-pop{bottom:auto;top:50%;transform:translate(-50%,-50%);max-height:88vh}}
.cf-head{display:flex;align-items:center;gap:8px}
.cf-badge{display:inline-flex;align-items:center;justify-content:center;width:30px;height:30px;border-radius:50%;flex-shrink:0;color:#1b1404;background:linear-gradient(135deg,#F9E7AD,#CDA637);box-shadow:0 0 12px rgba(212,175,55,.4)}
.cf-badge .ic{width:17px;height:17px}
.cf-head-t{min-width:0;flex:1}
.cf-kicker{display:block;font-family:var(--num);font-size:9px;letter-spacing:.16em;color:var(--gold-hi);line-height:1.3}
.cf-title{font-family:var(--serif);font-size:16.5px;font-weight:700;letter-spacing:.03em;color:var(--gold-pale);line-height:1.35}
.cf-x{margin-left:auto;flex-shrink:0;width:32px;height:32px;border-radius:50%;display:grid;place-items:center;border:1px solid var(--line-2);color:var(--gold-pale);background:rgba(255,255,255,.05);cursor:pointer}
.cf-x .ic{width:14px;height:14px;display:block}
.cf-x:disabled{opacity:.4}
.cf-body{margin-top:9px}
.cf-race{display:flex;align-items:baseline;gap:6px;flex-wrap:wrap;padding:7px 9px;border-radius:10px;border:1px solid rgba(245,215,127,.3);background:linear-gradient(180deg,rgba(245,215,127,.1),rgba(0,0,0,.2));line-height:1.4}
.cf-race b{font-family:var(--serif);font-size:15.5px;font-weight:700;color:#FFE9A8;letter-spacing:.03em}
.cf-race span{font-size:11px;color:var(--ink-2)}
.cf-sec{margin-top:8px;min-width:0}
.cf-k{display:flex;align-items:baseline;justify-content:space-between;gap:6px;font-size:10.5px;font-weight:700;letter-spacing:.04em;color:#D8C08A;line-height:1.35}
.cf-k span{font-size:9.5px;font-weight:600;color:var(--muted);letter-spacing:0}
.cf-cmbs{display:flex;flex-wrap:wrap;gap:4px;margin-top:4px}
.cf-cmb{display:inline-flex;align-items:center;gap:1px;padding:2px 4px;border-radius:7px;border:1px solid rgba(255,255,255,.1);background:rgba(255,255,255,.04)}
.cf-cmb .tb{width:21px;height:21px;border-radius:5px;font-family:var(--num);font-size:13px;font-weight:800;line-height:1;box-shadow:inset 0 0 0 1px rgba(255,255,255,.2),0 2px 5px rgba(0,0,0,.4)}
.cf-cmb i{font-style:normal;font-family:var(--num);font-size:11px;color:var(--gold-hi);margin:0 1px}
.cf-more{font-size:10px;color:var(--muted);align-self:center}
.cf-invest{display:flex;align-items:baseline;flex-wrap:wrap;gap:3px 5px;margin-top:4px;font-size:12px;color:var(--ink-2);line-height:1.45}
.cf-invest b{font-family:var(--num);font-size:16.5px;font-weight:800;color:#FFE9A8}
.cf-invest .cf-total b{font-size:20px;color:var(--gold-hi)}
.cf-mul,.cf-eq{color:var(--gold-hi);font-weight:700;font-size:12px}
.cf-total{font-weight:700;color:var(--ink)}
.cf-bal{margin-top:2px;font-size:10px;font-family:var(--num);color:var(--muted)}
.cf-bal b{color:var(--ink-2)}
.cf-formrows{display:flex;flex-wrap:wrap;gap:5px;margin-top:4px}
.cf-formrow{display:inline-flex;align-items:center;gap:3px;padding:2px 5px;border-radius:7px;border:1px solid rgba(255,255,255,.1);background:rgba(255,255,255,.04)}
.cf-formrow em{font-style:normal;font-size:9.5px;color:var(--muted);margin-right:1px}
.cf-formrow .tb{width:20px;height:20px;border-radius:5px;font-family:var(--num);font-size:12.5px;font-weight:800;line-height:1}
.cf-tags{display:flex;flex-wrap:wrap;gap:4px;margin-top:4px}
.cf-tag{padding:2px 8px;border-radius:999px;border:1px solid rgba(245,215,127,.45);background:rgba(245,215,127,.08);font-size:10.5px;font-weight:700;color:#FFE9A8;line-height:1.5}
.cf-none{font-size:10.5px;color:var(--muted)}
.cf-odds{margin-top:8px;border-radius:11px;border:1px solid rgba(245,215,127,.34);padding:7px 8px 8px;background:linear-gradient(180deg,rgba(28,25,14,.86),rgba(10,12,18,.95));min-width:0}
.cf-odds-h{display:flex;align-items:baseline;justify-content:space-between;gap:5px;font-size:11px;font-weight:700;color:var(--gold-pale);letter-spacing:.02em;line-height:1.3}
.cf-odds-h span{display:inline-flex;align-items:center;gap:3px}
.cf-odds-h .ic{width:13px;height:13px;color:#FFD766}
.cf-odds-upd{font-family:var(--num);font-size:9.5px;font-weight:600;color:var(--muted);white-space:nowrap}
.cf-odds-b{margin-top:4px}
.cf-actions{display:grid;grid-template-columns:1fr 1.35fr;gap:6px;margin-top:11px}
.cf-cancel{min-height:46px;border-radius:12px;border:1px solid rgba(255,255,255,.16);background:rgba(255,255,255,.05);color:var(--gold-pale);font-size:13.5px;font-weight:700;letter-spacing:.02em;cursor:pointer}
.cf-ok{min-height:46px;border-radius:12px;border:1px solid transparent;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 34%,#CDA637 68%,#EFD078 100%);color:#171204;font-size:14.5px;font-weight:800;letter-spacing:.03em;cursor:pointer;box-shadow:0 6px 18px rgba(212,175,55,.32),inset 0 1px 0 rgba(255,255,255,.65)}
.cf-ok:active{transform:scale(.985)}
.cf-ok:disabled,.cf-cancel:disabled{opacity:.6;filter:saturate(.55);cursor:default;box-shadow:none}
.cf-ok.is-busy{background:linear-gradient(135deg,#d9c17a,#b19342);color:#2a2109}
.cf-note{margin-top:7px;font-size:9.5px;line-height:1.5;color:var(--muted)}
html.cf-lock,html.cf-lock body{overflow:hidden}
@media (max-width:389.98px){.cf-title{font-size:15.5px}.cf-pop{padding:12px 12px 11px}.cf-ok{font-size:14px}}

/* ---------- バーチャルベット完了トースト（黒×金・2行・折り返し崩れなし）: BET ACCEPTED · HAVE A NICE RACE. ---------- */
.sim-toast.is-bet{display:flex;align-items:center;gap:8px;padding:9px 14px 9px 8px;border-radius:14px;border:1px solid transparent;background:linear-gradient(180deg,rgba(30,27,14,.98),rgba(8,9,13,.99)) padding-box,linear-gradient(135deg,#FFF6D8 0%,#E6C766 28%,#B88A20 52%,#F9E7AD 78%,#D4AF37 100%) border-box;color:#FFF3C4;box-shadow:0 14px 36px rgba(0,0,0,.6),0 0 20px rgba(245,200,90,.28),inset 0 1px 0 rgba(255,255,255,.08);text-align:left;max-width:calc(100vw - 20px);white-space:nowrap}
.sim-toast.is-bet .bt-ic{flex-shrink:0;display:inline-flex;align-items:center;justify-content:center;width:30px;height:30px;border-radius:50%;color:#1b1404;background:linear-gradient(135deg,#FFF1BE 0%,#F5D77F 38%,#D4AF37 72%,#F9E9B8 100%);box-shadow:0 0 12px rgba(245,200,90,.4),inset 0 1px 0 rgba(255,255,255,.7)}
.sim-toast.is-bet .bt-ic .ic{width:16px;height:16px;stroke-width:2.4}
.sim-toast.is-bet .bt-tx{display:flex;flex-direction:column;gap:1px;min-width:0}
.sim-toast.is-bet .bt-top{display:block;font-family:var(--num);font-size:9.5px;font-weight:700;letter-spacing:.14em;line-height:1.3;color:#F5D77F;white-space:nowrap}
.sim-toast.is-bet .bt-main{display:block;font-family:var(--num);font-size:13px;font-weight:700;letter-spacing:.01em;line-height:1.35;color:#FFF6DD;white-space:nowrap}
@media (max-width:389.98px){.sim-toast.is-bet{padding:8px 11px 8px 7px;gap:7px}.sim-toast.is-bet .bt-top{font-size:8.5px;letter-spacing:.1em}.sim-toast.is-bet .bt-main{font-size:12px}}
"""


# ---------- 2026-12-26: ヒーロー右上の金箔スタンプ（.hero-seal）とブランド行（PEGASUS DATA BANK — PREMIUM EDITION）の重なり解消 ----------
post_css += r"""
/* ヒーロー: 右上の丸い金箔エンブレムスタンプ（56px）と左側の文字列が絶対に重ならないよう、右に十分な余白を確保する */
.hero .hero-eyebrow{padding-right:64px}
.hero .hero-brand{padding-right:64px}
@media (max-width:429.98px){
  .hero .hero-brand{font-size:9px;letter-spacing:.04em;padding-right:62px}
  .hero .hero-brand .hb-ed{font-size:9px;letter-spacing:.06em;padding:2px 5px 1px}
  .hero .hero-eyebrow{padding-right:62px}
}
@media (min-width:430px){
  .hero .hero-brand{font-size:10.5px;letter-spacing:.1em;padding-right:68px}
  .hero .hero-brand .hb-ed{font-size:9.5px;letter-spacing:.08em}
}
@media (min-width:640px){
  .hero .hero-brand{font-size:11px;letter-spacing:.16em;padding-right:70px}
  .hero .hero-brand .hb-ed{font-size:10px;letter-spacing:.12em}
  .hero .hero-eyebrow{padding-right:70px}
}
@media (min-width:900px){
  .hero .hero-brand{font-size:11.5px;letter-spacing:.2em;padding-right:74px}
  .hero .hero-brand .hb-ed{font-size:10px;letter-spacing:.14em}
  .hero .hero-eyebrow{font-size:10px;padding-right:74px}
}
"""


# ---------- 2026-12-26: 1R〜12Rピル「締切済」（予想の無い通常レースは不的中と出さない）＋確定バーの枠線強化・決まり手バッジ ----------
post_css += r"""
/* 1R〜12Rピル: 予想の無い通常レース（結果確定・締切後）はニュートラルな「締切済」 */
.r12b .r12-res.is-closednote{color:#C9CCD6;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.2);filter:none}
.r12b.is-active .r12-res.is-closednote{color:#1b1404;background:rgba(27,20,4,.14);border-color:rgba(27,20,4,.36)}
.rpill .rp-res.is-closednote{color:#C9CCD6;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.2)}
.rpill.is-active .rp-res.is-closednote{color:#C9CCD6;background:rgba(255,255,255,.08);border-color:rgba(255,255,255,.24)}

/* レースカード内の確定結果バー: 枠線を太く（2px）して重厚感・視認性アップ */
.rc-result{border-width:2px;border-color:rgba(212,175,55,.78);box-shadow:inset 0 1px 0 rgba(245,215,127,.2),0 4px 14px rgba(0,0,0,.45),0 0 0 1px rgba(212,175,55,.16)}
.rc-result.is-hit{border-width:2px;border-color:#FFE08A;box-shadow:0 0 0 1px rgba(245,215,127,.38),0 0 16px rgba(212,175,55,.34),inset 0 1px 0 rgba(245,215,127,.28)}
.rc-result.is-canceled{border-width:2px;border-color:rgba(197,107,120,.78)}
/* 決まり手バッジ（取得できたレースのみ表示。通常は黒金、的中時は金地に濃色文字） */
.rc-result .rr-kimari{flex-shrink:0;display:inline-flex;align-items:center;justify-content:center;font-family:var(--sans);font-size:9.5px;font-weight:800;letter-spacing:.01em;line-height:1.5;padding:1px 5px;border-radius:6px;color:#FFE9A8;background:linear-gradient(180deg,rgba(60,48,18,.95),rgba(22,17,7,.98));border:1px solid rgba(245,215,127,.55);box-shadow:inset 0 1px 0 rgba(255,240,184,.22);white-space:nowrap}
.rc-result.is-hit .rr-kimari{color:#1b1404;background:linear-gradient(135deg,#FFF6D8 0%,#F5D77F 45%,#D4AF37 100%);border-color:#fff3c4;box-shadow:none}
@media (min-width:390px) and (max-width:429.98px){.rc-result{gap:2px}.rc-result .rr-kimari{font-size:8.5px;padding:1px 3px}}
@media (max-width:389.98px){.rc-result .rr-kimari{font-size:8.5px;padding:1px 3px}}
@media (min-width:640px){.rc-result .rr-kimari{font-size:11px;padding:1px 7px}}
"""

# ---------- 2026-12-26: メインタブは2行表示に変更（以前の「全場データ」左端sticky固定は廃止） ----------
# （横スクロールしなくなったので paddling-left:0 / margin-left / ::after のシャドウは不要）

# ---------- 2026-12-26 最終: メインタブ7タブ（上段3＋下段4）・🚨緊急・妙味タブ・直行バナー・ピックアップ内サブタブ ----------
post_css += r"""
/* メインタブ 7タブ・2行（上段: 全場データ｜ピックアップ｜緊急・妙味 / 下段: VIPルーム｜無料予想｜収支・順位｜水面データ） */
.mtab-in{display:grid;grid-template-columns:repeat(12,minmax(0,1fr));gap:5px;width:100%;max-width:var(--wrap);margin-inline:auto;padding:5px 12px;overflow:visible;white-space:normal}
.mtab{flex:none;width:auto;min-width:0;height:36px;padding:0 2px;gap:2px;font-size:12px;letter-spacing:0;line-height:1.1;position:relative;white-space:nowrap}
.mtab[data-maintab="all"],.mtab[data-maintab="pick"],.mtab[data-maintab="evr"]{grid-column:span 4}
.mtab[data-maintab="vip"],.mtab[data-maintab="free"],.mtab[data-maintab="rank"],.mtab[data-maintab="water"],.mtab[data-maintab="tilt"]{grid-column:span 3}
.mtab .mtab-ic{font-size:1em}
.mtab .mtab-ic svg{width:1em;height:1em}
.mtab > span{font-size:1em;letter-spacing:0}
.mtab[data-maintab="evr"] .mtab-ic{color:#FF8A96}
.mtab[data-maintab="evr"].is-active .mtab-ic{color:#7a0f18}
.mtab.has-evr-badge::after{content:attr(data-evr-count);position:absolute;top:-5px;right:1px;min-width:16px;height:16px;padding:0 4px;border-radius:999px;display:inline-flex;align-items:center;justify-content:center;font-family:var(--num);font-size:11px;font-weight:800;line-height:1;color:#fff;background:linear-gradient(135deg,#FF6B78,#C81E33);border:1px solid #FFD0D5;box-shadow:0 0 6px rgba(255,70,90,.55);pointer-events:none}
.mtab[data-maintab="evr"].has-evr-alert{animation:evrTabPulse 1.9s ease-in-out infinite;border-color:#FF5A6A;background:linear-gradient(180deg,rgba(70,14,20,.95),rgba(26,8,11,.96));color:#FFE3E6}
.mtab[data-maintab="evr"].has-evr-alert .mtab-ic{color:#FFD766}
.mtab[data-maintab="evr"].has-evr-alert.is-active{background:linear-gradient(135deg,#FFB199 0%,#FF6B6B 45%,#D81E35 100%);color:#fff;border-color:#FFD0D5}
.mtab[data-maintab="evr"].has-evr-alert.is-active .mtab-ic{color:#fff}
@keyframes evrTabPulse{0%,100%{box-shadow:0 0 0 1px rgba(255,90,105,.35),0 0 6px rgba(230,40,60,.25);opacity:1}50%{box-shadow:0 0 0 2px rgba(255,110,125,.9),0 0 16px rgba(255,50,75,.7);opacity:.86}}
@media (max-width:389.98px){
  .mtab{font-size:12px;letter-spacing:0;gap:2px;padding:0 1px}
  .mtab > span{font-size:1em}
  .mtab .mtab-ic{font-size:1em}
  .mtab .mtab-ic svg{width:1em;height:1em}
}
@media (min-width:760px){
  .mtab{height:40px;font-size:14px;padding:0 10px;gap:5px}
}
/* メインタブバー直下: 1タップ直行バナー（黒×赤・ふわっと赤点滅。有効な妙味レース≥1のときだけ表示） */
.evr-banner{display:flex;align-items:center;justify-content:space-between;gap:6px;width:calc(100% - 24px);max-width:var(--wrap);margin:8px auto 6px;min-height:42px;padding:5px 9px;border-radius:11px;border:1.5px solid #FF5A6A;background:linear-gradient(135deg,rgba(66,10,16,.98) 0%,rgba(28,7,10,.99) 46%,rgba(10,6,8,.99) 100%);color:#FFE3E6;font-family:var(--sans);font-size:13px;font-weight:800;letter-spacing:.02em;line-height:1.2;cursor:pointer;touch-action:manipulation;box-shadow:0 0 0 1px rgba(255,120,130,.25),0 0 14px rgba(230,40,60,.45),inset 0 1px 0 rgba(255,200,205,.18);animation:evrBannerPulse 1.8s ease-in-out infinite}
.evr-banner[hidden]{display:none}
.evr-banner-main{display:inline-flex;align-items:center;gap:4px;min-width:0;white-space:nowrap}
.evr-banner-siren{display:inline-flex;align-items:center;color:#FFD766;filter:drop-shadow(0 0 4px rgba(255,80,90,.9))}
.evr-banner-siren .ic{width:16px;height:16px;display:block}
.evr-banner-tx{color:#FFE3E6}
.evr-banner-tx b{font-family:var(--num);font-size:16px;font-weight:800;color:#FFD75E;margin:0 1px;text-shadow:0 0 8px rgba(255,90,80,.7)}
.evr-banner-go{flex-shrink:0;display:inline-flex;align-items:center;gap:2px;padding:4px 7px;border-radius:8px;font-size:12.5px;font-weight:800;color:#1a0507;background:linear-gradient(135deg,#FFE1A8 0%,#FFB35C 45%,#FF6A5A 100%);border:1px solid #FFD0A8;box-shadow:0 2px 8px rgba(255,80,90,.4);white-space:nowrap}
.evr-banner-go i{font-style:normal;font-family:var(--num)}
@keyframes evrBannerPulse{0%,100%{opacity:1;box-shadow:0 0 0 1px rgba(255,120,130,.25),0 0 10px rgba(230,40,60,.35),inset 0 1px 0 rgba(255,200,205,.18)}50%{opacity:.88;box-shadow:0 0 0 2px rgba(255,150,160,.85),0 0 24px rgba(255,60,80,.75),inset 0 1px 0 rgba(255,220,220,.3)}}
@media (max-width:389.98px){
  .evr-banner{font-size:12px;padding:5px 7px;gap:4px}
  .evr-banner-tx b{font-size:14px}
  .evr-banner-go{font-size:12px;padding:4px 6px}
}
@media (prefers-reduced-motion:reduce){.evr-banner,.mtab[data-maintab="evr"].has-evr-alert{animation:none}}
/* ピックアップ内 サブタブ（すべて｜鉄板｜波乱） */
.pksub{display:flex;gap:5px;margin:2px 0 7px;padding:4px;border-radius:12px;border:1px solid rgba(245,215,127,.28);background:linear-gradient(180deg,rgba(20,22,32,.9),rgba(10,12,18,.95))}
.pksub-btn{flex:1 1 0;min-width:0;min-height:38px;display:inline-flex;align-items:center;justify-content:center;gap:3px;padding:4px 4px;border-radius:9px;border:1px solid transparent;background:transparent;color:var(--ink-2);font-size:12.5px;font-weight:700;line-height:1.15;white-space:nowrap;cursor:pointer;touch-action:manipulation;position:relative}
.pksub-btn.is-active{color:#171204;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 38%,#CDA637 70%,#EFD078 100%);border-color:#FFF3C4;box-shadow:0 3px 10px rgba(212,175,55,.25),inset 0 1px 0 rgba(255,255,255,.6)}
#panel-pick[data-pksub="katai"] .pk-col-haran,#panel-pick[data-pksub="haran"] .pk-col-katai{display:none}
#panel-pick[data-pksub="katai"] .rr-block-haran,#panel-pick[data-pksub="haran"] .rr-block-katai{display:none}
/* トップヘッダー右上: メタリックプレート風ピル＋ランク固有マーク＋会員名（1位=ダイヤ／2〜5位=宝石／6〜10位=王冠／11位〜=VIP・名前／未設定は名前未設定） */
.topbar-rt{display:flex;flex-direction:column;align-items:flex-end;justify-content:center;gap:2px;margin-left:auto;flex:0 0 auto;min-width:0;padding:2px 0}
.topbar-rt .topbar-bal{margin-left:0}
.topbar-nick{display:inline-flex;align-items:center;gap:3px;max-width:188px;padding:2px 2px;border:0;background:none;color:#FFE7B0;font-family:var(--sans);font-size:15.5px;font-weight:800;line-height:1.2;white-space:nowrap;cursor:pointer;touch-action:manipulation;-webkit-tap-highlight-color:transparent}
.topbar-nick .tbn-p{display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;color:#FFD766;font-weight:800;font-size:.82em;letter-spacing:.01em}
.topbar-nick .tbn-p .ic{width:1.32em;height:1.32em;display:block}
.topbar-nick b{font-weight:800;color:#FFF3C8;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0;font-size:1.06em}
.topbar-nick.is-unset{color:var(--muted)}
.topbar-nick.is-unset .tbn-p{display:none}
.topbar-nick.is-unset b{color:var(--muted);font-weight:700}
.topbar-nick:active{transform:scale(.97)}
/* 緊急・妙味専用ビュー: 発生中／本日の履歴・確定結果 */
.evr-grp + .evr-grp{margin-top:11px}
.evr-grp-h{display:flex;align-items:center;gap:5px;margin:0 0 5px;font-size:13px;font-weight:800;color:var(--gold-pale);line-height:1.3}
.evr-grp-h b{font-family:var(--num);font-size:15px;font-weight:800;color:#FFD75E}
.evr-grp-open .evr-grp-h{color:#FF9AA5}
.evr-dot{width:8px;height:8px;border-radius:50%;background:#FF5A6A;box-shadow:0 0 8px rgba(255,90,105,.9);flex-shrink:0}
.evr-grp-hist .evr-grp-h{color:#D8C08A}
.evr-hist-ic{display:inline-flex;align-items:center;color:#D8C08A}
.evr-hist-ic .ic{width:15px;height:15px;display:block}
.evr-list.is-hist .evr-card{border-color:rgba(212,175,55,.34)}
.evr-about{margin:8px 1px 0;padding:8px 10px;border-radius:10px;border:1px solid rgba(245,215,127,.28);background:rgba(20,16,12,.72);font-size:12.5px;line-height:1.7;color:var(--ink-2);font-weight:600}
#evr .evr-note{font-size:12px;line-height:1.65}
"""

# ---------- 2026-12-26 同期: 前回直接反映分（データ引き継ぎカード・UI微調整CSS）＋今回の改修（1タップ最新更新／タブ名／レースカード重複解消／枠別データ統一表） ----------
post_css += r""".rr-item{display:grid;grid-template-columns:30px minmax(0,1fr) auto;align-items:center;gap:2px 7px;padding:8px 8px 8px 4px;border-radius:11px;border:1px solid var(--hair);background:linear-gradient(180deg,rgba(26,30,45,.86),rgba(13,16,25,.92));cursor:pointer;touch-action:manipulation}
.rr-ven{font-family:var(--serif);font-size:17px;font-weight:700;letter-spacing:.02em;color:var(--ink);line-height:1.3}
.rr-r{font-family:var(--num);font-size:15.5px;font-weight:700;color:var(--gold-hi)}
.rr-t{font-family:var(--num);font-size:14.5px;color:var(--muted)}
.rr-item .rbg-lv{font-size:12.5px;padding:1px 8px}
.rr-why{font-size:14px;color:var(--muted);line-height:1.4;overflow-wrap:anywhere}
.rr-res{display:flex;align-items:center;gap:5px;flex-wrap:wrap;font-size:14.5px;line-height:1.45}
.rr-res .rr-hit{display:inline-flex;align-items:center;gap:2px;padding:1px 8px;border-radius:999px;font-size:13.5px;font-weight:800;color:#1b1404;background:linear-gradient(135deg,#FFF6D8,#F5D77F 45%,#D4AF37);border:1px solid #fff3c4;box-shadow:0 0 8px rgba(245,215,127,.5)}
.rr-res .rr-miss{display:inline-flex;align-items:center;padding:1px 8px;border-radius:999px;font-size:13.5px;font-weight:700;color:#C9CCD6;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.2)}
.rr-res .rr-cxl{display:inline-flex;align-items:center;padding:1px 8px;border-radius:999px;font-size:13.5px;font-weight:700;color:#FFC9CE;background:linear-gradient(135deg,#8A3B48,#5C2630);border:1px solid rgba(240,168,176,.42)}
.rr-res .rr-ord{display:inline-flex;align-items:center;gap:2px;font-family:var(--num);font-weight:700;color:var(--ink)}
.rr-res .rr-ord .tb{width:25px;height:25px;border-radius:6px;font-size:15.5px;box-shadow:inset 0 1px 0 rgba(255,255,255,.28),inset 0 -2px 4px rgba(0,0,0,.28),0 2px 5px rgba(0,0,0,.45)}
.rr-res .rr-ord .tb.b2{box-shadow:inset 0 1px 0 rgba(255,255,255,.22),inset 0 0 0 1px rgba(245,215,127,.6),inset 0 -2px 4px rgba(0,0,0,.3),0 2px 5px rgba(0,0,0,.45)}
.rr-res .rr-dash{font-family:var(--num);color:var(--gold-lo);font-size:12.5px;margin:0 1px}
.rr-res .rr-pay{font-family:var(--num);font-size:16px;font-weight:800;color:#FFE08A}
.rr-res.is-manbari .rr-pay{color:#FFD24A;text-shadow:0 0 8px rgba(255,200,60,.65);font-size:17.5px}
.rr-side{display:flex;flex-direction:column;align-items:flex-end;gap:3px;min-width:0}
.rr-val{font-family:var(--num);font-size:22px;font-weight:700;color:var(--gold-pale);line-height:1.05;white-space:nowrap}
.rr-val small{font-family:var(--sans);font-size:14px;color:var(--gold-hi);margin-left:1px}
.rr-vip{display:inline-flex;align-items:center;gap:2px;min-height:28px;padding:0 7px;border-radius:999px;border:1px solid #F5D77F;background:linear-gradient(180deg,rgba(70,56,22,.95),rgba(24,19,9,.98));color:#FFE9A8;font-size:13.5px;font-weight:800;white-space:nowrap;touch-action:manipulation}
.evr-cd{display:inline-flex;align-items:center;padding:1px 7px;border-radius:999px;border:1px solid rgba(255,215,90,.6);background:linear-gradient(135deg,rgba(127,29,29,.85),rgba(69,10,10,.9));color:#FFD95A;font-family:var(--num);font-size:12px;font-weight:800;line-height:1.5;letter-spacing:.02em;white-space:nowrap;box-shadow:0 0 8px rgba(255,90,60,.3)}
.evr-cd:empty{display:none}
/* ---------- 枠別データ: 進入コース別 直近10走フォーム（黒×金・2段×5走） ---------- */
.rc10-list{display:flex;flex-direction:column;gap:7px;margin-top:4px}
.rc10-card{position:relative;border-radius:12px;padding:7px 8px 8px;border:1.5px solid transparent;background:linear-gradient(180deg,rgba(28,25,17,.96) 0%,rgba(11,12,17,.98) 100%) padding-box,linear-gradient(135deg,rgba(255,246,216,.62) 0%,rgba(212,175,55,.42) 36%,rgba(120,96,32,.34) 64%,rgba(245,215,127,.58) 100%) border-box;box-shadow:0 4px 14px rgba(0,0,0,.35),inset 0 1px 0 rgba(255,240,190,.10)}
.rc10-card::after{content:"";position:absolute;inset:0;border-radius:12px;pointer-events:none;background:radial-gradient(160px 70px at 100% 0%,rgba(245,215,127,.12),transparent 70%)}
.rc10-card > *{position:relative;z-index:1}
.rc10-head{display:flex;align-items:center;gap:6px;min-width:0}
.rc10-hi{display:flex;flex-direction:column;min-width:0;flex:1}
.rc10-nm{font-family:var(--serif);font-size:14px;font-weight:700;color:#FFF6D8;line-height:1.25;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.rc10-sub{font-size:12px;font-weight:700;color:var(--gold-pale);line-height:1.3;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.rc10-avg{flex-shrink:0;display:inline-flex;align-items:baseline;gap:4px;padding:2px 8px;border-radius:999px;border:1px solid rgba(245,215,127,.5);background:linear-gradient(135deg,rgba(245,215,127,.16),rgba(212,175,55,.05));white-space:nowrap}
.rc10-avg em{font-style:normal;font-size:12px;font-weight:700;color:var(--gold-pale)}
.rc10-avg b{font-family:var(--num);font-size:15px;font-weight:800;color:#FFD95A;line-height:1.1}
.rc10-grid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:4px;margin-top:6px}
.rc10-run{position:relative;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:1px;min-width:0;padding:6px 1px 4px;border-radius:7px;border:1px solid rgba(255,255,255,.10);background:linear-gradient(180deg,rgba(255,255,255,.055),rgba(0,0,0,.18));overflow:hidden}
.rc10-bar{position:absolute;left:0;right:0;top:0;height:4px;border-radius:0;box-shadow:none!important}
.rc10-st{font-family:var(--num);font-size:13.5px;font-weight:700;color:#FBFAF4;line-height:1.15;white-space:nowrap;margin-top:2px}
.rc10-rk{font-size:12px;font-weight:800;line-height:1.15;color:var(--ink-2);white-space:nowrap}
.rc10-rk.is-1{color:#FFD95A;text-shadow:0 0 8px rgba(255,215,90,.55)}
.rc10-rk.is-top{color:#FFF3C4}
.rc10-rk.is-pen{color:#FF8A96}
.rc10-run.is-empty{opacity:.42}
.rc10-run.is-empty .rc10-bar{background:rgba(255,255,255,.12)}
.rc10-tag{margin-left:auto;font-family:var(--num);font-size:12px;letter-spacing:.08em;color:var(--muted);border:1px solid var(--hair);border-radius:999px;padding:0 6px;white-space:nowrap}
@media (max-width:359.98px){
  .rc10-grid{gap:3px}
  .rc10-st{font-size:12.5px}
  .rc10-rk{font-size:12px}
}

/* ---------- データ引き継ぎ（引き継ぎコード 発行／復元） ---------- */
.trf-card{position:relative;margin-top:12px;border-radius:14px;padding:10px 10px 11px;border:1.5px solid transparent;background:linear-gradient(180deg,rgba(34,28,14,.96) 0%,rgba(12,12,16,.98) 100%) padding-box,linear-gradient(135deg,#FFF6D8 0%,#E6C766 28%,#B88A20 52%,#F9E7AD 76%,#D4AF37 100%) border-box;box-shadow:0 8px 22px rgba(0,0,0,.4),inset 0 1px 0 rgba(255,240,190,.16)}
.trf-head{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.trf-ic{flex-shrink:0;display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;border-radius:8px;color:#1b1404;background:linear-gradient(135deg,#FFF1BE 0%,#F5D77F 40%,#D4AF37 75%,#F9E9B8 100%);box-shadow:0 2px 8px rgba(212,175,55,.4)}
.trf-ic .ic{width:17px;height:17px}
.trf-title{margin:0;font-family:var(--serif);font-size:15px;font-weight:700;color:var(--gold-pale);letter-spacing:.03em;line-height:1.3}
.trf-sub{margin:5px 1px 0;font-size:12.5px;line-height:1.6;color:var(--ink-2)}
.trf-block{margin-top:9px;padding:8px 9px 9px;border-radius:11px;border:1px solid rgba(245,215,127,.28);background:rgba(8,10,16,.55)}
.trf-block-h{display:flex;align-items:center;gap:5px;font-size:13px;font-weight:800;color:#FFE9A8;line-height:1.3;margin-bottom:6px}
.trf-block-h span{flex-shrink:0;display:inline-flex;align-items:center;justify-content:center;width:19px;height:19px;border-radius:50%;font-family:var(--num);font-size:12px;font-weight:800;color:#1b1404;background:linear-gradient(135deg,#FFF1BE,#D4AF37)}
.trf-btn{display:inline-flex;align-items:center;justify-content:center;gap:5px;width:100%;min-height:42px;padding:8px 10px;border-radius:10px;border:1px solid #FFE08A;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 40%,#CDA637 72%,#EFD078 100%);color:#171204;font-family:var(--sans);font-size:13.5px;font-weight:800;letter-spacing:.02em;cursor:pointer;touch-action:manipulation;box-shadow:0 3px 12px rgba(212,175,55,.28),inset 0 1px 0 rgba(255,255,255,.55)}
.trf-btn:active{transform:scale(.98)}
.trf-btn[disabled]{opacity:.55;cursor:default}
.trf-btn .ic{width:1.1em;height:1.1em}
.trf-row{display:flex;gap:5px;align-items:stretch}
.trf-in{flex:1 1 auto;min-width:0;height:42px;padding:0 10px;border-radius:10px;border:1px solid rgba(245,215,127,.5);background:rgba(8,10,16,.85);color:#FFF6D8;font-family:var(--num);font-size:16px;font-weight:700;letter-spacing:.06em;text-transform:uppercase}
.trf-in::placeholder{color:var(--muted);font-weight:600;letter-spacing:.04em}
.trf-row .trf-btn{width:auto;flex:0 0 auto;padding:8px 12px}
.trf-code{margin-top:7px;display:none;align-items:center;gap:6px;flex-wrap:wrap;padding:8px 9px;border-radius:10px;border:1px dashed rgba(245,215,127,.6);background:linear-gradient(135deg,rgba(245,215,127,.14),rgba(212,175,55,.04))}
.trf-code.is-on{display:flex}
.trf-code[hidden]{display:none}
.trf-code b{font-family:var(--num);font-size:20px;font-weight:800;letter-spacing:.08em;color:#FFD95A;text-shadow:0 0 10px rgba(255,215,90,.35);white-space:nowrap}
.trf-copy{display:inline-flex;align-items:center;gap:4px;min-height:34px;padding:4px 10px;border-radius:8px;border:1px solid rgba(245,215,127,.6);background:rgba(20,18,10,.8);color:#FFE9A8;font-family:var(--sans);font-size:12.5px;font-weight:700;cursor:pointer;touch-action:manipulation}
.trf-msg{margin-top:6px;font-size:12.5px;font-weight:700;line-height:1.5;color:var(--gold-pale)}
.trf-msg:empty{display:none}
.trf-msg.is-err{color:#FF8A96}
.trf-msg.is-ok{color:#9FE3C0}
.trf-note{margin-top:8px;font-size:12px;line-height:1.65;color:var(--muted-2)}

.sim-toast.is-bet{display:flex;align-items:center;gap:10px;top:90px;bottom:auto;padding:12px 18px 12px 12px;border-radius:16px;border:1px solid transparent;background:linear-gradient(180deg,rgba(30,27,14,.98),rgba(8,9,13,.99)) padding-box,linear-gradient(135deg,#FFF6D8 0%,#E6C766 28%,#B88A20 52%,#F9E7AD 78%,#D4AF37 100%) border-box;color:#FFF3C4;box-shadow:0 14px 36px rgba(0,0,0,.6),0 0 20px rgba(245,200,90,.28),inset 0 1px 0 rgba(255,255,255,.08);text-align:left;max-width:calc(100vw - 24px);white-space:nowrap;transform:translate(-50%,-12px)}
.sim-toast.is-bet.is-on{transform:translate(-50%,0)}
.sim-toast.is-bet .bt-ic{flex-shrink:0;display:inline-flex;align-items:center;justify-content:center;width:38px;height:38px;border-radius:50%;color:#1b1404;background:linear-gradient(135deg,#FFF1BE 0%,#F5D77F 38%,#D4AF37 72%,#F9E9B8 100%);box-shadow:0 0 12px rgba(245,200,90,.4),inset 0 1px 0 rgba(255,255,255,.7)}
.sim-toast.is-bet .bt-ic .ic{width:20px;height:20px;stroke-width:2.4}
.sim-toast.is-bet .bt-tx{display:flex;flex-direction:column;gap:2px;min-width:0}
.sim-toast.is-bet .bt-top{display:block;font-family:var(--num);font-size:13px;font-weight:800;letter-spacing:.08em;line-height:1.3;color:#F5D77F;white-space:nowrap;text-shadow:0 0 8px rgba(245,200,90,.35)}
.sim-toast.is-bet .bt-main{display:block;font-family:var(--num);font-size:15px;font-weight:700;letter-spacing:.01em;line-height:1.35;color:#FFF6DD;white-space:nowrap}
@media (max-width:389.98px){.sim-toast.is-bet{top:82px;padding:10px 12px 10px 10px;gap:8px;max-width:calc(100vw - 16px)}.sim-toast.is-bet .bt-ic{width:32px;height:32px}.sim-toast.is-bet .bt-ic .ic{width:18px;height:18px}.sim-toast.is-bet .bt-top{font-size:13px;letter-spacing:.01em}.sim-toast.is-bet .bt-main{font-size:15px}}
.mtab.has-evr-badge::after{content:attr(data-evr-count);position:static;flex:0 0 auto;min-width:18px;height:18px;margin-left:1px;padding:0 5px;border-radius:999px;display:inline-flex;align-items:center;justify-content:center;font-family:var(--num);font-size:11px;font-weight:800;line-height:1;color:#fff;background:linear-gradient(135deg,#FF6B78,#C81E33);border:1px solid #FFD0D5;box-shadow:0 0 6px rgba(255,70,90,.55);pointer-events:none}
.mtab[data-maintab="evr"].has-evr-alert{animation:evrTabPulse 1.9s ease-in-out infinite;border-color:#FF5A6A;background:linear-gradient(180deg,#7f1d1d 0%,#450a0a 100%);color:#FFD95A;text-shadow:0 1px 2px rgba(0,0,0,.65)}
.mtab[data-maintab="evr"].has-evr-alert .mtab-ic{color:#FFD95A}
.mtab[data-maintab="evr"].has-evr-alert.is-active{background:linear-gradient(135deg,#7f1d1d 0%,#5a1010 48%,#450a0a 100%);color:#FFD95A;border-color:#FFD95A;box-shadow:0 0 0 1px rgba(255,217,90,.35),0 3px 14px rgba(127,29,29,.6),inset 0 1px 0 rgba(255,217,90,.22);text-shadow:0 1px 2px rgba(0,0,0,.7)}
.mtab[data-maintab="evr"].has-evr-alert.is-active .mtab-ic{color:#FFD95A}
/* ランキング内の絞り込み（すべて／鉄板／波乱）でも、該当しない方のセクション箱ごと隠す（空枠を残さない） */
#panel-pick[data-rrfilter="katai"] .rr-block-haran,#panel-pick[data-rrfilter="haran"] .rr-block-katai{display:none}
.topbar-nick{display:inline-flex;align-items:center;gap:0;max-width:188px;padding:2px 2px;border:0;background:none;color:#FFE7B0;font-family:var(--sans);font-size:15.5px;font-weight:800;line-height:1.2;white-space:nowrap;cursor:pointer;touch-action:manipulation;-webkit-tap-highlight-color:transparent}
/* 狭い画面（≤389px）で「VIP会員・〇〇」がブランド名と被らないようブランド側を少しだけ小さく */
@media (max-width:389.98px){.topbar .brand-name{font-size:19px}.topbar .brand-mark.brand-logo-wrap{width:46px;height:46px}}
@media (prefers-reduced-motion:reduce){.evr-banner,.mtab[data-maintab="evr"].has-evr-alert,.mtab[data-maintab="evr"].has-evr-alert.is-active{animation:none}}"""
post_css += r"""/* ---------- 2026-12-26: 丸いペガサスバッジで1タップ最新更新（トップバーロゴ＋ヒーロー金箔スタンプ） ---------- */
.topbar .brand{position:relative;appearance:none;-webkit-appearance:none;border:0;background:none;padding:0;margin:0;font:inherit;color:inherit;text-align:left;cursor:pointer;touch-action:manipulation;-webkit-tap-highlight-color:transparent}
.topbar .brand:active .brand-mark{transform:scale(.95)}
.topbar .brand:focus-visible,.hero-seal:focus-visible{outline:2px solid #FFE08A;outline-offset:2px}
.hero-seal{pointer-events:auto;cursor:pointer;touch-action:manipulation;-webkit-tap-highlight-color:transparent;transform-origin:50% 50%}
.rfr-tag{display:inline-flex;align-items:center;justify-content:center;gap:2px;font-family:var(--sans);font-size:9px;font-weight:800;letter-spacing:.05em;line-height:1.2;color:#FFE7A0;text-shadow:0 1px 3px rgba(0,0,0,.85);white-space:nowrap;user-select:none;-webkit-user-select:none}
.rfr-tag .rfr-arr{display:inline-block;font-family:var(--num);font-size:11px;font-weight:700;line-height:1;color:#FFD766;text-shadow:none}
.rfr-tag-top{display:none}
.rfr-tag-hero{position:absolute;right:10px;top:38px;padding:1px 6px 1px 5px;border-radius:999px;border:1px solid rgba(245,215,127,.5);background:linear-gradient(180deg,rgba(34,28,12,.94),rgba(10,11,16,.94));box-shadow:0 1px 5px rgba(0,0,0,.5),inset 0 1px 0 rgba(255,240,184,.14);cursor:pointer;z-index:3;touch-action:manipulation;-webkit-tap-highlight-color:transparent}
@media (min-width:640px){
  .rfr-tag-hero{right:60px;top:14px}
}
.hero-seal.is-refresh-spin,.brand.is-refresh-spin .brand-mark{animation:rfrSpin .6s cubic-bezier(.32,.72,.34,1) both}
@keyframes rfrSpin{0%{transform:rotate(0deg)}100%{transform:rotate(360deg)}}
.rfr-toast{position:fixed;left:50%;top:calc(env(safe-area-inset-top,0px) + 68px);transform:translate(-50%,-8px);z-index:10001;display:inline-flex;align-items:center;gap:6px;padding:7px 13px 7px 10px;border-radius:999px;border:1px solid rgba(245,215,127,.75);background:linear-gradient(180deg,rgba(32,27,12,.97),rgba(8,9,13,.98));color:#FFF3C8;font-family:var(--sans);font-size:12.5px;font-weight:800;letter-spacing:.02em;line-height:1.3;white-space:nowrap;box-shadow:0 10px 28px rgba(0,0,0,.55),0 0 16px rgba(212,175,55,.25),inset 0 1px 0 rgba(255,240,184,.18);opacity:0;pointer-events:none;transition:opacity .18s ease,transform .18s ease}
.rfr-toast.is-on{opacity:1;transform:translate(-50%,0)}
.rfr-toast .ic{width:15px;height:15px;color:#FFD766;flex-shrink:0}
.rfr-toast.is-spin .ic{animation:rfrSpinSm .8s linear infinite}
@keyframes rfrSpinSm{0%{transform:rotate(0deg)}100%{transform:rotate(360deg)}}
@media (max-width:389.98px){.rfr-toast{font-size:12px;padding:6px 11px 6px 9px;top:calc(env(safe-area-inset-top,0px) + 66px)}}
@media (prefers-reduced-motion:reduce){.rfr-toast.is-spin .ic,.hero-seal.is-refresh-spin,.brand.is-refresh-spin .brand-mark{animation:none}}

/* ---------- 2026-12-26: レースカード重複解消（.rc-head にバーチャルベットボタン／スリム固定バーは .rc-head が隠れたときだけ） ---------- */
/* ---------- 2026-12-26 改: バーチャルベットは1行目（レース名と締切の間・締切寄り）に収める。入らない時だけ無料予想/VIPルームを2行目へ ---------- */
.rc-head{flex-wrap:wrap;align-items:flex-start;column-gap:5px;row-gap:7px;justify-content:flex-start;padding:7px 2px 7px}
.rc-head > .rc-head-l{flex:1 1 0;min-width:auto}   /* min-content（場名＋R＋級別）より狭くしない → 収まらなければ次アイテムが折り返す */
.rc-head-acts{flex:0 0 auto;display:flex;align-items:center;min-width:0}
.rc-head-r{flex:0 0 auto;display:flex;align-items:center;gap:5px}
.rc-head-extra{order:2;flex:0 0 auto;display:flex;align-items:center;gap:5px;margin-left:auto}
/* レース名（サブタイトル）は全幅の独立行に。1行強制カット・省略記号をやめて全文表示（長い時は折り返す） */
.rc-head > .rc-meet{order:1;flex:1 1 100%;width:100%;margin-top:1px;display:block;overflow:visible;-webkit-line-clamp:unset;-webkit-box-orient:initial;white-space:normal;overflow-wrap:anywhere;line-height:1.55;font-size:11.5px;color:var(--muted);letter-spacing:.02em}
.rc-airbtn{flex:0 0 auto;display:inline-flex;align-items:center;justify-content:center;gap:3px;min-height:32px;padding:4px 8px;border-radius:9px;border:1px solid #FFD75E;background:linear-gradient(135deg,rgba(245,215,127,.26),rgba(212,175,55,.08));color:#FFE9A8;font-family:var(--sans);font-size:12.5px;font-weight:800;letter-spacing:.01em;line-height:1.15;white-space:nowrap;cursor:pointer;touch-action:manipulation;-webkit-tap-highlight-color:transparent;box-shadow:0 2px 8px rgba(0,0,0,.35),inset 0 1px 0 rgba(255,240,184,.2)}
.rc-airbtn .ic{width:14px;height:14px;flex-shrink:0;color:#FFD766}
.rc-airbtn:active{transform:scale(.98)}
.rc-airbtn.is-on{color:#1b1404;background:linear-gradient(135deg,#FFF1BE 0%,#F5D77F 45%,#D4AF37 100%);border-color:#FFF3C4;box-shadow:0 3px 10px rgba(212,175,55,.3),inset 0 1px 0 rgba(255,255,255,.6)}
.rc-airbtn.is-on .ic{color:#1b1404}
/* 1行目のヘッダーを詰めて、レース名・級別・締切予定が潰れず バーチャルベットまで収まるサイズ調整（390/360対応） */
/* 2026-12-26 18: レース名・サブタイトルを二回り大きく（場名27px/R24px/場コード25px・12px/サブタイトル14.5px #c8cdd8・360は24/22/22/13.5）。
   390/360 の全13場×12R で 1行目（場コード〜場名〜R〜級別・締切予定・バーチャルベット）が折り返さないよう、ヘッダー内の余白・ボタン・締切ボックスのみ圧縮 */
@media (max-width:639.98px){
  .rc-head{gap:7px 1px;padding:7px 1px 7px}
  .rc-head-r{gap:4px}
  .rc-head-l{gap:2px;padding-left:1px}
  .rc-jcd{display:inline-flex;align-items:center;justify-content:center;min-width:25px;box-sizing:border-box;font-size:12px;padding:1px 3px;margin-top:2px;line-height:1.45;letter-spacing:.02em}
  .rc-ven{gap:2px;line-height:1.15}
  .rc-ven b{font-size:27px;letter-spacing:.01em}
  .rc-ven span{font-size:24px;font-weight:600;letter-spacing:0}
  .rc-ven .grd{font-size:9.5px;padding:0 2px;line-height:1.5;letter-spacing:0}
  .rc-close{padding:2px 2px}
  .rc-close small{font-size:8.5px;letter-spacing:.04em}
  .rc-close b{font-size:17px}
  .rc-close .rc-dl{font-size:10.5px}
  .rc-head > .rc-meet{font-size:14.5px;line-height:1.5;margin-top:2px;color:#c8cdd8}
  .rc-airbtn{font-size:11.5px;padding:4px 6px;gap:2px}
  .rc-airbtn .ic{width:13px;height:13px}
}
@media (max-width:389.98px){
  .rc-head{gap:7px 1px;padding:7px 1px 7px}
  .rc-head-l{gap:2px;padding-left:1px}
  .rc-jcd{min-width:21px;font-size:11px;padding:1px 2.5px;letter-spacing:.02em}
  .rc-airbtn{font-size:11.5px;padding:4px 5px;min-height:31px}
  .rc-airbtn .ic{width:12px;height:12px}
  .rc-ven{gap:1px}
  .rc-ven b{font-size:24px;letter-spacing:0}
  .rc-ven span{font-size:22px}
  .rc-ven .grd{font-size:9px;padding:0 1px}
  .rc-close{padding:2px 1px}
  .rc-close small{font-size:8.5px}
  .rc-close b{font-size:16px}
  .rc-close .rc-dl{font-size:10.5px}
  .rc-head > .rc-meet{font-size:13.5px;line-height:1.5;color:#c8cdd8}
}
.rc-stickybar:not(.is-stuck){display:none}
.rc-stickybar.is-stuck{display:flex;position:fixed;top:calc(var(--topbar-h) + var(--archbar-h, 0px) + var(--mtabbar-h, 56px));z-index:50;margin:0}
/* ---------- 2026-12-26: 全場データのサブタブ（.sgrid）をスリム固定バーの直下に sticky 追従 ---------- */
.rcard[data-view="all"] .sgrid{position:sticky;top:calc(var(--topbar-h) + var(--archbar-h, 0px) + var(--mtabbar-h, 56px) + var(--rcsb-h, 42px) + 2px);z-index:49;background:#0b0d14;border-radius:10px}
.rcard[data-view="all"] .sgrid.is-stuck{box-shadow:0 0 0 1px rgba(245,215,127,.55),0 4px 14px rgba(0,0,0,.5),inset 0 1px 0 rgba(255,240,184,.14);background:linear-gradient(180deg,rgba(22,20,13,.992),rgba(10,12,18,.994))}


/* ---------- 2026-12-26: 枠別データ 決まり手 全6艇統一表（1C行の小さな役割ラベル） ---------- */
.cmp6.kim-cmp td.cmp6-v .kim-cl{display:block;font-family:var(--sans);font-size:10px;font-weight:700;letter-spacing:.02em;line-height:1.15;color:#D8C08A;margin:0 0 1px;white-space:nowrap}
.cmp6.kim-cmp td.cmp6-v.r1 .kim-cl{color:#FFD95A}
.cmp6.kim-cmp td.cmp6-v.r2 .kim-cl{color:#FFF3C4}
.cmp6.kim-cmp td.cmp6-v.r3 .kim-cl{color:#F2F3F6}
.cmp6.kim-cmp td.cmp6-v.is-na .kim-cl{display:none}
@media (max-width:389.98px){.cmp6.kim-cmp td.cmp6-v .kim-cl{font-size:9.5px}}

/* 2026-12-27 朝②: 枠別データ専用だった1〜3位の別配色（旧: 金・銀・灰の上書き）を撤去し、
   モーター比較・ヒートマップと同じ .cmp6 標準の r1（金枠＋薄赤グラデ・金文字）／r2（銀枠＋薄青グラデ）／
   r3（白枠＋薄グレー）に統一。対象＝「1着率・2連対率・3連対率」「決まり手」「平均ST」の3表。 */

/* ---------- 2026-12-26 19: 中項目見出し（◆ .cmp6-sec）を14.5〜15px・太字ゴールドに拡大（表とのメリハリ） ---------- */
.cmp6-sec{font-size:14.5px;font-weight:800;color:#F8E2A0;letter-spacing:.02em;line-height:1.32;gap:6px;margin:12px 0 3px}
.cmp6-sec::before{width:6px;height:6px}
.cmp6-sec > em{font-weight:600}
@media (min-width:640px){.spane-head h4{font-size:15px}}
@media (max-width:639.98px){
  .cmp6-sec{font-size:15px;letter-spacing:.01em;gap:5px;margin:11px 0 3px}
  .cmp6-sec .srz-tot{font-size:12.5px}
  .cmp6-sec .rc10-tag{font-size:12px}
}

/* ---------- 2026-12-26 19: 説明文（.mx-note）の折りたたみアコーディオン（黒×金バー・初期閉じ） ---------- */
details.mx-acc{margin:8px 0 4px;border:1px solid rgba(212,175,55,.32);border-radius:11px;background:linear-gradient(180deg,rgba(26,23,13,.94),rgba(11,11,15,.95));box-shadow:inset 0 1px 0 rgba(255,240,184,.07),0 2px 8px rgba(0,0,0,.25)}
details.mx-acc > summary.mx-acc-sum{display:flex;align-items:center;gap:6px;list-style:none;cursor:pointer;padding:8px 11px;font-family:var(--sans);font-size:13px;font-weight:700;letter-spacing:.03em;line-height:1.3;color:#F5D77F;-webkit-tap-highlight-color:transparent;-webkit-user-select:none;user-select:none;touch-action:manipulation}
details.mx-acc > summary.mx-acc-sum::-webkit-details-marker{display:none}
details.mx-acc > summary.mx-acc-sum::marker{content:""}
details.mx-acc .mx-acc-tri{display:inline-block;font-size:11px;line-height:1;color:#FFD766;transition:transform .15s}
details.mx-acc[open] > summary.mx-acc-sum .mx-acc-tri{transform:rotate(180deg)}
details.mx-acc[open] > summary.mx-acc-sum{border-bottom:1px solid rgba(212,175,55,.2);background:linear-gradient(180deg,rgba(245,215,127,.10),rgba(245,215,127,0));border-radius:10px 10px 0 0}
details.mx-acc > summary.mx-acc-sum:focus-visible{outline:2px solid #F5D77F;outline-offset:-3px}
.mx-acc-body{padding:2px 11px 9px}
.mx-acc-body > .mx-note:first-child{margin-top:6px}
.mx-acc-body > .mx-note:last-child{margin-bottom:0}
@media (max-width:639.98px){
  details.mx-acc > summary.mx-acc-sum{font-size:13.5px;padding:9px 11px;min-height:40px;box-sizing:border-box}
}
@media (max-width:389.98px){
  details.mx-acc > summary.mx-acc-sum{font-size:13.5px;padding:9px 10px}
  .mx-acc-body{padding:2px 10px 9px}
}"""

# ---------- 2026-12-26: メインタブ未選択の銀枠（押せるボタンと一目で分かる）＋PGcoin 2段ラベル・コーナー ----------
#  ユーザー：「まっ黒やと押してないときボタンってわかりにくいから…」「ふとめのシルバーでもええけど、金しつこいし」
#  → 未選択は 1.5px のシルバー枠（rgba(203,213,225,.34)）＋ほんのり明るいダーク背景。選択中（金塗り）・緊急妙味R（深紅）とは別物の見た目。
post_css += r"""
.mtab:not(.is-active):not([data-maintab="evr"].has-evr-alert){border:1.5px solid rgba(203,213,225,.34);background:rgba(255,255,255,.03);box-shadow:inset 0 0 0 1px rgba(203,213,225,.12)}
.mtab:not(.is-active):not([data-maintab="evr"].has-evr-alert):hover{border-color:rgba(203,213,225,.52)}
.mtab.mtab-pgcoin{position:relative;gap:3px}
.mtab.mtab-pgcoin::before{content:"";position:absolute;top:2px;right:3px;width:6px;height:6px;border-top:1.5px solid rgba(245,215,127,.72);border-right:1.5px solid rgba(245,215,127,.72);border-top-right-radius:2px;pointer-events:none}
.mtab.is-active.mtab-pgcoin::before{border-color:rgba(74,55,8,.55)}
.mtab .mtab-2l-top{font-family:var(--num);font-size:9.5px;font-weight:800;letter-spacing:.06em;color:#E8C766;text-shadow:0 0 6px rgba(245,200,90,.35)}
.mtab .mtab-2l-bot{font-family:var(--sans);font-size:12px;font-weight:700;letter-spacing:0}
.mtab.is-active .mtab-2l-top{color:#4a3708;text-shadow:none}
.mtab.is-active .mtab-2l-bot{color:#171204}
.mtab[data-maintab="evr"].has-evr-alert .mtab-2l-top{color:#FFD95A}
@media (max-width:389.98px){.mtab .mtab-2l-top{font-size:9.5px}.mtab .mtab-2l-bot{font-size:12px}}
@media (min-width:760px){.mtab .mtab-2l-top{font-size:10.5px}.mtab .mtab-2l-bot{font-size:14px}}

/* ---------- 2026-12-26: 今節レース成績（公式出走表風・黒×金グリッド） ---------- */
.srz-tot{margin-left:6px;font-family:var(--sans);font-size:12px;font-weight:600;font-style:normal;letter-spacing:0;color:var(--muted)}
.srz-list{display:flex;flex-direction:column;gap:5px;margin-top:3px}
.srz-card{border-radius:11px;border:1px solid rgba(245,215,127,.28);background:linear-gradient(180deg,rgba(20,22,32,.92),rgba(10,11,16,.96));box-shadow:0 4px 12px rgba(0,0,0,.3),inset 0 1px 0 rgba(255,255,255,.05);padding:5px 6px 6px}
.srz-head{display:flex;align-items:center;gap:5px;min-width:0;margin-bottom:4px}
.srz-nm{flex:1 1 auto;min-width:0;font-size:13.5px;font-weight:700;color:#F7F3E6;letter-spacing:.01em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.srz-sc,.srz-rk{flex:0 0 auto;display:inline-flex;align-items:baseline;gap:3px;padding:1px 6px;border-radius:999px;border:1px solid rgba(245,215,127,.34);background:rgba(245,215,127,.08);white-space:nowrap}
.srz-sc em,.srz-rk em{font-style:normal;font-size:12px;font-weight:600;color:var(--muted)}
.srz-sc b{font-family:var(--num);font-size:14px;font-weight:800;color:#FFD75E}
.srz-rk b{font-family:var(--num);font-size:13px;font-weight:800;color:#FFF3C8}
.srz-grid{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:3px}
.srz-run{position:relative;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:1px;min-width:0;padding:7px 1px 4px;border-radius:7px;border:1px solid rgba(255,255,255,.12);background:linear-gradient(180deg,rgba(255,255,255,.055),rgba(0,0,0,.16));line-height:1.15;overflow:hidden}
.srz-bar{position:absolute;left:0;right:0;top:0;height:4px;box-shadow:none!important}
.srz-bar.is-none{background:rgba(255,255,255,.12)}
.srz-r{font-style:normal;font-family:var(--num);font-size:12px;font-weight:800;color:#D8C08A;letter-spacing:0;white-space:nowrap;line-height:1.15}
.srz-bot{display:inline-flex;align-items:baseline;justify-content:center;gap:4px;white-space:nowrap;max-width:100%}
.srz-st{font-family:var(--num);font-size:13px;font-weight:800;color:#FBFAF4;white-space:nowrap;line-height:1.15}
.srz-f{font-family:var(--sans);font-size:12px;font-weight:800;color:#E8E6DC;white-space:nowrap;line-height:1.15}
.srz-run.is-1{border-color:#FFD75E;background:linear-gradient(180deg,rgba(245,215,127,.26) 0%,rgba(212,175,55,.09) 100%);box-shadow:inset 0 0 0 1.5px #FFD75E,0 0 8px rgba(245,205,80,.24),0 2px 5px rgba(0,0,0,.45)}
.srz-run.is-1 .srz-r{color:#FFE08A}
.srz-run.is-1 .srz-st{color:#FFF0B8}
.srz-run.is-1 .srz-f{color:#FFD95A;font-weight:900;text-shadow:0 1px 2px rgba(0,0,0,.6)}
.srz-run.is-top{border-color:rgba(245,215,127,.48);background:linear-gradient(180deg,rgba(245,215,127,.12),rgba(0,0,0,.12))}
.srz-run.is-top .srz-f{color:#FFE9A8}
.srz-run.is-pen{border-color:rgba(255,120,130,.55);background:linear-gradient(180deg,rgba(255,90,110,.16),rgba(0,0,0,.12))}
.srz-run.is-pen .srz-f,.srz-run.is-pen .srz-st{color:#FF8A96}
.srz-none{margin:0;padding:4px 2px;font-size:12px;color:var(--muted)}
@media (max-width:389.98px){
  .srz-card{padding:5px 5px 5px}
  .srz-grid{gap:2px}
  .srz-r,.srz-f{font-size:12px}
  .srz-st{font-size:12.5px}
}
"""
# ---------- 2026-12-26 夕③: ピックアップR の「VIPルーム」を「皆様の予想を投稿しよう！」の投稿コーナーだと一目でわかる見出し・ボタンに ----------
post_css += r"""
.pk-catch{display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin:6px 0 0;padding:6px 10px;border-radius:11px;border:1px solid rgba(245,215,127,.5);background:linear-gradient(115deg,rgba(66,53,20,.94) 0%,rgba(24,20,10,.97) 58%,rgba(48,37,14,.94) 100%);box-shadow:inset 0 1px 0 rgba(255,240,190,.18),0 3px 10px rgba(0,0,0,.3)}
.pk-catch-k{flex-shrink:0;font-family:var(--num);font-size:10px;font-weight:800;letter-spacing:.08em;padding:2px 7px;border-radius:999px;color:#1b1404;background:linear-gradient(135deg,#FFF1BE 0%,#F5D77F 40%,#D4AF37 100%);box-shadow:0 1px 4px rgba(0,0,0,.3)}
.pk-catch b{font-family:var(--serif);font-size:15px;font-weight:800;letter-spacing:.05em;line-height:1.3;background:linear-gradient(180deg,#FFF8E0 0%,#FFD75E 52%,#D4AF37 100%);-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent;white-space:nowrap}
.pk-catch-go{margin-left:auto;font-family:var(--num);font-size:15px;font-weight:800;color:#FFD75E;line-height:1}
/* 2026-12-28 02:55: ピックアップ行ボタンは3行目・右詰めの文字幅ぴったりなコンパクトピルへ（全幅のべた塗りをやめ、黒×金枠。左右は文字1字ぶん程度の余白） */
.pk-vipgo{font-size:11px;padding:0 11px;gap:2px}
.pk-vipgo .pk-vipgo-v{font-weight:700;opacity:.9}
.rr-vip{font-size:11.5px;padding:0 6px;gap:0}
.rr-vip .rr-vip-v{font-weight:700;opacity:.9}
.pk-item .pk-main{overflow:hidden;text-overflow:ellipsis}
.pk-foot{font-size:11px;line-height:1.55}
@media (max-width:389.98px){
  .pk-catch{padding:5px 8px;gap:5px}
  .pk-catch b{font-size:14px;letter-spacing:.03em}
  .pk-vipgo{font-size:11px;padding:0 10px}
  .rr-vip{font-size:11.5px;padding:0 5px}
  .pk-vipbtn span{font-size:13.5px}
}
"""

# ---------- 2026-12-26 夕④: 艇カラーバーを太め＆2号艇は濃チャコール＋銀縁 ----------
post_css += r"""
/* 艇カラーバー（今節レース成績 srz-bar／直近10走 r10m-bar）: 太め5px、2号艇は濃チャコール＋銀の縁取りで一目でわかる */
.srz-run{padding-top:8px}
.srz-bar{height:5px}
.r10m-bar.b1,.srz-bar.b1{background:linear-gradient(180deg,#FFFFFF,#E9E4D6)}
.r10m-bar.b2,.srz-bar.b2{background:#1f2430;box-shadow:inset 0 0 0 1.5px #cbd5e1!important}
.r10m-bar.b3,.srz-bar.b3{background:linear-gradient(180deg,#F0564C,#C9281F)}
.r10m-bar.b4,.srz-bar.b4{background:linear-gradient(180deg,#4C86E8,#2258B5)}
.r10m-bar.b5,.srz-bar.b5{background:linear-gradient(180deg,#F7CE3C,#D6A20E)}
.r10m-bar.b6,.srz-bar.b6{background:linear-gradient(180deg,#3BB072,#1E7B4C)}
"""

# ---------- 2026-12-26 夜①: 直近10走フォームを「左に1〜6号艇（行）・右に直近10走を横並び（5列×2段）」へ統一（今節成績と同じ見方） ----------
post_css += r"""
/* 直近10走フォーム: 左列＝1〜6号艇（艇番・選手名・進入コース・平均ST・ST順位）／右＝5列×2段（上段＝直近1〜5走・下段＝6〜10走） */
.r10m{display:flex;flex-direction:column;gap:4px;margin-top:4px}
.r10m-row{display:grid;grid-template-columns:104px minmax(0,1fr);gap:4px;align-items:stretch}
.r10m-boat{display:flex;flex-direction:column;justify-content:center;gap:1px;min-width:0;padding:3px 2px 3px 3px;border-radius:9px;border:1px solid rgba(245,215,127,.26);background:linear-gradient(180deg,rgba(20,24,36,.94),rgba(10,12,18,.97));box-shadow:inset 0 1px 0 rgba(255,255,255,.06),0 2px 6px rgba(0,0,0,.35)}
.r10m-btop{display:flex;align-items:center;gap:4px;min-width:0}
.r10m-btop .cmp6-b{width:22px;height:22px;min-width:22px;font-size:12.5px;line-height:22px;border-radius:6px}
.r10m-nm{flex:1 1 auto;min-width:0;font-size:12.5px;font-weight:700;color:#F7F3E6;letter-spacing:.01em;line-height:1.25;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.r10m-meta{display:block;font-size:10.5px;font-weight:700;color:var(--muted);line-height:1.3;letter-spacing:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.r10m-meta em{font-style:normal;font-family:var(--num);font-size:11px;font-weight:800;color:#FFD75E;margin-right:4px}
.r10m-meta b{font-family:var(--num);font-size:11.5px;font-weight:800;color:#FFF3C4}
.r10m-runs{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:3px;min-width:0}
.r10m-cell{position:relative;display:flex;align-items:center;justify-content:center;min-width:0;padding:8px 1px 4px;border-radius:7px;border:1px solid rgba(255,255,255,.12);background:linear-gradient(180deg,rgba(255,255,255,.055),rgba(0,0,0,.16));line-height:1.15;overflow:hidden}
.r10m-bar{position:absolute;left:0;right:0;top:0;height:5px;box-shadow:none!important}
.r10m-bar.is-none{background:rgba(255,255,255,.12)}
.r10m-bot{display:inline-flex;align-items:baseline;justify-content:center;gap:3px;white-space:nowrap;max-width:100%}
.r10m-st{font-family:var(--num);font-size:13px;font-weight:800;color:#FBFAF4;white-space:nowrap;line-height:1.15}
.r10m-rk{font-family:var(--sans);font-size:12px;font-weight:800;color:#E8E6DC;white-space:nowrap;line-height:1.15}
.r10m-cell.is-1{border-color:#FFD75E;background:linear-gradient(180deg,rgba(245,215,127,.26) 0%,rgba(212,175,55,.09) 100%);box-shadow:inset 0 0 0 1.5px #FFD75E,0 0 8px rgba(245,205,80,.24),0 2px 5px rgba(0,0,0,.45)}
.r10m-cell.is-1 .r10m-st{color:#FFF0B8}
.r10m-cell.is-1 .r10m-rk{color:#FFD95A;font-weight:900;text-shadow:0 1px 2px rgba(0,0,0,.6)}
.r10m-cell.is-top{border-color:rgba(245,215,127,.48);background:linear-gradient(180deg,rgba(245,215,127,.12),rgba(0,0,0,.12))}
.r10m-cell.is-top .r10m-rk{color:#FFE9A8}
.r10m-cell.is-pen{border-color:rgba(255,120,130,.55);background:linear-gradient(180deg,rgba(255,90,110,.16),rgba(0,0,0,.12))}
.r10m-cell.is-pen .r10m-rk,.r10m-cell.is-pen .r10m-st{color:#FF8A96}
.r10m-cell.is-empty{opacity:.38}
@media (max-width:389.98px){
  .r10m-row{grid-template-columns:100px minmax(0,1fr);gap:3px}
  .r10m-runs{gap:2px}
  .r10m-boat{padding:3px 1px 3px 2px}
  .r10m-btop{gap:3px}
  .r10m-btop .cmp6-b{width:21px;height:21px;min-width:21px;font-size:12px;line-height:21px}
  .r10m-nm{font-size:12px}
  .r10m-meta{font-size:10px}
  .r10m-meta em{font-size:10.5px}
  .r10m-meta b{font-size:11px}
  .r10m-st{font-size:12.5px}
  .r10m-rk{font-size:12px}
}
"""

# ---------- 2026-12-26 夕⑤: 確認モーダルのはみ出し修正（高さ制限＋ヘッダー/ボタン常時見え＋中身だけスクロール） ----------
post_css += r"""
/* 小さい画面でも「確定する／キャンセル」が必ず画面内：全体は flex 縦並び・max-height calc(100dvh - 32px)、中身(.cf-body)だけスクロール */
.cf-pop{display:flex;flex-direction:column;overflow:hidden;max-height:calc(100vh - 32px);max-height:calc(100dvh - 32px - env(safe-area-inset-bottom,0px))}
.cf-head{flex:0 0 auto}
.cf-body{flex:1 1 auto;min-height:0;overflow-y:auto;-webkit-overflow-scrolling:touch;overscroll-behavior:contain;padding-right:1px}
.cf-actions{flex:0 0 auto}
.cf-note{flex:0 0 auto}
@media (min-width:640px){.cf-pop{max-height:calc(100dvh - 32px)}}
"""
# ---------- 2026-12-26 夕②: BET ACCEPTED 中央ドカンカード＋確認モーダル赤メタリック太枠＋確定ボタン光沢（すべて静止・アニメなし） ----------
post_css += r"""
/* BET ACCEPTED · HAVE A NICE RACE. を画面中央にドカンと出す豪華黒×金カード（静止のメタリック光沢＋斜めハイライト） */
.sim-toast.is-bet{position:fixed;left:50%;top:50%;bottom:auto;right:auto;transform:translate(-50%,-50%);display:flex;flex-direction:column;align-items:center;gap:12px;width:min(340px,calc(100vw - 32px));max-width:none;padding:26px 20px 22px;border-radius:22px;border:2px solid transparent;color:#FFF3C4;text-align:center;white-space:normal;pointer-events:none;opacity:0;transition:opacity .18s ease;z-index:10000;
  background:
    linear-gradient(115deg,rgba(255,255,255,0) 20%,rgba(255,246,216,.16) 34%,rgba(255,255,255,0) 46%) padding-box,
    linear-gradient(180deg,rgba(34,29,14,.995) 0%,rgba(9,10,15,.998) 100%) padding-box,
    linear-gradient(135deg,#FFF6D8 0%,#E6C766 24%,#B88A20 48%,#F9E7AD 72%,#D4AF37 100%) border-box;
  box-shadow:0 26px 64px rgba(0,0,0,.74),0 0 36px rgba(245,200,90,.32),inset 0 1px 0 rgba(255,255,255,.12)}
.sim-toast.is-bet.is-on{opacity:1;transform:translate(-50%,-50%)}
.sim-toast.is-bet .bt-ic{flex-shrink:0;display:inline-flex;align-items:center;justify-content:center;width:60px;height:60px;border-radius:50%;color:#1b1404;background:linear-gradient(135deg,#FFF6D8 0%,#F5D77F 36%,#D4AF37 72%,#F9E9B8 100%);box-shadow:0 0 18px rgba(245,200,90,.5),inset 0 2px 0 rgba(255,255,255,.75),inset 0 -4px 8px rgba(140,100,15,.3)}
.sim-toast.is-bet .bt-ic .ic{width:32px;height:32px;stroke-width:2.8}
.sim-toast.is-bet .bt-tx{display:flex;flex-direction:column;align-items:center;gap:7px;min-width:0;white-space:normal}
.sim-toast.is-bet .bt-top{display:flex;flex-direction:column;align-items:center;gap:4px;font-size:20px;font-weight:900;line-height:1.2;letter-spacing:.04em;color:#FFD75E;white-space:normal;text-shadow:0 0 14px rgba(245,200,90,.4)}
.sim-toast.is-bet .bt-k{display:block;font-family:var(--num);font-size:11.5px;font-weight:700;letter-spacing:.18em;color:#E8C766;text-shadow:none}
.sim-toast.is-bet .bt-hn{display:block;font-family:var(--num);font-size:20px;font-weight:900;letter-spacing:.05em;line-height:1.2;color:#FFD75E;background:linear-gradient(180deg,#FFF6D8 0%,#FFD75E 46%,#D4AF37 100%);-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent}
.sim-toast.is-bet .bt-dv{display:block;width:74%;height:1px;background:linear-gradient(90deg,transparent,rgba(245,215,127,.8),transparent)}
.sim-toast.is-bet .bt-main{display:block;font-family:var(--num);font-size:15.5px;font-weight:700;letter-spacing:.01em;line-height:1.4;color:#FFF6DD;white-space:normal}
@media (max-width:389.98px){.sim-toast.is-bet{padding:22px 16px 18px;gap:10px}.sim-toast.is-bet .bt-top,.sim-toast.is-bet .bt-hn{font-size:19px}.sim-toast.is-bet .bt-main{font-size:15px}.sim-toast.is-bet .bt-ic{width:54px;height:54px}.sim-toast.is-bet .bt-ic .ic{width:28px;height:28px}}

/* バーチャルベット／VIPルーム投稿の最終確認モーダル: 濃い暗転＋赤メタリック太枠（静止光沢） */
.cf-mask{background:rgba(0,0,0,.78)}
.cf-pop{border:2.5px solid transparent;border-radius:18px;
  background:
    linear-gradient(115deg,rgba(255,255,255,0) 22%,rgba(255,208,216,.10) 36%,rgba(255,255,255,0) 48%) padding-box,
    linear-gradient(180deg,rgba(32,17,21,.995) 0%,rgba(11,8,11,.998) 100%) padding-box,
    linear-gradient(135deg,#ffd6dd 0%,#e11d48 26%,#8f1030 52%,#ff758f 76%,#b3123a 100%) border-box;
  box-shadow:0 0 28px rgba(225,29,72,.35),0 20px 54px rgba(0,0,0,.82),inset 0 1px 0 rgba(255,160,180,.3)}
.cf-pop .cf-kicker{color:#FF8FA3}
.cf-pop .cf-title{color:#FFE3E8}
.cf-pop .cf-badge{background:linear-gradient(135deg,#ffd6dd 0%,#e11d48 55%,#8f1030 100%);color:#fff;box-shadow:0 0 10px rgba(225,29,72,.5)}
/* 確定するボタン: 斜めのハイライト入り静止メタリック金（アニメなし） */
.cf-ok{background:linear-gradient(115deg,#FFF6D8 0%,#F9E7AD 18%,#FFFBEA 30%,#F0D27A 42%,#E6C766 56%,#CDA637 76%,#EFD078 100%);border:1px solid #FFF3C4;box-shadow:0 6px 18px rgba(212,175,55,.35),inset 0 1px 0 rgba(255,255,255,.8),inset 0 -6px 10px rgba(140,100,15,.22)}
"""

# (a) データ引き継ぎカード（収支・順位パネル）
_trf_block = r"""      <!-- ---------- データ引き継ぎ（別ブラウザ・機種変更用） ---------- -->
      <section class="trf-card" id="trf-card" aria-label="データ引き継ぎ（別ブラウザ・機種変更用）">
        <div class="trf-head">
          <span class="trf-ic" aria-hidden="true"><svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><circle cx="8" cy="15" r="3.6"/><path d="M10.6 12.4 19.5 3.5M16.2 6.8l3 3M13.6 9.4l2.6 2.6"/></svg></span>
          <h3 class="trf-title">データ引き継ぎ（別ブラウザ・機種変更用）</h3>
        </div>
        <p class="trf-sub">いまのPGcoin残高・戦績・的中履歴・ニックネームを「引き継ぎコード」にまとめて保存し、別のブラウザや新しいスマホで同じデータに戻せます（コードの有効期限は180日・最新の発行分のみ有効）。</p>
        <div class="trf-block">
          <div class="trf-block-h"><span aria-hidden="true">1</span>この端末のデータを引き継ぎコードにする</div>
          <button type="button" class="trf-btn" id="trf-issue">引き継ぎコードを発行する</button>
          <div class="trf-code" id="trf-code-box" hidden>
            <b id="trf-code-txt">PGS-XXXX-XXXX</b>
            <button type="button" class="trf-copy" id="trf-copy">コードをコピー</button>
          </div>
          <p class="trf-msg" id="trf-issue-msg" role="status" aria-live="polite"></p>
        </div>
        <div class="trf-block">
          <div class="trf-block-h"><span aria-hidden="true">2</span>引き継ぎコードでこの端末に復元する</div>
          <div class="trf-row">
            <input type="text" class="trf-in" id="trf-in" name="transfer-code" placeholder="PGS-XXXX-XXXX" maxlength="14" inputmode="text" autocomplete="off" autocapitalize="characters" spellcheck="false" aria-label="引き継ぎコード">
            <button type="button" class="trf-btn" id="trf-restore">復元する</button>
          </div>
          <p class="trf-msg" id="trf-restore-msg" role="status" aria-live="polite"></p>
        </div>
        <p class="trf-note">※引き継ぎコードは人に見せないでください。復元すると、この端末のいまのPGcoin残高・戦績・履歴は引き継ぎコードの内容に置き換わります。コードの再発行は何度でもでき、新しく発行すると古いコードは無効になります。</p>
      </section>"""
_trf_anchor = '<p class="rk-note">※無料シミュレーション（PGcoin）です。実際のお金・公営投票とは無関係の独自コンテンツで、的中を保証するものではありません。</p>\n'
if 'id="trf-card"' not in t:
    assert _trf_anchor in t, 'trf anchor not found'
    t = t.replace(_trf_anchor, _trf_anchor + _trf_block + '\n', 1)
# (b) トップバー丸ロゴ .brand を1タップ更新ボタン化＋「↻ 更新」ラベル
m_topbrand = re.search(r'<a class="brand" href="#top" aria-label="[^"]*">(.*?)</a>', t, re.S)
assert m_topbrand, 'brand link not found'
_brand_inner = m_topbrand.group(1).rstrip()
_new_brand = ('<button type="button" class="brand" id="refresh-brand" role="button" aria-label="最新データに更新" title="タップで最新データに更新">'
              + _brand_inner + '\n    </button>')
t = t.replace(m_topbrand.group(0), _new_brand, 1)
# (c) ヒーロー右上の金箔スタンプ（.hero-seal）を1タップ更新ボタン化＋真下に密着する「↻ 更新」ラベル（同じ更新ボタンの1セット）
#     2026-12-28 深夜: 「↻ 更新」はエンブレム直下に密着する専用ラベル（button）へ。👁 今日｜累計 カウンターは別位置（下段右）へ分離。
t = t.replace('<svg class="hero-seal" viewBox="0 0 120 120" role="img" aria-label="PEGASUS DATA BANK 金箔エンブレムスタンプ">',
              '<svg class="hero-seal" viewBox="0 0 120 120" role="button" tabindex="0" aria-label="最新データに更新" title="タップで最新データに更新">')
t = t.replace('</svg>\n    <p class="hero-eyebrow">',
              '</svg>\n    <div class="hero-topr" id="hero-topr">\n      ' + PV_COUNTER_HTML + '\n      <button type="button" class="rfr-tag rfr-tag-hero" id="refresh-hero-tag" aria-label="最新データに更新" title="タップで最新データに更新"><b class="rfr-arr" aria-hidden="true">↻</b>更新</button>\n    </div>\n    <p class="hero-eyebrow">', 1)
# (d) メインタブ表記: ピックアップR／緊急妙味R
# 2026-12-26 夜: 8タブ化に伴いラベルは new_nav 側で確定（ピックアップはRを外す／緊急妙味R・緊急前付R）

# ---------- 2026-12-26 夜②: レースヘッダー「バーチャルベット」を2段（上段：小さいPGcoinで／下段：🎫 バーチャルベット）に＋締切ボックス(.rc-close)を少しゆったり幅広に ----------
post_css += r"""
.rc-head{align-items:stretch}
.rc-head-r{align-items:stretch;margin-right:1px}   /* 締切ボックスとバーチャルベットの間隔（ベース5px＋1px＝6px） */
.rc-head-acts{align-items:stretch}
.rc-airbtn{flex-direction:column;align-items:center;justify-content:center;gap:1px;align-self:stretch;padding:3px 8px;min-height:32px;line-height:1.1}
.rc-air-k{display:block;font-family:var(--num);font-size:9.5px;font-weight:700;line-height:1;letter-spacing:.05em;color:#E8C766;text-shadow:0 0 6px rgba(245,200,90,.35);white-space:nowrap}
.rc-air-b{display:inline-flex;align-items:center;justify-content:center;gap:3px;line-height:1.15;white-space:nowrap}
.rc-airbtn.is-on .rc-air-k{color:#4a3708;text-shadow:none}
.rc-close{padding:3px 6px}
@media (max-width:639.98px){
  /* 締切ボックスを広げた分、ヘッダー内の余白を1px単位で詰めて 390/360 の1行を維持 */
  .rc-head{gap:7px 0;padding:7px 0}
  .rc-head-l{gap:1px;padding-left:0}
  .rc-ven{gap:1px}
  .rc-jcd{min-width:22px}
  .rc-ven .grd{padding:0 1px}
  .rc-close .rc-dl{font-size:10px;letter-spacing:0}
  .rc-head-r{margin-right:6px}
  .rc-airbtn{padding:3px 4px;gap:1px}
  .rc-air-k{font-size:9.5px}
  .rc-air-b{gap:2px}
}
@media (max-width:389.98px){
  .rc-close{padding:3px 4px}
  .rc-jcd{min-width:19px}
  .rc-airbtn{padding:3px 4px}
  .rc-air-k{font-size:9px}
}
#panel-rank .blk-sub{white-space:normal;line-height:1.5}
@media (max-width:389.98px){#panel-rank .blk-title small{display:block;margin-left:0;margin-top:1px}}
@media (min-width:760px){
  .rc-air-k{font-size:10.5px}
  .rc-airbtn{padding:3px 10px}
}
"""

# ---------- 2026-12-26 夜③: 2号艇＝黒を維持＆全艇の枠線・カラーバーの縁取りを明るく太めに（背景に沈まない） ----------
post_css += r"""
/* 艇カラーバー（今節レース成績 srz-bar／直近10走 r10m-bar）: 少し太め7px＋明るい縁取り */
.srz-bar,.r10m-bar{height:7px}
.srz-run{padding-top:10px}
.r10m-cell{padding-top:10px}
/* 2号艇バー: 黒（#0A0C10〜#111318）を維持し、明るいシルバー#E2E8F0の縁取り1.5px＋ほのかな光で存在感を出す */
.srz-bar.b2,.r10m-bar.b2{background:linear-gradient(180deg,#111318 0%,#0a0c10 100%)!important;box-shadow:inset 0 0 0 1.5px #E2E8F0,0 0 5px rgba(226,232,240,.4)!important}
/* 1・3・4・5・6号艇バー: ほんのり明るく＋1pxの明るい縁取りで統一感 */
.srz-bar.b1,.r10m-bar.b1{background:linear-gradient(180deg,#FFFFFF 0%,#F4F1E6 100%)!important;box-shadow:inset 0 0 0 1px rgba(255,255,255,.95)!important}
.srz-bar.b3,.r10m-bar.b3{background:linear-gradient(180deg,#FF655C 0%,#DB3028 100%)!important;box-shadow:inset 0 0 0 1px rgba(255,205,198,.92)!important}
.srz-bar.b4,.r10m-bar.b4{background:linear-gradient(180deg,#659BF6 0%,#2B66C8 100%)!important;box-shadow:inset 0 0 0 1px rgba(196,222,255,.92)!important}
.srz-bar.b5,.r10m-bar.b5{background:linear-gradient(180deg,#FFDF6A 0%,#E3B01C 100%)!important;box-shadow:inset 0 0 0 1px rgba(255,247,196,.95)!important}
.srz-bar.b6,.r10m-bar.b6{background:linear-gradient(180deg,#50CB8C 0%,#26945E 100%)!important;box-shadow:inset 0 0 0 1px rgba(190,246,220,.9)!important}
/* セル枠線: ほんのり明るく・少し太め（border1pxを明るく＋inset 1pxの線を追加＝見た目2px）。1着の金枠(.is-1)は詳細度が高いのでそのまま優先 */
.srz-run{border-color:rgba(255,255,255,.24);box-shadow:inset 0 0 0 1px rgba(255,255,255,.14)}
.r10m-cell{border-color:rgba(255,255,255,.24);box-shadow:inset 0 0 0 1px rgba(255,255,255,.14)}
.r10m-boat{border-color:rgba(245,215,127,.42)}
/* 2号艇の艇番バッジ（出走表・ヒートマップ・決まり手・平均ST・直近10走・モーター・今節成績・ピックアップ・確定結果 等）: 黒背景を維持＋明るいシルバーの外枠1.5px */
.boat.b2,.tb.b2,.cmp6-b.b2,.g6c.b2,.ab-no.b2{background:linear-gradient(180deg,#15171d 0%,#0a0c10 100%);color:#F7F4EA;box-shadow:inset 0 0 0 1.5px #D7DEE9,inset 0 1px 0 rgba(255,255,255,.30),0 0 0 0.5px rgba(226,232,240,.55),0 2px 6px rgba(0,0,0,.5)}
.g6c.b2{box-shadow:inset 0 0 0 1.5px #D7DEE9,inset 0 1px 0 rgba(255,255,255,.30),inset 0 -3px 5px rgba(0,0,0,.35),0 0 0 0.5px rgba(226,232,240,.55),0 3px 7px rgba(0,0,0,.5)}
.cmp6-b.b2{box-shadow:inset 0 0 0 1.5px #D7DEE9,inset 0 1px 0 rgba(255,255,255,.30),inset 0 -3px 5px rgba(0,0,0,.3),0 0 0 0.5px rgba(226,232,240,.55),0 2px 5px rgba(0,0,0,.45)}
.tkt .tb.b2,.rr-res .rr-ord .tb.b2{box-shadow:inset 0 0 0 1.5px #D7DEE9,inset 0 1px 0 rgba(255,255,255,.30),0 0 0 0.5px rgba(226,232,240,.55),0 2px 6px rgba(0,0,0,.45)}
.slit-badge.sb2,.slit-boat.sb2{border-color:#D7DEE9;box-shadow:inset 0 0 0 0.5px rgba(215,222,233,.9),0 0 0 0.5px rgba(226,232,240,.4),0 2px 6px rgba(0,0,0,.45)}
/* 1・3・4・5・6号艇の艇番バッジ: 縁取りをほんのり明るく・少し太めに（2号艇の銀枠が最優先） */
.boat:not(.b2){box-shadow:inset 0 0 0 1.5px rgba(255,255,255,.32),0 2px 6px rgba(0,0,0,.45)}
.cmp6-b:not(.b2){box-shadow:inset 0 1px 0 rgba(255,255,255,.42),inset 0 0 0 1.5px rgba(255,255,255,.28),inset 0 -3px 5px rgba(0,0,0,.2),0 2px 5px rgba(0,0,0,.45)}
.g6c:not(.b2){box-shadow:inset 0 1px 0 rgba(255,255,255,.36),inset 0 0 0 1.5px rgba(255,255,255,.28),0 1px 4px rgba(0,0,0,.35)}
/* 直近10走フォームの時系列ガイド（左上＝最新・左→右・上段→下段が一発でわかる1行） */
.r10m-guide{display:flex;align-items:center;justify-content:center;gap:5px;margin:4px 0 5px;padding:4px 8px;border-radius:8px;border:1px solid rgba(245,215,127,.4);background:linear-gradient(90deg,rgba(245,215,127,.16),rgba(245,215,127,.04));font-size:11.5px;line-height:1.3;white-space:nowrap;overflow:hidden;letter-spacing:.01em;color:#F5EEDC;box-shadow:inset 0 1px 0 rgba(255,255,255,.06)}
.r10m-g-arr{flex-shrink:0;font-family:var(--num);font-weight:800;font-size:13px;color:#FFD75E;line-height:1}
.r10m-g-new{flex-shrink:0;font-family:var(--sans);font-weight:800;color:#FFE08A;letter-spacing:.02em}
.r10m-g-txt{font-weight:700;color:#E9E2CF}
@media (max-width:389.98px){.r10m-guide{font-size:11px;gap:4px;padding:4px 6px}.r10m-g-arr{font-size:12.5px}}
/* 全タブのカラーバー補助（旧rc10カード用）も同じ色に揃える */
.rc10-bar{height:5px}
.rc10-bar.b1{background:linear-gradient(180deg,#FFFFFF 0%,#F4F1E6 100%)}
.rc10-bar.b2{background:linear-gradient(180deg,#111318 0%,#0a0c10 100%);box-shadow:inset 0 0 0 1.5px #E2E8F0!important}
.rc10-bar.b3{background:linear-gradient(180deg,#FF655C 0%,#DB3028 100%)}
.rc10-bar.b4{background:linear-gradient(180deg,#659BF6 0%,#2B66C8 100%)}
.rc10-bar.b5{background:linear-gradient(180deg,#FFDF6A 0%,#E3B01C 100%)}
.rc10-bar.b6{background:linear-gradient(180deg,#50CB8C 0%,#26945E 100%)}
"""

# ---------- 2026-12-26 夜④（追加要望）: バーチャルベットボタン上段「PGcoinで」(.rc-air-k) を拡大（9.5px→11.5px / ≤389.98px 11px / PC 12px） ----------
post_css += r"""
.rc-air-k{font-size:11.5px;letter-spacing:.03em}
@media (max-width:389.98px){.rc-air-k{font-size:11px}}
@media (min-width:760px){.rc-air-k{font-size:12px}}
"""

# ---------- 2026-12-26 夜⑤: 枠別データ「🔄 進入コース切替（前付シミュレート）」コントロール ----------
post_css += r"""
/* 枠別データ上部のスリムな進入コース切替: 各艇の行に 1C〜6C のピル（タップで入れ替え）＋枠なりリセット＋変更中バッジ */
.csw{margin:2px 0 9px;border-radius:12px;padding:7px 8px 8px;border:1.5px solid rgba(245,215,127,.34);background:linear-gradient(180deg,rgba(28,25,17,.96) 0%,rgba(11,12,17,.98) 100%);box-shadow:0 4px 14px rgba(0,0,0,.32),inset 0 1px 0 rgba(255,240,190,.08)}
.csw.is-mod{border-color:#FFD75E;box-shadow:0 0 0 1px rgba(255,215,90,.32),0 4px 14px rgba(0,0,0,.35),inset 0 1px 0 rgba(255,240,190,.14)}
.csw-head{display:flex;align-items:center;gap:6px;min-width:0;margin-bottom:5px}
.csw-title{flex:1 1 auto;min-width:0;display:inline-flex;align-items:center;gap:4px;font-family:var(--serif);font-size:13px;font-weight:800;color:#FFE9A8;letter-spacing:.01em;line-height:1.3;white-space:nowrap;overflow:hidden}
.csw-t-main{font-weight:800}
.csw-t-sub{font-family:var(--sans);font-size:10.5px;font-weight:700;color:#D9C48E;letter-spacing:0}
.csw-ic{flex-shrink:0;font-size:13px;line-height:1}
.csw-badge{flex-shrink:0;display:inline-flex;align-items:center;padding:1px 8px;border-radius:999px;border:1px solid rgba(203,213,225,.4);background:rgba(255,255,255,.05);font-family:var(--sans);font-size:11.5px;font-weight:800;color:#C9D2E0;line-height:1.5;white-space:nowrap}
.csw-badge.is-on{border-color:#FFF3C4;background:linear-gradient(135deg,#FFF6D8 0%,#F5D77F 45%,#D4AF37 100%);color:#1b1404;box-shadow:0 0 10px rgba(245,215,127,.55)}
.csw-list{display:flex;flex-direction:column;gap:2px}
.csw-row{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:center;gap:5px;padding:1px 3px 1px 2px;border-radius:8px;border:1px solid transparent}
.csw-row.is-mod{border-color:rgba(245,215,127,.55);background:linear-gradient(90deg,rgba(245,215,127,.16),rgba(245,215,127,.03))}
.csw-boat{display:flex;align-items:center;gap:4px;min-width:0}
.csw-boat .cmp6-b{width:22px;height:22px;min-width:22px;line-height:22px;font-size:12.5px;border-radius:6px}
.csw-nm{flex:1 1 auto;min-width:0;font-size:12px;font-weight:700;color:#F7F3E6;letter-spacing:.01em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.csw-row.is-mod .csw-nm{color:#FFE08A}
.csw-pills{display:grid;grid-template-columns:repeat(6,30px);gap:3px}
.csw-pill{appearance:none;-webkit-appearance:none;display:inline-flex;align-items:center;justify-content:center;height:26px;padding:0;margin:0;border-radius:7px;border:1px solid rgba(203,213,225,.34);background:rgba(255,255,255,.04);color:#CBD5E1;font-family:var(--num);font-size:12px;font-weight:800;line-height:1;cursor:pointer;touch-action:manipulation}
.csw-pill.is-orig{border-color:rgba(245,215,127,.45);color:#E8D9A8}
.csw-pill.is-on{border-color:#FFF3C4;background:linear-gradient(135deg,#FFF6D8 0%,#F5D77F 45%,#D4AF37 100%);color:#1b1404;box-shadow:0 1px 6px rgba(245,215,127,.5),inset 0 1px 0 rgba(255,255,255,.6)}
.csw-foot{display:flex;flex-wrap:nowrap;align-items:center;gap:6px;margin-top:6px}
.csw-hint{flex:1 1 0;min-width:0;font-size:11px;font-weight:600;color:var(--muted);line-height:1.35}
.csw-reset{flex-shrink:0;margin-left:auto;min-height:28px;padding:2px 10px;border-radius:999px;border:1px solid #FFE08A;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 40%,#CDA637 72%,#EFD078 100%);color:#171204;font-family:var(--sans);font-size:12px;font-weight:800;line-height:1.2;white-space:nowrap;cursor:pointer;touch-action:manipulation;box-shadow:0 2px 8px rgba(212,175,55,.25),inset 0 1px 0 rgba(255,255,255,.55)}
.csw-reset:disabled{opacity:.42;filter:grayscale(.5);cursor:default;box-shadow:none}
.csw-reset:active:not(:disabled){transform:scale(.97)}
@media (max-width:389.98px){
  .csw{padding:6px 6px 7px}
  .csw-title{font-size:12px}
  .csw-t-sub{font-size:10px}
  .csw-pills{grid-template-columns:repeat(6,27px);gap:2px}
  .csw-pill{height:25px;font-size:11.5px}
  .csw-boat .cmp6-b{width:21px;height:21px;min-width:21px;line-height:21px;font-size:12px}
  .csw-nm{font-size:11.5px}
}
"""


# =====================================================================
# 2026-12-26 夜: 大型刷新（8タブ・緊急前付R・1枚VIPカード・3段階VIP/累計資産・3期間勝率・折りたたみコース切替）
# =====================================================================
post_css += r"""
/* ---------- ① メインタブ 8タブ（上段4＋下段4・対称） ---------- */
.mtab-in{grid-template-columns:repeat(12,minmax(0,1fr));gap:4px;padding:5px 12px}
.mtab[data-maintab="all"],.mtab[data-maintab="pick"],.mtab[data-maintab="evr"],.mtab[data-maintab="mae"]{grid-column:span 3}
.mtab[data-maintab="free"],.mtab[data-maintab="vip"],.mtab[data-maintab="rank"],.mtab[data-maintab="tilt"],.mtab[data-maintab="water"]{grid-column:span 3}
@media (max-width:429.98px){
  .mtab{font-size:11px;letter-spacing:-.01em;gap:1px;padding:0 1px}
  .mtab .mtab-ic{font-size:.95em}
  .mtab > span{font-size:1em}
  .mtab-in{gap:4px;padding:5px 10px}
}
@media (max-width:374.98px){ .mtab{font-size:10.2px} .mtab .mtab-ic{font-size:.9em} }
@media (min-width:760px){ .mtab{height:40px;font-size:13.5px;padding:0 8px;gap:4px} }

/* ---------- ② 🔥 緊急前付R タブ（青点滅＋件数バッジ）＋青テロップ ---------- */
.mtab[data-maintab="mae"] .mtab-ic{color:#7CC8FF}
.mtab[data-maintab="mae"].is-active .mtab-ic{color:#0b1220}
.mtab.has-mae-badge::after{content:attr(data-mae-count);position:absolute;top:-5px;right:1px;min-width:16px;height:16px;padding:0 4px;border-radius:999px;display:inline-flex;align-items:center;justify-content:center;font-family:var(--num);font-size:11px;font-weight:800;line-height:1;color:#fff;background:linear-gradient(135deg,#3FB6FF,#1565E0);border:1px solid #BFE6FF;box-shadow:0 0 6px rgba(50,150,255,.6);pointer-events:none}
.mtab[data-maintab="mae"].has-mae-alert{animation:maeTabPulse 1.9s ease-in-out infinite;border-color:#3FA9FF;background:linear-gradient(180deg,rgba(12,38,72,.96),rgba(6,14,28,.97));color:#DDF0FF}
.mtab[data-maintab="mae"].has-mae-alert .mtab-ic{color:#8FD3FF}
.mtab[data-maintab="mae"].has-mae-alert.is-active{background:linear-gradient(135deg,#BFE6FF 0%,#5BB8FF 45%,#1E78E0 100%);color:#04101e;border-color:#D8F0FF}
@keyframes maeTabPulse{0%,100%{box-shadow:0 0 0 1px rgba(80,170,255,.35),0 0 6px rgba(30,120,230,.25);opacity:1}50%{box-shadow:0 0 0 2px rgba(120,190,255,.9),0 0 16px rgba(40,130,255,.7);opacity:.86}}
.mae-banner{display:flex;align-items:center;justify-content:space-between;gap:6px;width:calc(100% - 24px);max-width:var(--wrap);margin:0 auto 6px;min-height:42px;padding:5px 9px;border-radius:11px;border:1.5px solid #3FA9FF;background:linear-gradient(135deg,rgba(8,30,60,.98) 0%,rgba(6,18,38,.99) 46%,rgba(4,8,16,.99) 100%);color:#DDF0FF;font-family:var(--sans);font-size:13px;font-weight:800;letter-spacing:.02em;line-height:1.2;cursor:pointer;touch-action:manipulation;box-shadow:0 0 0 1px rgba(110,190,255,.25),0 0 14px rgba(30,110,230,.5),inset 0 1px 0 rgba(190,225,255,.2);animation:maeBannerPulse 1.8s ease-in-out infinite}
.mae-banner[hidden]{display:none}
.mae-banner .evr-banner-main{display:inline-flex;align-items:center;gap:4px;min-width:0;white-space:nowrap}
.mae-banner .evr-banner-siren{display:inline-flex;align-items:center;color:#8FD3FF;filter:drop-shadow(0 0 4px rgba(60,150,255,.9))}
.mae-banner .evr-banner-siren .ic{width:16px;height:16px;display:block}
.mae-banner .evr-banner-tx{color:#DDF0FF}
.mae-banner .evr-banner-tx b{font-family:var(--num);font-size:16px;font-weight:800;color:#9BD8FF;margin:0 1px;text-shadow:0 0 8px rgba(60,150,255,.7)}
.mae-banner .evr-banner-go{flex-shrink:0;display:inline-flex;align-items:center;gap:2px;padding:4px 7px;border-radius:8px;font-size:12.5px;font-weight:800;color:#04101e;background:linear-gradient(135deg,#E6F5FF 0%,#8FD0FF 45%,#3E9BFF 100%);border:1px solid #BFE6FF;box-shadow:0 2px 10px rgba(40,130,255,.45);white-space:nowrap}
.mae-banner .evr-banner-go i{font-style:normal;font-family:var(--num)}
@keyframes maeBannerPulse{0%,100%{opacity:1;box-shadow:0 0 0 1px rgba(110,190,255,.25),0 0 10px rgba(30,110,230,.35),inset 0 1px 0 rgba(190,225,255,.2)}50%{opacity:.88;box-shadow:0 0 0 2px rgba(130,200,255,.85),0 0 24px rgba(50,140,255,.75),inset 0 1px 0 rgba(210,235,255,.3)}}
@media (max-width:389.98px){.mae-banner{font-size:12px;padding:5px 7px;gap:4px}.mae-banner .evr-banner-tx b{font-size:14px}.mae-banner .evr-banner-go{font-size:12px;padding:4px 6px}}
@media (prefers-reduced-motion:reduce){.mae-banner,.mtab[data-maintab="mae"].has-mae-alert{animation:none}}
#evr-banner{margin-bottom:0}
/* 緊急前付R 専用ビュー（青アクセント） */
#panel-mae .evr-head{border-color:rgba(63,169,255,.45)}
#panel-mae .evr-title{color:#DDF0FF}
#panel-mae .evr-siren{color:#8FD3FF}
#panel-mae .evr-live{background:linear-gradient(135deg,#2563EB,#0EA5E9);border-color:#BFE6FF;color:#fff}
#panel-mae .mae-dot{background:#3FA9FF;box-shadow:0 0 8px rgba(63,169,255,.9)}
#panel-mae .mae-grp-open .evr-grp-h{color:#9BD8FF}
#panel-mae .mae-grp-open .evr-grp-h b{color:#9BD8FF}
#panel-mae .evr-card{border-color:rgba(63,169,255,.55)}
#panel-mae .evr-card.is-closed{border-color:rgba(120,150,190,.3)}
#panel-mae .evr-no{background:linear-gradient(135deg,#2563EB,#0EA5E9);color:#fff}
#panel-mae .evr-cd{border-color:rgba(63,169,255,.6);background:linear-gradient(135deg,rgba(12,40,80,.9),rgba(6,18,38,.9));color:#9BD8FF;box-shadow:0 0 8px rgba(40,130,255,.3)}
.mae-tags{display:flex;flex-wrap:wrap;gap:4px 5px;margin:5px 0 4px}
.mae-tag{display:inline-flex;align-items:center;gap:2px;padding:2px 7px 2px 4px;border-radius:999px;border:1px solid rgba(63,169,255,.55);background:linear-gradient(180deg,rgba(12,34,64,.95),rgba(6,14,28,.96));color:#DDF0FF;font-size:12px;font-weight:800;line-height:1.4;white-space:nowrap}
.mae-tag .tb{width:22px;height:22px;border-radius:6px;font-size:13px;margin-right:2px}
.mae-tag b{font-family:var(--num);font-size:14px;color:#8FD3FF;margin:0 1px}
.mae-tag em{font-style:normal;font-size:10.5px;font-weight:800;color:#9BD8FF;margin-left:2px}
.mae-tag.is-out{border-color:rgba(245,215,127,.5);background:linear-gradient(180deg,rgba(40,34,16,.95),rgba(16,13,8,.96));color:#FFE9A8}
.mae-tag.is-out b{color:#FFD75E}
.mae-tag.is-out em{color:#D8C08A}
.mae-order{display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin:2px 0 6px}
.mae-order-k{font-size:11px;font-weight:800;color:#9BD8FF;letter-spacing:.02em;white-space:nowrap}
.mae-order-b{display:inline-flex;align-items:center;gap:1px}
.mae-order-b .tb{width:22px;height:22px;border-radius:6px;font-size:13px}
.mae-dash{font-style:normal;color:#57708f;font-family:var(--num);font-size:12px;margin:0 1px}
#panel-mae .evr-btn.mae-gobtn{background:linear-gradient(135deg,#1E78E0 0%,#2563EB 55%,#0EA5E9 100%);color:#fff;border-color:#BFE6FF}
#panel-mae .evr-btn.mae-betbtn{background:linear-gradient(135deg,#FFF6D8 0%,#F5D77F 45%,#D4AF37 100%);color:#1b1404;border-color:#fff3c4}
.mae-about{border-color:rgba(63,169,255,.3);background:rgba(10,20,34,.72)}
#mae,#panel-mae{--mae-b:#3FA9FF}
#mae{border-color:rgba(63,169,255,.55);background:radial-gradient(120% 100% at 50% -25%,rgba(50,130,255,.22),rgba(50,130,255,0) 62%),linear-gradient(180deg,rgba(9,23,42,.94),rgba(9,10,14,.98));box-shadow:0 10px 26px rgba(0,0,0,.42),inset 0 1px 0 rgba(160,210,255,.14)}
#mae .evr-siren{color:#EAF6FF;background:linear-gradient(160deg,#1E78E0,#0B2E63);box-shadow:0 0 0 1px rgba(160,210,255,.45),0 3px 12px rgba(30,110,230,.5)}
#mae .evr-title{color:#DDF0FF;text-shadow:0 0 14px rgba(60,150,255,.5),0 1px 0 rgba(0,0,0,.6)}
#mae .evr-kicker{color:#A8D4FF}
#mae .evr-card{background:linear-gradient(180deg,rgba(10,24,44,.9),rgba(12,12,16,.96));border-color:rgba(63,169,255,.42)}
#mae .evr-none .ic{color:#8FD3FF}
#mae .evr-grp-hist .evr-grp-h{color:#9FB8D8}

/* ---------- ③ ヒーロー: 大きめ日付（のみ）＋コピー ---------- */
.hero .hero-eyebrow{padding-right:64px}
.hero .hero-eyebrow #hero-date{font-family:var(--num);font-size:18px;font-weight:800;letter-spacing:.08em;color:#F7E6AE;text-shadow:0 2px 10px rgba(0,0,0,.7);line-height:1.25}
@media (min-width:900px){.hero .hero-eyebrow #hero-date{font-size:20px}}
.hero-sub .hs-seg{display:inline-block;white-space:nowrap}

/* ---------- ④ 折りたたみ 進入コース切替（1行スリムバー） ---------- */
.csw{padding:5px 8px 6px}
.csw-bar{display:flex;align-items:center;gap:6px;min-width:0}
.csw-toggle{flex:1 1 auto;min-width:0;display:flex;align-items:center;justify-content:space-between;gap:6px;padding:4px 2px;border:0;background:none;color:inherit;font:inherit;cursor:pointer;touch-action:manipulation}
.csw-bar-l{display:inline-flex;align-items:center;gap:5px;min-width:0}
.csw-bar-t{font-size:12.5px;font-weight:800;color:#F7F3E6;letter-spacing:.01em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.csw.is-mod .csw-bar-t{color:#FFE08A}
.csw-tg{flex-shrink:0;display:inline-flex;align-items:center;gap:2px;padding:3px 8px;border-radius:999px;border:1px solid rgba(245,215,127,.55);background:linear-gradient(180deg,rgba(64,52,22,.85),rgba(24,20,10,.85));color:#FFE9A8;font-size:11.5px;font-weight:800;white-space:nowrap}
.csw-chev{font-style:normal;display:inline-block;transition:transform .2s ease}
.csw.is-open .csw-chev{transform:rotate(180deg)}
.csw-reset-bar{flex-shrink:0;min-height:26px;padding:0 8px;font-size:11px}
.csw-list{margin-top:6px;padding-top:6px;border-top:1px solid rgba(245,215,127,.2)}
@media (max-width:389.98px){ .csw-bar-t{font-size:12px} .csw-tg{font-size:11px;padding:3px 6px} }

/* ---------- ⑤ 進入コース別 1着率・2連対率・3連対率（3ヶ月｜6ヶ月｜1年 1タップ切替・1艇1行6行） ---------- */
/* .k3-wrap は .cmp6-wrap と共用（2026-12-27 朝: 角丸11px・立体ボックス統一） */
.k3-tabs{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:4px;padding:5px 5px 4px;border-bottom:1px solid rgba(245,215,127,.2);background:rgba(255,255,255,.02)}
.k3-tab{min-height:34px;padding:3px 4px;border-radius:9px;border:1px solid rgba(245,215,127,.32);background:linear-gradient(180deg,rgba(36,32,20,.92),rgba(14,13,10,.94));color:#CFBF92;font-family:var(--sans);font-size:13px;font-weight:800;letter-spacing:.02em;white-space:nowrap;cursor:pointer;touch-action:manipulation;-webkit-tap-highlight-color:transparent}
.k3-tab.is-active{color:#171204;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 38%,#CDA637 70%,#EFD078 100%);border-color:#FFF3C4;box-shadow:0 3px 10px rgba(212,175,55,.25),inset 0 1px 0 rgba(255,255,255,.6)}
.k3-tab:active{transform:scale(.97)}
/* 2026-12-27 朝: 上の「進入コース別 1着率・2連対率・3連対率」表を下の決まり手／平均ST表（table.cmp6）と同じ
   角丸ダーク立体ボックス型に統一。表本体は class="cmp6 k3"＋.cmp6-wrap を共用し、平坦格子の旧 .k3 専用セル装飾は撤去。
   1〜3位ハイライトは .cmp6 標準の r1／r2／r3（モーター比較・ヒートマップと同じ配色）を適用。 */
table.k3[hidden]{display:none}
.k3-wrap{padding:2px}
@media (max-width:389.98px){ .k3-tab{font-size:12.5px;min-height:33px} }

/* ---------- ⑥ 1枚VIPカード（利用可能額・今週収支・累計資産）2026-12-26 最高級リニューアル ---------- */
/* 二重ゴールド枠（外側太めメタリック＋内側ヘアライン）・角装飾・透かし・斜め光沢・金文字・立体ICチップ */
.vipcard{
  --vc-frame:linear-gradient(135deg,#fffbe6 0%,#e9c968 10%,#a1721a 24%,#f8e4a2 38%,#c79e34 52%,#fff3c4 66%,#a67c1c 80%,#f0d070 92%,#8a6414 100%);
  --vc-hair:linear-gradient(135deg,#fff8dc 0%,#e6c45c 22%,#8f6a18 48%,#f7e3a0 72%,#a67c1c 100%);
  --vc-hair-c:rgba(250,228,160,.62);
  --vc-cnr1:#FFF6D2; --vc-cnr2:#E2BD55;
  --vc-num-grad:linear-gradient(180deg,#fff9dc 0%,#ffe9a0 20%,#f5d77f 42%,#d4a93c 60%,#f9e7ad 80%,#c99b2c 100%);
  --vc-num-fx:drop-shadow(0 1px 0 rgba(40,26,0,.7)) drop-shadow(0 0 6px rgba(245,215,127,.5));
  --vc-ink:#F7E6AE; --vc-sub:#C9B98A; --vc-gold-txt:#F5D77F;
  --vc-wm-col:#f5d77f; --vc-wm-op:.17;
  --vc-guil-col:rgba(245,215,127,.5);
  position:relative;padding:12px 12px 11px;border-radius:20px;border:3px solid transparent;color:#f4ecd6;overflow:hidden;
  background:
    linear-gradient(148deg,#241f15 0%,#0b0b0d 28%,#141109 60%,#20190c 100%) padding-box,
    var(--vc-frame) border-box;
  box-shadow:0 14px 32px rgba(0,0,0,.62),0 3px 9px rgba(0,0,0,.5),0 0 0 1px rgba(0,0,0,.55),0 0 26px rgba(212,175,55,.22),inset 0 1px 0 rgba(255,255,255,.16);
}
.vc-guil,.vc-wm,.vc-gem,.vc-shine{position:absolute;display:block;pointer-events:none;z-index:0}
.vc-guil{inset:0;display:none;opacity:.5;background:
  repeating-radial-gradient(circle at 2% 110%, rgba(0,0,0,0) 0 5px, var(--vc-guil-col) 5px 5.8px, rgba(0,0,0,0) 5.8px 11px),
  repeating-radial-gradient(circle at 98% -10%, rgba(0,0,0,0) 0 5px, var(--vc-guil-col) 5px 5.8px, rgba(0,0,0,0) 5.8px 11px),
  repeating-radial-gradient(circle at 108% 112%, rgba(0,0,0,0) 0 7px, var(--vc-guil-col) 7px 7.8px, rgba(0,0,0,0) 7.8px 15px),
  repeating-radial-gradient(circle at -8% -12%, rgba(0,0,0,0) 0 7px, var(--vc-guil-col) 7px 7.8px, rgba(0,0,0,0) 7.8px 15px);
  -webkit-mask-image:radial-gradient(ellipse 78% 66% at 50% 50%, rgba(0,0,0,0) 34%, rgba(0,0,0,.9) 100%);
  mask-image:radial-gradient(ellipse 78% 66% at 50% 50%, rgba(0,0,0,0) 34%, rgba(0,0,0,.9) 100%)}
.vc-wm{background-color:var(--vc-wm-col);opacity:var(--vc-wm-op);
  -webkit-mask-image:url("./assets/pegasus_wm.png");-webkit-mask-repeat:no-repeat;-webkit-mask-position:center;-webkit-mask-size:contain;
  mask-image:url("./assets/pegasus_wm.png");mask-repeat:no-repeat;mask-position:center;mask-size:contain;mask-mode:alpha}
.vc-gem{display:none;background-color:var(--vc-wm-col);opacity:.15;
  -webkit-mask-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Cpath d='M17 9h30l13 15-28 31L4 24z' fill='none' stroke='%23000' stroke-width='2'/%3E%3Cpath d='M4 24h56M17 9l7 15 8-15 8 15 7-15M24 24l8 31 8-31' fill='none' stroke='%23000' stroke-width='1.3'/%3E%3C/svg%3E");-webkit-mask-repeat:no-repeat;-webkit-mask-position:center;-webkit-mask-size:contain;
  mask-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Cpath d='M17 9h30l13 15-28 31L4 24z' fill='none' stroke='%23000' stroke-width='2'/%3E%3Cpath d='M4 24h56M17 9l7 15 8-15 8 15 7-15M24 24l8 31 8-31' fill='none' stroke='%23000' stroke-width='1.3'/%3E%3C/svg%3E");mask-repeat:no-repeat;mask-position:center;mask-size:contain;mask-mode:alpha}
.vc-shine{inset:0;background:linear-gradient(118deg,rgba(255,255,255,0) 6%,rgba(255,255,255,.05) 20%,rgba(255,255,255,0) 34%,rgba(255,255,255,0) 50%,rgba(255,255,255,.04) 62%,rgba(255,255,255,0) 76%)}
.vc-frame{position:absolute;left:4px;top:4px;right:4px;bottom:4px;z-index:2;pointer-events:none;border-radius:15px;
  border:1px solid var(--vc-hair-c);
  box-shadow:0 0 0 1px rgba(40,26,0,.35),inset 0 0 0 1px rgba(255,248,220,.14),inset 0 0 12px rgba(255,236,170,.08)}
.vc-cnr{position:absolute;width:13px;height:13px;z-index:3;pointer-events:none}
.vc-cnr::before{content:"";position:absolute;inset:0;
  background:linear-gradient(90deg,var(--vc-cnr1) 0%,var(--vc-cnr2) 40%,rgba(226,189,85,0) 100%) left top/100% 1.5px no-repeat,
             linear-gradient(180deg,var(--vc-cnr1) 0%,var(--vc-cnr2) 40%,rgba(226,189,85,0) 100%) left top/1.5px 100% no-repeat}
.vc-cnr::after{content:"";position:absolute;left:2.5px;top:2.5px;width:3px;height:3px;transform:rotate(45deg);border-radius:.5px;background:linear-gradient(135deg,var(--vc-cnr1),var(--vc-cnr2))}
.vc-cnr-tl{left:7px;top:7px}
.vc-cnr-tr{right:7px;top:7px;transform:scaleX(-1)}
.vc-cnr-bl{left:7px;bottom:7px;transform:scaleY(-1)}
.vc-cnr-br{right:7px;bottom:7px;transform:scale(-1)}
.vipcard .vc-card{display:block;position:static}
.vc-head,.vc-body{position:relative;z-index:1}
.vc-head{display:flex;align-items:center;gap:7px;min-width:0;padding:1px 3px 0 4px}
.vc-emblem{width:38px;height:38px;border-radius:50%;flex-shrink:0;border:1.5px solid rgba(245,215,127,.8);box-shadow:0 0 0 2px rgba(0,0,0,.4),0 0 0 3px rgba(212,175,55,.35),0 2px 8px rgba(0,0,0,.5);object-fit:cover;background:#0b0b0c}
.vc-titles{flex:1 1 auto;min-width:0}
.vc-titles::after{content:"";display:block;height:1.5px;margin-top:2px;background:linear-gradient(90deg,var(--vc-gold-txt) 0%,var(--vc-gold-txt) 55%,rgba(226,189,85,0) 100%);opacity:.9}
.vc-cert{margin:0;font-family:var(--num);font-size:7.5px;font-weight:800;letter-spacing:.06em;color:var(--vc-gold-txt);line-height:1.25;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;opacity:.95}
.vc-kicker{margin:1px 0 0;padding:0;font-family:var(--serif);font-weight:700;font-size:14px;letter-spacing:.01em;line-height:1.2;color:var(--vc-ink);white-space:nowrap;overflow:visible;text-overflow:clip;text-shadow:0 1px 0 rgba(0,0,0,.4)}
/* 2026-12-27 朝③: VIPカード右上の金色ICチップを「🏆 ランキング確認」ボタン化（タップで収支・順位の週間ランキングへ） */
.vc-chipbox{flex-shrink:0;display:flex;flex-direction:column;align-items:center;gap:0;margin:0 10px 0 auto;padding:2px 6px 2px;border-radius:12px;border:1px solid rgba(245,215,127,.62);background:linear-gradient(180deg,rgba(74,60,24,.9) 0%,rgba(36,29,12,.92) 46%,rgba(18,15,8,.95) 100%);box-shadow:inset 0 1px 0 rgba(255,240,184,.32),inset 0 -1px 0 rgba(0,0,0,.55),0 2px 8px rgba(0,0,0,.45),0 0 10px rgba(245,205,80,.16);cursor:pointer;font:inherit;color:inherit;-webkit-tap-highlight-color:transparent;touch-action:manipulation}
.vc-chipbox:hover{border-color:rgba(255,233,160,.85);box-shadow:inset 0 1px 0 rgba(255,240,184,.4),inset 0 -1px 0 rgba(0,0,0,.55),0 2px 10px rgba(0,0,0,.5),0 0 14px rgba(245,205,80,.3)}
.vc-chipbox:active{transform:scale(.95)}
.vc-chipbox:focus-visible{outline:none;box-shadow:0 0 0 2px #0b0b0c,0 0 0 4px #f5d77f}
.vc-chip-lbl{display:inline-flex;align-items:center;justify-content:center;gap:2px;margin:0 0 1px;font-family:var(--sans);font-size:10px;font-weight:800;letter-spacing:.03em;line-height:1.15;color:#FFE9A8;white-space:nowrap;text-shadow:0 1px 1px rgba(0,0,0,.6)}
.vc-chip-tf{display:inline-flex;width:11px;height:11px;flex-shrink:0;color:#FFD766}
.vc-chip-tf .ic{width:100%;height:100%;display:block}
.vc-chip{display:block;width:32px;height:24px;filter:drop-shadow(0 1px 2px rgba(0,0,0,.55)) drop-shadow(0 0 5px rgba(255,220,130,.3))}
.vc-chip svg{display:block;width:100%;height:100%}
.vc-tier{font-family:var(--num);font-size:7.5px;font-weight:800;letter-spacing:.08em;color:var(--vc-gold-txt);line-height:1.2;white-space:nowrap}
@media (max-width:389.98px){.vc-chipbox{margin-right:6px}.vc-chip-lbl{font-size:9.5px}.vc-chip-tf{width:10px;height:10px}}
.vc-body{display:grid;grid-template-columns:minmax(0,1.02fr) minmax(0,1.3fr);gap:7px;align-items:stretch;margin-top:5px}
.vc-l{display:flex;flex-direction:column;gap:1.5px;min-width:0}
.vc-l>*{min-width:0;max-width:100%}
.vc-plate{display:flex;flex-direction:column;gap:1.5px;min-width:0}
.vc-plate>*{min-width:0;max-width:100%}
.vc-prism{display:none}
.vc-jwl{display:none}
.vc-rankrow{display:flex;align-items:center;gap:4px;min-width:0}
.vc-crown{display:none;width:18px;height:18px;flex-shrink:0;color:var(--vc-gold-txt);filter:drop-shadow(0 1px 1px rgba(0,0,0,.45))}
.vc-crown .ic{width:100%;height:100%;display:block}
.vc-rank{margin:0;font-family:var(--num);font-size:19px;font-weight:800;letter-spacing:.005em;line-height:1.18;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:100%;
  background:var(--vc-num-grad);-webkit-background-clip:text;background-clip:text;color:transparent;-webkit-text-fill-color:transparent;filter:var(--vc-num-fx)}
.vc-holder,.vc-cno,.vc-since{margin:0;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;line-height:1.22}
.vc-holder,.vc-cno{display:flex;flex-direction:column;align-items:flex-start}
.vc-holder .vc-k,.vc-cno .vc-k{display:block;margin:0;font-size:8.5px;letter-spacing:.05em}
.vc-k{display:inline;font-family:var(--sans);font-size:9.5px;font-weight:700;letter-spacing:.05em;color:var(--vc-sub);margin-right:4px}
.vc-holder b,.vc-cno b{display:block;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.vc-holder b{font-size:13.5px;font-weight:800;color:#FFF3C8}
.vc-holder b.is-unset{color:#FFB199;font-weight:700}
.vc-cno b{font-family:var(--num);font-size:11.5px;font-weight:700;letter-spacing:.01em;color:#F7E6AE}
.vc-since{font-family:var(--num);font-size:8.5px;letter-spacing:.05em;color:var(--vc-sub)}
.vc-since b{color:#E9D9A8;font-weight:700}
.vc-r{display:flex;flex-direction:column;justify-content:center;gap:1px;min-width:0;padding:4px 7px;border-radius:11px;border:1px solid rgba(245,215,127,.3);background:linear-gradient(180deg,rgba(255,255,255,.06),rgba(0,0,0,.16));box-shadow:inset 0 1px 0 rgba(255,248,220,.12)}
.vc-cell{display:flex;align-items:baseline;justify-content:space-between;gap:4px;min-width:0;padding:1px 0}
.vc-cell .vc-k{white-space:nowrap;font-size:9px;margin:0;color:var(--vc-sub)}
.vc-v{display:inline-flex;align-items:baseline;gap:2px;white-space:nowrap;justify-content:flex-end;min-width:0}
.vc-v small{font-family:var(--num);font-size:9px;color:var(--vc-gold-txt);letter-spacing:.03em}
.vc-main .vc-v b{font-family:var(--num);font-size:21px;font-weight:800;letter-spacing:.005em;line-height:1.15;white-space:nowrap;
  background:var(--vc-num-grad);-webkit-background-clip:text;background-clip:text;color:transparent;-webkit-text-fill-color:transparent;filter:var(--vc-num-fx)}
.vc-main .vc-v small{font-size:10px}
.vc-cell:not(.vc-main) .vc-v b{font-family:var(--num);font-size:13.5px;font-weight:800;color:#FFE9A8}
.vc-v b.is-plus{color:#4ADE80}
.vc-v b.is-minus{color:#FF6B7A}
.vc-main + .vc-cell{border-top:1px dashed rgba(245,215,127,.25);margin-top:1px;padding-top:2px}
.vc-acts{display:grid;grid-template-columns:1fr 1fr 1.2fr;gap:5px;margin-top:7px}
.vip-act{display:inline-flex;align-items:center;justify-content:center;gap:3px;min-height:34px;padding:0 5px;border-radius:999px;border:1px solid rgba(245,215,127,.55);background:linear-gradient(180deg,rgba(48,40,18,.9),rgba(20,17,9,.92));color:#FFE9A8;font-family:var(--sans);font-size:11.5px;font-weight:800;letter-spacing:.01em;white-space:nowrap;cursor:pointer;touch-action:manipulation;box-shadow:inset 0 1px 0 rgba(255,255,255,.14)}
.vip-act .ic{width:1.05em;height:1.05em;color:var(--gold-hi);display:block}
.vip-act:active{transform:scale(.97)}
.vip-act.vip-nick-edit.is-unset{border-color:#FFB35C;background:linear-gradient(180deg,#FFE1A8,#E6A64A);color:#2a1c02}
.vip-act.vip-act-x{border-color:rgba(255,255,255,.6);background:linear-gradient(180deg,rgba(40,40,46,.95),rgba(14,14,18,.96));color:#fff}
.vip-act.vip-act-x .vip-xg{font-weight:800}
.vipcard .vip-nick-form{margin-top:6px}
.vipcard .vip-note{margin-top:6px;font-size:10px;line-height:1.5;color:var(--muted)}
/* ---------- 3段階→4段階VIP: DIAMOND（1位）／PLATINUM（2〜5位）／GOLD（6〜10位）／黒×金VIP（11位〜） ---------- */
.vipcard.is-diamond{
  --vc-hair:linear-gradient(135deg,#ffffff 0%,#c9ecff 20%,#6fb4f0 42%,#fff3c4 58%,#9fd6ff 78%,#f0d070 100%);
  --vc-hair-c:rgba(226,240,255,.62);
  --vc-cnr1:#e8f5ff; --vc-cnr2:#f2d27a;
  --vc-num-grad:linear-gradient(180deg,#fffbe0 0%,#ffe9a0 20%,#f5d77f 42%,#d4a93c 60%,#fff0b8 80%,#c99b2c 100%);
  --vc-num-fx:drop-shadow(0 1px 0 rgba(8,16,44,.8)) drop-shadow(0 0 7px rgba(150,205,255,.5));
  --vc-ink:#F2F8FF; --vc-sub:#A9C4E8; --vc-gold-txt:#F5D77F;
  --vc-wm-col:#a8d6ff; --vc-wm-op:.2;
  --vc-guil-col:rgba(160,205,255,.45);
  color:#eef4ff;
  background:
    radial-gradient(46% 30% at 80% 10%,rgba(214,238,255,.34),rgba(120,180,255,0) 62%) padding-box,
    conic-gradient(from 204deg at 20% 32%,rgba(100,172,255,.30) 0deg,rgba(100,172,255,0) 20deg,rgba(214,238,255,.24) 46deg,rgba(214,238,255,0) 72deg,rgba(80,146,250,.26) 104deg,rgba(80,146,250,0) 138deg,rgba(150,205,255,.16) 222deg,rgba(150,205,255,0) 266deg,rgba(224,244,255,.22) 318deg,rgba(224,244,255,0) 346deg) padding-box,
    conic-gradient(from 30deg at 86% 98%,rgba(190,225,255,.30) 0deg,rgba(190,225,255,0) 28deg,rgba(255,255,255,.18) 56deg,rgba(255,255,255,0) 92deg,rgba(120,188,255,.22) 186deg,rgba(120,188,255,0) 236deg) padding-box,
    linear-gradient(142deg,#060b20 0%,#0c1740 18%,#152a68 34%,#070d26 52%,#0f1c4e 70%,#050916 100%) padding-box,
    var(--vc-frame) border-box;
  box-shadow:0 14px 32px rgba(0,0,0,.6),0 3px 9px rgba(0,0,0,.45),0 0 0 1px rgba(8,14,36,.75),0 0 28px rgba(120,180,255,.32),0 0 22px rgba(212,175,55,.2),inset 0 1px 0 rgba(220,240,255,.4);
}
.vipcard.is-diamond .vc-kicker{color:#F4F9FF;text-shadow:0 1px 2px rgba(4,10,30,.8)}
.vipcard.is-diamond .vc-emblem{border-color:rgba(190,220,255,.9);box-shadow:0 0 0 2px rgba(8,16,44,.5),0 0 0 3px rgba(160,205,255,.45),0 2px 10px rgba(0,0,0,.55)}
.vipcard.is-diamond .vc-holder b{color:#F4F9FF}
.vipcard.is-diamond .vc-holder b.is-unset{color:#FFC4A8}
.vipcard.is-diamond .vc-cno b{color:#E8F2FF}
.vipcard.is-diamond .vc-since b{color:#D9E8FF}
.vipcard.is-diamond .vc-r{background:linear-gradient(180deg,rgba(120,170,255,.18),rgba(10,18,48,.4));border-color:rgba(170,205,255,.5);box-shadow:inset 0 1px 0 rgba(220,240,255,.3)}
.vipcard.is-diamond .vc-cell:not(.vc-main) .vc-v b{color:#EAF3FF}
.vipcard.is-diamond .vc-v b.is-plus{color:#4ADE80}
.vipcard.is-diamond .vc-v b.is-minus{color:#FF6B7A}
.vipcard.is-diamond .vc-main + .vc-cell{border-top-color:rgba(160,200,255,.3)}
.vipcard.is-diamond .vc-gem{display:block;right:-22px;top:30px;width:148px;height:148px;opacity:.14}
.vipcard.is-diamond .vc-crown{color:#c9e8ff}
.vipcard.is-diamond::before{opacity:.45;background:repeating-linear-gradient(115deg,rgba(190,225,255,.12) 0 1px,transparent 1px 7px)}
.vipcard.is-diamond::after{background:radial-gradient(closest-side,rgba(150,205,255,.35),rgba(120,160,255,.12) 46%,transparent 72%)}
.vipcard.is-diamond .vip-act{border-color:rgba(170,205,255,.55);background:linear-gradient(180deg,rgba(28,42,84,.95),rgba(10,16,40,.96));color:#EAF3FF}
.vipcard.is-diamond .vip-act .ic{color:#c9e8ff}
.vipcard.is-diamond .vip-act.vip-act-x{background:linear-gradient(180deg,#23335f,#0b1230);border-color:rgba(190,220,255,.6);color:#fff}
.vipcard.is-diamond .vip-note{color:#9fb3d4}
.vipcard.is-platinum{
  border:3px solid transparent;
  --vc-hair:linear-gradient(135deg,#fff6d8 0%,#d8b24a 22%,#8a6414 48%,#f0d070 72%,#a67c1c 100%);
  --vc-hair-c:rgba(132,96,22,.62);
  --vc-cnr1:#9a6c10; --vc-cnr2:#7a5408;
  --vc-num-grad:linear-gradient(180deg,#8C5E08 0%,#6E4700 16%,#A67514 34%,#4A2D00 52%,#8C5E08 70%,#5E3C00 86%,#A67514 100%);
  --vc-num-fx:drop-shadow(0 1px 0 rgba(255,252,235,.95)) drop-shadow(0 1px 1.5px rgba(58,36,0,.9)) drop-shadow(0 2px 2px rgba(58,36,0,.55));
  --vc-ink:#14161a; --vc-sub:#4a5566; --vc-gold-txt:#6a5210;
  --vc-wm-col:#8a6414; --vc-wm-op:.2;
  --vc-guil-col:rgba(140,102,20,.4);
  color:#14161a;
  background:
    linear-gradient(118deg,rgba(255,255,255,0) 6%,rgba(255,255,255,.6) 19%,rgba(255,255,255,.05) 31%,rgba(255,255,255,0) 44%,rgba(255,255,255,.45) 59%,rgba(255,255,255,0) 73%) padding-box,
    radial-gradient(120% 90% at 12% 0%,rgba(255,255,255,.85),rgba(255,255,255,0) 56%) padding-box,
    linear-gradient(135deg,#fbfcfe 0%,#d3dae4 14%,#f6f8fb 28%,#bfc8d6 44%,#eef1f6 58%,#ffffff 72%,#c2cbd8 88%,#a9b3c3 100%) padding-box,
    var(--vc-frame) border-box;
  box-shadow:0 14px 32px rgba(0,0,0,.5),0 3px 9px rgba(0,0,0,.35),0 0 0 1px rgba(40,46,60,.4),0 0 26px rgba(214,178,80,.35),inset 0 1px 0 rgba(255,255,255,.9);
}
.vipcard.is-platinum .vc-kicker{color:#14161a;text-shadow:0 1px 0 rgba(255,255,255,.9)}
.vipcard.is-platinum .vc-cert{color:#6a5210}
.vipcard.is-platinum .vc-k{color:#4a5566}
.vipcard.is-platinum .vc-holder b{color:#14161a}
.vipcard.is-platinum .vc-holder b.is-unset{color:#b3261e}
.vipcard.is-platinum .vc-cno b{color:#2c313a}
.vipcard.is-platinum .vc-since{color:#55606f}
.vipcard.is-platinum .vc-since b{color:#3a4354}
.vipcard.is-platinum .vc-r{background:linear-gradient(180deg,rgba(255,255,255,.78),rgba(222,230,242,.55));border-color:rgba(150,116,40,.6);box-shadow:inset 0 1px 0 rgba(255,255,255,.95),0 1px 0 rgba(255,255,255,.6)}
.vipcard.is-platinum .vc-cell:not(.vc-main) .vc-v b{color:#14161a}
.vipcard.is-platinum .vc-v b.is-plus{color:#0b6b3a}
.vipcard.is-platinum .vc-v b.is-minus{color:#b3261e}
.vipcard.is-platinum .vc-main + .vc-cell{border-top-color:rgba(140,104,24,.45)}
.vipcard.is-platinum .vc-emblem{border-color:rgba(176,136,40,.9);box-shadow:0 0 0 2px rgba(255,255,255,.65),0 0 0 3.5px rgba(176,140,40,.4),0 2px 8px rgba(60,72,92,.35)}
.vipcard.is-platinum .vc-crown{color:#8a6414}
.vipcard.is-platinum .vip-act{border-color:rgba(120,96,32,.55);background:linear-gradient(180deg,#ffffff,#dde3ec);color:#1e2530;box-shadow:inset 0 1px 0 #fff,0 2px 8px rgba(40,52,72,.18)}
.vipcard.is-platinum .vip-act .ic{color:#7a5c12}
.vipcard.is-platinum .vip-act.vip-act-x{background:linear-gradient(180deg,#2a2d33,#14161a);color:#fff;border-color:#14161a}
.vipcard.is-platinum .vip-note{color:#4f5a6b}
.vipcard.is-platinum::before{opacity:.55;background:repeating-linear-gradient(115deg,rgba(255,255,255,.55) 0 1px,transparent 1px 6px),repeating-linear-gradient(25deg,rgba(84,96,116,.06) 0 1px,transparent 1px 8px)}
.vipcard.is-platinum::after{background:radial-gradient(closest-side,rgba(150,190,255,.28),rgba(255,208,160,.14) 46%,transparent 72%)}
.vipcard.is-gold{
  --vc-hair:linear-gradient(135deg,#fffbe8 0%,#f0d070 22%,#8a6414 48%,#fff0b0 72%,#a67c1c 100%);
  --vc-hair-c:rgba(112,76,8,.62);
  --vc-cnr1:#7a5204; --vc-cnr2:#5c3e00;
  --vc-num-grad:linear-gradient(180deg,#fffbe0 0%,#c98a0c 15%,#5a3200 38%,#a06600 54%,#432600 72%,#d99a16 100%);
  --vc-num-fx:drop-shadow(0 1px 0 rgba(255,253,235,.98)) drop-shadow(1px 0 0 rgba(255,250,225,.7)) drop-shadow(-1px 0 0 rgba(255,250,225,.5)) drop-shadow(0 2px 3px rgba(70,40,0,.55));
  --vc-ink:#2a1f02; --vc-sub:#5a4408; --vc-gold-txt:#6a4a02;
  --vc-wm-col:#8a5c00; --vc-wm-op:.2;
  --vc-guil-col:rgba(110,70,0,.35);
  color:#2a1f02;
  background:
    linear-gradient(118deg,rgba(255,255,255,0) 6%,rgba(255,252,235,.55) 19%,rgba(255,255,255,.05) 31%,rgba(255,255,255,0) 44%,rgba(255,250,220,.45) 59%,rgba(255,255,255,0) 73%) padding-box,
    radial-gradient(120% 90% at 12% 0%,rgba(255,252,232,.8),rgba(255,255,255,0) 56%) padding-box,
    linear-gradient(148deg,#fff6cf 0%,#e6c25a 22%,#fbeaa4 44%,#c99a25 66%,#f3d672 86%,#a87c18 100%) padding-box,
    var(--vc-frame) border-box;
  box-shadow:0 14px 32px rgba(0,0,0,.55),0 3px 9px rgba(0,0,0,.4),0 0 0 1px rgba(90,67,6,.4),0 0 26px rgba(214,178,80,.35),inset 0 1px 0 rgba(255,255,255,.65);
}
.vipcard.is-gold::before{opacity:.55;background:repeating-linear-gradient(115deg,rgba(255,255,255,.4) 0 1px,transparent 1px 6px)}
.vipcard.is-gold::after{background:radial-gradient(closest-side,rgba(255,248,210,.5),rgba(255,220,120,.18) 46%,transparent 72%)}
.vipcard.is-gold .vc-kicker{color:#2a1f02;text-shadow:0 1px 0 rgba(255,250,220,.85)}
.vipcard.is-gold .vc-cert{color:#5a4306}
.vipcard.is-gold .vc-k{color:#5a4408}
.vipcard.is-gold .vc-holder b{color:#2a1f02}
.vipcard.is-gold .vc-holder b.is-unset{color:#a5231b}
.vipcard.is-gold .vc-cno b{color:#3a2b05}
.vipcard.is-gold .vc-since{color:#6a5210}
.vipcard.is-gold .vc-since b{color:#5a4306}
.vipcard.is-gold .vc-emblem{border-color:rgba(120,90,10,.85);box-shadow:0 0 0 2px rgba(255,250,220,.55),0 0 0 3.5px rgba(120,90,10,.3),0 2px 8px rgba(90,67,6,.4)}
.vipcard.is-gold .vc-r{background:linear-gradient(180deg,rgba(255,252,235,.72),rgba(250,235,180,.6));border-color:rgba(120,90,10,.5);box-shadow:inset 0 1px 0 rgba(255,255,255,.9)}
.vipcard.is-gold .vc-cell:not(.vc-main) .vc-v b{color:#2a1f02}
.vipcard.is-gold .vc-v b.is-plus{color:#0b5a2e}
.vipcard.is-gold .vc-v b.is-minus{color:#a5231b}
.vipcard.is-gold .vc-main + .vc-cell{border-top-color:rgba(110,80,10,.45)}
.vipcard.is-gold .vc-crown{color:#7a5204}
.vipcard.is-gold .vip-act{border-color:rgba(120,90,10,.6);background:linear-gradient(180deg,#fffbe6,#f0d27a);color:#2a1f02;box-shadow:inset 0 1px 0 #fff,0 2px 8px rgba(90,67,6,.25)}
.vipcard.is-gold .vip-act .ic{color:#7a5c12}
.vipcard.is-gold .vip-act.vip-act-x{background:linear-gradient(180deg,#3a2c08,#1c1502);color:#FFE9A8;border-color:#5a4306}
.vipcard.is-gold .vip-note{color:#5a4712}
@media (max-width:389.98px){
  .vipcard{padding:11px 10px 10px}
  .vc-body{gap:6px}
  .vc-emblem{width:34px;height:34px}
  .vc-kicker{font-size:13px}
  .vc-rank{font-size:17.5px}
  .vc-main .vc-v b{font-size:19px}
  .vc-main .vc-v small{font-size:9px}
  .vc-cell:not(.vc-main) .vc-v b{font-size:12px}
  .vc-cell .vc-k{font-size:8.5px}
  .vc-holder b{font-size:12.5px}
  .vc-cno b{font-size:11px}
  .vip-act{font-size:11px;min-height:32px}
}
/* ---------- デザイン案 A / B / C（プレビュー用クラス .vipfx-a/.vipfx-b/.vipfx-c で切替） ---------- */
/* 案A: 繊細なライン彫りペガサス透かし（右下〜中央寄り）＋重厚二重ゴールド枠＋角装飾 */
.vipcard.vipfx-a .vc-wm{right:-34px;bottom:-44px;width:206px;height:206px}
/* 案B: ロゴベースのエンブレム透かし大きめ＋斜めシャンパンゴールド光沢強め＋立体的ベゼル枠 */
.vipcard.vipfx-b{border-width:4px;padding:11px 11px 10px;
  box-shadow:0 16px 38px rgba(0,0,0,.68),0 4px 11px rgba(0,0,0,.55),0 0 0 1px rgba(0,0,0,.6),0 0 30px rgba(212,175,55,.32),inset 0 2px 0 rgba(255,255,255,.3),inset 0 -2px 0 rgba(80,52,6,.45),inset 0 0 0 1px rgba(255,240,190,.35)}
.vipcard.vipfx-b .vc-frame{left:3px;top:3px;right:3px;bottom:3px;border-width:2px;box-shadow:0 0 0 1px rgba(40,26,0,.5),0 0 0 2px rgba(255,240,190,.22),inset 0 0 0 1px rgba(255,248,220,.25),inset 0 0 14px rgba(255,236,170,.12)}
.vipcard.vipfx-b .vc-wm{right:-62px;top:-42px;width:272px;height:272px;opacity:calc(var(--vc-wm-op) + .08)}
.vipcard.vipfx-b .vc-shine{background:linear-gradient(118deg,rgba(255,240,180,0) 4%,rgba(255,238,180,.26) 17%,rgba(255,222,130,.07) 29%,rgba(255,246,210,.24) 43%,rgba(255,255,255,0) 58%,rgba(255,236,170,.14) 72%,rgba(255,255,255,0) 86%)}
/* 案C: ギョーシェ彫り＋ペガサス透かし＋王冠アクセント付き LIVE RANK */
.vipcard.vipfx-c .vc-guil{display:block}
.vipcard.vipfx-c .vc-wm{left:50%;top:-4px;width:190px;height:190px;margin-left:-95px;opacity:calc(var(--vc-wm-op) - .03)}
.vipcard.vipfx-c .vc-crown{display:inline-block}
.vipcard.vipfx-c .vc-rank{font-size:17px}
@media (max-width:389.98px){ .vipcard.vipfx-c .vc-rank{font-size:15.5px} }
/* ---------- デザイン案 JEWEL（B＋Cハイブリッド・DIAMOND/PLATINUM限定 宝飾キラキラ枠＋金属ネームプレート） ---------- */
/* 土台: 案Bの大きめペガサス透かし＋立体的ベゼル枠 / 案Cのギョーシェ細線＋LIVE RANK横の金王冠 */
.vipcard.vipfx-jewel{border-width:4px;padding:11px 11px 10px;
  box-shadow:0 16px 40px rgba(0,0,0,.7),0 4px 11px rgba(0,0,0,.55),0 0 0 1px rgba(0,0,0,.6),0 0 34px rgba(212,175,55,.42),0 0 16px rgba(255,246,210,.22),inset 0 2px 0 rgba(255,255,255,.32),inset 0 -2px 0 rgba(80,52,6,.45),inset 0 0 0 1px rgba(255,240,190,.4)}
.vipcard.vipfx-jewel .vc-frame{left:3px;top:3px;right:3px;bottom:3px;border-width:2px;
  box-shadow:0 0 0 1px rgba(40,26,0,.55),0 0 0 2px rgba(255,240,190,.28),inset 0 0 0 1px rgba(255,248,220,.3),inset 0 0 16px rgba(255,236,170,.14)}
.vipcard.vipfx-jewel .vc-shine{background:linear-gradient(118deg,rgba(255,240,180,0) 4%,rgba(255,238,180,.26) 17%,rgba(255,222,130,.07) 29%,rgba(255,246,210,.24) 43%,rgba(255,255,255,0) 58%,rgba(255,236,170,.14) 72%,rgba(255,255,255,0) 86%)}
.vipcard.vipfx-jewel .vc-guil{display:block;opacity:.62}
.vipcard.vipfx-jewel .vc-crown{display:inline-block;filter:drop-shadow(0 0 4px rgba(255,228,140,.55))}
.vipcard.vipfx-jewel .vc-rank{font-size:17px}
@media (max-width:389.98px){ .vipcard.vipfx-jewel .vc-rank{font-size:15.5px} }
/* 上段フル幅ヘッダー強調（金下線・立体ICチップ） */
.vipcard.vipfx-jewel .vc-head{padding:1px 4px 2px 3px}
.vipcard.vipfx-jewel .vc-titles::after{height:2px;margin-top:2.5px;border-radius:1px;box-shadow:0 0 5px rgba(255,230,150,.45)}
.vipcard.vipfx-jewel .vc-chip{width:34px;height:26px;filter:drop-shadow(0 2px 2px rgba(0,0,0,.6)) drop-shadow(0 0 6px rgba(255,220,130,.5))}
/* ペガサス透かし: コントラスト強めのpegasus_wm_crisp＋金／プラチナ調の陰影（opacity .26〜.28） */
.vipcard.vipfx-jewel .vc-wm{right:-50px;top:-24px;width:300px;height:300px;opacity:.26;
  background-image:linear-gradient(155deg,#fffdf0 0%,#ffeead 20%,#e9b84a 42%,#b07c1f 56%,#ffe598 72%,#d2a238 88%,#fff3c4 100%);
  -webkit-mask-image:url("./assets/pegasus_wm_crisp.png");mask-image:url("./assets/pegasus_wm_crisp.png");
  filter:drop-shadow(0 1px 0 rgba(20,12,0,.5)) drop-shadow(0 0 5px rgba(255,232,150,.35))}
.vipcard.is-diamond.vipfx-jewel{--vc-frame:linear-gradient(135deg,#ffffff 0%,#cfe9ff 12%,#ffe9a8 26%,#d4b24a 40%,#e8f4ff 54%,#f5d77f 68%,#bcd9f8 82%,#fff6d0 100%);
  --vc-num-grad:linear-gradient(180deg,#fffbe2 0%,#ffe9a0 16%,#f7d87a 34%,#d2a235 52%,#fff1bc 70%,#c9972c 88%,#ffe9a0 100%);
  --vc-num-fx:drop-shadow(0 1px 0 rgba(8,16,44,.85)) drop-shadow(0 0 7px rgba(255,224,130,.55));
  box-shadow:0 16px 44px rgba(0,0,0,.72),0 4px 12px rgba(0,0,0,.55),0 0 0 1px rgba(0,0,0,.6),0 0 30px rgba(140,195,255,.42),0 0 20px rgba(255,220,140,.3),inset 0 2px 0 rgba(230,245,255,.4),inset 0 -2px 0 rgba(20,40,90,.5),inset 0 0 0 1px rgba(255,240,190,.42)}
.vipcard.is-diamond.vipfx-jewel .vc-prism{display:block;position:absolute;inset:-4px;border-radius:20px;padding:2px;z-index:2;pointer-events:none;opacity:.8;
  background:conic-gradient(from 210deg,#ffd9f2,#d9ecff,#fff6c4,#d6ffe6,#e3d6ff,#ffe2c4,#ffd9f2);
  -webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);
  -webkit-mask-composite:xor;mask-composite:exclude;filter:drop-shadow(0 0 3px rgba(190,225,255,.85))}
.vipcard.is-diamond.vipfx-jewel .vc-wm{opacity:.28;
  background-image:linear-gradient(155deg,#ffffff 0%,#e6f4ff 22%,#a8d2fb 44%,#f7e0a0 60%,#d4ebff 78%,#9ec6f0 100%);
  filter:drop-shadow(0 1px 0 rgba(4,12,40,.6)) drop-shadow(0 0 6px rgba(180,220,255,.5))}
.vipcard.is-platinum.vipfx-jewel{--vc-num-grad:linear-gradient(180deg,#8C5E08 0%,#6E4700 16%,#A67514 34%,#4A2D00 52%,#8C5E08 70%,#5E3C00 86%,#A67514 100%);
  --vc-num-fx:drop-shadow(0 1px 0 rgba(255,252,235,.95)) drop-shadow(0 1px 1.5px rgba(58,36,0,.9)) drop-shadow(0 2px 2px rgba(58,36,0,.55))}
/* PLATINUM（2〜5位）白銀背景: 金文字を濃い深金＋くっきり影で視認性UP（LIVE RANK #◯・利用可能額の数字） */
.vipcard.is-platinum.vipfx-jewel .vc-rank{text-shadow:none}
.vipcard.is-platinum.vipfx-jewel .vc-main .vc-v small{color:#4A2D00;font-weight:800}
.vipcard.is-platinum.vipfx-jewel .vc-wm{opacity:.28;background-image:linear-gradient(155deg,#c9922a 0%,#a06c14 22%,#6f4a0a 45%,#4e3406 62%,#9c6a12 80%,#7a5210 100%);
  filter:drop-shadow(0 1px 0 rgba(255,255,255,.45))}
.vipcard.is-platinum.vipfx-jewel .vc-r{background:linear-gradient(180deg,rgba(255,255,255,.42),rgba(226,233,244,.24))}
/* 金属ネームプレート（四隅リベット・ヘアライン・レーザー刻印風） */
.vipcard.vipfx-jewel .vc-plate{position:relative;margin-top:2px;flex:1 1 auto;justify-content:center;gap:1px;padding:4px 7px 4px 8px;border-radius:6px;border:1px solid rgba(245,215,127,.8);
  box-shadow:inset 0 1px 0 rgba(255,248,220,.4),inset 0 -1px 0 rgba(0,0,0,.6),0 1px 2px rgba(0,0,0,.5)}
.vipcard.is-diamond.vipfx-jewel .vc-plate{
  background:
    radial-gradient(circle at 5px 5px,#fffbe8 0 1.1px,#f0cf72 1.5px,#8a6414 2.3px,transparent 2.8px) left top/10px 10px no-repeat,
    radial-gradient(circle at 5px 5px,#fffbe8 0 1.1px,#f0cf72 1.5px,#8a6414 2.3px,transparent 2.8px) right top/10px 10px no-repeat,
    radial-gradient(circle at 5px 5px,#fffbe8 0 1.1px,#f0cf72 1.5px,#8a6414 2.3px,transparent 2.8px) left bottom/10px 10px no-repeat,
    radial-gradient(circle at 5px 5px,#fffbe8 0 1.1px,#f0cf72 1.5px,#8a6414 2.3px,transparent 2.8px) right bottom/10px 10px no-repeat,
    repeating-linear-gradient(0deg,rgba(220,235,255,.09) 0 .6px,rgba(0,0,0,.16) .6px 1.6px),
    linear-gradient(158deg,#3b4a78 0%,#141d3e 26%,#25325c 48%,#0b1128 72%,#1c2748 100%)}
.vipcard.is-diamond.vipfx-jewel .vc-plate .vc-k{color:#a9c4e8}
.vipcard.is-diamond.vipfx-jewel .vc-plate .vc-holder b{color:#f4f9ff;text-shadow:0 1px 0 rgba(4,10,30,.85)}
.vipcard.is-diamond.vipfx-jewel .vc-plate .vc-holder b.is-unset{color:#ffc4a8}
.vipcard.is-diamond.vipfx-jewel .vc-plate .vc-cno b{color:#e8f2ff;text-shadow:0 1px 0 rgba(4,10,30,.8)}
.vipcard.is-diamond.vipfx-jewel .vc-plate .vc-since{color:#9fb9df}
.vipcard.is-diamond.vipfx-jewel .vc-plate .vc-since b{color:#eaf2ff}
.vipcard.is-platinum.vipfx-jewel .vc-plate{border-color:rgba(255,246,214,.95);
  background:
    radial-gradient(circle at 5px 5px,#ffffff 0 1.1px,#b9c2d0 1.6px,#5d6878 2.4px,transparent 2.9px) left top/10px 10px no-repeat,
    radial-gradient(circle at 5px 5px,#ffffff 0 1.1px,#b9c2d0 1.6px,#5d6878 2.4px,transparent 2.9px) right top/10px 10px no-repeat,
    radial-gradient(circle at 5px 5px,#ffffff 0 1.1px,#b9c2d0 1.6px,#5d6878 2.4px,transparent 2.9px) left bottom/10px 10px no-repeat,
    radial-gradient(circle at 5px 5px,#ffffff 0 1.1px,#b9c2d0 1.6px,#5d6878 2.4px,transparent 2.9px) right bottom/10px 10px no-repeat,
    repeating-linear-gradient(0deg,rgba(255,255,255,.55) 0 .6px,rgba(90,104,126,.14) .6px 1.7px),
    linear-gradient(158deg,#ffffff 0%,#dfe5ee 22%,#b9c2d0 44%,#f7f9fc 60%,#aeb8c8 82%,#e9edf4 100%)}
.vipcard.is-platinum.vipfx-jewel .vc-plate .vc-k{color:#3f4a5c}
.vipcard.is-platinum.vipfx-jewel .vc-plate .vc-holder b{color:#14161a;text-shadow:0 1px 0 rgba(255,255,255,.85)}
.vipcard.is-platinum.vipfx-jewel .vc-plate .vc-cno b{color:#1b2230;text-shadow:0 1px 0 rgba(255,255,255,.8)}
.vipcard.is-platinum.vipfx-jewel .vc-plate .vc-since{color:#4a5566}
.vipcard.is-platinum.vipfx-jewel .vc-plate .vc-since b{color:#262e3c}
/* 四隅のダイヤカット宝石＋唐草フィグリー・枠線上のダイヤ煌めき＆宝石スタッズ */
.vipcard.vipfx-jewel .vc-jwl{position:absolute;inset:0;z-index:3;pointer-events:none;display:block}
.vc-jwl .jq-defs{position:absolute;width:0;height:0;overflow:hidden}
.vc-jwl .jq-c{position:absolute;width:46px;height:46px;overflow:visible;filter:drop-shadow(0 1px 1px rgba(0,0,0,.55)) drop-shadow(0 0 3px rgba(255,232,150,.6))}
.vc-jwl .jq-tl{left:1px;top:1px}
.vc-jwl .jq-tr{right:1px;top:1px;transform:scaleX(-1)}
.vc-jwl .jq-bl{left:1px;bottom:1px;transform:scaleY(-1)}
.vc-jwl .jq-br{right:1px;bottom:1px;transform:scale(-1)}
.vc-jwl .jq-s{position:absolute;width:9px;height:9px;transform:translate(-50%,-50%);clip-path:polygon(50% 0%,57% 43%,100% 50%,57% 57%,50% 100%,43% 57%,0% 50%,43% 43%);background:linear-gradient(135deg,#fff 0%,#fff3c4 40%,#e8c05a 78%,#fff 100%);filter:drop-shadow(0 0 3px rgba(255,236,160,.95))}
.vc-jwl .jq-s2,.vc-jwl .jq-s5{width:11px;height:11px}
.vc-jwl .jq-s1{left:30%;top:4px}
.vc-jwl .jq-s2{left:49%;top:4px}
.vc-jwl .jq-s3{left:69%;top:4px}
.vc-jwl .jq-s4{left:29%;top:calc(100% - 4px)}
.vc-jwl .jq-s5{left:58%;top:calc(100% - 4px)}
.vc-jwl .jq-s6{left:4px;top:54%}
.vc-jwl .jq-s7{left:calc(100% - 4px);top:36%}
.vc-jwl .jq-s8{left:calc(100% - 4px);top:68%}
.vc-jwl .jq-g{position:absolute;width:5px;height:5px;border-radius:50%;transform:translate(-50%,-50%);background:radial-gradient(circle at 35% 30%,#fff 0 22%,#ffe9a0 46%,#c79a36 78%,#6b4c10 100%);box-shadow:0 0 0 .5px rgba(50,34,0,.7),0 0 3px rgba(255,230,150,.7)}
.vc-jwl .jq-g1{left:20%;top:4px}
.vc-jwl .jq-g2{left:40%;top:4px}
.vc-jwl .jq-g3{left:60%;top:4px}
.vc-jwl .jq-g4{left:80%;top:4px}
.vc-jwl .jq-g5{left:20%;top:calc(100% - 4px)}
.vc-jwl .jq-g6{left:44%;top:calc(100% - 4px)}
.vc-jwl .jq-g7{left:78%;top:calc(100% - 4px)}
.vc-jwl .jq-g8{left:4px;top:30%}
.vc-jwl .jq-g9{left:4px;top:72%}
.vc-jwl .jq-g10{left:calc(100% - 4px);top:18%}
.vc-jwl .jq-g11{left:calc(100% - 4px);top:52%}
.vc-jwl .jq-g12{left:calc(100% - 4px);top:84%}
.vipcard.is-diamond.vipfx-jewel .vc-jwl .jq-c{filter:drop-shadow(0 1px 1px rgba(0,0,0,.55)) drop-shadow(0 0 4px rgba(200,230,255,.8))}
.vipcard.is-diamond.vipfx-jewel .vc-jwl .jq-s{background:linear-gradient(135deg,#fff 0%,#dff2ff 45%,#a9d4ff 78%,#fff 100%);filter:drop-shadow(0 0 3px rgba(190,225,255,.95)) drop-shadow(0 0 7px rgba(255,255,255,.6))}
.vipcard.is-diamond.vipfx-jewel .vc-jwl .jq-g{background:radial-gradient(circle at 35% 30%,#fff 0 24%,#e6f4ff 48%,#9cc6ee 78%,#3c5f8c 100%);box-shadow:0 0 0 .5px rgba(10,24,60,.7),0 0 4px rgba(200,230,255,.9)}
.vipcard.vipfx-jewel .vip-note{padding:0 10px}
/* ---------- DIAMOND VIP（1位）: ランキング行／VIPルームバッジ ---------- */
.rk-vip-tag.rk-vip-diam{color:#0a1230;border-color:#e6f4ff;background:linear-gradient(135deg,#ffffff 0%,#c9e6ff 34%,#8fc2f0 62%,#eaf6ff 100%);box-shadow:0 2px 8px rgba(140,190,240,.35)}
.rk-vip-tag.rk-vip-diam .ic{color:#1c3260}
.rk-row.rk-diam{border-color:rgba(170,205,255,.65)}
.vr-badge.is-diam{color:#0a1230;border:1px solid #e6f4ff;background:linear-gradient(135deg,#ffffff 0%,#c9e6ff 40%,#8fc2f0 70%,#eaf6ff 100%);box-shadow:0 2px 8px rgba(140,190,240,.35);font-weight:800}
.vr-badge.is-diam .ic{color:#1c3260}
/* ---------- ⑦ トップバー: 利用可能額（1行）＋3段階会員バッジ ---------- */
.topbar-bal .tb-k{font-size:8.5px;letter-spacing:.01em}
.topbar-bal b{font-size:13px}
@media (max-width:389.98px){
  .topbar-bal{gap:2px;padding:0 7px;height:34px}
  .topbar-bal .tb-k{font-size:8px}
  .topbar-bal b{font-size:11.5px}
  .topbar-bal small{font-size:7.5px}
}
/* 会員バッジ: メタリックプレート風ピル（上下ハイライト＋ベベル縁）＋ランク固有マーク＋会員名 */
.topbar-nick.is-vip{padding:2px 9px 2px 7px;border-radius:999px;border:1px solid rgba(245,215,127,.62);background:linear-gradient(180deg,#3d3418 0%,#241e0e 22%,#14110a 50%,#2b2310 78%,#3a3016 100%);box-shadow:inset 0 1px 0 rgba(255,240,190,.42),inset 0 -1px 0 rgba(0,0,0,.6),0 0 0 1px rgba(80,60,12,.7),0 1px 4px rgba(0,0,0,.5);text-shadow:0 1px 0 rgba(0,0,0,.65)}
.topbar-nick.is-vip .tbn-p{color:#FFD766}
.topbar-nick.is-vip b{color:#FFF3C8}
.topbar-nick.is-diamond{padding:2px 10px 2px 7px;border-radius:999px;border:1px solid #eaf6ff;background:linear-gradient(180deg,#ffffff 0%,#dcefff 20%,#9ccbf5 46%,#eaf6ff 60%,#a9d4f8 82%,#f2faff 100%);color:#0a1230;box-shadow:inset 0 1px 0 #fff,inset 0 -1px 0 rgba(30,70,130,.45),0 0 0 1px rgba(90,140,210,.65),0 2px 8px rgba(120,175,235,.45);text-shadow:0 1px 0 rgba(255,255,255,.85)}
.topbar-nick.is-diamond .tbn-p{color:#16326c;text-shadow:0 1px 0 rgba(255,255,255,.9)}
.topbar-nick.is-diamond b{color:#081733}
.topbar-nick.is-platinum{padding:2px 10px 2px 7px;border-radius:999px;border:1px solid #ffffff;background:linear-gradient(180deg,#ffffff 0%,#e6ebf2 20%,#b9c3d2 46%,#f8fafc 60%,#c7d0dd 82%,#eef1f6 100%);color:#14161a;box-shadow:inset 0 1px 0 #fff,inset 0 -1px 0 rgba(70,80,100,.4),0 0 0 1px rgba(150,165,190,.6),0 2px 8px rgba(190,200,220,.4);text-shadow:0 1px 0 rgba(255,255,255,.9)}
.topbar-nick.is-platinum .tbn-p{color:#3c4658;text-shadow:0 1px 0 rgba(255,255,255,.9)}
.topbar-nick.is-platinum b{color:#14161a}
.topbar-nick.is-gold{padding:2px 10px 2px 7px;border-radius:999px;border:1px solid #FFF6D0;background:linear-gradient(180deg,#fff8d4 0%,#f0cf6c 20%,#c48f1e 46%,#fbe9a6 60%,#d4a62f 82%,#f5dc84 100%);color:#2a1f02;box-shadow:inset 0 1px 0 #fffbe6,inset 0 -1px 0 rgba(95,62,0,.5),0 0 0 1px rgba(150,110,15,.6),0 2px 8px rgba(200,160,40,.45);text-shadow:0 1px 0 rgba(255,250,220,.85)}
.topbar-nick.is-gold .tbn-p{color:#5a3c00;text-shadow:0 1px 0 rgba(255,250,220,.85)}
.topbar-nick.is-gold b{color:#231802}
@media (max-width:429.98px){
  .topbar-nick.is-vip{padding:2px 7px 2px 6px;max-width:180px}
  .topbar-nick.is-diamond,.topbar-nick.is-platinum,.topbar-nick.is-gold{font-size:12px;padding:2px 8px 2px 6px;max-width:180px;letter-spacing:-.01em;gap:2px}
  .topbar-nick.is-diamond b,.topbar-nick.is-platinum b,.topbar-nick.is-gold b,.topbar-nick.is-vip b{font-size:13px}
  .topbar-nick.is-diamond .tbn-p,.topbar-nick.is-platinum .tbn-p,.topbar-nick.is-gold .tbn-p{font-size:11px}
  .topbar-nick .tbn-p .ic{width:14px;height:14px}
}
@media (max-width:389.98px){ .topbar-nick{font-size:13.5px} }
@media (max-width:374.98px){
  .topbar-nick.is-vip{padding:2px 6px 2px 5px;max-width:168px}
  .topbar-nick.is-diamond,.topbar-nick.is-platinum,.topbar-nick.is-gold{font-size:11px;padding:2px 7px 2px 5px;max-width:168px}
  .topbar-nick.is-diamond b,.topbar-nick.is-platinum b,.topbar-nick.is-gold b,.topbar-nick.is-vip b{font-size:12px}
  .topbar-nick .tbn-p .ic{width:13px;height:13px}
}
@media (min-width:640px){
  .topbar-nick.is-diamond,.topbar-nick.is-platinum,.topbar-nick.is-gold{max-width:260px}
}

/* ---------- ⑧ 収支・順位: 週間 ｜ 累計資産ランキング切替＋3段階VIPタグ ---------- */
.rk-board-seg{display:grid;grid-template-columns:1fr 1fr;gap:4px;margin:2px 0 7px;padding:4px;border-radius:12px;border:1px solid rgba(245,215,127,.3);background:linear-gradient(180deg,rgba(20,22,32,.9),rgba(10,12,18,.95))}
.rk-board-btn{min-height:36px;padding:2px 4px;border-radius:9px;border:1px solid transparent;background:transparent;color:var(--ink-2);font-family:var(--sans);font-size:12.5px;font-weight:800;letter-spacing:.01em;white-space:nowrap;cursor:pointer;touch-action:manipulation}
.rk-board-btn.is-active{color:#171204;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 38%,#CDA637 70%,#EFD078 100%);border-color:#FFF3C4;box-shadow:0 3px 10px rgba(212,175,55,.25),inset 0 1px 0 rgba(255,255,255,.6)}
.rk-vip-tag.rk-vip-plat{color:#14161a;border-color:#FFF3C4;background:linear-gradient(135deg,#FFFFFF 0%,#E8EDF4 34%,#C6CEDA 62%,#FFFFFF 100%);box-shadow:0 2px 8px rgba(210,220,235,.3)}
.rk-vip-tag.rk-vip-plat .ic{color:#7a5c12}
.rk-vip-tag.rk-vip-gold{color:#2a1f02;border-color:#FFF3C4;background:linear-gradient(135deg,#fff3c4 0%,#e8c45a 40%,#f3d672 70%,#c99a25 100%);box-shadow:0 2px 8px rgba(200,160,40,.3)}
.rk-vip-tag.rk-vip-gold .ic{color:#5a3c00}
.rk-row.rk-plat{border-color:rgba(226,234,248,.6)}
.rk-row.rk-gold{border-color:rgba(245,215,127,.5)}
#rk-week-seg[hidden]{display:none}

/* ---------- ⑨ VIPルーム: GOLD VIP バッジ ---------- */
.vr-badge.is-gold{color:#2a1f02;border:1px solid #FFF3C4;background:linear-gradient(135deg,#fff3c4 0%,#e8c45a 40%,#f3d672 70%,#c99a25 100%);box-shadow:0 2px 8px rgba(200,160,40,.35);font-weight:800}
.vr-badge.is-gold .ic{color:#5a4306}
.vr-badge-pre{font-style:normal;margin-right:1px}
"""

# ---------- 2026-12-27 最終仕上げ（枠別共通スイッチ・確定バー拡大＋金ぐるぐる・ヘッダー改行・広い枠・ランク色統一・シマー） ----------
post_css += r"""
/* ① 枠別データ 共通連動スイッチ（全国｜当地のみ × 1ヶ月｜3ヶ月｜6ヶ月｜1年） */
.kvsw{display:flex;flex-direction:column;gap:5px;margin:2px 0 8px;padding:6px;border-radius:12px;border:1px solid rgba(245,215,127,.36);background:linear-gradient(180deg,rgba(22,22,28,.94),rgba(10,12,18,.96));box-shadow:inset 0 1px 0 rgba(255,248,220,.12),0 2px 8px rgba(0,0,0,.25)}
.kvsw-row{display:grid;gap:4px}
.kvsw-row-scope{grid-template-columns:1fr 1fr}
.kvsw-row-per{grid-template-columns:repeat(4,minmax(0,1fr))}
.kvsw-b{display:inline-flex;align-items:center;justify-content:center;gap:4px;min-height:34px;padding:2px 5px;border-radius:9px;border:1px solid rgba(245,215,127,.3);background:linear-gradient(180deg,rgba(36,32,20,.92),rgba(14,13,10,.94));color:#CFBF92;font-family:var(--sans);font-size:12.5px;font-weight:800;letter-spacing:.01em;white-space:nowrap;cursor:pointer;touch-action:manipulation;-webkit-tap-highlight-color:transparent}
.kvsw-b .ic{width:1.15em;height:1.15em;flex-shrink:0}
.kvsw-b.is-active{color:#171204;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 38%,#CDA637 70%,#EFD078 100%);border-color:#FFF3C4;box-shadow:0 3px 10px rgba(212,175,55,.28),inset 0 1px 0 rgba(255,255,255,.6)}
.kvsw-b:active{transform:scale(.97)}
.kvsw-empty{margin:4px 0 6px;padding:6px 8px;border-radius:9px;border:1px dashed rgba(245,215,127,.42);background:rgba(245,215,127,.06);font-size:11.5px;line-height:1.55;color:#E9D9A8}
.kvsw-empty .ic{width:1.1em;height:1.1em;vertical-align:-.16em}
@media (max-width:389.98px){ .kvsw-b{font-size:12px;min-height:33px} }
/* ① 中見出し: 1行＋2行目の小さめサブテキスト */
.cmp6-sec.cmp6-sec-h{margin:12px 0 1px}
.cmp6-sec-sub{margin:0 0 4px 13px;font-family:var(--sans);font-size:11px;font-weight:600;letter-spacing:.02em;line-height:1.4;color:var(--muted)}
@media (max-width:389.98px){ .cmp6-sec-sub{font-size:10.5px;margin-left:12px} }

/* ② 確定結果バー（.rc-res）2段階拡大＋現在レースの金色ぐるぐる光 */
@property --rcg-ang{syntax:"<angle>";initial-value:0deg;inherits:false}
@keyframes rcgSpin{to{--rcg-ang:360deg}}
.rc-result{min-height:46px;padding:5px 8px;gap:5px;font-size:13.5px;border-radius:12px;position:relative}
.rc-result .rr-kon{font-size:12.5px;padding:2px 7px;letter-spacing:.05em}
.rc-result .rr-order .boat.xs{width:28px;height:28px;font-size:17px;border-radius:7px}
.rc-result .rr-dash{font-size:14px;margin:0 1.5px}
.rc-result .rr-slash{font-size:14px}
.rc-result .rr-g{font-size:12.5px}
.rc-result .rr-pay{font-size:18.5px;line-height:1.15}
.rc-result .rr-pay small{font-size:12px}
.rc-result .rr-hit{font-size:12.5px;padding:2px 8px}
.rc-result .rr-kimari{font-size:11.5px;padding:1px 6px;border-radius:6px}
.rc-result .rr-cxl-tx{font-size:13.5px}
.rc-result.is-tight{gap:2px;padding:4px 6px}
.rc-result.is-tight .rr-kon{font-size:11px;padding:2px 5px}
.rc-result.is-tight .rr-order .boat.xs{width:24px;height:24px;font-size:14.5px}
.rc-result.is-tight .rr-dash{font-size:12px;margin:0 1px}
.rc-result.is-tight .rr-slash{font-size:12px}
.rc-result.is-tight .rr-g{font-size:10.5px}
.rc-result.is-tight .rr-pay{font-size:15.5px}
.rc-result.is-tight .rr-pay small{font-size:10.5px}
.rc-result.is-tight .rr-hit{font-size:10.5px;padding:1px 5px}
.rc-result.is-tight .rr-kimari{font-size:10px;padding:1px 4px}
@media (max-width:389.98px){
  .rc-result{min-height:44px;padding:5px 6px;gap:4px}
  .rc-result.is-tight{min-height:44px}
  .rc-result .rr-kon{font-size:12px;padding:2px 6px}
  .rc-result .rr-order .boat.xs{width:26px;height:26px;font-size:16px}
  .rc-result .rr-pay{font-size:17px}
  .rc-result .rr-g{font-size:11.5px}
  .rc-result .rr-kimari{font-size:11px;padding:1px 5px}
  .rc-result .rr-hit{font-size:11.5px;padding:2px 6px}
}
@media (min-width:640px){
  .rc-result{min-height:48px}
  .rc-result .rr-order .boat.xs{width:30px;height:30px;font-size:18px}
  .rc-result .rr-pay{font-size:20px}
  .rc-result .rr-kimari{font-size:12.5px;padding:1px 7px}
}
/* 開いているレースの確定結果バーだけ、フチを金色の光がぐるっと回る（軽量CSS: conic-gradient + @property） */
.rcard .rc-result::before{content:"";position:absolute;inset:0;border-radius:inherit;padding:2.5px;pointer-events:none;z-index:4;
  background:conic-gradient(from var(--rcg-ang) at 50% 50%,rgba(245,215,127,0) 0deg,rgba(255,246,216,.98) 26deg,rgba(250,222,140,.98) 52deg,rgba(212,175,55,.34) 92deg,rgba(212,175,55,0) 140deg,rgba(212,175,55,0) 225deg,rgba(255,233,168,.82) 292deg,rgba(255,246,216,0) 340deg,rgba(255,246,216,0) 360deg);
  -webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;
  mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);mask-composite:exclude;
  animation:rcgSpin 3.4s linear infinite}
.rcard .rc-result{box-shadow:inset 0 1px 0 rgba(245,215,127,.16),0 4px 14px rgba(0,0,0,.4),0 0 10px rgba(245,200,90,.18)}
@media (prefers-reduced-motion:reduce){ .rcard .rc-result::before{animation:none} }

/* ③ レースヘッダー: 「〇〇 1800m」で改行＋1行目右に無料予想/予想を投稿ピル */
.rc-head > .rc-meetrow{order:2;flex:1 1 100%;display:flex;flex-wrap:wrap;align-items:center;gap:3px 5px;min-width:0;width:100%}
.rc-head > .rc-meetrow .rc-head-extra{order:0;margin-left:auto;flex:0 0 auto;gap:4px}
.rc-meet2{margin:0;display:block;overflow:visible;white-space:normal;overflow-wrap:anywhere;line-height:1.45;font-size:11.5px;color:var(--muted);letter-spacing:.02em}
.rc-meet-l1{flex:0 1 auto;min-width:max-content;max-width:100%;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-weight:600;color:#c8cdd8}
.rc-head > .rc-meet-l2{order:3;flex:1 1 100%;width:100%;margin-top:0;color:#c8cdd8}
.rc-ml2-dot{margin-right:3px;color:var(--gold-hi)}
.rc-head-extra .rc-feat,.rc-head-extra .rc-vipgo{min-height:29px;padding:0 8px;font-size:11.5px;gap:3px;line-height:1.2}
.rc-head-extra .rc-feat .ic,.rc-head-extra .rc-vipgo .ic{width:1.05em;height:1.05em}
@media (max-width:639.98px){ .rc-meet2{font-size:14.5px} .rc-head-extra .rc-feat,.rc-head-extra .rc-vipgo{font-size:10.5px;padding:0 6px;gap:3px;min-height:28px} }
@media (max-width:389.98px){ .rc-meet2{font-size:13.5px} .rc-head-extra .rc-feat,.rc-head-extra .rc-vipgo{font-size:10.5px;padding:0 5px;min-height:27px} }

/* ⑤ 最初から広い枠: ヘッダー残高・カード利用可能額・投票合計・来場者カウンター */
.topbar-bal{padding:0 12px;gap:4px}
.topbar-bal b{font-size:14px}
.topbar-rt{max-width:calc(100vw - 172px)}
.vc-body{grid-template-columns:minmax(0,1fr) minmax(0,1.45fr);gap:5px}
.vc-main .vc-v b{font-size:21px}
.vc-r{padding:4px 5px}
.vc-rank{font-size:17px}
.vc-cno b{font-size:10.5px}
.rb-sum{grid-template-columns:minmax(0,1fr) minmax(0,1fr) minmax(0,2fr)}
.rb-sum-cell{padding:7px 6px;overflow:hidden}
.rb-sum-cell .rk-k{white-space:normal;letter-spacing:.02em;font-size:9px;line-height:1.25}
#rk-board-seg[hidden]{display:none}
.pv-counter{padding:4px 12px 4px 10px}
.pv-cell{min-width:54px}
.pv-v{font-size:17px}
@media (max-width:389.98px){
  .topbar-bal{padding:0 9px}
  .topbar-bal b{font-size:12.5px}
  .topbar-rt{max-width:calc(100vw - 150px)}
  .vc-main .vc-v b{font-size:19px}
  .vc-rank{font-size:16px}
  .vc-cno b{font-size:9.5px}
  .pv-counter{padding:4px 9px 4px 8px}
  .pv-cell{min-width:48px}
  .pv-v{font-size:15.5px}
}

/* ⑤ ランク色分け統一: 1位 DIAMOND＝紺鋼×白金文字／2〜5位 PLATINUM＝白銀×黒文字／6〜10位 GOLD＝金×黒文字 */
.topbar-nick.is-diamond{border:1px solid #e6f4ff;background:linear-gradient(180deg,#4a5d8f 0%,#22305a 22%,#101a3a 48%,#283a68 74%,#3c4d7c 100%);color:#eaf4ff;box-shadow:inset 0 1px 0 rgba(230,245,255,.55),inset 0 -1px 0 rgba(4,10,30,.7),0 0 0 1px rgba(80,110,170,.75),0 2px 10px rgba(70,110,180,.4);text-shadow:0 1px 0 rgba(4,10,30,.85)}
.topbar-nick.is-diamond .tbn-p{color:#cfe6ff;text-shadow:0 1px 0 rgba(4,10,30,.85)}
.topbar-nick.is-diamond b{color:#ffffff}
.rk-vip-tag.rk-vip-diam{color:#f2f9ff;border-color:#dceeff;background:linear-gradient(135deg,#3f5183 0%,#1a274e 40%,#2c3d6c 70%,#111c3d 100%);box-shadow:0 2px 8px rgba(60,100,170,.4),inset 0 1px 0 rgba(220,240,255,.4)}
.rk-vip-tag.rk-vip-diam .ic{color:#eaf4ff}
.rk-row.rk-diam{border-color:rgba(170,205,255,.65);background:linear-gradient(90deg,rgba(28,42,84,.42),rgba(10,14,30,.2))}
.vr-badge.is-diam{color:#f2f9ff;border:1px solid #dceeff;background:linear-gradient(135deg,#3f5183 0%,#1a274e 40%,#2c3d6c 70%,#111c3d 100%);box-shadow:0 2px 8px rgba(60,100,170,.4),inset 0 1px 0 rgba(220,240,255,.4);font-weight:800}
.vr-badge.is-diam .ic{color:#eaf4ff}

/* ⑤ 無料予想でバーチャルベットチャレンジ枠: 太め金枠2px＋光沢／キラッと軽量シマー */
.chbar{border:2px solid #F5D77F;box-shadow:0 0 0 1px rgba(90,62,8,.8),0 6px 20px rgba(212,175,55,.22),inset 0 1px 0 rgba(255,248,220,.22)}
.chbar::after{content:"";position:absolute;top:-30%;bottom:-30%;left:-40%;width:34%;pointer-events:none;background:linear-gradient(105deg,rgba(255,255,255,0) 0%,rgba(255,240,180,.22) 40%,rgba(255,255,255,.5) 50%,rgba(255,240,180,.22) 60%,rgba(255,255,255,0) 100%);transform:skewX(-18deg);animation:chbarShimmer 4.2s ease-in-out infinite}
@keyframes chbarShimmer{0%,72%{transform:translateX(0) skewX(-18deg);opacity:0}76%{opacity:.9}100%{transform:translateX(460%) skewX(-18deg);opacity:0}}
.chbar .ch-title{font-size:13px;letter-spacing:.01em;color:#FFF1BE;gap:4px}
@media (max-width:389.98px){ .chbar .ch-title{font-size:12px;letter-spacing:0} }
.chbar .ch-go{border:1.5px solid #FFF3C4;position:relative;overflow:hidden}
@media (prefers-reduced-motion:reduce){ .chbar::after{animation:none;opacity:0} }

/* ⑤ ピックアップ/VIPルームの大型ゴールドボタン（💎 VIPルームへ行く（予想を投稿する））: 豪華な縁取り＋斜めシマー */
.pk-vipbtn{position:relative;overflow:hidden;border:2px solid #FFF3C4;box-shadow:0 0 0 1px rgba(120,86,12,.85),0 6px 20px rgba(212,175,55,.36),0 0 16px rgba(255,226,130,.28),inset 0 1px 0 rgba(255,255,255,.7),inset 0 -1px 0 rgba(120,80,10,.4)}
.pk-vipbtn::after{content:"";position:absolute;top:-30%;bottom:-30%;left:-45%;width:30%;pointer-events:none;background:linear-gradient(105deg,rgba(255,255,255,0) 0%,rgba(255,255,255,.4) 42%,rgba(255,255,255,.82) 50%,rgba(255,255,255,.4) 58%,rgba(255,255,255,0) 100%);transform:skewX(-20deg);animation:vipBtnShimmer 3.4s ease-in-out infinite}
@keyframes vipBtnShimmer{0%,64%{transform:translateX(0) skewX(-20deg);opacity:0}70%{opacity:1}100%{transform:translateX(520%) skewX(-20deg);opacity:0}}
@media (prefers-reduced-motion:reduce){ .pk-vipbtn::after{animation:none;opacity:0} }

/* ⑥ 2026-12-27 朝④: VIPカード 5秒に1回キラッと光るレアリティ別シマー（カード表面を斜めに横切る・pointer-events:none で操作を邪魔しない）
   VIP＝上品な細い1本光 / GOLD＝シャンパンゴールド / PLATINUM＝白銀×アイスブルーの二段 / DIAMOND＝虹色プリズムの二重フラッシュ＋瞬き */
.vc-shine::after{content:"";position:absolute;top:-14%;bottom:-14%;left:0;width:40%;pointer-events:none;background:linear-gradient(100deg,rgba(255,255,255,0) 0%,rgba(255,248,232,.07) 34%,rgba(255,255,255,.22) 50%,rgba(255,248,232,.07) 66%,rgba(255,255,255,0) 100%);transform:translateX(-130%) skewX(-18deg);animation:vcShimmerSweep 5s linear infinite}
@keyframes vcShimmerSweep{0%{transform:translateX(-130%) skewX(-18deg)}20%{transform:translateX(360%) skewX(-18deg)}100%{transform:translateX(360%) skewX(-18deg)}}
.vipcard.is-gold .vc-shine::after{width:52%;background:linear-gradient(100deg,rgba(255,222,120,0) 0%,rgba(255,222,120,.16) 30%,rgba(255,236,170,.48) 50%,rgba(255,222,120,.16) 70%,rgba(255,222,120,0) 100%)}
.vipcard.is-platinum .vc-shine::after{width:64%;background:linear-gradient(100deg,rgba(220,240,255,0) 0%,rgba(224,242,255,.22) 20%,rgba(255,255,255,.64) 32%,rgba(160,210,250,.22) 40%,rgba(255,255,255,0) 46%,rgba(220,240,255,0) 52%,rgba(255,255,255,.48) 66%,rgba(180,225,255,.24) 76%,rgba(220,240,255,0) 100%);filter:drop-shadow(0 0 6px rgba(200,232,255,.5))}
.vipcard.is-diamond .vc-shine::after{width:76%;background:linear-gradient(100deg,rgba(190,240,255,0) 0%,rgba(150,235,255,.28) 16%,rgba(255,255,255,.76) 28%,rgba(255,170,235,.36) 36%,rgba(255,230,150,.32) 42%,rgba(255,255,255,0) 48%,rgba(190,240,255,0) 54%,rgba(255,255,255,.54) 68%,rgba(150,235,255,.32) 76%,rgba(255,180,240,.28) 84%,rgba(255,230,150,0) 100%);filter:drop-shadow(0 0 8px rgba(190,235,255,.55))}
.vipcard.is-diamond .vc-shine::before{content:"";position:absolute;left:16%;top:10%;width:48%;height:60%;pointer-events:none;background:radial-gradient(ellipse at 42% 42%,rgba(255,255,255,.85) 0%,rgba(190,240,255,.38) 22%,rgba(255,180,240,.20) 44%,rgba(255,232,160,.14) 62%,rgba(255,255,255,0) 76%);opacity:0;transform:scale(.55) rotate(-8deg);animation:vcShimmerTwinkle 5s ease-out infinite}
@keyframes vcShimmerTwinkle{0%,5%{opacity:0;transform:scale(.55) rotate(-8deg)}11%{opacity:.95;transform:scale(1.02) rotate(-8deg)}17%{opacity:.5;transform:scale(1.08) rotate(-8deg)}23%{opacity:0;transform:scale(1.12) rotate(-8deg)}100%{opacity:0;transform:scale(1.12) rotate(-8deg)}}
@media (prefers-reduced-motion:reduce){.vc-shine::after,.vc-shine::before{animation:none!important;opacity:0}}

/* ⑦ 2026-12-27 朝⑤: 収支・累計資産のプラス＝緑／マイナス＝赤／ゼロ＝白・銀ニュートラルに統一（#vip-card の .vc-cell 基底ルールより優先するIDセレクタ） */
#vip-card .vc-v b.is-plus{color:#4ADE80}
#vip-card .vc-v b.is-minus{color:#FF6B7A}
#vip-card .vc-v b.is-zero{color:#EDEAE2}
#vip-card.is-diamond .vc-v b.is-plus{color:#4ADE80}
#vip-card.is-diamond .vc-v b.is-minus{color:#FF6B7A}
#vip-card.is-diamond .vc-v b.is-zero{color:#EAF3FF}
#vip-card.is-platinum .vc-v b.is-plus{color:#0b6b3a}
#vip-card.is-platinum .vc-v b.is-minus{color:#b3261e}
#vip-card.is-platinum .vc-v b.is-zero{color:#14161a}
#vip-card.is-gold .vc-v b.is-plus{color:#0b5a2e}
#vip-card.is-gold .vc-v b.is-minus{color:#a5231b}
#vip-card.is-gold .vc-v b.is-zero{color:#2a1f02}

/* ⑧ 2026-12-27 朝⑥: ランキングの「4つのルール・VIP特典」ボックスを details.mx-acc の折りたたみに（初期は1行スリム＋右端にリセット残り時間） */
.rk-rule-acc{margin:0 0 10px;border-radius:14px}
details.rk-rule-acc > summary.mx-acc-sum{font-size:12.5px;gap:5px;padding:9px 11px}
.rk-rule-acc .mx-acc-txt{flex:1 1 auto;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;letter-spacing:.02em}
.rk-rule-sum-reset{flex-shrink:0;font-family:var(--num);font-size:10.5px;font-weight:700;color:var(--gold-hi);letter-spacing:.01em;white-space:nowrap}
.rk-rule-acc[open] > summary.mx-acc-sum{border-bottom:1px dashed rgba(245,215,127,.25);border-radius:13px 13px 0 0}
.rk-rule-acc .rk-rule-body{padding:8px 11px 10px}
@media (max-width:389.98px){
  details.rk-rule-acc > summary.mx-acc-sum{font-size:12px;padding:8px 9px;gap:4px}
  .rk-rule-sum-reset{font-size:9.5px}
  .rk-rule-sum-reset .rr-rs-pre{display:none}
  .rk-rule-acc .rk-rule-body{padding:8px 9px 9px}
}
@media (max-width:359.98px){
  details.rk-rule-acc > summary.mx-acc-sum{font-size:11px}
  .rk-rule-sum-reset{font-size:9px}
}

/* ⑨ 2026-12-27 朝⑦: VIPカード左上の旧丸ペガサスエンブレムを撤去 → ランク別キラキラ宝石SVG＋タイトル文字を拡大 */
.vc-gemstar{display:none;flex-shrink:0;align-items:center;justify-content:center;width:26px;height:26px;filter:drop-shadow(0 1px 2px rgba(0,0,0,.55)) drop-shadow(0 0 6px rgba(255,255,255,.3))}
.vc-gemstar svg{width:100%;height:100%;display:block}
.vipcard:not(.is-diamond):not(.is-platinum):not(.is-gold) .vc-gemstar-vip{display:inline-flex}
.vipcard.is-gold .vc-gemstar-gold{display:inline-flex}
.vipcard.is-platinum .vc-gemstar-platinum{display:inline-flex}
.vipcard.is-diamond .vc-gemstar-diamond{display:inline-flex}
.vipcard.is-diamond .vc-gemstar-diamond{filter:drop-shadow(0 1px 2px rgba(4,12,40,.6)) drop-shadow(0 0 8px rgba(150,225,255,.65))}
.vipcard.is-platinum .vc-gemstar-platinum{filter:drop-shadow(0 1px 2px rgba(40,50,72,.5)) drop-shadow(0 0 7px rgba(230,240,255,.6))}
.vipcard.is-gold .vc-gemstar-gold{filter:drop-shadow(0 1px 2px rgba(60,36,0,.55)) drop-shadow(0 0 7px rgba(255,214,110,.55))}
.vc-head{gap:4px;padding:1px 1px 0 1px}
.vipcard.vipfx-jewel .vc-head{padding:1px 1px 2px 1px}
.vc-chipbox{margin:0 8px 0 auto;padding:2px 4px}
.vc-cert{font-size:9px;letter-spacing:.07em;line-height:1.25}
.vc-kicker{font-size:15px;line-height:1.15}
@media (max-width:389.98px){
  .vc-head{gap:3px}
  .vc-gemstar{width:22px;height:22px}
  .vc-chipbox{margin-right:7px}
  .vc-cert{font-size:8.5px}
  .vc-kicker{font-size:14px}
}

/* ⑩ 2026-12-27 朝⑧改: PLATINUM右ボックス（.vc-r）を暗めメタリックシルバー/ガンメタに＋利用可能額は明るい純金・ラベル白・収支は±緑/赤/白 */
#vip-card.is-platinum .vc-r,
#vip-card.is-platinum.vipfx-jewel .vc-r{
  color:#F4F7FC;
  border-color:rgba(214,226,242,.92);
  background:
    repeating-linear-gradient(0deg,rgba(255,255,255,.07) 0 .6px,rgba(0,0,0,.18) .6px 1.7px),
    linear-gradient(155deg,rgba(66,76,94,.96) 0%,rgba(36,44,58,.97) 28%,rgba(22,28,38,.97) 52%,rgba(48,58,74,.96) 74%,rgba(24,30,40,.97) 100%);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.42),inset 0 -1px 0 rgba(0,0,0,.7),0 2px 7px rgba(14,20,32,.55),0 0 14px rgba(190,214,244,.14);
}
#vip-card.is-platinum .vc-r .vc-k{color:#F2F6FC;text-shadow:0 1px 1px rgba(0,0,0,.6)}
#vip-card.is-platinum .vc-r .vc-v small{color:#DCE4F0;font-weight:700;text-shadow:0 1px 1px rgba(0,0,0,.5)}
#vip-card.is-platinum .vc-r .vc-main .vc-v b,
#vip-card.is-platinum.vipfx-jewel .vc-r .vc-main .vc-v b{
  background:linear-gradient(180deg,#fffbe0 0%,#ffe9a0 20%,#f5d77f 42%,#d4a93c 60%,#fff0b8 80%,#c99b2c 100%);
  -webkit-background-clip:text;background-clip:text;
  color:#FFE9A0;-webkit-text-fill-color:transparent;
  -webkit-text-stroke:0;paint-order:normal;
  filter:drop-shadow(0 1px 0 rgba(8,10,16,.96)) drop-shadow(0 0 7px rgba(245,215,127,.5));
}
#vip-card.is-platinum .vc-r .vc-main .vc-v small,
#vip-card.is-platinum.vipfx-jewel .vc-r .vc-main .vc-v small{color:#FFE9A8;font-weight:800}
#vip-card.is-platinum .vc-r .vc-cell:not(.vc-main) .vc-v b{color:#F4F7FC}
#vip-card.is-platinum .vc-r .vc-cell:not(.vc-main) .vc-v b.is-plus{color:#4ADE80}
#vip-card.is-platinum .vc-r .vc-cell:not(.vc-main) .vc-v b.is-minus{color:#FF6B7A}
#vip-card.is-platinum .vc-r .vc-cell:not(.vc-main) .vc-v b.is-zero{color:#EDEAE2}
#vip-card.is-platinum .vc-r .vc-main + .vc-cell{border-top-color:rgba(214,226,242,.42)}

/* ⑪ 2026-12-27 朝⑨: LIVE RANK を全4ランク共通の高級プレートに（VIP=黒×金枠／GOLD=深金ブロンズ×金枠／PLATINUM=暗メタリックシルバー／DIAMOND=濃紺サファイア×白銀枠）。プレートを全幅にして省略なし */
.vipcard .vc-l{display:contents}
.vipcard .vc-body{grid-template-areas:"rank rank" "plate box";grid-template-columns:minmax(0,1fr) minmax(0,1.45fr);grid-template-rows:auto 1fr;column-gap:5px;row-gap:5px}
.vipcard .vc-rankrow{
  grid-area:rank;position:relative;display:flex;align-items:center;gap:6px;min-width:0;max-width:100%;width:100%;box-sizing:border-box;
  padding:5px 11px 5px 9px;border-radius:10px;border:1px solid rgba(245,215,127,.9);
  background:
    repeating-linear-gradient(0deg,rgba(255,255,255,.05) 0 .6px,rgba(0,0,0,.16) .6px 1.8px),
    linear-gradient(180deg,#3b3323 0%,#191509 46%,#0a0906 100%);
  box-shadow:inset 0 1px 0 rgba(255,244,200,.45),inset 0 -1px 0 rgba(0,0,0,.8),0 2px 6px rgba(0,0,0,.6),0 0 12px rgba(245,205,80,.16);
}
.vipcard .vc-plate{grid-area:plate}
.vipcard .vc-r{grid-area:box}
.vipcard .vc-rankrow .vc-crown{display:inline-block;width:17px;height:17px;color:#FFE39A;filter:drop-shadow(0 1px 1px rgba(0,0,0,.8))}
.vipcard .vc-rankrow .vc-rank{
  flex:0 1 auto;min-width:0;max-width:100%;
  font-size:18px;letter-spacing:.03em;line-height:1.15;
  background:linear-gradient(180deg,#fffbe2 0%,#ffe9a0 30%,#f5d77f 54%,#d4a93c 74%,#fff0b8 100%);
  -webkit-background-clip:text;background-clip:text;
  color:#FFE9A0;-webkit-text-fill-color:transparent;
  filter:drop-shadow(0 1px 0 rgba(10,6,0,.9));
}
/* GOLD: 深金ブロンズ×金枠 */
.vipcard.is-gold .vc-rankrow{
  border-color:rgba(255,232,150,.95);
  background:
    repeating-linear-gradient(0deg,rgba(255,255,255,.06) 0 .6px,rgba(0,0,0,.18) .6px 1.8px),
    linear-gradient(180deg,#7a5518 0%,#4b2e07 46%,#281601 100%);
  box-shadow:inset 0 1px 0 rgba(255,238,170,.55),inset 0 -1px 0 rgba(0,0,0,.78),0 2px 6px rgba(60,36,0,.5),0 0 12px rgba(255,214,110,.24);
}
.vipcard.is-gold .vc-rankrow .vc-crown{color:#FFE39A}
.vipcard.is-gold .vc-rankrow .vc-rank{
  background:linear-gradient(180deg,#fffbe6 0%,#fff0b8 30%,#ffd766 56%,#f2b93a 78%,#ffe9a0 100%);
  -webkit-background-clip:text;background-clip:text;
  filter:drop-shadow(0 1px 0 rgba(26,14,0,.92));
}
/* PLATINUM: 暗めブラッシュドシルバー／ガンメタ */
.vipcard.is-platinum .vc-rankrow{
  border-color:rgba(226,235,248,.95);
  background:
    repeating-linear-gradient(0deg,rgba(255,255,255,.11) 0 .6px,rgba(0,0,0,.22) .6px 1.7px),
    linear-gradient(158deg,#7d899a 0%,#4a5462 22%,#2c3340 48%,#5a6474 64%,#232932 84%,#454e5d 100%);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.55),inset 0 -1px 0 rgba(0,0,0,.72),0 2px 6px rgba(20,28,42,.55),0 0 12px rgba(200,220,245,.22);
}
.vipcard.is-platinum .vc-rankrow .vc-crown{color:#EDF3FC;filter:drop-shadow(0 1px 1px rgba(0,0,0,.75)) drop-shadow(0 0 4px rgba(200,225,255,.5))}
.vipcard.is-platinum .vc-rankrow .vc-rank{
  background:linear-gradient(180deg,#ffffff 0%,#f4f8fd 34%,#cfd9e8 68%,#ffffff 100%);
  -webkit-background-clip:text;background-clip:text;
  filter:drop-shadow(0 1px 0 rgba(8,12,20,.92));
}
/* DIAMOND: 濃紺サファイア×白銀ダイヤ枠 */
.vipcard.is-diamond .vc-rankrow{
  border-color:rgba(210,234,255,.96);
  background:
    radial-gradient(130% 170% at 12% 0%,rgba(130,190,255,.30),rgba(20,34,90,0) 62%),
    repeating-linear-gradient(0deg,rgba(190,225,255,.08) 0 .6px,rgba(0,0,0,.2) .6px 1.8px),
    linear-gradient(155deg,#20357a 0%,#0d1a45 46%,#070e28 100%);
  box-shadow:inset 0 1px 0 rgba(225,243,255,.55),inset 0 -1px 0 rgba(0,0,0,.78),0 2px 6px rgba(4,10,30,.65),0 0 14px rgba(120,180,255,.4);
}
.vipcard.is-diamond .vc-rankrow .vc-crown{color:#CBE7FF;filter:drop-shadow(0 1px 1px rgba(0,0,0,.8)) drop-shadow(0 0 5px rgba(140,205,255,.7))}
.vipcard.is-diamond .vc-rankrow .vc-rank{
  background:linear-gradient(180deg,#ffffff 0%,#e8f6ff 30%,#a9dcff 64%,#ffffff 100%);
  -webkit-background-clip:text;background-clip:text;
  filter:drop-shadow(0 1px 0 rgba(4,10,30,.92));
}
@media (max-width:389.98px){
  .vipcard .vc-rankrow{padding:4px 9px 4px 8px;gap:5px;border-radius:9px}
  .vipcard .vc-rankrow .vc-rank{font-size:16.5px}
  .vipcard .vc-rankrow .vc-crown{width:15px;height:15px}
}

/* ⑫ 2026-12-27 朝⑩: VIPカード上部——「・競艇データバンク ペガサス認定」を削除して「PEGASUS MEMBER」のみに。
   「〇〇 VIP PEGASUS CARD」をカードの主役タイトルとして拡大（宝石SVGも少し大きく）。
   最長の PLATINUM / DIAMOND VIP PEGASUS CARD が 390px・360px で1行・省略なし・🏆順位確認チップと重ならないよう余白と字間を調整。 */
.vc-head{gap:2px;padding:1px 0 0 0}
.vipcard.vipfx-jewel .vc-head{padding:1px 0 2px 0}
.vc-chipbox{margin:0 2px 0 auto;padding:2px 2px}
.vc-gemstar{width:28px;height:28px}
.vc-kicker{font-size:17px;font-weight:800;letter-spacing:-.02em;line-height:1.1}
.vc-cert{letter-spacing:.07em}
@media (max-width:389.98px){
  .vc-gemstar{width:24px;height:24px}
  .vc-kicker{font-size:15.5px;letter-spacing:-.025em}
}

/* ⑬ 2026-12-27 朝⑪: オッズ幅・的中時払戻見込みを「見出し＋数値」の2ブロック縦並びに統一
   （バーチャルベット作成パネル・確認モーダル BET FINAL CONFIRM・VIPルーム投稿確認の .rt-blocks 共通） */
.rt-blocks{display:flex;flex-direction:column;gap:6px;min-width:0;font-size:13px;line-height:1.3;color:var(--ink-2)}
.rt-blk{display:flex;flex-direction:column;gap:1px;min-width:0}
.rt-blk > .rt-k{display:block;font-size:12.5px;font-weight:700;color:var(--muted);line-height:1.35;letter-spacing:.02em}
.rt-blk > .rt-v{display:flex;align-items:baseline;flex-wrap:wrap;gap:0;min-width:0}
.rt-blk .rt-oddsv{font-family:var(--num);font-size:24px;font-weight:800;color:var(--gold-hi);letter-spacing:.01em;line-height:1.1}
.rt-blk .rt-pay{font-family:var(--num);font-size:20px;font-weight:800;color:#FFE9A8;line-height:1.1}
.rt-blk .rt-u{font-family:var(--sans);font-size:13.5px;font-weight:800;color:var(--gold-hi);margin-left:1px}
.rt-blk .rt-tilde{margin:0 2px;color:var(--gold-hi);font-weight:700;font-size:15px;line-height:1}
.rt-blk small{font-family:var(--sans);font-size:12.5px;font-weight:700;color:var(--gold-hi);margin-left:4px}
.rt-blocks .rt-amt{display:block;font-style:normal;font-size:12px;color:var(--muted);line-height:1.5;margin:0}
@media (max-width:389.98px){
  .rt-blk .rt-oddsv{font-size:22px}
  .rt-blk .rt-pay{font-size:18.5px}
}

/* ⑭ 2026-12-27 朝⑫: ピックアップタブ見出し「☆ 本日のピックアップ6R」とサブタイトルをしっかり強調 */
.pk-title{font-size:19px;font-weight:800;letter-spacing:.04em;color:#FFF7DC;line-height:1.3;gap:5px;text-shadow:0 1px 2px rgba(0,0,0,.62),0 0 10px rgba(245,200,90,.3)}
.pk-title .ic{width:1.15em;height:1.15em;color:#FFD766}
.pk-tag{font-size:12.5px;font-weight:700;letter-spacing:.03em;color:#E8D9AC;line-height:1.45;white-space:normal}
@media (max-width:389.98px){
  .pk-title{font-size:18px}
  .pk-tag{font-size:12px}
}
@media (min-width:640px){
  .pk-title{font-size:20px}
  .pk-tag{font-size:13px}
}

/* ⑮ 2026-12-27 朝⑬: ベット金額「1点あたり」入力欄を7〜8桁（1000000〜99999999）でも見切れない幅に。
   390/360pxでは 1行目「有効〇点 ／ 合計〇〇 PGcoin」・2行目「1点あたり [横幅いっぱいの入力欄]」の2段グリッドで綺麗に収める */
.ab-calc{display:grid;grid-template-columns:auto minmax(0,1fr);align-items:center;gap:8px 10px}
.ab-calc .ab-c1{grid-column:1;grid-row:1}
.ab-calc .ab-c3{grid-column:2;grid-row:1;justify-self:end;margin-left:0;text-align:right}
.ab-calc .ab-c2{grid-column:1 / -1;grid-row:2;display:flex;align-items:center;gap:6px;min-width:0;white-space:normal}
.ab-calc .ab-c2 > span{flex:0 0 auto}
.ab-calc .ab-amt-in{flex:1 1 auto;width:auto;min-width:0;max-width:none;text-align:right}

"""

post_css += r"""
/* ================================================================ 2026-12-27 v2 アップデート（β版・白銀プレート・ボックス・上位人気10位・ご意見） */
/* ⑯ ヘッダー: 上に小さく「競艇データバンク」／下に大きく金文字「ペガサス」＋「β版」バッジ */
.topbar .brand-stack{display:flex;flex-direction:column;justify-content:center;gap:1px;min-width:0;line-height:1}
.topbar .brand-top{display:block;font-family:var(--sans);font-size:12px;font-weight:800;letter-spacing:.07em;color:#EAD9A6;white-space:nowrap;line-height:1.05;text-shadow:0 1px 2px rgba(0,0,0,.65)}
.topbar .brand-bot{display:inline-flex;align-items:center;gap:5px;min-width:0}
.topbar .brand-bot .brand-name{font-size:27px;line-height:.95;letter-spacing:.03em}
.topbar .brand-beta{display:inline-flex;align-items:center;justify-content:center;flex:0 0 auto;height:18px;padding:0 5px;border-radius:6px;font-family:var(--sans);font-size:11px;font-weight:800;letter-spacing:.02em;line-height:1;color:#1b1404;background:linear-gradient(135deg,#FFF6D8 0%,#F5D77F 42%,#D4AF37 100%);border:1px solid #FFF3C4;box-shadow:0 1px 5px rgba(0,0,0,.45),inset 0 1px 0 rgba(255,255,255,.75);white-space:nowrap}
@media (max-width:389.98px){
  .topbar .brand-top{font-size:11px;letter-spacing:.05em}
  .topbar .brand-bot .brand-name{font-size:24px}
  .topbar .brand-beta{height:17px;font-size:10.5px;padding:0 4px}
  .topbar .brand-mark.brand-logo-wrap{width:44px;height:44px}
}
@media (min-width:760px){
  .topbar .brand-top{font-size:13px}
  .topbar .brand-bot .brand-name{font-size:30px}
  .topbar .brand-beta{height:20px;font-size:12px;padding:0 6px}
}

/* ⑰ β版リセット注記＋VIPカード名義・カード番号の拡大ベース（実サイズは JS fitVipLeftText が幅に合わせて算出） */
.vip-note + .vip-beta-note{display:block;margin-top:2px;font-size:12px;line-height:1.6;color:#FFE3A0;font-weight:700;letter-spacing:.01em}
.vipcard.is-diamond .vip-beta-note{color:#FFE9B8}
.vipcard .vc-body{grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:5px}
.vc-main .vc-v{flex-shrink:0}
.vc-main[class]{flex-direction:column;align-items:flex-start;justify-content:center;gap:0}
.vc-main .vc-v{justify-content:flex-start}
.rk-beta-note{margin:8px 0 0;padding:7px 9px;border-radius:8px;border:1px dashed rgba(245,215,127,.5);background:rgba(245,215,127,.08);font-size:12.5px;font-weight:700;line-height:1.55;color:#FFE3A0}
.vc-holder b{font-size:17px;letter-spacing:.01em;line-height:1.15}
.vc-cno b{font-size:12px;letter-spacing:.01em;line-height:1.15}
@media (max-width:389.98px){
  .vc-holder b{font-size:15px}
  .vc-cno b{font-size:11.5px}
}

/* ⑱ バーチャルベット題名: 高級白銀プレート（メイン：バーチャルベット／サブ：PGcoinで仮想ベット（無料）） */
.ab-plate{position:relative;display:flex;align-items:center;gap:10px;margin:0 0 10px;padding:8px 13px 8px 10px;border-radius:12px;overflow:hidden;
  background:linear-gradient(135deg,#FBFCFE 0%,#D5DCE7 16%,#F3F6FA 30%,#A9B4C4 47%,#E7ECF3 60%,#C2CBD8 76%,#F8FAFD 88%,#C8D0DC 100%);
  border:1px solid #FFFFFF;
  box-shadow:0 3px 10px rgba(0,0,0,.5),0 0 0 1px rgba(60,72,92,.55),inset 0 1px 0 rgba(255,255,255,.95),inset 0 -2px 3px rgba(45,56,74,.32)}
.ab-plate::before{content:"";position:absolute;inset:0;pointer-events:none;background:repeating-linear-gradient(0deg,rgba(255,255,255,.22) 0 1px,rgba(255,255,255,0) 1px 3px);opacity:.55}
.ab-plate::after{content:"";position:absolute;top:0;bottom:0;left:-40%;width:28%;pointer-events:none;background:linear-gradient(100deg,rgba(255,255,255,0),rgba(255,255,255,.75),rgba(255,255,255,0));transform:skewX(-18deg);animation:abPlateShine 5.2s ease-in-out infinite}
@keyframes abPlateShine{0%,70%{left:-40%;opacity:0}74%{opacity:.9}100%{left:130%;opacity:0}}
.ab-plate-ic{position:relative;z-index:1;flex:0 0 auto;display:inline-flex;align-items:center;justify-content:center;width:32px;height:32px;border-radius:9px;color:#F6E3A1;background:linear-gradient(160deg,#2b3345 0%,#0d111a 100%);border:1px solid #8f9cb0;box-shadow:inset 0 1px 0 rgba(255,255,255,.3),0 1px 4px rgba(0,0,0,.45)}
.ab-plate-ic .ic{width:19px;height:19px;display:block}
.ab-plate-tx{position:relative;z-index:1;display:flex;flex-direction:column;gap:0;min-width:0;line-height:1.1}
.ab-plate-main{font-family:var(--serif);font-size:20px;font-weight:800;letter-spacing:.08em;color:#121722;text-shadow:0 1px 0 rgba(255,255,255,.85)}
.ab-plate-sub{font-family:var(--sans);font-size:12px;font-weight:800;letter-spacing:.08em;color:#3c4759;text-shadow:0 1px 0 rgba(255,255,255,.65)}
.ab-plate-edge{position:relative;z-index:1;margin-left:auto;font-family:var(--num);font-size:10.5px;font-weight:800;letter-spacing:.22em;color:#4a5668;padding:2px 7px;border-radius:5px;border:1px solid rgba(70,82,102,.5);background:linear-gradient(180deg,rgba(255,255,255,.5),rgba(160,172,190,.25));text-shadow:0 1px 0 rgba(255,255,255,.7);white-space:nowrap}
@media (max-width:389.98px){ .ab-plate-main{font-size:19px} .ab-plate-sub{font-size:11.5px} .ab-plate-edge{letter-spacing:.14em;font-size:10px} }
@media (prefers-reduced-motion:reduce){ .ab-plate::after{animation:none;display:none} }

/* ⑲ フォーメーション｜ボックス切替（バーチャルベット） */
.ab-sub2-s{margin-left:2px;font-family:var(--sans);font-size:12px;font-weight:700;letter-spacing:.04em;color:var(--muted);vertical-align:1px}
.ab-mode{display:grid;grid-template-columns:1fr 1fr;gap:4px;margin-top:6px;padding:4px;border-radius:12px;border:1px solid rgba(245,215,127,.3);background:linear-gradient(180deg,rgba(20,22,32,.9),rgba(10,12,18,.95))}
.ab-mode-b{min-height:38px;display:inline-flex;align-items:center;justify-content:center;padding:4px 6px;border-radius:9px;border:1px solid transparent;background:transparent;color:var(--ink-2);font-family:var(--sans);font-size:13.5px;font-weight:800;letter-spacing:.02em;line-height:1.15;white-space:nowrap;cursor:pointer;touch-action:manipulation}
.ab-mode-b.is-active{color:#171204;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 38%,#CDA637 70%,#EFD078 100%);border-color:#FFF3C4;box-shadow:0 3px 10px rgba(212,175,55,.25),inset 0 1px 0 rgba(255,255,255,.6)}
.ab-mode-b[disabled]{opacity:.5;cursor:default}
.ab-mode-hint{margin:6px 1px 0;font-size:12px;font-weight:600;line-height:1.5;color:var(--muted)}
.ab-tbl.is-box .ab-thead,.ab-tbl.is-box .ab-trow{grid-template-columns:30px minmax(0,1fr) 26px 112px}
.ab-th-box{text-align:center}
.ab-b.ab-bbox{width:100%}
@media (max-width:389.98px){
  .ab-tbl.is-box .ab-thead,.ab-tbl.is-box .ab-trow{grid-template-columns:28px minmax(0,1fr) 24px 96px}
}
@media (min-width:640px){
  .ab-tbl.is-box .ab-thead,.ab-tbl.is-box .ab-trow{grid-template-columns:34px minmax(0,1fr) 30px 150px}
}

/* ⑳ 買い目オッズ一覧: 他◯点の省略を廃止して全点を12行分の高さでボックス内スクロール＋上位人気10位 */
.rt-list{max-height:464px;overflow-y:auto;-webkit-overflow-scrolling:touch;overscroll-behavior:contain;padding-right:2px;scrollbar-width:thin;scrollbar-color:rgba(245,215,127,.55) rgba(255,255,255,.05)}
.rt-list::-webkit-scrollbar{width:6px}
.rt-list::-webkit-scrollbar-track{background:rgba(255,255,255,.05);border-radius:3px}
.rt-list::-webkit-scrollbar-thumb{background:linear-gradient(180deg,#F5D77F,#CDA637);border-radius:3px}
.rt-scrollhint{display:flex;align-items:center;gap:4px;margin:6px 0 0;font-size:11.5px;font-weight:700;color:#FFE3A0;line-height:1.4}
.rt-scrollhint .ic{width:13px;height:13px;color:#FFD766;flex:0 0 auto}
.rt-p10{margin-top:8px;border-top:1px dashed rgba(245,215,127,.28);padding-top:7px}
.rt-p10-btn{display:flex;align-items:center;gap:5px;width:100%;min-height:40px;padding:5px 9px;border-radius:10px;border:1px solid rgba(245,215,127,.42);background:linear-gradient(180deg,rgba(52,44,20,.85),rgba(18,16,10,.9));color:#FFE9A8;font-family:var(--sans);font-size:13.5px;font-weight:800;line-height:1.2;cursor:pointer;touch-action:manipulation;text-align:left}
.rt-p10-btn[aria-expanded="true"]{border-color:#F5D77F;box-shadow:0 0 0 1px rgba(245,215,127,.4),inset 0 1px 0 rgba(255,255,255,.12)}
.rt-p10-ic{display:inline-flex;flex:0 0 auto;color:#FFD766}
.rt-p10-ic .ic{width:16px;height:16px;display:block}
.rt-p10-t{flex:0 0 auto;white-space:nowrap}
.rt-p10-s{flex:1 1 auto;min-width:0;font-size:11.5px;font-weight:600;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.rt-p10-ar{flex:0 0 auto;font-size:11px;color:#FFD766}
.rt-p10-body{margin-top:6px}
.rt-p10-body[hidden]{display:none}
.rt-p10-hint{margin:0 0 4px;font-size:11.5px;font-weight:600;color:var(--muted);line-height:1.4}
.rt-p10-list{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:4px}
.rt-p10-li{margin:0;padding:0}
.rt-p10-row{display:flex;align-items:center;gap:6px;width:100%;min-height:36px;padding:4px 8px;border-radius:8px;border:1px solid rgba(255,255,255,.12);background:rgba(255,255,255,.045);color:var(--ink-2);font-family:var(--num);font-size:13px;line-height:1.25;cursor:pointer;touch-action:manipulation;text-align:left}
.rt-p10-row:active{transform:scale(.985)}
.rt-p10-row.is-static{cursor:default}
.rt-p10-rk{flex:0 0 34px;display:inline-flex;align-items:baseline;gap:1px;font-family:var(--num);font-size:15px;font-weight:800;color:#D9CC9A}
.rt-p10-rk small{font-size:9.5px;font-weight:700;color:var(--muted)}
.rt-p10-rk.is-top{color:#FFD95A;text-shadow:0 0 8px rgba(255,215,90,.5)}
.rt-p10-row .rt-cmb{display:inline-flex;align-items:center;flex:0 0 auto}
.rt-p10-row .rt-cmb .tb{width:23px;height:23px;font-size:13px;border-radius:5px;flex-shrink:0}
.rt-p10-row .rt-cmb i{font-style:normal;color:var(--gold-hi);margin:0 1px;font-size:12px}
.rt-p10-o{margin-left:auto;font-family:var(--num);font-size:14.5px;font-weight:800;color:var(--gold-pale);white-space:nowrap}
.rt-p10-plus{flex:0 0 auto;display:inline-flex;align-items:center;justify-content:center;width:22px;height:22px;border-radius:6px;border:1px solid rgba(245,215,127,.55);background:rgba(245,215,127,.14);color:#FFE08A;font-size:14px;font-weight:800;line-height:1}
.rt-p10-btn.is-disabled{opacity:.72;cursor:default;border-style:dashed}
.rt-p10-btn.is-disabled .rt-p10-ar{visibility:hidden}
.rt-p10-slot{margin:0 0 8px}
.rt-p10-slot[hidden]{display:none}
.rt-p10-slot .rt-p10{margin-top:0;padding:7px 8px 8px;border:1px solid rgba(245,215,127,.34);border-radius:11px;background:linear-gradient(180deg,rgba(28,25,14,.86),rgba(10,12,18,.95));box-shadow:inset 0 1px 0 rgba(255,255,255,.06),0 4px 12px rgba(0,0,0,.3)}

/* ㉑ VIPルーム予想投稿: フォーメーション｜ボックス＋全選択（全・全・全） */
.vr-mode{display:grid;grid-template-columns:1fr 1fr;gap:4px;margin:0 0 8px;padding:4px;border-radius:11px;border:1px solid rgba(245,215,127,.3);background:linear-gradient(180deg,rgba(20,22,32,.9),rgba(10,12,18,.95))}
.vr-mode-b{min-height:36px;display:inline-flex;align-items:center;justify-content:center;padding:3px 4px;border-radius:8px;border:1px solid transparent;background:transparent;color:var(--ink-2);font-family:var(--sans);font-size:13px;font-weight:800;line-height:1.15;white-space:nowrap;cursor:pointer;touch-action:manipulation}
.vr-mode-b.is-active{color:#171204;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 38%,#CDA637 70%,#EFD078 100%);border-color:#FFF3C4;box-shadow:0 2px 8px rgba(212,175,55,.25),inset 0 1px 0 rgba(255,255,255,.6)}
.vr-tr-h.is-box,.vr-trow.is-box{grid-template-columns:30px minmax(0,1fr) repeat(2,46px)}
.vr-tr-h .vr-box-th{text-align:center;font-size:11px;font-weight:800;letter-spacing:.01em;line-height:1.15;color:#FFE3A0;white-space:nowrap}
.vr-tb.vr-tbb{width:100%}
@media (max-width:389.98px){
  .vr-tr-h.is-box,.vr-trow.is-box{grid-template-columns:28px minmax(0,1fr) repeat(2,44px)}
  .vr-tr-h .vr-box-th{font-size:10.5px}
}
.vr-count-box{font-family:var(--sans);font-size:11.5px;font-weight:700;color:var(--muted);margin-left:4px;letter-spacing:0}
.vr-allrow{display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin:7px 0 0}
.vr-allbtn{display:inline-flex;align-items:center;justify-content:center;min-height:36px;padding:4px 12px;border-radius:9px;border:1px solid rgba(245,215,127,.6);background:linear-gradient(180deg,rgba(70,58,26,.95),rgba(26,22,12,.95));color:#FFE9A8;font-family:var(--sans);font-size:13px;font-weight:800;letter-spacing:.02em;line-height:1.2;cursor:pointer;touch-action:manipulation;box-shadow:inset 0 1px 0 rgba(255,240,184,.2),0 2px 8px rgba(0,0,0,.35)}
.vr-allbtn:active{transform:scale(.97)}
.vr-all-hint{font-size:11.5px;font-weight:600;color:var(--muted);line-height:1.3}

/* ㉒ 💬 ご意見・バグ報告（匿名β版フィードバック） */
.fb-foot{display:flex;justify-content:center;margin:0 0 12px}
.fb-open{display:inline-flex;align-items:center;justify-content:center;gap:7px;min-height:44px;padding:8px 18px;border-radius:999px;border:1px solid rgba(245,215,127,.7);background:linear-gradient(180deg,rgba(56,47,20,.96),rgba(18,16,10,.97));color:#FFE9A8;font-family:var(--sans);font-size:14px;font-weight:800;letter-spacing:.03em;line-height:1.2;cursor:pointer;touch-action:manipulation;box-shadow:0 4px 14px rgba(0,0,0,.45),inset 0 1px 0 rgba(255,240,184,.25)}
.fb-open:active{transform:scale(.97)}
.fb-open .ic{width:18px;height:18px;color:#FFD766}
.fb-open em{font-style:normal;font-size:10.5px;font-weight:700;color:#1b1404;background:linear-gradient(135deg,#FFF6D8,#F5D77F 45%,#D4AF37);border:1px solid #FFF3C4;border-radius:999px;padding:1px 6px;line-height:1.35;letter-spacing:.02em}
.fb-mask{position:fixed;inset:0;z-index:96;background:rgba(3,4,8,.78)}
.fb-pop{position:fixed;left:50%;top:50%;transform:translate(-50%,-50%);z-index:97;width:min(94vw,460px);max-height:90vh;display:flex;flex-direction:column;border-radius:16px;border:1px solid transparent;background:linear-gradient(180deg,#1b160c 0%,#0b0c13 46%,#08090d 100%) padding-box,linear-gradient(135deg,#FFF3C4 0%,#D4AF37 28%,#6B5418 52%,#F5D77F 76%,#D4AF37 100%) border-box;box-shadow:0 24px 60px rgba(0,0,0,.72),0 0 34px rgba(212,175,55,.18),inset 0 1px 0 rgba(255,240,184,.12);padding:14px 14px calc(14px + env(safe-area-inset-bottom,0px));overflow-y:auto;-webkit-overflow-scrolling:touch}
.fb-pop[hidden],.fb-mask[hidden]{display:none}
.fb-head{display:flex;align-items:center;gap:8px}
.fb-badge{flex:0 0 auto;display:inline-flex;align-items:center;justify-content:center;width:36px;height:36px;border-radius:50%;color:#1b1404;background:linear-gradient(135deg,#FFF1BE 0%,#F5D77F 40%,#D4AF37 75%,#F9E9B8 100%);box-shadow:0 2px 10px rgba(212,175,55,.4),inset 0 1px 0 rgba(255,255,255,.7)}
.fb-badge .ic{width:20px;height:20px}
.fb-head-t{flex:1 1 auto;min-width:0}
.fb-kicker{display:block;font-family:var(--num);font-size:11px;font-weight:800;letter-spacing:.1em;color:#E8C97A;line-height:1.2}
.fb-title{margin:0;font-family:var(--serif);font-size:18px;font-weight:800;letter-spacing:.04em;line-height:1.3;background:linear-gradient(180deg,#FFF6D8 0%,#F5D77F 52%,#CDA637 100%);-webkit-background-clip:text;background-clip:text;color:transparent}
.fb-x{flex:0 0 auto;display:inline-flex;align-items:center;justify-content:center;width:34px;height:34px;border-radius:9px;border:1px solid var(--line-2);background:rgba(255,255,255,.05);color:var(--gold-pale);cursor:pointer;touch-action:manipulation}
.fb-x .ic{width:16px;height:16px}
.fb-lead{margin:9px 0 0;font-size:13.5px;line-height:1.66;color:var(--ink-2)}
.fb-safe{margin:6px 0 0;padding:7px 9px;border-radius:9px;border:1px solid rgba(245,215,127,.32);background:rgba(245,215,127,.08);font-size:12.5px;font-weight:700;line-height:1.55;color:#FFE3A0}
.fb-who{margin:8px 0 0;display:flex;align-items:center;gap:4px;font-size:12.5px;font-weight:700;color:var(--ink-2)}
.fb-who b{color:#FFE9A8}
.fb-who.is-anon b{color:#CFD5E2}
.fb-who .ic{width:14px;height:14px;color:#FFD766;flex:0 0 auto}
.fb-type{display:grid;grid-template-columns:1fr 1.25fr 1fr;gap:0;margin:10px 0 0;padding:4px;border-radius:11px;border:1px solid rgba(245,215,127,.24);background:rgba(10,12,18,.8)}
.fb-type-b{min-height:38px;border-radius:8px;border:1px solid transparent;background:transparent;color:var(--ink-2);font-family:var(--sans);font-size:13px;font-weight:800;line-height:1.15;white-space:nowrap;cursor:pointer;touch-action:manipulation}
.fb-type-b.is-active{color:#171204;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 38%,#CDA637 70%,#EFD078 100%);border-color:#FFF3C4;box-shadow:0 2px 8px rgba(212,175,55,.28),inset 0 1px 0 rgba(255,255,255,.6)}
.fb-lbl{display:flex;align-items:baseline;justify-content:space-between;gap:6px;margin:10px 0 4px;font-size:13px;font-weight:800;color:var(--gold-pale);letter-spacing:.02em}
.fb-lbl span{font-family:var(--num);font-size:12px;font-weight:700;color:var(--muted);letter-spacing:.02em}
.fb-ta{display:block;width:100%;min-height:112px;padding:9px 10px;border-radius:10px;border:1px solid rgba(245,215,127,.4);background:rgba(8,10,16,.85);color:#FFF6D8;font-family:var(--sans);font-size:14px;line-height:1.6;resize:vertical}
.fb-ta::placeholder{color:#6f7484}
.fb-ta:focus{outline:none;border-color:#F5D77F;box-shadow:0 0 0 2px rgba(212,175,55,.3)}
.fb-res{margin:8px 0 0;font-size:13px;font-weight:700;line-height:1.5;color:#FFE08A}
.fb-res:empty{display:none}
.fb-res.is-ok{color:#9FE3C0}
.fb-res.is-err{color:#FF8A96}
.fb-send{width:100%;min-height:46px;margin-top:10px;border-radius:11px;border:1px solid #FFE08A;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 38%,#CDA637 70%,#EFD078 100%);color:#171204;font-family:var(--sans);font-size:14.5px;font-weight:800;letter-spacing:.04em;cursor:pointer;touch-action:manipulation;box-shadow:0 4px 14px rgba(212,175,55,.3),inset 0 1px 0 rgba(255,255,255,.55)}
.fb-send:active{transform:scale(.985)}
.fb-send:disabled{opacity:.55;cursor:default}
.fb-note{margin:8px 0 0;font-size:11.5px;line-height:1.55;color:var(--muted-2)}
.fb-lock{overflow:hidden}
@media (max-width:389.98px){ .fb-type-b{font-size:12px} .fb-title{font-size:17px} .fb-type{grid-template-columns:1fr 1.2fr .9fr} }

/* ================================================================ 2026-12-27 v3.1 */

/* ㉓ 固定ヘッダー: 日付＋リアルタイム時刻（ブランド左列の3段目）／ヘッダー少し太く */
:root{--topbar-h:82px}
.topbar-in{height:var(--topbar-h)}
.topbar .brand-clock{display:inline-flex;align-items:center;gap:4px;margin-top:2px;font-family:var(--num);font-size:11.5px;font-weight:800;letter-spacing:.04em;line-height:1.05;white-space:nowrap;color:#FFE9A8;text-shadow:0 1px 2px rgba(0,0,0,.7);font-variant-numeric:tabular-nums}
.topbar .brand-clock .bc-date{color:#FFD766}
.topbar .brand-clock .bc-time{display:inline-flex;align-items:center;padding:1px 5px;border-radius:5px;border:1px solid rgba(245,215,127,.5);background:linear-gradient(180deg,rgba(54,45,20,.92),rgba(18,16,10,.94));color:#FFF6D8;letter-spacing:.06em}
@media (max-width:389.98px){
  :root{--topbar-h:78px}
  .topbar .brand-clock{font-size:10.5px;gap:3px}
  .topbar .brand-clock .bc-time{padding:0 4px}
}
@media (min-width:760px){
  :root{--topbar-h:84px}
  .topbar .brand-clock{font-size:12.5px}
}

/* ㉔ メインタブ件数バッジ: 緊急妙味R／緊急前付R とも右上角の通知バッジに統一（文字は中央） */
.mtab-bar .mtab{overflow:visible}
.mtab-bar .mtab.has-evr-badge::after,
.mtab-bar .mtab.has-mae-badge::after{position:absolute;top:-5px;right:-5px;left:auto;bottom:auto;min-width:18px;height:18px;margin:0;padding:0 4px;display:inline-flex;align-items:center;justify-content:center;font-family:var(--num);font-size:10.5px;font-weight:800;line-height:1;text-align:center;border-radius:999px;box-sizing:border-box;pointer-events:none}
.mtab-bar .mtab.has-evr-badge::after{content:attr(data-evr-count);color:#fff;background:linear-gradient(135deg,#FF6B78,#C81E33);border:1px solid #FFD0D5;box-shadow:0 0 6px rgba(255,70,90,.55)}
.mtab-bar .mtab.has-mae-badge::after{content:attr(data-mae-count);color:#fff;background:linear-gradient(135deg,#3FB6FF,#1565E0);border:1px solid #BFE6FF;box-shadow:0 0 6px rgba(50,150,255,.6)}

/* ㉕ 艇番ボタン（バーチャルベット・VIPルーム投稿モーダル共通／フォーメーション・ボックス）
   IMG_5293の正解デザインに統一:
   未選択 = 落ち着いたダーク紺＋各艇色の控えめな枠線＋明るい艇色数字（グレー #8b95a8 は廃止）
   選択時 = ボタン全体をその艇のカラーで鮮やかに塗りつぶし＋金枠＋外側ゴールド発光＋くっきりコントラスト文字
   (1白=黒文字 / 2黒=白文字＋チャコール / 3赤=白文字 / 4青=白文字 / 5黄=黒文字 / 6緑=白文字) */
.ab-b.b1,.ab-b.b2,.ab-b.b3,.ab-b.b4,.ab-b.b5,.ab-b.b6,
.vr-tb.b1,.vr-tb.b2,.vr-tb.b3,.vr-tb.b4,.vr-tb.b5,.vr-tb.b6{
  border:1.5px solid var(--bb-bd);background:linear-gradient(180deg,#3d4760 0%,#232b3c 100%);color:var(--bb-tc);
  font-weight:800;text-shadow:none;
  box-shadow:inset 0 1px 0 rgba(255,255,255,.22),0 1px 3px rgba(0,0,0,.45);
  transition:transform .1s,box-shadow .14s,border-color .14s,color .14s,background .14s;
}
.ab-b.b1,.vr-tb.b1{--bb-bd:rgba(255,255,255,.62);--bb-tc:#FFF9E8}
.ab-b.b2,.vr-tb.b2{--bb-bd:rgba(245,215,127,.65);--bb-tc:#FFE9A8}
.ab-b.b3,.vr-tb.b3{--bb-bd:rgba(240,105,95,.78);--bb-tc:#FFB4AD}
.ab-b.b4,.vr-tb.b4{--bb-bd:rgba(110,165,245,.78);--bb-tc:#B5D4FF}
.ab-b.b5,.vr-tb.b5{--bb-bd:rgba(240,200,60,.82);--bb-tc:#FFE07A}
.ab-b.b6,.vr-tb.b6{--bb-bd:rgba(80,200,140,.8);--bb-tc:#A4EEC5}
.ab-b.is-on,.vr-tb.is-on{
  border-color:#F5D77F;color:#fff;text-shadow:none;
  box-shadow:0 0 0 1px rgba(245,215,127,.95),0 0 12px rgba(245,215,127,.55),inset 0 1px 0 rgba(255,255,255,.55);
  transform:translateY(-1px);font-weight:800;
}
.ab-b.is-on.b1,.vr-tb.is-on.b1{background:linear-gradient(180deg,#fffdf6,#ece5cf);color:#14130f;border-color:#F5D77F}
.ab-b.is-on.b2,.vr-tb.is-on.b2{background:linear-gradient(180deg,#3a3d47,#121317);color:#FFFFFF;border-color:#F5D77F}
.ab-b.is-on.b3,.vr-tb.is-on.b3{background:linear-gradient(180deg,#f2544a,#c2251e);color:#fff;border-color:#F5D77F}
.ab-b.is-on.b4,.vr-tb.is-on.b4{background:linear-gradient(180deg,#4c86ee,#1d4a9e);color:#fff;border-color:#F5D77F}
.ab-b.is-on.b5,.vr-tb.is-on.b5{background:linear-gradient(180deg,#ffd84a,#dcab10);color:#1b1503;border-color:#F5D77F}
.ab-b.is-on.b6,.vr-tb.is-on.b6{background:linear-gradient(180deg,#37b274,#17683f);color:#fff;border-color:#F5D77F}

/* ㉖ VIPルーム投稿モーダル フォーメーション: 列別 [全] ボタン（1着/2着/3着の下） */
.vr-allrow > .vr-trow-all{flex:1 1 100%;width:100%;display:grid;grid-template-columns:30px minmax(0,1fr) repeat(3,38px);align-items:center;gap:4px;margin-top:1px;padding-top:6px;border-top:1px solid rgba(245,215,127,.2)}
.vr-all-lbl{grid-column:1 / span 2;display:flex;align-items:baseline;gap:4px;flex-wrap:wrap;min-width:0;font-size:11px;font-weight:700;letter-spacing:.04em;color:var(--gold-pale);white-space:nowrap;line-height:1.25}
.vr-all-lbl small{font-size:10px;font-weight:600;color:var(--muted);letter-spacing:0}
.vr-allb{width:100%;height:38px;border-radius:9px;border:1px solid rgba(245,215,127,.55);background:linear-gradient(180deg,#3d4760 0%,#232b3c 100%);color:#FFE9A8;font-family:var(--serif);font-weight:800;font-size:14px;line-height:1;letter-spacing:.02em;cursor:pointer;touch-action:manipulation;box-shadow:inset 0 1px 0 rgba(255,255,255,.22),0 1px 3px rgba(0,0,0,.45);transition:transform .1s,box-shadow .12s,background .12s,color .12s}
.vr-allb.is-on{color:#171204;border-color:#F5D77F;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 38%,#CDA637 70%,#EFD078 100%);box-shadow:0 0 0 1px rgba(245,215,127,.95),0 0 12px rgba(245,215,127,.5),inset 0 1px 0 rgba(255,255,255,.55)}
.vr-allb:active{transform:scale(.94)}
@media (max-width:389.98px){ .vr-all-lbl small{font-size:9.5px} .vr-allb{height:36px;font-size:13px} }


/* ㉗ メインナビ「全場データ」タブ: 未選択時も少し太めのメタリックシルバー枠＋ほのかなシルバー光沢（選択時は従来どおり金色アクティブのまま） */
.mtab-bar .mtab[data-maintab="all"]:not(.is-active):not(.has-evr-alert){
  border:2px solid rgba(226,234,245,.72);
  background:linear-gradient(180deg,rgba(226,234,245,.17) 0%,rgba(186,202,224,.07) 46%,rgba(255,255,255,.03) 100%);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.34),inset 0 0 0 1px rgba(226,234,245,.16),0 0 8px rgba(196,214,238,.25);
  color:#EEF3FB;
}
.mtab-bar .mtab[data-maintab="all"]:not(.is-active):not(.has-evr-alert) .mtab-ic{color:#DDE8F6}
.mtab-bar .mtab[data-maintab="all"]:not(.is-active):not(.has-evr-alert):hover{border-color:rgba(240,246,253,.92);color:#FFFFFF}

/* ㉘ VIPカード「順位確認」ICチップ: 右上角の宝石装飾（四隅ダイヤ＋唐草フィル）と重ならないよう少し内側（下）へ移動 */
.vipcard .vc-head{padding-bottom:18px}
.vipcard.vipfx-jewel .vc-head{padding-bottom:18px}
.vipcard .vc-chipbox{position:relative;top:18px;padding:2px 1px;margin-right:4px}

/* ㉙ VIPカード右ボックス「利用可能額」: 金額・PGcoinを右寄せに（マイナス・0でも今週収支／累計資産と同じ右端に揃う） */
#vip-card .vc-main{align-items:stretch}
#vip-card .vc-main .vc-k{align-self:flex-start}
#vip-card .vc-main .vc-v{align-self:flex-end;justify-content:flex-end;max-width:100%}

/* ㉚ VIPカード カード名義: 左枠いっぱいの幅で最大サイズに（390pxで全角10文字が約18px・360pxでもはみ出し0） */
#vip-card .vc-body{grid-template-columns:minmax(0,1.34fr) minmax(0,1fr);gap:3px}
#vip-card .vc-r{padding:4px 3px}
#vip-card.vipfx-jewel .vc-plate{padding:4px 5px 4px 5px}
.vc-holder b{width:100%;letter-spacing:0}
@media (max-width:389.98px){ #vip-card .vc-body{grid-template-columns:minmax(0,1.12fr) minmax(0,1fr)} }

/* ㉛ VIPカード下部注意書き・β版注意書きのコントラスト（白銀PLATINUM・金GOLDでも読める濃色／紺DIAMONDはより明るく） */
.vipcard.is-platinum .vip-note{color:#334155}
.vipcard.is-platinum .vip-beta-note{color:#1e293b;font-weight:800}
.vipcard.is-gold .vip-beta-note{color:#3f2d05}
.vipcard.is-diamond .vip-note{color:#c3d3ea}

/* ㉜ メインナビ「緊急前付R」タブ: アラート発生中（1件以上）は、隣の「緊急妙味R」の赤グラデ＋赤枠＋赤バッジと対になる青系グラデーション背景＋青枠＋青通知バッジで目立たせる（選択時はさらに強調） */
.mtab-bar .mtab[data-maintab="mae"].has-mae-alert{border:1.5px solid #3FA9FF;background:linear-gradient(180deg,#0f4f96 0%,#082f5c 52%,#05182f 100%);color:#E6F4FF;text-shadow:0 1px 2px rgba(0,0,0,.6);box-shadow:0 0 0 1px rgba(90,180,255,.4),0 0 12px rgba(30,120,230,.45),inset 0 1px 0 rgba(190,225,255,.3)}
.mtab-bar .mtab[data-maintab="mae"].has-mae-alert .mtab-ic{color:#9BD8FF}
.mtab-bar .mtab[data-maintab="mae"].has-mae-alert.is-active{border-color:#9BD8FF;background:linear-gradient(135deg,#2E8BFF 0%,#1560C8 48%,#0A3A7E 100%);color:#FFFFFF;box-shadow:0 0 0 1px rgba(150,210,255,.5),0 3px 14px rgba(20,90,200,.6),inset 0 1px 0 rgba(220,240,255,.35);text-shadow:0 1px 2px rgba(0,20,60,.6)}
.mtab-bar .mtab[data-maintab="mae"].has-mae-alert.is-active .mtab-ic{color:#FFFFFF}


/* ㉝ パトランプ（回転灯）SVG＋CSSアニメ: 光りながら回転・点滅（妙味＝赤発光／前付＝青発光）。タブは文字の前後、バナーは左右に統一配置 */
@keyframes plSpin{to{transform:rotate(360deg)}}
@keyframes plBlink{0%,100%{opacity:.3}50%{opacity:1}}
@keyframes plGlowRed{0%,100%{filter:drop-shadow(0 0 1px rgba(255,80,90,.7))}50%{filter:drop-shadow(0 0 3px rgba(255,95,105,.95)) drop-shadow(0 0 7px rgba(255,120,130,.7))}}
@keyframes plGlowBlue{0%,100%{filter:drop-shadow(0 0 1px rgba(60,150,255,.7))}50%{filter:drop-shadow(0 0 3px rgba(70,160,255,.95)) drop-shadow(0 0 7px rgba(140,210,255,.7))}}
.pl-ic .pl-beam{transform-origin:12px 14.6px;animation:plSpin 1.4s linear infinite}
.pl-ic .pl-dome{animation:plBlink .8s ease-in-out infinite}
.mtab-bar .mtab[data-maintab="evr"].has-evr-alert .pl-ic{animation:plGlowRed 1.3s ease-in-out infinite}
.mtab-bar .mtab[data-maintab="mae"].has-mae-alert .pl-ic{animation:plGlowBlue 1.3s ease-in-out infinite}
.mtab-bar .mtab[data-maintab="evr"].has-evr-alert:not(.is-active) .mtab-ic{color:#FF7A86}
.mtab-bar .mtab[data-maintab="mae"].has-mae-alert:not(.is-active) .mtab-ic{color:#7CC8FF}
.mtab-bar .mtab-evr .mtab-ic,.mtab-bar .mtab-mae .mtab-ic{font-size:.92em}
.evr-banner:not(.mae-banner) .evr-banner-siren{color:#FF6B78}
.evr-banner:not(.mae-banner) .pl-ic{animation:plGlowRed 1.3s ease-in-out infinite}
.mae-banner .evr-banner-siren{color:#6CC4FF}
.mae-banner .pl-ic{animation:plGlowBlue 1.3s ease-in-out infinite}
@media (prefers-reduced-motion:reduce){.pl-ic,.pl-ic .pl-beam,.pl-ic .pl-dome{animation:none!important}}

/* ㉞ 緊急・妙味レース(赤)バナーと緊急・前付レース(青)バナーが2つ同時に出るとき、外枠の発光が重ならないよう間に9pxの余白 */
#mae-banner{margin-top:9px}


/* ㊱ VIPカード 4ランク共通の仕上げ: ペガサス透かし削除／順位確認チップを少し左・上へ（宝石装飾と非重複）／タイトル下罫線をタイトル幅に短く／縦幅を少しコンパクト */
.vipcard .vc-wm{display:none !important}
.vipcard .vc-titles{flex:0 1 auto;width:fit-content;max-width:100%}
.vipcard .vc-head{padding-bottom:8px}
.vipcard.vipfx-jewel .vc-head{padding-bottom:8px}
.vipcard .vc-chipbox{top:6px;margin-right:10px;padding:2px 0}
.vipcard .vc-chip-lbl{font-size:9px;gap:1px}
.vipcard .vc-chip-tf{width:9px;height:9px}
.vipcard.vipfx-jewel{padding:9px 11px 8px}
.vipcard .vc-body{margin-top:3px}
.vipcard .vc-acts{margin-top:4px}
.vipcard .vc-acts .vip-act{min-height:32px}
.vipcard .vip-note{margin-top:4px;line-height:1.42}
.vipcard .vip-note + .vip-beta-note{margin-top:1px;font-size:11.5px;line-height:1.45}


/* ㊲ 2026-12-27 昼: VIPカード右上「順位確認」ICチップのランク文字余白改善
   （PLATINUM/DIAMOND等の文字がチップ左右端スレスレ→チップ幅を少し広げ、枠内に左右余白を追加。右上の宝石装飾・タイトルとは非重複のまま） */
.vipcard .vc-chipbox{padding:2px 3.5px 3px}
.vipcard .vc-chip,.vipcard.vipfx-jewel .vc-chip{width:38px;height:28px}
.vipcard .vc-tier{letter-spacing:.01em;line-height:1.25}
/* ㊲b 2026-12-27 昼②: 上部ラベル「🏆順位確認」が枠の左右端スレスレ（余白1px）→ ラベル文字とトロフィーを8pxに少し下げ、枠の左右余白を3.5pxへ増やして左右3.5pxを確保（枠幅51pxは維持しタイトルとの間隔も非干渉のまま） */
.vipcard .vc-chip-lbl{font-size:8px;gap:1px}
.vipcard .vc-chip-tf{width:8px;height:8px}

/* ㊳ 2026-12-27 昼②: オッズ一覧行（VIPルーム最終確認・ベット確認モーダル・バーチャルベット／VIPルームのリアルタイムオッズ）
   左右バランス調整＋配当をゴールド太字に＋10万・100万超えでも見切れないレイアウト
   左:買い目 ／ 中:倍率（中央寄せ・左右均等余白） ／ 右:払戻見込（大きめゴールド太字・右端に余白） */
.rt-li{display:grid;grid-template-columns:auto minmax(0,1fr) auto;align-items:center;column-gap:6px;padding:5px 9px 5px 8px}
.rt-li .rt-cmb{grid-column:1}
.rt-li .rt-o{grid-column:2;justify-self:center;margin-left:0;font-size:15px;font-weight:800;letter-spacing:.01em;line-height:1.15}
.rt-li em{grid-column:3;justify-self:end;min-width:0;font-family:var(--num);font-size:15.5px;font-weight:800;letter-spacing:.01em;line-height:1.15;color:#FFD766;text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums;text-shadow:0 1px 2px rgba(0,0,0,.75),0 0 8px rgba(255,205,90,.35)}
@media (max-width:389.98px){.rt-li{padding:5px 7px 5px 6px;column-gap:5px}.rt-li .rt-o{font-size:14px}.rt-li em{font-size:14.5px}}
/* ㊴ 2026-12-27 監査対応: 無料予想成績の検証成績注記 */
.stats-note{margin:5px 0 0;font-size:11.5px;line-height:1.5;color:var(--muted)}

/* ㊶ 2026-12-27 夕②: 緊急バナー2段（赤＝妙味／青＝前付）大毅さん指定レイアウト
   並び: [左余白16px] 🚨 緊 急 🚨（1つのバッジ塊）　　レース名 N件発生中　　🚨 [今すぐ見る →]（右端固定）
   ・パトランプと「緊」・「緊」と「急」・「急」と右パトランプの間にそれぞれ均等な数pxの余白
   ・「緊急」ブロックは左端ベタ付けせず、左にしっかり余白（16px）を取り、右端のボタン余白と釣り合うバランスに
   ・2段とも同じ構造・同じ余白なので、バッジ塊・右パトランプ・ボタンの縦軸が一直線に揃う */
.evr-banner{display:flex;align-items:center;justify-content:flex-start;gap:0;column-gap:3px;padding:5px 10px 5px 16px}
.evr-banner > .evr-ban-badge{flex:0 0 auto;display:inline-flex;align-items:center;column-gap:3px;white-space:nowrap}
.evr-banner > .evr-ban-badge > .evr-banner-siren{flex:0 0 auto}
.evr-banner > .evr-ban-badge > .evr-ban-k{flex:0 0 auto;white-space:nowrap;letter-spacing:.3em;margin-right:-.3em;font-weight:800}
.evr-banner > .evr-banner-tx{flex:1 1 auto;min-width:0;white-space:nowrap;text-align:center;padding:0 2px}
.evr-banner > .evr-ban-lamp-r{flex:0 0 auto}
.evr-banner > .evr-banner-go{flex:0 0 auto;margin-left:0;padding:4px 6px}
/* 320〜339px級の小さいスマホでも折り返し・見切れしないよう一段だけ小さく */
@media (max-width:339.98px){
  .evr-banner{column-gap:2px;padding:5px 6px 5px 11px;font-size:11px;letter-spacing:0}
  .evr-banner > .evr-ban-badge{column-gap:2px}
  .evr-banner > .evr-ban-badge > .evr-banner-siren .ic{width:14px;height:14px}
  .evr-banner .evr-banner-tx b{font-size:13px}
  .evr-banner > .evr-banner-go{font-size:11px;padding:4px 5px}
}

/* ㊷ 2026-12-27 夕: ヒーロー刷新 —— 副文（バーチャルベット統一・太字）＋「本日開催」見出しラベル＋カウンター右上＆更新ボタン下移動 */
.hero .hero-topr{position:absolute;right:0;top:52px;z-index:3;display:flex;flex-direction:column;align-items:flex-end;gap:3px}
.hero .hero-topr .pv-counter{flex:0 0 auto;padding:2px 10px 3px 9px}
.hero .hero-topr .pv-ic{margin-right:6px}
.hero .hero-topr .pv-ic svg{width:12px;height:12px}
.hero .hero-topr .pv-cell{min-width:48px}
.hero .hero-topr .pv-k{font-size:7px;margin-bottom:1px;letter-spacing:.1em}
.hero .hero-topr .pv-v{font-size:15px}
.hero .hero-topr .pv-bar{margin:2px 6px}
.hero .hero-topr .rfr-tag-hero{position:static;right:auto;top:auto;min-height:26px;padding:2px 11px 2px 9px;border-radius:999px;font-size:10.5px;gap:3px;color:#FFEFC0;display:inline-flex;align-items:center;justify-content:center}
.hero .hero-topr .rfr-tag-hero .rfr-arr{font-size:13px}
.hero .hero-title-row h1{max-width:calc(100% - 160px)}
.hero-sub{margin-top:14px;font-weight:700;color:#EFE4C6}
.hero-sub .hs-seg{display:block;white-space:normal;overflow-wrap:anywhere}
.hero-sub .hs-seg + .hs-seg{margin-left:0}
.hero-sub b{font-weight:800;color:#FFE9A8}
.hero .hero-chips li.hc-label{display:inline-flex;align-items:center;justify-content:center;padding:1px 10px;border-radius:8px;border:2px solid #F5D77F;background:linear-gradient(180deg,rgba(58,46,16,.96) 0%,rgba(20,16,8,.98) 100%);font-family:var(--sans);font-size:12px;font-weight:800;letter-spacing:.08em;line-height:1.55;color:#FFE9A8;text-shadow:0 1px 2px rgba(0,0,0,.7),0 0 8px rgba(245,205,90,.35);box-shadow:0 0 0 1px rgba(90,62,8,.85),0 4px 12px rgba(0,0,0,.5),0 0 12px rgba(245,205,90,.22),inset 0 1px 0 rgba(255,240,184,.35);white-space:nowrap}
.hero .hero-chips li.hc-label::before{display:none}
.hero-bg::after{background:linear-gradient(90deg,rgba(7,8,12,.92) 0%,rgba(8,10,15,.60) 42%,rgba(9,11,16,.10) 100%),linear-gradient(180deg,rgba(6,7,11,.40) 0%,rgba(7,8,12,0) 30%,rgba(7,8,12,.58) 100%)}
@media (max-width:479.98px){
  .hero .hero-chips{margin-top:8px;gap:4px 4px}
  .hero .hero-chips li{padding:2px 6px;font-size:11.5px;letter-spacing:.02em;gap:2px}
  .hero .hero-chips li.hc-label{padding:1px 6px;font-size:11px;letter-spacing:.04em;border-width:2px}
  .hero .hero-chips b{font-size:13px}
}
@media (max-width:389.98px){
  .hero .hero-topr .pv-counter{padding:2px 8px 2px 7px}
  .hero .hero-topr .pv-cell{min-width:42px}
  .hero .hero-topr .pv-v{font-size:14px}
  .hero .hero-topr .rfr-tag-hero{padding:2px 10px 2px 8px;font-size:10px}
  .hero-sub{font-size:12px;letter-spacing:.03em}
  .hero .hero-chips{gap:3px 3px}
  .hero .hero-chips li{padding:2px 5px;font-size:11px}
  .hero .hero-chips li.hc-label{padding:1px 5px;font-size:10.5px}
  .hero .hero-chips b{font-size:12.5px}
}

/* ㊸ 2026-12-27 夕: VIPカード 全4ランク タイトルサイズ統一（大きく迫力あるサイズ）＋下端の注意書きが枠・宝石に隠れないよう余白調整 */
.vipcard:not(.is-compact) .vc-kicker{font-size:19px;letter-spacing:-.035em;line-height:1.08}
.vipcard .vc-gemstar{width:22px;height:22px}
.vipcard .vc-head{gap:2px;padding-left:0;padding-right:0}
.vipcard .vc-chipbox{padding:2px 1px 3px;margin-right:2px}
.vipcard .vc-chip-lbl{font-size:8px;gap:1px}
.vipcard{padding-bottom:22px}
.vipcard.vipfx-jewel{padding-bottom:40px}
.vipcard.vipfx-jewel .vc-jwl .jq-c{width:32px;height:32px}
@media (max-width:639.98px){
  .vipcard.vipfx-jewel{padding-left:8px;padding-right:8px}
}
@media (max-width:389.98px){
  .vipcard:not(.is-compact) .vc-kicker{font-size:17.5px;letter-spacing:-.04em}
  .vipcard .vc-gemstar{width:20px;height:20px}
  .vipcard.vipfx-jewel{padding-left:7px;padding-right:7px}
}
@media (min-width:430px){ .vipcard:not(.is-compact) .vc-kicker{font-size:21px;letter-spacing:-.03em} }
@media (min-width:640px){
  .vipcard:not(.is-compact) .vc-kicker{font-size:25px;letter-spacing:-.02em}
  .vipcard .vc-gemstar{width:26px;height:26px}
}

/* ㊹ 2026-12-27 夕: 終了済みレースのヘッダーチップ「締切済 HH:MM」 */
.rc-close.is-closed{border-color:rgba(255,255,255,.14);background:rgba(255,255,255,.04)}
.rc-close.is-closed small{color:#AEB4C2}
.rc-close.is-closed b{color:#D8DCE6}

/* ㊺ 2026-12-27 夕②: 全R終了時の案内（全場データ／無料予想の初期表示） */
.ended-note{display:flex;flex-direction:column;gap:2px;margin:0 0 9px;padding:9px 12px;border-radius:11px;border:1px solid rgba(245,215,127,.55);background:linear-gradient(180deg,rgba(46,38,16,.92),rgba(14,13,10,.96));color:#FFF3C4;text-align:center}
.ended-note[hidden]{display:none}
.ended-note b{font-family:var(--serif);font-size:14px;font-weight:800;letter-spacing:.04em;color:#FFE9A8}
.ended-note span{font-size:11.5px;color:#C9BE9C;font-weight:600}

/* ㊻ 2026-12-27 夕②: VIPルーム レースチップの「締切済」小バッジ（受付中の部屋には出さない） */
.vr-room-closed{margin-left:auto;flex:0 0 auto;align-self:center;padding:1px 3px 1.5px;border-radius:4px;border:1px solid rgba(255,255,255,.28);background:rgba(8,10,16,.72);font-family:var(--sans);font-size:8.5px;font-weight:800;letter-spacing:0;line-height:1.35;color:#D9DEEA;white-space:nowrap}
.vr-room.is-closed .vr-room-bot{gap:2px}
.vr-room.is-closed .vr-room-time{color:#9AA1B2}
.vr-room.is-closed .vr-room-ven{color:#C9CEDB;font-size:14px}
.vr-room.is-closed .vr-room-r{color:#B9A76A;font-size:12.5px}
@media (max-width:359.98px){.vr-room-closed{font-size:8px;padding:1px 2px 1.5px}}
.vr-room.is-closed:not(.is-active){opacity:.86}
.vr-room.is-closed.is-active .vr-room-closed{color:#FFF3C4;border-color:rgba(245,215,127,.6)}

/* ㊼ 2026-12-27 夕②: 水面データ 本日開催なしの会場表示 */
.wg-meet-off{color:#C9BE9C;font-weight:700}
.wg-card.is-notheld .wg-goto{display:none}

/* ㊽ 2026-12-27 夕②: オッズ取得中の補足（初回のみ時間がかかる案内） */
.rt-msg-note{display:block;margin-top:2px;font-size:11px;font-weight:500;color:var(--muted)}

/* ㊾ 2026-12-27 夜: 開催日ピッカー（左=最新開催日 ｜ 右=過去の結果を見る → パネル）。旧「全過去日を横に並べる」ピルから2ボタン構成へ */
.dayswitch{overflow:visible;display:flex;align-items:stretch;gap:6px}
.ds-pill{flex:1 1 0;min-width:0;min-height:46px;padding:5px 8px;gap:5px;cursor:pointer;font-family:inherit}
.ds-pill .ds-date{font-family:var(--num);font-size:15px;font-weight:800;letter-spacing:.01em;line-height:1.1}
.ds-pill .ds-tag{font-size:11.5px;font-weight:800;padding:1px 6px;line-height:1.35}
.ds-pill .ds-tag.ds-today{background:linear-gradient(135deg,#F9E7AD,#D4AF37);color:#1b1404;border-color:#FFF3C4}
.ds-pill .ds-tag.ds-tomorrow{background:linear-gradient(135deg,#D9E6FF,#8FB4E8);color:#101827;border-color:#EEF4FF}
.ds-pill.ds-cur{flex:0 0 auto;border-color:rgba(245,215,127,.55);color:#FFE9A8}
a.ds-pill.ds-cur .ds-tag.ds-result{background:linear-gradient(135deg,#E8ECF2,#9AA3B1);color:#141820;border-color:#fff}
.ds-pill.ds-past{flex:1 1 auto;appearance:none;-webkit-appearance:none;border:1px solid rgba(245,215,127,.55);background:linear-gradient(180deg,rgba(34,30,18,.96),rgba(12,14,21,.97));color:#FFE9A8;font-family:var(--sans);font-weight:800;letter-spacing:.01em;box-shadow:0 3px 10px rgba(0,0,0,.35),inset 0 1px 0 rgba(255,240,184,.16);white-space:nowrap}
.ds-pill.ds-past.is-on{border-color:transparent;background:linear-gradient(180deg,rgba(62,50,20,.96),rgba(18,15,9,.98)) padding-box,linear-gradient(135deg,#FFF6D8,#D4AF37 45%,#F5D77F 75%,#8a6d1f) border-box;box-shadow:0 4px 14px rgba(212,175,55,.25),inset 0 1px 0 rgba(255,240,184,.35)}
.ds-pill.ds-past:active{transform:scale(.985)}
.ds-past-ic{display:inline-flex;flex-shrink:0;color:#FFD766}
.ds-past-ic .ic{width:18px;height:18px}
.ds-past-t{font-size:12.5px;font-weight:800;white-space:nowrap;letter-spacing:.01em;overflow:hidden;text-overflow:ellipsis;min-width:0}
.ds-past-n{font-family:var(--num);font-size:11px;font-weight:800;padding:1px 5px;border-radius:999px;border:1px solid rgba(245,215,127,.55);background:rgba(245,215,127,.12);color:#FFF3C8;white-space:nowrap;line-height:1.35;flex-shrink:0}
.ds-caret{display:inline-flex;flex-shrink:0;color:#FFD766;transition:transform .18s ease}
.ds-caret .ic{width:15px;height:15px}
button.ds-past[aria-expanded="true"] .ds-caret{transform:rotate(180deg)}
/* 過去の結果一覧パネル（ドロップダウン） */
.ds-panel{margin:-2px 0 8px;padding:9px 9px 8px;border-radius:13px;border:1px solid rgba(245,215,127,.5);background:linear-gradient(180deg,rgba(26,22,12,.98),rgba(11,13,20,.99));box-shadow:0 10px 26px rgba(0,0,0,.55),inset 0 1px 0 rgba(255,240,184,.16)}
.ds-panel[hidden]{display:none}
.ds-panel-hd{display:flex;align-items:center;gap:6px;padding:0 2px 7px;margin-bottom:7px;border-bottom:1px solid rgba(245,215,127,.22)}
.ds-panel-ic{display:inline-flex;color:#FFD766;flex-shrink:0}
.ds-panel-ic .ic{width:17px;height:17px}
.ds-panel-ttl{font-size:13px;font-weight:800;color:#FFF3C8;letter-spacing:.02em}
.ds-panel-n{font-family:var(--num);font-size:11px;font-weight:800;color:#1b1404;background:linear-gradient(135deg,#FFF6D8,#F5D77F 45%,#D4AF37);border:1px solid #FFF3C4;border-radius:999px;padding:1px 7px;line-height:1.35}
.ds-panel-x{margin-left:auto;width:32px;height:32px;border-radius:999px;border:1px solid rgba(245,215,127,.45);background:rgba(255,255,255,.05);color:#FFE9A8;font-size:18px;font-weight:700;line-height:1;display:inline-flex;align-items:center;justify-content:center;cursor:pointer;touch-action:manipulation}
.ds-opts{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px;max-height:min(46vh,300px);overflow-y:auto;-webkit-overflow-scrolling:touch}
.ds-opt{display:flex;align-items:center;gap:5px;min-height:44px;padding:5px 8px;border-radius:10px;border:1px solid var(--line);background:linear-gradient(180deg,rgba(26,29,42,.9),rgba(12,14,21,.95));color:var(--ink-2);text-decoration:none;line-height:1.2;white-space:nowrap}
.ds-opt:active{transform:scale(.985)}
.ds-opt .ds-opt-date{font-family:var(--num);font-size:14px;font-weight:800;color:#FFF3C8;letter-spacing:.01em}
.ds-opt .ds-opt-tag{font-size:10.5px;font-weight:800;padding:1px 5px;border-radius:999px;background:linear-gradient(135deg,#E8ECF2,#9AA3B1);color:#141820;border:1px solid #fff;line-height:1.35}
.ds-opt .ds-opt-go{margin-left:auto;font-size:13px;font-weight:800;color:#FFD766}
.ds-opt.is-active{border-color:transparent;background:linear-gradient(180deg,rgba(62,50,20,.96),rgba(18,15,9,.98)) padding-box,linear-gradient(135deg,#FFF6D8,#D4AF37 45%,#F5D77F 75%,#8a6d1f) border-box;color:#FFF3C8;box-shadow:0 3px 12px rgba(212,175,55,.22)}
.ds-opt .ds-opt-now{margin-left:auto;font-size:10px;font-weight:800;padding:1px 5px;border-radius:999px;background:linear-gradient(135deg,#F9E7AD,#D4AF37);color:#1b1404;border:1px solid #FFF3C4;line-height:1.35}
.ds-none{margin:4px 2px 2px;font-size:12.5px;color:var(--muted)}
@media (max-width:374.98px){
  .ds-pill{padding:5px 6px;gap:4px}
  .ds-pill .ds-date{font-size:13.5px}
  .ds-pill .ds-tag{font-size:10.5px;padding:1px 4px}
  .ds-past-t{font-size:11.5px}
  .ds-past-n{font-size:10px;padding:1px 4px}
  .ds-opts{grid-template-columns:1fr}
}

/* ㊿ 2026-12-27 夜: フッター「公式SNS」リンク列（X / note / YouTube / Instagram / TikTok）黒×ゴールド統一 */
.sns-foot{margin:2px 0 12px;padding:10px 8px 9px;border-radius:14px;border:1px solid rgba(245,215,127,.32);background:linear-gradient(180deg,rgba(22,19,12,.85),rgba(9,11,17,.92));box-shadow:inset 0 1px 0 rgba(255,240,184,.1)}
.sns-head{display:flex;align-items:center;justify-content:center;gap:7px;margin:0 0 8px;line-height:1.2}
.sns-line{flex:1 1 auto;height:1px;max-width:64px;background:linear-gradient(90deg,rgba(212,175,55,0),rgba(245,215,127,.7))}
.sns-line:last-child{background:linear-gradient(90deg,rgba(245,215,127,.7),rgba(212,175,55,0))}
.sns-title{font-family:var(--serif);font-size:14px;font-weight:800;color:#FFF3C8;letter-spacing:.08em;white-space:nowrap}
.sns-sub{font-family:var(--num);font-size:10px;font-weight:800;color:#1b1404;background:linear-gradient(135deg,#FFF6D8,#F5D77F 45%,#D4AF37);border:1px solid #FFF3C4;border-radius:999px;padding:1px 6px;letter-spacing:.05em;line-height:1.35;white-space:nowrap}
.sns-list{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:5px}
.sns-list li{min-width:0}
.sns-a{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;min-height:56px;padding:5px 2px 4px;border-radius:11px;border:1px solid rgba(245,215,127,.45);background:linear-gradient(180deg,rgba(34,30,18,.95),rgba(10,12,18,.98));color:#FFE9A8;text-decoration:none;line-height:1.1;touch-action:manipulation;box-shadow:inset 0 1px 0 rgba(255,240,184,.12)}
.sns-a:active{transform:scale(.96);border-color:#F5D77F}
.sns-ic{display:inline-flex;align-items:center;justify-content:center;width:22px;height:22px;color:#FFD766}
.sns-ic svg{width:22px;height:22px}
.sns-nm{font-family:var(--num);font-size:10.5px;font-weight:800;letter-spacing:.01em;color:#FFF3C8;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.sns-lead{margin:7px 0 0;text-align:center;font-size:11px;font-weight:600;color:var(--muted);line-height:1.5}
@media (max-width:359.98px){ .sns-nm{font-size:9.5px} }

"""

# ---------------------------------------------------------------------
# 51) 2026-12-27 深夜: UI4点改善（日付バーを8タブ上へ・過去日シルバーブルー追従・前付R折りたたみ・境目くっきり・妙味R VBet強化）
# ---------------------------------------------------------------------
post_css += r"""
/* ===== 51-a) 日付切替バーを8タブの上へ（1本化）＋過去日アーカイブのシルバーブルー追従ヘッダー ===== */
html{--archbar-h:0px}
html.is-archive{--archbar-h:48px}
.daybar{position:relative;padding-top:2px}
.daybar .dayswitch{margin:0 -4px 0;padding:6px 4px 8px;border-radius:12px 12px 0 0;border-top:1px solid rgba(245,215,127,.35);border-bottom:1px solid rgba(212,175,55,.42)}
.daybar .ds-panel{margin:0 0 6px}
.archbar{position:sticky;top:var(--topbar-h);z-index:66;width:100%;height:48px;box-sizing:border-box;background:linear-gradient(180deg,#F4F8FC 0%,#D2DEEC 36%,#A3BBD6 100%);border-top:1px solid #FFFFFF;border-bottom:2px solid #4E6E93;box-shadow:0 6px 18px rgba(0,0,0,.5),inset 0 1px 0 #FFFFFF;color:#12263F}
.archbar-in{display:flex;align-items:center;gap:6px;height:100%;padding:0 4px;min-width:0}
.archbar-ic{flex-shrink:0;display:inline-flex;align-items:center;justify-content:center;width:26px;height:26px;border-radius:8px;background:linear-gradient(160deg,#3F6A9C,#1B3A5C);color:#F2F8FF;box-shadow:inset 0 1px 0 rgba(255,255,255,.35),0 2px 6px rgba(0,0,0,.3)}
.archbar-ic .ic{width:16px;height:16px}
.archbar-tx{flex:1 1 auto;min-width:0;display:flex;align-items:baseline;gap:5px;line-height:1.15;white-space:nowrap;overflow:hidden}
.archbar-date{font-family:var(--num);font-size:15px;font-weight:800;color:#0C2138;letter-spacing:.01em;flex-shrink:0}
.archbar-k{font-size:12.5px;font-weight:800;color:#1C3A5E;letter-spacing:.01em;overflow:hidden;text-overflow:ellipsis;min-width:0}
.archbar-back{flex-shrink:0;display:inline-flex;align-items:center;justify-content:center;gap:2px;min-height:34px;padding:3px 9px;border-radius:999px;border:1.5px solid #F4F9FF;background:linear-gradient(180deg,#35608F 0%,#173A60 100%);color:#fff;font-family:inherit;font-size:12px;font-weight:800;letter-spacing:.01em;line-height:1.2;white-space:nowrap;text-decoration:none;box-shadow:0 3px 8px rgba(0,0,0,.35),inset 0 1px 0 rgba(255,255,255,.22)}
.archbar-back:active{transform:scale(.97)}
@media (max-width:359.98px){.archbar-k{font-size:11.5px}.archbar-date{font-size:14px}.archbar-back{font-size:11px;padding:3px 7px}}

/* ===== 51-b) 緊急・前付R の確定済み折りたたみ（青アクセントの 📂 本日の履歴・確定結果） ===== */
#panel-mae .evr-hist-btn{border-color:rgba(63,169,255,.5);background:linear-gradient(180deg,rgba(14,36,66,.94),rgba(10,12,18,.97));color:#DDF0FF}
#panel-mae .evr-hist-btn .evr-hist-ic .ic{color:#8FD3FF}
#panel-mae .evr-hist-btn .evr-hist-t b{color:#9BD8FF}
#panel-mae .evr-hist-tri{color:#8FD3FF}
#panel-mae .evr-hist-btn.is-open{border-color:rgba(140,205,255,.8);background:linear-gradient(180deg,rgba(20,52,94,.96),rgba(10,14,22,.98))}

/* ===== 51-c) 妙味R・前付R: レースとレースの境目をくっきり（明瞭な外枠＋余白＋背景コントラスト＋影） ===== */
.evr-list{gap:14px}
.evr-grp + .evr-grp{margin-top:16px}
.evr-card{padding:9px 9px 10px;border-width:2px;border-color:rgba(255,124,88,.9);background:linear-gradient(180deg,rgba(68,24,17,.96),rgba(13,12,16,.99));box-shadow:0 10px 22px rgba(0,0,0,.55),0 0 0 1px rgba(255,156,116,.25),inset 0 1px 0 rgba(255,222,194,.16)}
.evr-card.is-closed{border-color:rgba(230,194,98,.78);background:linear-gradient(180deg,rgba(42,34,18,.96),rgba(10,11,15,.99));box-shadow:0 10px 22px rgba(0,0,0,.5),0 0 0 1px rgba(245,215,127,.18),inset 0 1px 0 rgba(255,236,190,.14)}
.evr-list.is-hist .evr-card{border-color:rgba(230,194,98,.74)}
#mae .evr-card,#panel-mae .evr-card{border-width:2px;border-color:rgba(72,178,255,.9);background:linear-gradient(180deg,rgba(13,36,68,.96),rgba(10,12,18,.99));box-shadow:0 10px 22px rgba(0,0,0,.55),0 0 0 1px rgba(124,204,255,.25),inset 0 1px 0 rgba(184,226,255,.16)}
#mae .evr-card.is-closed,#panel-mae .evr-card.is-closed{border-color:rgba(156,186,220,.62);background:linear-gradient(180deg,rgba(22,31,46,.96),rgba(10,11,15,.99));box-shadow:0 10px 22px rgba(0,0,0,.5),0 0 0 1px rgba(172,202,238,.16),inset 0 1px 0 rgba(214,232,252,.12)}
#panel-mae .evr-list.is-hist .evr-card{border-color:rgba(156,186,220,.58)}
/* 前付Rのカード（.mae-card）は従来カード外枠が無く境目が分かりにくかった → 妙味Rと同じ明瞭なカードに */
.mae-card{position:relative;border-radius:12px;border:2px solid rgba(72,178,255,.9);background:linear-gradient(180deg,rgba(13,36,68,.96),rgba(10,12,18,.99));padding:9px 9px 10px;box-shadow:0 10px 22px rgba(0,0,0,.55),0 0 0 1px rgba(124,204,255,.25),inset 0 1px 0 rgba(184,226,255,.16)}
.mae-card.is-closed{border-color:rgba(156,186,220,.62);background:linear-gradient(180deg,rgba(22,31,46,.96),rgba(10,11,15,.99));box-shadow:0 10px 22px rgba(0,0,0,.5),0 0 0 1px rgba(172,202,238,.16),inset 0 1px 0 rgba(214,232,252,.12)}
#mae .evr-list.is-hist .mae-card{border-color:rgba(156,186,220,.58)}

/* ===== 51-d) 妙味R: 買い目タップで即バーチャルベット＋カード下部のVBet導線を強化 ===== */
button.evr-hon-i,button.evr-tkt-miyo[data-evr-bet]{border-color:transparent;box-shadow:0 0 0 1px rgba(255,224,138,.42),0 3px 10px rgba(0,0,0,.35);cursor:pointer}
button.evr-hon-i:active,button.evr-tkt-miyo[data-evr-bet]:active{transform:scale(.985)}
button.evr-hon-i.is-disabled,button.evr-hon-i[disabled],button.evr-tkt-miyo.is-disabled,button.evr-tkt-miyo[disabled]{box-shadow:none;opacity:.92;cursor:default}
.evr-betmini{flex-shrink:0;display:inline-flex;align-items:center;gap:2px;padding:2px 5px 2px 4px;border-radius:6px;border:1px solid #FFF3C4;background:linear-gradient(135deg,#FFF1BE 0%,#F5D77F 45%,#D4AF37 100%);color:#1B1204;font-family:var(--num);font-size:10px;font-weight:800;line-height:1.1;letter-spacing:.02em;white-space:nowrap;box-shadow:0 2px 6px rgba(212,175,55,.35)}
.evr-betmini .ic{width:11px;height:11px}
.evr-btns .evr-betmain{order:-1;min-height:54px;padding:6px 10px;gap:8px;border-radius:12px;border:1.5px solid #FFF6D8;background:linear-gradient(115deg,#FFF6D8 0%,#F9DE8A 24%,#E3BB4E 50%,#FFF0BC 70%,#D4AF37 100%);color:#1B1204;box-shadow:0 5px 18px rgba(212,175,55,.55),0 0 0 1px rgba(255,240,184,.5),inset 0 1px 0 #FFFFFF}
.evr-betmain .ic{width:20px;height:20px;flex-shrink:0}
.evr-betmain-tx{display:flex;flex-direction:column;align-items:flex-start;gap:1px;min-width:0;line-height:1.2;text-align:left}
.evr-betmain-l{font-size:14.5px;font-weight:800;letter-spacing:.03em}
.evr-betmain-s{font-size:10.5px;font-weight:700;color:#4A3508;letter-spacing:.01em}
.evr-btns .evr-gobtn{min-height:42px}
@media (min-width:640px){.evr-btns .evr-betmain{grid-column:1 / -1}}

/* ===== 54) 2026-12-28: ヘッダー「β版」バッジが利用可能額ピルに重なって欠ける問題の修正（390/360/320px） =====
   390px: brand-name 27px→22px・β版 11px→9.5px・ロゴ 44→42px・残高ピルを少し縮小
   360px以下: さらに縮小、340px以下は上段「競艇データバンク」を隠して1行分確保 */
@media (max-width:430px){
  .topbar-in{gap:6px}
  .topbar .brand{gap:5px}
  .topbar .brand-mark.brand-logo-wrap{width:42px;height:42px}
  .topbar .brand-top{font-size:10.5px;letter-spacing:.04em}
  .topbar .brand-bot{gap:4px;flex-wrap:nowrap}
  .topbar .brand-bot .brand-name{font-size:22px;letter-spacing:.02em}
  .topbar .brand-beta{height:15px;font-size:9.5px;padding:0 3px;border-radius:5px}
  .topbar-bal{padding:0 8px;gap:3px;height:34px}
  .topbar-bal .tb-k{font-size:8px}
  .topbar-bal b{font-size:12.5px}
  .topbar-bal small{font-size:7.5px}
  .topbar-rt{max-width:calc(100vw - 156px)}
}
@media (max-width:374.98px){
  .topbar .brand-mark.brand-logo-wrap{width:38px;height:38px}
  .topbar .brand-top{font-size:9.5px;letter-spacing:.03em}
  .topbar .brand-bot .brand-name{font-size:19.5px}
  .topbar .brand-beta{height:14px;font-size:9px;padding:0 2.5px}
  .topbar-bal{padding:0 6px;gap:2px;height:32px}
  .topbar-bal .tb-k{font-size:7.5px}
  .topbar-bal b{font-size:11.5px}
  .topbar-bal small{font-size:7px}
  .topbar-rt{max-width:calc(100vw - 142px)}
}
@media (max-width:339.98px){
  .topbar .brand-top{display:none}
  .topbar .brand-mark.brand-logo-wrap{width:36px;height:36px}
  .topbar .brand-bot .brand-name{font-size:19px}
  .topbar-rt{max-width:calc(100vw - 126px)}
}
"""

# ---------------------------------------------------------------------
# 55) 2026-12-28: 通常ベット金ボタン（.ab-go / .ch-go / .cf-ok / .nk-go / .evr-betmain / .vr-bet / .mae-betbtn 等）を「純金インゴット風」メタリックへ刷新
#   - 水色メタリック（フリープレイ）に負けない多層グラデーション＋鏡面帯＋インゴット縁＋金の外光彩＋シマー
#   - 鏡面/シマーは ::before/::after（z-index:-1）に置き、文字の上を光が横切らない（視認性キープ）
#   - post_css の末尾に追加 → 過去日アーカイブ（html.is-archive）は _arch_auto が同規則をシルバーブルーへ自動リカラー
#   - 文言・ロジック・JS は無変更（CSSのみ）
# ---------------------------------------------------------------------
post_css += r"""
/* ===== 55) 2026-12-28: 通常ベット金ボタンを「純金インゴット風」メタリックへ刷新 =====
   対象: .ab-go（厳選5点ワンタップ／フォーメーション・ボックス）・.ch-go（チャレンジバー）・.cf-ok（確認モーダル確定）・
         .nk-go（ニックネーム登録ゲート）・.evr-btns .evr-betmain（妙味R この買い目でバーチャルベット）・.vr-bet（VIPルーム）・#panel-mae .evr-btn.mae-betbtn（前付R）
   ・水色メタリック（フリープレイ）に負けない多層グラデーション（斜めの鏡面帯＋上下の立体陰影）＋上端ハイライト＋インゴット縁＋金の外光彩＋ゆっくりシマー
   ・文字は濃茶 #1E1303 ＋ 下側に淡い浮き彫りハイライト。鏡面・シマーは z-index:-1 の ::before/::after に置き、文字の上を光が横切らない（視認性を落とさない）
   ・無効状態（残高不足・未選択）は従来どおり明確にグレーアウト（シマー・鏡面も消す）
   ・post_css 末尾に置くので html.is-archive（過去日シルバーブルー）は _arch_auto が同規則を銀青メタリックへ自動リカラーする */
.ab-go,.ch-go,.cf-ok,.nk-go,.vr-bet,.evr-btns .evr-betmain,#panel-mae .evr-btn.mae-betbtn{position:relative;overflow:hidden;isolation:isolate;border:1.5px solid #FFF3BE;color:#1E1303;font-weight:800;letter-spacing:.03em;
  text-shadow:0 1px 0 rgba(255,248,214,.78);
  background:
    linear-gradient(180deg,rgba(255,255,255,.82) 0%,rgba(255,250,214,.34) 9%,rgba(255,246,200,.06) 26%,rgba(255,246,200,0) 50%,rgba(255,232,140,.12) 70%,rgba(122,72,2,.22) 90%,rgba(92,50,0,.42) 100%),
    linear-gradient(118deg,#FFEFA6 0%,#FFDE5C 10%,#F9C832 22%,#E9AD18 34%,#D29510 43%,#F2BE30 53%,#FFD95C 64%,#FFEFA6 74%,#F9CE44 84%,#E0A418 100%);
  box-shadow:inset 0 0 0 1px rgba(255,248,214,.62),inset 0 1px 0 rgba(255,255,255,.98),inset 0 2px 2px rgba(255,255,255,.42),inset 0 -2px 0 rgba(118,70,2,.55),inset 0 -8px 12px rgba(140,82,4,.26),0 0 0 1px rgba(104,64,4,.78),0 5px 16px rgba(212,175,55,.46),0 0 22px rgba(255,214,96,.32)}
.ab-go::before,.ch-go::before,.cf-ok::before,.nk-go::before,.vr-bet::before,.evr-btns .evr-betmain::before,#panel-mae .evr-btn.mae-betbtn::before{content:"";position:absolute;inset:0;z-index:-1;pointer-events:none;border-radius:inherit;
  background:
    linear-gradient(118deg,rgba(255,255,255,0) 0%,rgba(255,255,255,0) 18%,rgba(255,255,255,.30) 23%,rgba(255,255,255,.74) 27%,rgba(255,255,255,.28) 31%,rgba(255,255,255,0) 37%),
    linear-gradient(118deg,rgba(255,255,255,0) 0%,rgba(255,255,255,0) 68%,rgba(255,255,255,.22) 72%,rgba(255,255,255,.55) 76%,rgba(255,255,255,.16) 80%,rgba(255,255,255,0) 86%),
    radial-gradient(130% 140% at 50% -55%,rgba(255,255,255,.52) 0%,rgba(255,255,255,.14) 40%,rgba(255,255,255,0) 64%)}
.ab-go::after,.ch-go::after,.cf-ok::after,.nk-go::after,.vr-bet::after,.evr-btns .evr-betmain::after,#panel-mae .evr-btn.mae-betbtn::after{content:"";position:absolute;top:-40%;bottom:-40%;left:-40%;width:30%;z-index:-1;pointer-events:none;
  background:linear-gradient(105deg,rgba(255,255,255,0) 0%,rgba(255,250,224,.34) 38%,rgba(255,252,232,.85) 50%,rgba(255,250,224,.34) 62%,rgba(255,255,255,0) 100%);
  transform:skewX(-20deg);opacity:0;animation:goldIngotShimmer 4.6s ease-in-out infinite}
@keyframes goldIngotShimmer{0%,64%{transform:skewX(-20deg) translateX(0);opacity:0}68%{opacity:.95}100%{transform:skewX(-20deg) translateX(560%);opacity:0}}
@media (prefers-reduced-motion:reduce){.ab-go::after,.ch-go::after,.cf-ok::after,.nk-go::after,.vr-bet::after,.evr-btns .evr-betmain::after,#panel-mae .evr-btn.mae-betbtn::after{animation:none;opacity:0}}
/* チャレンジバー内は太めの明るい金枠を維持して新メタリックと調和 */
.chbar .ch-go{border:1.5px solid #FFF5C6}
/* 無効状態（残高不足・未選択）: 従来どおり明確にグレーアウト（シマー・鏡面も消す） */
.ab-go[disabled],.ch-go[disabled]{background:rgba(255,255,255,.06);color:var(--muted-2);border:1px solid rgba(255,255,255,.1);box-shadow:none;cursor:default;text-shadow:none}
.ab-go[disabled]::before,.ab-go[disabled]::after,.ch-go[disabled]::before,.ch-go[disabled]::after{display:none}
.cf-ok:disabled::after,.nk-go:disabled::after,.vr-bet.is-locked::after{display:none}
/* 過去日アーカイブ（html.is-archive）の無効状態: 自動リカラーの html.is-archive .ab-go / .ch-go（詳細度が上）に負けずグレーアウトを明確に維持 */
html.is-archive .ab-go[disabled],html.is-archive .ch-go[disabled]{background:rgba(255,255,255,.06);color:var(--muted-2);border:1px solid rgba(255,255,255,.14);box-shadow:none;text-shadow:none;cursor:default}
"""

# ---------------------------------------------------------------------
# 58) 2026-12-28: 3連単シングル買い（1点ずつ「＋ 買い目に追加」→カート→まとめて確定）CSS
#   - 買い方タブを フォーメーション｜ボックス｜シングル の3列へ（360/390pxでも1行フィット）
#   - 「＋ 買い目に追加」・追加済み買い目カート（舟券チップ＋×削除・全削除）
#   - post_css 末尾 → 過去日アーカイブは _arch_auto がシルバーブルーへ自動リカラー
# ---------------------------------------------------------------------
post_css += r"""
/* ===== 58) 2026-12-28: 3連単シングル買い（1着・2着・3着を1艇ずつ選んで「＋ 買い目に追加」→カートに溜めてまとめて確定） ===== */
/* --- 買い方タブ 3列化（フォーメーション｜ボックス｜シングル）: 360/390pxでも1行に収まるよう文字サイズ・余白を調整 --- */
.ab-mode{grid-template-columns:repeat(3,minmax(0,1fr));gap:3px}
.ab-mode-b{padding:4px 2px;font-size:13px;letter-spacing:0}
@media (max-width:389.98px){ .ab-mode-b{font-size:11.5px;padding:4px 1px} }
@media (max-width:339.98px){ .ab-mode-b{font-size:10.5px} }
@media (min-width:640px){ .ab-mode-b{font-size:14.5px} }
.vr-mode{grid-template-columns:repeat(3,minmax(0,1fr));gap:3px}
.vr-mode-b{padding:3px 2px;font-size:12.5px;letter-spacing:0}
@media (max-width:389.98px){ .vr-mode-b{font-size:11.5px;padding:3px 1px} }
@media (max-width:339.98px){ .vr-mode-b{font-size:10.5px} }
@media (min-width:640px){ .vr-mode-b{font-size:13.5px} }
/* --- シングル: 「＋ 買い目に追加」ボタン --- */
.ab-single-add,.vr-single-add{display:flex;align-items:center;justify-content:center;gap:5px;width:100%;min-height:44px;margin-top:8px;border-radius:11px;border:1px solid rgba(245,215,127,.7);background:linear-gradient(180deg,rgba(70,58,26,.95),rgba(26,22,12,.95));color:#FFE9A8;font-family:var(--sans);font-size:14px;font-weight:800;letter-spacing:.03em;line-height:1.2;cursor:pointer;touch-action:manipulation;box-shadow:inset 0 1px 0 rgba(255,240,184,.25),0 2px 8px rgba(0,0,0,.35);transition:transform .1s,box-shadow .12s,background .12s,color .12s}
.ab-single-add:active,.vr-single-add:active{transform:scale(.985)}
.ab-single-add[disabled],.vr-single-add[disabled]{opacity:.42;cursor:default;box-shadow:none;filter:saturate(.4)}
.ab-single-limit,.vr-single-limit{margin-top:5px;font-size:11px;font-weight:700;color:#FFB454;line-height:1.45;display:flex;align-items:center;gap:4px}
.ab-single-limit[hidden],.vr-single-limit[hidden]{display:none}
.ab-single-limit .ic,.vr-single-limit .ic{width:1.05em;height:1.05em;flex:0 0 auto}
/* --- シングル: 追加済み買い目リスト（カート） --- */
.ab-single-cart,.vr-cart{margin-top:8px;padding:8px 9px 9px;border-radius:11px;border:1px solid rgba(245,215,127,.34);background:linear-gradient(180deg,rgba(28,25,14,.86),rgba(10,12,18,.95));box-shadow:inset 0 1px 0 rgba(255,255,255,.06),0 4px 12px rgba(0,0,0,.3)}
.ab-cart-head,.vr-cart-head{display:flex;align-items:center;justify-content:space-between;gap:6px;min-height:26px}
.ab-cart-t,.vr-cart-t{font-size:12px;font-weight:800;letter-spacing:.03em;color:var(--gold-pale)}
.ab-cart-t b,.vr-cart-t b{font-family:var(--num);font-size:15px;color:var(--gold-pale);margin:0 2px}
.ab-sclear,.vr-sclear{display:inline-flex;align-items:center;justify-content:center;min-height:28px;padding:2px 9px;border-radius:8px;border:1px solid rgba(245,215,127,.5);background:rgba(245,215,127,.1);color:#FFE3A0;font-family:var(--sans);font-size:11.5px;font-weight:800;line-height:1.2;cursor:pointer;touch-action:manipulation}
.ab-sclear:active,.vr-sclear:active{transform:scale(.96)}
.ab-cart-list,.vr-cart-list{display:flex;flex-wrap:wrap;gap:5px;margin-top:6px}
.ab-cart-item,.vr-cart-item{display:inline-flex;align-items:center;gap:2px;padding:2px 3px 2px 4px;border-radius:8px;border:1px solid rgba(245,215,127,.34);background:rgba(255,255,255,.05)}
.ab-cart-item .tb,.vr-cart-item .tb{width:22px;height:22px;font-size:12.5px;border-radius:5px;flex:0 0 auto}
.ab-cart-item .t-dash,.vr-cart-item .t-dash{color:var(--gold-hi);font-size:11px;line-height:1}
.ab-sdel,.vr-sdel{display:inline-flex;align-items:center;justify-content:center;width:24px;height:24px;margin-left:2px;border-radius:6px;border:1px solid rgba(255,120,130,.55);background:rgba(255,70,90,.14);color:#FF9AA4;font-family:var(--sans);font-size:15px;font-weight:800;line-height:1;cursor:pointer;touch-action:manipulation;padding:0}
.ab-sdel:active,.vr-sdel:active{transform:scale(.92)}
.ab-cart-empty,.vr-cart-empty{margin:6px 0 0;font-size:11.5px;font-weight:600;line-height:1.55;color:var(--muted)}
/* VIPモーダル: シングル時は .vr-allrow を隠す（display:flex が hidden を上書きしないよう明示） */
.vr-allrow[hidden]{display:none}
.vr-single[hidden]{display:none}
.vr-single{margin-top:2px}
"""

_style_end = t.rfind('</style>')
assert _style_end > 0, 'style end not found'
t = t[:_style_end] + post_css + t[_style_end:]

# ---------------------------------------------------------------------
# 53) 2026-12-28 深夜: ヒーロー右上の更新ボタンセットと 👁 今日｜累計 カウンターの分離配置（全ページ共通）
#   - 丸い金箔エンブレム（.hero-seal）＝1タップ更新ボタン（refreshNow 維持）。
#   - その真下に「↻ 更新」ラベル（#refresh-hero-tag）を -6px 程度重ねて密着＋中央揃え＝1つの更新ボタンセットに見せる。
#   - 👁 今日｜累計 カウンター（#pv-counter）はその下段（右寄せ）へ独立配置し、エンブレム/更新ラベルと重ならない。
# ---------------------------------------------------------------------
hero_fix_css = r"""
/* ===== 53) ヒーロー右上: 金箔エンブレム（.hero-seal＝更新ボタン）＋真下に密着する「↻ 更新」ラベルを1セットに。
   👁 今日｜累計 カウンターはその下段（右寄せ）へ独立配置して、エンブレム／更新ラベルと重ならないようにする
   ※ html.is-archive 版も併記（52の自動リカラーが同セレクタへ出したルールより後に置いて上書きする） ===== */
.hero .hero-topr,html.is-archive .hero .hero-topr{top:66px;align-items:flex-end;gap:0}
.hero .hero-topr .pv-counter,html.is-archive .hero .hero-topr .pv-counter{flex:0 0 auto}
.hero .hero-topr .rfr-tag-hero,html.is-archive .hero .hero-topr .rfr-tag-hero{position:absolute;right:-2px;top:-23px;width:60px;height:22px;min-height:0;padding:0;box-sizing:border-box;border-radius:999px;font-size:10.5px;line-height:1;display:inline-flex;align-items:center;justify-content:center;gap:3px;cursor:pointer;appearance:none;-webkit-appearance:none;z-index:4}
.hero .hero-topr .rfr-tag-hero:active,html.is-archive .hero .hero-topr .rfr-tag-hero:active{transform:scale(.96)}
.hero .hero-topr .rfr-tag-hero:focus-visible,html.is-archive .hero .hero-topr .rfr-tag-hero:focus-visible{outline:2px solid #FFE08A;outline-offset:2px}
@media (max-width:389.98px){.hero .hero-topr .rfr-tag-hero,html.is-archive .hero .hero-topr .rfr-tag-hero{width:58px;top:-22px;font-size:10px}}
"""
_style_end = t.rfind('</style>')
t = t[:_style_end] + t[_style_end:]

# ---------------------------------------------------------------------
# 54) 2026-12-28 01:05: VIPカード右上「🏆 順位確認」ICチップ: 外枠の横幅を広げてラベル左右に余白を確保（文字は小さくしない）
#   - これまで .vc-chipbox の左右 padding が 1px で、ラベル（42px）が枠の左右端スレスレだった（大毅さん指摘）。
#   - 枠の左右 padding を 6px に広げて枠幅 46px→56px（「🏆 順位確認」の左右に約6pxの内側余白、PLATINUM 表記にも余白）。
#   - 枠拡大で PLATINUM / DIAMOND の長いタイトルと狭い画面で近づくため、JEWEL カードのタイトルだけ
#     画面幅に応じて一段だけ調整（〜440px:17.5px / 〜390px:16px / 〜360px:15px / 〜340px:14px＋枠padding 4px）。
#   - 320〜640px の全4ランク（VIP/GOLD/PLATINUM/DIAMOND）でタイトル・右余白と重ならないことを計測確認済み。
# ---------------------------------------------------------------------
chip_fit_css = r"""
/* ===== 54) VIPカード右上「🏆 順位確認」ICチップ: 枠を横幅拡大してラベル左右に余白を確保 ===== */
/* 2026-12-28: タイトル文字を縮小していた media ルールは廃止（大毅さん「ここまたちっさくなっとるな」）。
   タイトル拡大は末尾の 56) で幅別に最終指定する（先祖返りしないよう、ここでは触らない）。 */
.vipcard .vc-chipbox{padding:2px 6px 3px;margin-right:2px}
@media (max-width:339.98px){
  .vipcard .vc-chipbox{padding:2px 4px 3px}
}
"""

# ---------------------------------------------------------------------
# 52) 2026-12-28 深夜: 過去日アーカイブ（html.is-archive）全体をシルバーブルー基調に統一
#   - ここまでの全CSS（post_css 含む）から金系アクセント色（#D4AF37 / rgba(212,175,55,..) 等）を含むルールを走査し、
#     色をアイスブルー系へ変換した html.is-archive スコープのオーバーライドを末尾へ自動生成して追加する。
#   - 当日 index.html（html にクラスなし）は黒×金のまま。過去日ページ（<html class="is-archive">）だけが
#     背景・カード・会場タイル・レースボタン・タブ・バッジまで青みがかった銀青になる。
#   - 変換しないもの: 1〜6号艇の公式ボートカラー（.b1〜.b6 / .boat / .tb）、的中・不的中・万舟・トリガミの判定色
#     （is-hit / is-manbari / hitlux 等）、VIPカード JEWEL とランク色（#vip-card / .vipcard / .vc- / .vip- /
#     .vg- / .pl- / .nk- / .rbg- / .rk-vip-tag / .vr-badge 等）。
# ---------------------------------------------------------------------
def _sb_conv(r, g, b):
    import colorsys
    h, l, s = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
    hd = h * 360.0
    if hd < 18.0 or hd > 76.0 or s < 0.10:
        return None
    if l < 0.20:      # 金色の上に載る濃い茶文字・濃い暖色背景 → 深いネイビー
        nl, ns = l, min(0.62, s * 0.80 + 0.06)
    else:             # 金・シャンパンゴールド → シルバーブルー／アイスブルー
        nl, ns = min(0.975, l + (1.0 - l) * 0.45), min(0.90, s * 0.95)
    rr, gg, bb = colorsys.hls_to_rgb(214.0 / 360.0, nl, ns)
    return round(rr * 255), round(gg * 255), round(bb * 255)

_SB_HEX = re.compile(r'#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3})(?![0-9a-fA-F])')
_SB_RGB = re.compile(r'(rgba?\(\s*)(\d{1,3})(\s*,\s*)(\d{1,3})(\s*,\s*)(\d{1,3})')
_SB_NOT = re.compile(r':not\([^()]*\)')
# 2026-12-28 0:20: 固定ヘッダー（.topbar ／ .brand* ／ .tb-k ／ .tbn-p ／ .bc-*）は過去日でも黒×金のまま
#   維持する（大毅さん最終指示「本ヘッダーはそのままでええんちゃうの？」）。自動リカラーの対象から除外する。
_SB_EXCL = re.compile(r'\.b[1-6](?![\w-])|\.boat(?![\w-])|\.tb(?![\w-])|\.topbar|\.brand(?![A-Za-z0-9_])|\.tbn-|\.tb-|\.bc-|#vip-card|\.vipcard|\.vc-|\.vip-|\.vg-|\.pl-|\.nk-|\.rk-vip-tag|\.vr-badge|\.vipfx|\.vc(?![\w-])')
_SB_SEM = re.compile(r'is-hit|is-manbari|is-hitres|rb-hit|hitbar|hit-badge|hitlux|rr-hit|is-trigami|\.hit(?![\w-])')


def _sb_xform(body):
    def hrep(m):
        hx = m.group(0)[1:]
        if len(hx) == 3:
            hx = ''.join(ch * 2 for ch in hx)
        if len(hx) == 8:
            hx = hx[:6]
        c = _sb_conv(int(hx[:2], 16), int(hx[2:4], 16), int(hx[4:6], 16))
        return ('#%02X%02X%02X' % c) if c else m.group(0)
    out = _SB_HEX.sub(hrep, body)

    def rrep(m):
        c = _sb_conv(int(m.group(2)), int(m.group(4)), int(m.group(6)))
        if not c:
            return m.group(0)
        return '%s%d%s%d%s%d' % (m.group(1), c[0], m.group(3), c[1], m.group(5), c[2])
    return _SB_RGB.sub(rrep, out)


def _sb_split_sel(sel):
    parts, depth, cur = [], 0, ''
    for ch in sel:
        if ch in '([':
            depth += 1
        elif ch in ')]':
            depth -= 1
        if ch == ',' and depth == 0:
            parts.append(cur)
            cur = ''
        else:
            cur += ch
    parts.append(cur)
    return [p.strip() for p in parts if p.strip()]


def _sb_ok(p):
    if p.startswith(':root') or p.startswith('html') or '@' in p:
        return False
    q = _SB_NOT.sub('', p)
    if _SB_EXCL.search(q) or _SB_SEM.search(q):
        return False
    return True


def _sb_build(css):
    css = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
    out = []
    i, n = 0, len(css)
    while i < n:
        c = css[i]
        if c in ' \t\r\n':
            i += 1
            continue
        if c == '@':
            b = css.find('{', i)
            if b < 0:
                break
            d, j = 1, b + 1
            while j < n and d:
                if css[j] == '{':
                    d += 1
                elif css[j] == '}':
                    d -= 1
                j += 1
            if css.startswith('@media', i):
                head = css[i:b].strip()
                items = []
                for m in re.finditer(r'([^{}]+)\{([^{}]*)\}', css[b + 1:j - 1]):
                    body = m.group(2).strip()
                    nb = _sb_xform(body)
                    if nb == body:
                        continue
                    ps = [p for p in _sb_split_sel(m.group(1).strip()) if _sb_ok(p)]
                    if ps:
                        items.append(','.join('html.is-archive ' + p for p in ps) + '{' + nb + '}')
                if items:
                    out.append(head + '{' + ''.join(items) + '}')
            i = j
            continue
        b = css.find('{', i)
        if b < 0:
            break
        e = css.find('}', b)
        sel, body = css[i:b].strip(), css[b + 1:e].strip()
        i = e + 1
        nb = _sb_xform(body)
        if nb == body:
            continue
        ps = [p for p in _sb_split_sel(sel) if _sb_ok(p)]
        if ps:
            out.append(','.join('html.is-archive ' + p for p in ps) + '{' + nb + '}')
    return '\n'.join(out)


_sb_st = t.find('<style')
_sb_body = t.find('>', _sb_st) + 1
_sb_end = t.rfind('</style>')
_arch_auto = _sb_build(t[_sb_body:_sb_end])
_arch_manual = r"""
/* ===== 52-a) html.is-archive: 過去日アーカイブ全体のシルバーブルー基調（パレット変数・背景・ヒーロー） ===== */
html.is-archive{--bg:#070d18;--bg-2:#0a1322;--panel:#0e1726;--panel-2:#122033;--panel-3:#172a42;--gold:#8ab4f8;--gold-hi:#b8d0f0;--gold-pale:#dce9fb;--gold-lo:#6b96d6;--gold-deep:#3e5c86;--ink:#eef4fb;--ink-2:#cfdcec;--muted:#9db2ca;--muted-2:#7e94ad;--line:rgba(138,180,248,.30);--line-2:rgba(138,180,248,.52);--hair:rgba(190,214,245,.10)}
html.is-archive body{background:var(--bg);color:var(--ink)}
html.is-archive body::before{background:radial-gradient(900px 480px at 50% -12%,rgba(110,160,230,.17),transparent 62%),radial-gradient(620px 380px at 100% 10%,rgba(110,160,230,.08),transparent 60%),linear-gradient(180deg,#070d18 0%,#0a1322 42%,#070d18 100%)}
/* 固定ヘッダー（.topbar）は当日ページと同じ黒×金のまま。html.is-archive で上書きされたパレット変数を
   .topbar の中だけ元の金系へ戻す（文字・残高ピル・ニックネーム・時計・ロゴ枠がすべて金×黒に戻る）。 */
html.is-archive .topbar{--bg:#090B10;--bg-2:#0B0E15;--panel:#11141E;--panel-2:#151925;--panel-3:#1A1F2D;--gold:#D4AF37;--gold-hi:#F5D77F;--gold-pale:#F9E9B8;--gold-lo:#A8862B;--gold-deep:#6B5418;--ink:#F3F0E8;--ink-2:#D6D2C6;--muted:#9A9DA8;--muted-2:#7B7F8E;--line:rgba(212,175,55,.26);--line-2:rgba(212,175,55,.48);--hair:rgba(255,255,255,.07)}
html.is-archive .mtab-bar{background:#081120}
html.is-archive .hero-bg{filter:hue-rotate(178deg) saturate(.55) brightness(.84)}
html.is-archive .hero-bg::after{background:linear-gradient(90deg,rgba(7,13,24,.94) 0%,rgba(8,16,30,.72) 46%,rgba(9,18,34,.30) 100%),linear-gradient(180deg,rgba(7,13,24,.44) 0%,rgba(7,13,24,0) 40%,rgba(7,13,24,.88) 100%)}
html.is-archive .hero-seal{filter:drop-shadow(0 2px 5px rgba(0,0,0,.55)) drop-shadow(0 0 9px rgba(150,190,240,.35)) hue-rotate(178deg) saturate(.62)}
html.is-archive .rcard{background:linear-gradient(180deg,rgba(15,26,44,.97) 0%,rgba(8,16,29,.985) 100%)}
html.is-archive .rnav,html.is-archive .wg-panel,html.is-archive .wg-card{background:linear-gradient(180deg,rgba(16,29,48,.94),rgba(8,17,30,.97))}
html.is-archive .vtile{background:linear-gradient(180deg,rgba(18,32,52,.9),rgba(8,16,28,.94))}
html.is-archive .vtile.is-done{background:linear-gradient(180deg,rgba(17,32,54,.9),rgba(8,16,28,.95))}
html.is-archive .stats-box{background:linear-gradient(180deg,rgba(14,26,44,.78),rgba(8,15,26,.96))}
html.is-archive .pickpanel{background:linear-gradient(180deg,rgba(13,25,42,.86),rgba(8,15,26,.97))}
html.is-archive .rr-item,html.is-archive .pk-item{background:linear-gradient(180deg,rgba(17,31,51,.88),rgba(8,16,28,.93))}
html.is-archive .sns-foot{background:linear-gradient(180deg,rgba(10,19,32,.88),rgba(7,13,24,.94))}
html.is-archive .fb-open{background:linear-gradient(180deg,rgba(14,28,47,.96),rgba(8,14,24,.97))}
html.is-archive .rr-ctrl{background:rgba(9,16,27,.72)}
html.is-archive .rcard[data-view="all"] .sgrid{background:#0a1524}
html.is-archive .rcard[data-view="all"] .sgrid.is-stuck{background:linear-gradient(180deg,rgba(16,28,46,.992),rgba(8,16,28,.994))}
"""
BAND_CSS = r'''

/* ===== 53) 2026-12-28: 24場タイル 時間帯カラー区分（文字なし・アイコンのみ）
   モーニング=黄／デイ=橙／ナイター=紫（ミッドナイトは深い紫）
   ① 右上: 色付き丸バッジ（🌅／☀／🌙 のベクターアイコンのみ・朝/昼/夜の文字なし）
   ② 左端: 3px カラーライン（has-race の左帯を時間帯色に）
   ＋ タイル面にごく薄い時間帯カラーのティント
   ※クラス名 tb-* は過去日アーカイブの自動リカラー（_sb_build）の除外対象（.tb-）に一致するため、
     シルバーブルー化されず黄・橙・紫の色がそのまま残る。 */
.vtile.tb-morning{--tb:#FACC15;--tb-hi:#FDE047;--tb-lo:#EAB308;--tb-ink:#3A2900;--tb-glow:rgba(250,204,21,.45);--tb-tint:rgba(250,204,21,.10)}
.vtile.tb-day{--tb:#FB923C;--tb-hi:#FDBA74;--tb-lo:#EA580C;--tb-ink:#3E1502;--tb-glow:rgba(251,146,60,.45);--tb-tint:rgba(251,146,60,.12)}
.vtile.tb-nighter{--tb:#A78BFA;--tb-hi:#DDD6FE;--tb-lo:#7C3AED;--tb-ink:#2A1466;--tb-glow:rgba(139,92,246,.50);--tb-tint:rgba(139,92,246,.16)}
.vtile.tb-midnight{--tb:#8B5CF6;--tb-hi:#C4B5FD;--tb-lo:#6D28D9;--tb-ink:#1E0A52;--tb-glow:rgba(109,40,217,.50);--tb-tint:rgba(109,40,217,.18)}
.vtile.has-race:is(.tb-morning,.tb-day,.tb-nighter,.tb-midnight){border-left-color:var(--tb);isolation:isolate}
.vtile.has-race:is(.tb-morning,.tb-day,.tb-nighter,.tb-midnight)::before{content:"";position:absolute;inset:0;z-index:-1;pointer-events:none;background:linear-gradient(135deg,var(--tb-tint) 0%,transparent 54%),radial-gradient(120% 85% at 0% 100%,var(--tb-tint) 0%,transparent 62%)}
/* 締切直前の警告色・中止色は左ラインを優先（右上バッジ色は残るので時間帯は判別できる） */
.vtile.has-race.dl-warn{border-left-color:#EF4444}
.vtile.has-race.dl-urgent{border-left-color:#FF4D5E}
.vtile.has-race.is-canceled{border-left-color:#C56B78}
/* 右上の丸バッジ（アイコンのみ・文字なし） */
.vt-kind.vt-tb{display:inline-flex;align-items:center;justify-content:center;flex:0 0 auto;width:20px;height:20px;padding:0;border:1px solid rgba(255,255,255,.42);border-radius:999px;background:linear-gradient(135deg,var(--tb-hi) 0%,var(--tb) 48%,var(--tb-lo) 100%);color:var(--tb-ink);box-shadow:0 1px 6px var(--tb-glow),inset 0 1px 0 rgba(255,255,255,.62);line-height:1;white-space:nowrap}
.vt-kind.vt-tb svg{width:12px;height:12px;display:block;stroke-width:2.2}
@media (max-width:389.98px){
  .vt-kind.vt-tb{width:19px;height:19px}
  .vt-kind.vt-tb svg{width:11.5px;height:11.5px}
}
@media (min-width:640px){
  .vt-kind.vt-tb{width:22px;height:22px}
  .vt-kind.vt-tb svg{width:13px;height:13px}
}
/* 過去日アーカイブ（シルバーブルー）でも時間帯カラーは潰さず維持（暗い紺背景に合わせて一段明るく） */
html.is-archive .vtile.tb-morning{--tb:#FDE047;--tb-hi:#FEF08A;--tb-lo:#FACC15;--tb-ink:#3A2900;--tb-glow:rgba(253,224,71,.45);--tb-tint:rgba(253,224,71,.14)}
html.is-archive .vtile.tb-day{--tb:#FDBA74;--tb-hi:#FED7AA;--tb-lo:#FB923C;--tb-ink:#3E1502;--tb-glow:rgba(253,186,116,.45);--tb-tint:rgba(251,146,60,.17)}
html.is-archive .vtile.tb-nighter{--tb:#B8A4FF;--tb-hi:#E4DCFF;--tb-lo:#8B5CF6;--tb-ink:#2A1466;--tb-glow:rgba(167,139,250,.50);--tb-tint:rgba(139,92,246,.22)}
html.is-archive .vtile.tb-midnight{--tb:#A78BFA;--tb-hi:#DCD2FF;--tb-lo:#7C3AED;--tb-ink:#1E0A52;--tb-glow:rgba(139,92,246,.50);--tb-tint:rgba(124,58,237,.24)}
/* 過去日アーカイブは全タイル is-done のため、シルバーブルーの border-color に負けないよう左ラインを明示（警告・中止色を優先） */
html.is-archive .vtile.has-race:is(.tb-morning,.tb-day,.tb-nighter,.tb-midnight){border-left-color:var(--tb)}
html.is-archive .vtile.has-race.dl-warn{border-left-color:#EF4444}
html.is-archive .vtile.has-race.dl-urgent{border-left-color:#FF4D5E}
html.is-archive .vtile.has-race.is-canceled{border-left-color:#C56B78}
'''
FREE_CSS = r'''
/* ===== 54) 2026-12-28: 🪙 フリープレイ（PGcoin消費なし・成績反映なし）＋ベット履歴切替ピル ===== */
/* 通常ベット: 既存の金メタリック（.ab-go / .ch-go）。フリープレイ: 水色メタリックの専用ボタン */
.ab-free,.ch-free{display:flex;align-items:center;justify-content:center;gap:6px;width:100%;min-height:46px;margin-top:8px;border-radius:12px;border:1px solid rgba(190,230,255,.7);cursor:pointer;white-space:nowrap;overflow:hidden;
  background:linear-gradient(135deg,#F2FBFF 0%,#A9DDF7 22%,#63BCEA 48%,#8FD4F5 72%,#DDF3FF 100%);color:#0B2239;font-size:14px;font-weight:800;letter-spacing:.02em;text-shadow:0 1px 0 rgba(255,255,255,.6);
  box-shadow:0 4px 14px rgba(86,178,232,.34),inset 0 1px 0 rgba(255,255,255,.9),inset 0 -2px 0 rgba(28,104,150,.22)}
.ab-free:active,.ch-free:active{transform:scale(.985)}
.ab-free[disabled],.ch-free[disabled]{background:rgba(255,255,255,.06);color:var(--muted-2);border-color:rgba(255,255,255,.1);box-shadow:none;cursor:default;text-shadow:none}
.ab-free-note{margin-top:4px;text-align:center;font-size:11px;line-height:1.4;color:rgba(200,224,240,.68);letter-spacing:.01em;white-space:nowrap}
.ab-free-warn{margin-top:5px;font-size:11px;color:#FFB454;line-height:1.45;display:flex;align-items:center;justify-content:center;gap:4px;text-align:center}
.ab-free-warn .ic{width:1.05em;height:1.05em;flex-shrink:0}
@media (max-width:374.98px){.ab-free,.ch-free{font-size:13px}.ab-free-note{font-size:10.5px;letter-spacing:0}}
@media (min-width:640px){.ab-free,.ch-free{min-height:50px;font-size:15px}.ab-free-note{font-size:11px}}
/* フリープレイ控え・確認モーダル・トースト */
.ab-rcpt.is-free{border-color:rgba(140,215,250,.42);background:linear-gradient(160deg,rgba(22,52,72,.42),rgba(10,12,16,.72))}
.ab-rcpt.is-free .ab-rc-tag,.ab-rcpt.is-free .ab-rc-status{color:#BFE6FA}
.cf-free-badge{display:flex;align-items:center;gap:5px;margin:8px 0 0;padding:7px 9px;border-radius:9px;border:1px solid rgba(140,215,250,.4);background:rgba(110,195,238,.12);color:#CDEBFB;font-size:11.5px;font-weight:700;line-height:1.45}
.cf-free-bal{color:#BFE6FA!important;font-weight:700}
.sim-toast.is-bet.is-free{border-color:rgba(140,215,250,.55);box-shadow:0 14px 36px rgba(0,0,0,.6),0 0 20px rgba(110,195,238,.3),inset 0 1px 0 rgba(255,255,255,.08)}
.sim-toast.is-bet.is-free .bt-ic{color:#0B2239;background:linear-gradient(135deg,#F2FBFF 0%,#A9DDF7 38%,#5DB8E6 72%,#D8F1FF 100%);box-shadow:0 0 12px rgba(110,195,238,.45),inset 0 1px 0 rgba(255,255,255,.85)}
.sim-toast.is-bet.is-free .bt-top{color:#8FD4F5}
.sim-toast.is-bet .bt-free{display:block;font-family:var(--sans);font-size:11px;font-weight:700;line-height:1.45;letter-spacing:.01em;color:#BFE6FA;white-space:normal}
/* ベット履歴: 通常ベット｜🪙 フリープレイ 切替ピル */
.rb-src-seg{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:5px;margin:0 0 9px;padding:4px;border-radius:13px;border:1px solid rgba(245,215,127,.28);background:linear-gradient(180deg,rgba(22,24,34,.92),rgba(10,12,18,.95))}
.rb-src-btn{display:flex;align-items:center;justify-content:center;gap:5px;min-width:0;min-height:40px;padding:0 6px;border-radius:9px;border:1px solid transparent;background:none;color:var(--ink-2);font-family:inherit;font-size:11.5px;font-weight:800;letter-spacing:.01em;white-space:nowrap;cursor:pointer}
.rb-src-btn .rb-src-l{min-width:0;overflow:hidden;text-overflow:ellipsis}
.rb-src-btn.is-active{color:#171204;background:linear-gradient(135deg,#F9E7AD 0%,#E6C766 38%,#CDA637 70%,#EFD078 100%);box-shadow:0 3px 12px rgba(212,175,55,.26),inset 0 1px 0 rgba(255,255,255,.6)}
.rb-src-btn.rb-src-free.is-active{color:#0B2239;background:linear-gradient(135deg,#F2FBFF 0%,#A9DDF7 28%,#63BCEA 58%,#DDF3FF 100%);box-shadow:0 3px 12px rgba(86,178,232,.32),inset 0 1px 0 rgba(255,255,255,.85)}
.rb-src-n{display:inline-flex;align-items:center;justify-content:center;min-width:20px;height:18px;padding:0 5px;border-radius:999px;font-family:var(--num);font-size:10px;font-weight:800;line-height:1;background:rgba(255,255,255,.12);color:var(--gold-pale);flex-shrink:0}
.rb-src-btn.is-active .rb-src-n{background:rgba(23,18,4,.18);color:#171204}
.rb-src-btn.rb-src-free.is-active .rb-src-n{background:rgba(11,34,57,.2);color:#0B2239}
.rb-free-note{margin:0 0 9px;padding:7px 10px;border-radius:10px;border:1px solid rgba(140,215,250,.32);background:linear-gradient(180deg,rgba(45,95,125,.28),rgba(12,22,32,.55));color:#C9E9FA;font-size:11px;line-height:1.55}
.rb-item.rb-free{border-left:3px solid #6EC3EE}
.rb-item.rb-free.rb-open{border-left-color:#6EC3EE}
.rb-freetag{display:inline-block;margin-left:4px;padding:1px 5px;border-radius:999px;border:1px solid rgba(140,215,250,.5);background:rgba(110,195,238,.14);color:#BFE6FA;font-style:normal;font-family:var(--sans);font-size:10px;font-weight:700;line-height:1.5;white-space:nowrap}
.rb-item.rb-free.rb-hit.rb-hitlux{border:1.5px solid transparent;background:linear-gradient(90deg,rgba(24,58,82,.72),rgba(13,15,22,.9) 72%) padding-box,linear-gradient(120deg,#F2FBFF 0%,#8FD4F5 30%,#4BA7D8 55%,#BFEAFF 80%,#F2FBFF 100%) border-box;box-shadow:0 0 16px rgba(110,195,238,.28),inset 0 1px 0 rgba(255,255,255,.16)}
.rb-item.rb-free.rb-hit.rb-hitlux::after{background:radial-gradient(120% 70% at 50% 0%,rgba(140,215,250,.16),transparent 60%)}
.rb-item.rb-free.rb-hit.rb-hitlux .rb-hitbar{color:#EAF8FF;background:linear-gradient(135deg,rgba(24,78,112,.96),rgba(8,24,38,.97));box-shadow:none;border:1px solid rgba(140,215,250,.5)}
.rb-item.rb-free.rb-hit.rb-hitlux .rb-hitbar .rb-tag.is-hit{color:#EAF8FF!important}
.rb-item.rb-free.rb-hit.rb-hitlux .rb-hitbar .rb-pl,.rb-item.rb-free.rb-hit.rb-hitlux .rb-hitbar .rb-pl.is-plus{color:#9BE7FF}
.rb-item.rb-free.rb-hit.rb-hitlux .rb-hitbar .rb-pl.is-minus{color:#FFB3BA}
.rb-item.rb-free .rb-pl small{font-size:9px;font-weight:700;opacity:.85}
'''
# ---------------------------------------------------------------------
# 56) 2026-12-28: VIPカードをボタンで閉じてクレジットカード感＋上部タイトル拡大・左宝石マーク非重複（最終上書き）
#   - HTML: .vipcard 内にあった <p class="vip-note">… を </section> 直後の .vip-notes へ移動（カードは .vc-acts で閉じる）。
#   - カード下端 padding-bottom を通常の内側余白へ戻す（jewel の 40px 等を上書き）。
#   - .vc-head は左の宝石マークとタイトルのあいだに十分な余白（gap 9px）を確保して絶対に重ねない。
#   - タイトルは幅別に大きく：〜389px kicker 22px／cert 11px、〜359px 20px／10.5px、〜339px 18px／10px、
#     〜439px 24px、〜639px 24-25px、640px〜 28px／13px（PLATINUM が最長でも「🏆順位確認」チップと干渉しない実測値）。
#   - すべて #vip-card 付きの高詳細度・末尾配置で、後から足す調整に負けない（先祖返り防止）。
# ---------------------------------------------------------------------
VIPFINAL_CSS = r"""
/* ===== 56) 2026-12-28: VIPカードをボタンで閉じてクレジットカード感＋上部タイトル拡大・左宝石マーク非重複（最終上書き） ===== */
/* --- 注記（カード外・黒背景エリア）: 読みやすい落ち着いた注記ボックス --- */
.vip-notes{margin:8px 2px 0;padding:9px 12px 10px;border-radius:12px;border:1px solid rgba(245,215,127,.16);
  background:linear-gradient(180deg,rgba(255,255,255,.035) 0%,rgba(255,255,255,.012) 60%,rgba(0,0,0,.16) 100%);
  display:flex;flex-direction:column;gap:4px;text-align:left}
.vip-notes .vip-note{margin:0;padding:0;font-size:11px;line-height:1.55;letter-spacing:.01em;color:#B6BCC9;font-weight:500}
.vip-notes .vip-note + .vip-beta-note{margin:0;font-size:11.5px;line-height:1.5;letter-spacing:.01em;color:#FFDD97;font-weight:700}
.vip-notes .vip-cash-note{color:#A6ADBB;font-size:10.5px}
.vip-notes .vip-beta-note + .vip-note{margin-top:1px}
html.is-archive .vip-notes{border-color:rgba(150,185,230,.22);background:linear-gradient(180deg,rgba(140,180,235,.07) 0%,rgba(10,20,36,.25) 100%)}
html.is-archive .vip-notes .vip-note{color:#B9C6DA}
html.is-archive .vip-notes .vip-note + .vip-beta-note{color:#FFE2A4}
@media (max-width:359.98px){
  .vip-notes{padding:8px 10px 9px}
  .vip-notes .vip-note{font-size:10.5px}
  .vip-notes .vip-note + .vip-beta-note{font-size:11px}
}
@media (min-width:640px){
  .vip-notes{padding:11px 16px 12px;gap:5px}
  .vip-notes .vip-note{font-size:12.5px}
  .vip-notes .vip-note + .vip-beta-note{font-size:13px}
  .vip-notes .vip-cash-note{font-size:12px}
}

/* --- カード下端は .vc-acts（ニックネームフォーム展開時はその下端）で美しく閉じる --- */
#vip-card.vipcard,#vip-card.vipcard.vipfx-jewel{padding-bottom:11px}
@media (max-width:389.98px){#vip-card.vipcard,#vip-card.vipcard.vipfx-jewel{padding-bottom:10px}}
#vip-card .vc-acts{margin-bottom:0}
#vip-card .vip-nick-form{margin-top:8px}

/* --- 上部ヘッド: 左の宝石マークとタイトル文字のあいだに十分な余白（絶対に重ねない） --- */
#vip-card .vc-head,#vip-card.vipcard.vipfx-jewel .vc-head{display:flex;align-items:center;gap:7px;min-width:0;padding:2px 0 8px 1px}
#vip-card .vc-gemstar{width:24px;height:24px;flex:0 0 24px;margin:0}
#vip-card .vc-titles{flex:0 1 auto;width:auto;min-width:0;max-width:100%}
#vip-card .vc-titles::after{height:2px;margin-top:2.5px}

/* --- タイトル文字: PEGASUS MEMBER / 〇〇 VIP PEGASUS CARD を堂々と大きく。
       幅別ベースサイズ（常に収まる値）＋ JS fitVipKicker() が宝石マーク〜順位確認チップの実幅いっぱいまで自動拡大
       （iPhoneの細いHiragino明朝では更に大きく、Chromium等の太い代替フォントでは安全なサイズに自動調整） --- */
#vip-card .vc-cert{margin:0;font-size:11.5px;font-weight:800;letter-spacing:.09em;line-height:1.25;white-space:nowrap;overflow:visible;text-overflow:clip}
#vip-card.vipcard:not(.is-compact) .vc-kicker{font-size:19px;font-weight:800;letter-spacing:-.045em;line-height:1.06;white-space:nowrap;overflow:visible;text-overflow:clip}
@media (min-width:440px){
  #vip-card.vipcard:not(.is-compact) .vc-kicker{font-size:21px;letter-spacing:-.04em}
}
@media (min-width:640px){
  #vip-card .vc-head,#vip-card.vipcard.vipfx-jewel .vc-head{gap:10px;padding-left:2px;padding-bottom:9px}
  #vip-card .vc-gemstar{width:30px;height:30px;flex-basis:30px}
  #vip-card .vc-cert{font-size:13px;letter-spacing:.1em}
  #vip-card.vipcard:not(.is-compact) .vc-kicker{font-size:24px;letter-spacing:-.03em}
}
@media (max-width:439.98px){
  #vip-card .vc-head,#vip-card.vipcard.vipfx-jewel .vc-head{gap:5px;padding:2px 0 8px 0}
  #vip-card .vc-gemstar{width:22px;height:22px;flex-basis:22px}
  #vip-card.vipcard,#vip-card.vipcard.vipfx-jewel{padding-left:6px;padding-right:6px}
  #vip-card .vc-cert{font-size:11px;letter-spacing:.08em}
  #vip-card.vipcard:not(.is-compact) .vc-kicker{font-size:19px;letter-spacing:-.045em}
}
@media (max-width:359.98px){
  #vip-card .vc-head,#vip-card.vipcard.vipfx-jewel .vc-head{gap:5px}
  #vip-card .vc-gemstar{width:20px;height:20px;flex-basis:20px}
  #vip-card .vc-cert{font-size:10.5px}
  #vip-card.vipcard:not(.is-compact) .vc-kicker{font-size:17px;letter-spacing:-.045em}
}
@media (max-width:339.98px){
  #vip-card .vc-cert{font-size:10px}
  #vip-card.vipcard:not(.is-compact) .vc-kicker{font-size:15.5px}
}
"""

# ---------------------------------------------------------------------
# 57) 2026-12-28: 🔔 的中ネオン通知バッジ（未確認の的中）
#   - JS（all_script.js の hitUnreadSync）が対象ボタンへ .has-hit-* を付け、内部に挿入した
#     .hit-neon-red / .hit-neon-blue を発光表示する（8タブの狭いボタンでも見切れないネオン丸ドット）。
#   - VIPルーム的中＝赤／通常バーチャルベット的中＝赤（🎫 ベット履歴 サブタブ・🎫 通常ベット ピル）／
#     フリープレイ的中＝青（🎫 ベット履歴 サブタブ・🪙 フリープレイ ピル）。両方あれば赤＋青を横並びで発光。
# ---------------------------------------------------------------------
HIT_NEON_CSS = r"""
/* ===== 57) 2026-12-28: 🔔 的中ネオン通知（未確認の的中）バッジ ===== */
.hit-neon{position:absolute;top:-3px;right:-2px;width:12px;height:12px;border-radius:50%;display:none;pointer-events:none;z-index:9}
.hit-neon-red{background:radial-gradient(circle at 34% 30%,#fff 0 16%,#ffd2da 24%,#ff3558 54%,#cf0026 100%);border:1px solid rgba(255,232,236,.95);
  box-shadow:0 0 2px #fff,0 0 5px #ff4d6a,0 0 10px #ff1744,0 0 18px rgba(255,23,68,.78);
  animation:hitNeonRedPulse 1.45s ease-in-out infinite}
.hit-neon-blue{background:radial-gradient(circle at 34% 30%,#fff 0 16%,#c9f6ff 24%,#22ddff 54%,#0078c8 100%);border:1px solid rgba(230,250,255,.95);
  box-shadow:0 0 2px #fff,0 0 5px #3fe3ff,0 0 10px #00b8ff,0 0 18px rgba(0,184,255,.82);
  animation:hitNeonBluePulse 1.45s ease-in-out infinite}
@keyframes hitNeonRedPulse{
  0%,100%{box-shadow:0 0 2px #fff,0 0 5px #ff4d6a,0 0 10px #ff1744,0 0 17px rgba(255,23,68,.72);transform:scale(1)}
  50%{box-shadow:0 0 3px #fff,0 0 8px #ff6b85,0 0 15px #ff1744,0 0 27px rgba(255,23,68,.95);transform:scale(1.08)}
}
@keyframes hitNeonBluePulse{
  0%,100%{box-shadow:0 0 2px #fff,0 0 5px #3fe3ff,0 0 10px #00b8ff,0 0 17px rgba(0,184,255,.74);transform:scale(1)}
  50%{box-shadow:0 0 3px #fff,0 0 8px #6feaff,0 0 15px #00b8ff,0 0 27px rgba(0,184,255,.95);transform:scale(1.08)}
}
.has-hit-vip > .hit-neon-red,
.has-hit-normal > .hit-neon-red,
.has-hit-free > .hit-neon-blue{display:block}
/* 赤＋青の同時表示は横並び（赤を左・青を右端） */
.has-hit-normal.has-hit-free > .hit-neon-red{right:11px}
/* ホスト側は absolute 基準 */
.rk-subtab,.rb-src-btn{position:relative}
/* 「🎫 ベット履歴」サブタブ: 右上角 */
.rk-subtab > .hit-neon{top:-3px;right:-3px}
/* 「🎫 通常ベット｜🪙 フリープレイ」ピル: ピル右上（セグメント内に収まる） */
.rb-src-btn > .hit-neon{top:-2px;right:2px;width:11px;height:11px}
@media (max-width:359.98px){
  .hit-neon{width:11px;height:11px}
  .has-hit-normal.has-hit-free > .hit-neon-red{right:10px}
}
@media (prefers-reduced-motion:reduce){
  .hit-neon-red,.hit-neon-blue{animation:none}
}
"""

# ---------------------------------------------------------------------
# 58-b) 2026-12-28: 3連単シングル: 過去日アーカイブ（_arch_auto）が .ab-mode/.vr-mode を 2列（1fr 1fr）へ
#   戻さないよう、3列・文字サイズを最終上書き（_arch_auto の後に置く）。
# ---------------------------------------------------------------------
SINGLE_TABFIX_CSS = r"""
/* ===== 58-b) 2026-12-28: 買い方3タブ（フォーメーション｜ボックス｜シングル）を過去日アーカイブでも1行3列に固定 ===== */
.ab-mode,html.is-archive .ab-mode{grid-template-columns:repeat(3,minmax(0,1fr));gap:3px}
.ab-mode-b,html.is-archive .ab-mode-b{padding:4px 2px;font-size:13px;letter-spacing:0}
.vr-mode,html.is-archive .vr-mode{grid-template-columns:repeat(3,minmax(0,1fr));gap:3px}
.vr-mode-b,html.is-archive .vr-mode-b{padding:3px 2px;font-size:12.5px;letter-spacing:0}
@media (max-width:389.98px){
  .ab-mode-b,html.is-archive .ab-mode-b{font-size:11.5px;padding:4px 1px}
  .vr-mode-b,html.is-archive .vr-mode-b{font-size:11.5px;padding:3px 1px}
}
@media (max-width:339.98px){
  .ab-mode-b,html.is-archive .ab-mode-b{font-size:10.5px}
  .vr-mode-b,html.is-archive .vr-mode-b{font-size:10.5px}
}
@media (min-width:640px){
  .ab-mode-b,html.is-archive .ab-mode-b{font-size:14.5px}
  .vr-mode-b,html.is-archive .vr-mode-b{font-size:13.5px}
}
"""

TILT_HERO_CSS = r"""
/* ===== 59) 2026-12-28: 🟢 緊急チルトR（緑パトランプ）＋スリムヒーロー＋PGcoinバーチャルベット導線 ===== */
/* --- 🟢 緊急チルトR タブ（緑ネオン・点滅＋件数バッジ） --- */
.mtab[data-maintab="tilt"] .mtab-ic{color:#34D399}
.mtab[data-maintab="tilt"].is-active .mtab-ic{color:#052e1c}
.mtab.has-tilt-badge::after{content:attr(data-tilt-count);position:absolute;top:-5px;right:1px;min-width:16px;height:16px;padding:0 4px;border-radius:999px;display:inline-flex;align-items:center;justify-content:center;font-family:var(--num);font-size:11px;font-weight:800;line-height:1;color:#02160f;background:linear-gradient(135deg,#A7F3D0,#10B981);border:1px solid #D1FAE5;box-shadow:0 0 6px rgba(16,185,129,.6);pointer-events:none}
.mtab-bar .mtab.has-tilt-badge::after{content:attr(data-tilt-count);position:absolute;top:-5px;right:-5px;left:auto;bottom:auto;min-width:18px;height:18px;margin:0;padding:0 4px;display:inline-flex;align-items:center;justify-content:center;font-family:var(--num);font-size:10.5px;font-weight:800;line-height:1;text-align:center;border-radius:999px;box-sizing:border-box;pointer-events:none;color:#02160f;background:linear-gradient(135deg,#A7F3D0,#10B981);border:1px solid #D1FAE5;box-shadow:0 0 6px rgba(16,185,129,.6)}
.mtab[data-maintab="tilt"].has-tilt-alert{animation:tiltTabPulse 1.9s ease-in-out infinite;border-color:#10B981;background:linear-gradient(180deg,rgba(4,52,34,.96),rgba(2,20,14,.97));color:#D1FAE5}
.mtab[data-maintab="tilt"].has-tilt-alert .mtab-ic{color:#6EE7B7}
.mtab[data-maintab="tilt"].has-tilt-alert.is-active{background:linear-gradient(135deg,#A7F3D0 0%,#34D399 45%,#059669 100%);color:#03130c;border-color:#D1FAE5}
.mtab[data-maintab="tilt"].has-tilt-alert.is-active .mtab-ic{color:#03130c}
@keyframes tiltTabPulse{0%,100%{box-shadow:0 0 0 1px rgba(52,211,153,.38),0 0 6px rgba(16,185,129,.3);opacity:1}50%{box-shadow:0 0 0 2px rgba(110,231,183,.95),0 0 18px rgba(16,185,129,.8);opacity:.88}}
.mtab-bar .mtab[data-maintab="tilt"].has-tilt-alert{border:1.5px solid #10B981;background:linear-gradient(180deg,#065f46 0%,#043a2a 52%,#021a12 100%);color:#D1FAE5;text-shadow:0 1px 2px rgba(0,0,0,.6);box-shadow:0 0 0 1px rgba(52,211,153,.45),0 0 12px rgba(16,185,129,.5),inset 0 1px 0 rgba(167,243,208,.3)}
.mtab-bar .mtab[data-maintab="tilt"].has-tilt-alert .mtab-ic{color:#6EE7B7}
.mtab-bar .mtab[data-maintab="tilt"].has-tilt-alert.is-active{border-color:#D1FAE5;background:linear-gradient(135deg,#34D399 0%,#10B981 48%,#047857 100%);color:#03130c;box-shadow:0 0 0 1px rgba(167,243,208,.5),0 3px 14px rgba(16,185,129,.6),inset 0 1px 0 rgba(220,255,240,.35);text-shadow:none}
.mtab-bar .mtab[data-maintab="tilt"].has-tilt-alert.is-active .mtab-ic{color:#03130c}
.mtab-bar .mtab[data-maintab="tilt"].has-tilt-alert .pl-ic{animation:plGlowGreen 1.3s ease-in-out infinite}
.mtab-bar .mtab[data-maintab="tilt"].has-tilt-alert:not(.is-active) .mtab-ic{color:#6EE7B7}
.mtab-bar .mtab-tilt .mtab-ic{font-size:.92em}
@keyframes plGlowGreen{0%,100%{filter:drop-shadow(0 0 1px rgba(16,185,129,.75))}50%{filter:drop-shadow(0 0 3px rgba(52,211,153,.98)) drop-shadow(0 0 7px rgba(110,231,183,.75))}}
@media (prefers-reduced-motion:reduce){.tilt-banner,.mtab[data-maintab="tilt"].has-tilt-alert,.mtab[data-maintab="tilt"].has-tilt-alert.is-active{animation:none}}
/* --- 緑テロップ（1タップ直行バナー） --- */
.evr-banner.tilt-banner{border:1.5px solid #10B981;background:linear-gradient(135deg,rgba(4,48,32,.98) 0%,rgba(3,28,20,.99) 46%,rgba(2,10,8,.99) 100%);color:#D1FAE5;box-shadow:0 0 0 1px rgba(52,211,153,.28),0 0 14px rgba(16,185,129,.45),inset 0 1px 0 rgba(167,243,208,.2);animation:tiltBannerPulse 1.8s ease-in-out infinite}
.evr-banner.tilt-banner[hidden]{display:none}
.evr-banner.tilt-banner .evr-banner-siren{color:#6EE7B7;filter:drop-shadow(0 0 4px rgba(16,185,129,.95))}
.evr-banner.tilt-banner .evr-banner-tx{color:#D1FAE5}
.evr-banner.tilt-banner .evr-banner-tx b{font-family:var(--num);font-size:16px;font-weight:800;color:#6EE7B7;margin:0 1px;text-shadow:0 0 8px rgba(16,185,129,.75)}
.evr-banner.tilt-banner .evr-banner-go{flex-shrink:0;display:inline-flex;align-items:center;gap:2px;padding:4px 7px;border-radius:8px;font-size:12.5px;font-weight:800;color:#03130c;background:linear-gradient(135deg,#D1FAE5 0%,#6EE7B7 45%,#10B981 100%);border:1px solid #A7F3D0;box-shadow:0 2px 10px rgba(16,185,129,.45);white-space:nowrap}
.evr-banner.tilt-banner .evr-banner-go i{font-style:normal;font-family:var(--num)}
.evr-banner.tilt-banner .pl-ic{animation:plGlowGreen 1.3s ease-in-out infinite}
@keyframes tiltBannerPulse{0%,100%{opacity:1;box-shadow:0 0 0 1px rgba(52,211,153,.28),0 0 10px rgba(16,185,129,.38),inset 0 1px 0 rgba(167,243,208,.2)}50%{opacity:.88;box-shadow:0 0 0 2px rgba(110,231,183,.9),0 0 24px rgba(16,185,129,.8),inset 0 1px 0 rgba(210,255,235,.32)}}
#tilt-banner{margin-top:9px}
@media (max-width:389.98px){.evr-banner.tilt-banner{font-size:12px}.evr-banner.tilt-banner .evr-banner-tx b{font-size:14px}.evr-banner.tilt-banner .evr-banner-go{font-size:12px;padding:4px 6px}}
/* --- 緊急チルトR パネル（緑アクセント） --- */
#panel-tilt .evr-head{border-color:rgba(16,185,129,.5)}
#panel-tilt .evr-title{color:#D1FAE5}
#panel-tilt .evr-siren{color:#6EE7B7}
#panel-tilt .evr-live{background:linear-gradient(135deg,#059669,#10B981);border-color:#A7F3D0;color:#02160f}
#panel-tilt .tilt-dot{background:#10B981;box-shadow:0 0 8px rgba(16,185,129,.9)}
#panel-tilt .tilt-grp-open .evr-grp-h{color:#6EE7B7}
#panel-tilt .tilt-grp-open .evr-grp-h b{color:#6EE7B7}
#panel-tilt .evr-card{border-color:rgba(16,185,129,.6)}
#panel-tilt .evr-card.is-closed{border-color:rgba(120,150,140,.3)}
#panel-tilt .evr-no{background:linear-gradient(135deg,#059669,#34D399);color:#02160f}
#panel-tilt .evr-cd{border-color:rgba(52,211,153,.6);background:linear-gradient(135deg,rgba(4,44,30,.92),rgba(2,18,14,.92));color:#A7F3D0;box-shadow:0 0 8px rgba(16,185,129,.3)}
.tilt-tags{display:flex;flex-wrap:wrap;gap:4px 5px;margin:5px 0 4px}
.tilt-tag{display:inline-flex;align-items:center;gap:2px;padding:2px 8px 2px 4px;border-radius:999px;border:1px solid rgba(52,211,153,.6);background:linear-gradient(180deg,rgba(4,44,30,.95),rgba(2,18,14,.96));color:#D1FAE5;font-size:12px;font-weight:800;line-height:1.4;white-space:nowrap}
.tilt-tag .tb{width:22px;height:22px;border-radius:6px;font-size:13px;margin-right:2px}
.tilt-tag b{font-family:var(--num);font-size:14px;color:#6EE7B7;margin:0 1px}
.tilt-tag em{font-style:normal;font-size:10.5px;font-weight:800;color:#A7F3D0;margin-left:3px}
.tilt-tag small{font-family:var(--num);font-size:10px;color:#9FB8AC;margin-left:3px;font-weight:700}
.tilt-tag.is-hot{border-color:#FDE68A;background:linear-gradient(180deg,rgba(64,40,8,.95),rgba(24,14,4,.96));color:#FFEDB0;box-shadow:0 0 10px rgba(251,191,36,.35)}
.tilt-tag.is-hot b{color:#FCD34D}
.tilt-hot{display:inline-flex;align-items:center;gap:2px;margin-left:4px;padding:1px 7px;border-radius:999px;font-size:11px;font-weight:800;color:#2a1002;background:linear-gradient(135deg,#FFE08A 0%,#FF9E3D 55%,#FF5A3C 100%);border:1px solid #FFF0C2;box-shadow:0 0 10px rgba(255,120,60,.55);white-space:nowrap}
.tilt-res{display:flex;flex-wrap:wrap;align-items:center;gap:3px 6px;margin:1px 0 6px;font-size:11.5px;font-weight:700;color:#BFE8D6}
.tilt-res .tb{width:20px;height:20px;border-radius:5px;font-size:12px}
.tilt-res .is-hit{color:#6EE7B7;font-weight:800}
.tilt-res .is-miss{color:#9CA3AF;font-weight:800}
#panel-tilt .evr-btn.tilt-gobtn{background:linear-gradient(135deg,#047857 0%,#10B981 55%,#34D399 100%);color:#02160f;border-color:#A7F3D0}
#panel-tilt .evr-btn.tilt-betbtn{background:linear-gradient(135deg,#FFF6D8 0%,#F5D77F 45%,#D4AF37 100%);color:#1b1404;border-color:#fff3c4}
.tilt-about{border-color:rgba(16,185,129,.3);background:rgba(6,22,16,.72)}
#tilt,#panel-tilt{--tilt-b:#10B981}
#tilt{border-color:rgba(16,185,129,.6);background:radial-gradient(120% 100% at 50% -25%,rgba(16,185,129,.24),rgba(16,185,129,0) 62%),linear-gradient(180deg,rgba(4,24,17,.94),rgba(8,10,12,.98));box-shadow:0 10px 26px rgba(0,0,0,.42),inset 0 1px 0 rgba(167,243,208,.16)}
#tilt .evr-siren{color:#052e1c;background:linear-gradient(160deg,#34D399,#047857);box-shadow:0 0 0 1px rgba(167,243,208,.45),0 3px 12px rgba(16,185,129,.5)}
#tilt .evr-title{color:#D1FAE5;text-shadow:0 0 14px rgba(16,185,129,.55),0 1px 0 rgba(0,0,0,.6)}
#tilt .evr-kicker{color:#A7F3D0}
#tilt .evr-card{background:linear-gradient(180deg,rgba(4,26,19,.9),rgba(10,12,14,.96));border-color:rgba(16,185,129,.45)}
#tilt .evr-none .ic{color:#6EE7B7}
#tilt .evr-grp-hist .evr-grp-h{color:#9FB8AC}
#panel-tilt .evr-hist-btn{border-color:rgba(16,185,129,.5);background:linear-gradient(180deg,rgba(4,30,22,.94),rgba(8,12,12,.97));color:#D1FAE5}
#panel-tilt .evr-hist-btn .evr-hist-ic .ic{color:#6EE7B7}
#panel-tilt .evr-hist-btn .evr-hist-t b{color:#6EE7B7}
#panel-tilt .evr-hist-tri{color:#6EE7B7}
#panel-tilt .evr-hist-btn.is-open{border-color:rgba(110,231,183,.8);background:linear-gradient(180deg,rgba(6,44,32,.96),rgba(8,14,14,.98))}
/* レース一覧・出走表の小さな緑バッジ */
.tilt-mini{display:inline-flex;align-items:center;gap:2px;padding:0 6px;border-radius:999px;font-size:10px;font-weight:800;line-height:1.65;color:#02160f;background:linear-gradient(135deg,#A7F3D0,#34D399);border:1px solid #D1FAE5;white-space:nowrap;vertical-align:middle;letter-spacing:0;box-shadow:0 0 6px rgba(16,185,129,.45)}
.tilt-mini.is-hot{background:linear-gradient(135deg,#FFE08A,#FF9E3D 60%,#FF5A3C);border-color:#FFF0C2;color:#2a1002;box-shadow:0 0 6px rgba(255,120,60,.5)}
.rc-head h3 .tilt-mini{margin-left:4px;font-size:10.5px}
.rc-xinfo.is-tilt{border-color:#10B981;color:#A7F3D0}
.r12-tiltdot{position:absolute;top:2px;right:2px;width:7px;height:7px;border-radius:50%;background:radial-gradient(circle at 35% 30%,#D1FAE5 0 25%,#34D399 55%,#059669 100%);box-shadow:0 0 5px rgba(16,185,129,.9);pointer-events:none}
.r12-tiltdot.is-hot{background:radial-gradient(circle at 35% 30%,#FFF3C4 0 25%,#FBBF24 55%,#EA580C 100%);box-shadow:0 0 6px rgba(251,146,60,.95)}
.rpill{position:relative}
.rp-tilt{position:absolute;top:3px;right:4px;font-size:9px;line-height:1.5;padding:0 4px}
/* --- スリムヒーロー（1画面目にヘッダー→ヒーロー→8タブ→本編を収める） --- */
.hero.hero-slim,html.is-archive .hero.hero-slim{padding:8px 0 9px;min-height:0}
.hero.hero-slim .hero-seal,html.is-archive .hero.hero-slim .hero-seal{display:none}
.hero.hero-slim .hero-brand,html.is-archive .hero.hero-slim .hero-brand{display:none}
.hero.hero-slim .hero-sub,html.is-archive .hero.hero-slim .hero-sub{display:none}
.hero.hero-slim .hero-chips,html.is-archive .hero.hero-slim .hero-chips{display:none}
.hero.hero-slim .hero-topr,html.is-archive .hero.hero-slim .hero-topr{position:absolute;right:0;top:1px;display:flex;flex-direction:row;align-items:center;gap:4px;z-index:5}
.hero.hero-slim .hero-topr .pv-counter,html.is-archive .hero.hero-slim .hero-topr .pv-counter{padding:1px 7px 1px 6px}
.hero.hero-slim .hero-topr .pv-cell,html.is-archive .hero.hero-slim .hero-topr .pv-cell{min-width:38px}
.hero.hero-slim .hero-topr .pv-v,html.is-archive .hero.hero-slim .hero-topr .pv-v{font-size:13px}
.hero.hero-slim .hero-topr .pv-k,html.is-archive .hero.hero-slim .hero-topr .pv-k{font-size:6.5px}
.hero.hero-slim .hero-topr .pv-bar,html.is-archive .hero.hero-slim .hero-topr .pv-bar{margin:1px 4px}
.hero.hero-slim .hero-topr .rfr-tag-hero,html.is-archive .hero.hero-slim .hero-topr .rfr-tag-hero{position:static;right:auto;top:auto;width:auto;height:22px;min-height:0;padding:0 9px;font-size:10px;gap:2px;display:inline-flex;align-items:center;justify-content:center}
.hero.hero-slim .hero-eyebrow,html.is-archive .hero.hero-slim .hero-eyebrow{padding-right:0;min-height:23px;display:flex;align-items:center;gap:6px;line-height:1.1}
.hero.hero-slim .hero-eyebrow #hero-date,html.is-archive .hero.hero-slim .hero-eyebrow #hero-date{font-size:15px;letter-spacing:.06em;line-height:1.1}
.hero.hero-slim .hero-title-row,html.is-archive .hero.hero-slim .hero-title-row{margin-top:2px;gap:6px}
.hero.hero-slim .hero-title-row h1,html.is-archive .hero.hero-slim .hero-title-row h1{max-width:100%;font-size:clamp(18px,5.9vw,25px);line-height:1.18;letter-spacing:.02em}
.hero.hero-slim .hero-vbet{margin-top:7px;position:relative;padding:6px 9px 7px;border-radius:12px;border:1px solid rgba(245,215,127,.55);background:linear-gradient(135deg,rgba(26,22,10,.92) 0%,rgba(12,11,8,.94) 55%,rgba(8,8,10,.95) 100%);box-shadow:0 4px 16px rgba(0,0,0,.45),inset 0 1px 0 rgba(255,240,190,.18)}
.hero.hero-slim .hero-vbet::before{content:"";position:absolute;left:12px;right:12px;top:0;height:1px;background:linear-gradient(90deg,transparent,#F7E6AE 50%,transparent);opacity:.75}
.hv-head{display:flex;align-items:center;gap:5px;min-width:0}
.hv-coin{font-size:15px;line-height:1;flex:0 0 auto;filter:drop-shadow(0 0 5px rgba(245,200,90,.6))}
.hv-title{font-size:13.5px;font-weight:800;letter-spacing:.01em;color:#FFE9A8;white-space:nowrap;text-shadow:0 1px 6px rgba(0,0,0,.7)}
.hv-ts{color:#FFF7DE}
.hv-bal{display:inline-flex;align-items:baseline;gap:2px;white-space:nowrap}
.hv-bk{font-size:9px;color:#CBBE9A}
.hv-bal b{font-family:var(--num);font-size:12px;font-weight:800;color:#FFE08A}
.hv-bal small{font-size:8px;color:#CBBE9A}
.hv-mission{margin:2px 0 0;font-size:10.5px;line-height:1.4;color:#EDE3C8;letter-spacing:.01em}
.hv-info{margin:2px 0 0;display:flex;align-items:baseline;gap:7px;min-width:0;white-space:nowrap}
.hv-note{font-size:9.5px;line-height:1.3;color:#D9BE74;font-weight:700;overflow:hidden;text-overflow:ellipsis;min-width:0}
.hv-go{display:flex;align-items:center;justify-content:center;gap:4px;width:100%;height:31px;margin-top:4px;border-radius:9px;border:1.5px solid #FFF3BE;font-family:var(--sans);font-size:12.5px;font-weight:800;letter-spacing:.02em;color:#1E1303;background:linear-gradient(135deg,#FFF6D8 0%,#F5D77F 38%,#D4AF37 68%,#F7E3A1 100%);box-shadow:0 3px 12px rgba(212,175,55,.4),inset 0 1px 0 rgba(255,255,255,.7);cursor:pointer;touch-action:manipulation}
.hv-go i{font-style:normal;font-family:var(--num);font-size:13px}
.hv-go:active{transform:scale(.985)}
.hv-sub{display:flex;align-items:center;justify-content:center;gap:4px;width:100%;height:28px;margin-top:4px;border-radius:9px;border:1.5px solid rgba(245,215,127,.78);font-family:var(--sans);font-size:11.5px;font-weight:800;letter-spacing:.02em;color:#FFE9A8;background:linear-gradient(180deg,rgba(56,46,18,.94) 0%,rgba(24,19,9,.96) 52%,rgba(14,12,8,.97) 100%);box-shadow:inset 0 1px 0 rgba(255,240,190,.3),0 2px 8px rgba(0,0,0,.35);cursor:pointer;touch-action:manipulation}
.hv-sub i{font-style:normal;font-family:var(--num);font-size:12px}
.hv-sub .hv-sub-ic{font-size:12px;line-height:1}
.hv-sub:active{transform:scale(.985)}
@media (max-width:359.98px){.hv-title{font-size:12.5px}.hv-go{font-size:11.5px}.hv-note{font-size:9px}}
/* VIPカードは収支・順位タブ先頭へ移設（余白調整） */
#panel-rank #viptop{margin-top:0;margin-bottom:10px}
/* ヘッダー右上：「名前を登録」ボタン風ピル（未設定）／設定済みは名前＋✎ */
.topbar-nick.is-unset{padding:3px 11px 3px 8px;border-radius:999px;border:1.5px solid #F5D77F;background:linear-gradient(180deg,rgba(62,50,18,.96) 0%,rgba(26,21,10,.98) 55%,rgba(14,11,6,.98) 100%);box-shadow:inset 0 1px 0 rgba(255,240,190,.35),0 0 0 1px rgba(90,62,8,.85),0 2px 10px rgba(0,0,0,.45),0 0 10px rgba(245,215,127,.22);color:#FFE9A8}
.topbar-nick.is-unset::before{content:"";flex:0 0 auto;width:12px;height:12px;margin-right:3px;background:#FFE08A;-webkit-mask:url('data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="black" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M4 20l4.2-1 10.4-10.4a2.1 2.1 0 0 0-3-3L5.2 16 4 20z"/><path d="M14.5 6.5l3 3"/></svg>') center/contain no-repeat;mask:url('data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="black" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M4 20l4.2-1 10.4-10.4a2.1 2.1 0 0 0-3-3L5.2 16 4 20z"/><path d="M14.5 6.5l3 3"/></svg>') center/contain no-repeat}
.topbar-nick.is-unset .tbn-p{display:none}
.topbar-nick.is-unset b{color:#FFE9A8;font-weight:800;font-size:12.5px}
.topbar-nick.is-unset:active{transform:scale(.97)}
.topbar-nick.is-vip::after,.topbar-nick.is-gold::after,.topbar-nick.is-platinum::after,.topbar-nick.is-diamond::after{content:"";flex:0 0 auto;width:10px;height:10px;margin-left:2px;opacity:.85;background:currentColor;-webkit-mask:url('data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="black" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M4 20l4.2-1 10.4-10.4a2.1 2.1 0 0 0-3-3L5.2 16 4 20z"/><path d="M14.5 6.5l3 3"/></svg>') center/contain no-repeat;mask:url('data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="black" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M4 20l4.2-1 10.4-10.4a2.1 2.1 0 0 0-3-3L5.2 16 4 20z"/><path d="M14.5 6.5l3 3"/></svg>') center/contain no-repeat}
"""

HERO_LUX_CSS = r"""
/* ===== 60) 2026-12-29: スリムヒーロー豪華純金ブラッシュアップ（黒×純金フレーム＋金箔ペガサス紋章＋ラグジュアリーカード） ===== */
/* --- ヒーロー外枠: 黒シルク×純金の光沢・放射グロー・微細斜線・金箔ダブルフレーム --- */
.hero.hero-slim,html.is-archive .hero.hero-slim{padding:8px 0 9px;min-height:0;border-bottom:1px solid rgba(247,226,160,.62);box-shadow:inset 0 -1px 0 rgba(90,62,8,.85),inset 0 -18px 26px -20px rgba(212,175,55,.42),0 5px 16px rgba(0,0,0,.55)}
.hero.hero-slim::before,html.is-archive .hero.hero-slim::before{height:2px;background:linear-gradient(90deg,rgba(249,231,173,0) 0%,rgba(249,231,173,.62) 12%,#FFF3C4 32%,#F7D77A 50%,#FFF3C4 68%,rgba(249,231,173,.62) 88%,rgba(249,231,173,0) 100%);box-shadow:0 0 12px rgba(245,200,90,.6)}
.hero.hero-slim::after,html.is-archive .hero.hero-slim::after{background:
  radial-gradient(64% 44% at 42% 27%,rgba(4,5,9,.58) 0%,rgba(4,5,9,.24) 58%,transparent 82%),
  radial-gradient(50% 80% at 100% -24%,rgba(255,222,120,.30) 0%,rgba(212,175,55,.10) 42%,transparent 68%),
  radial-gradient(48% 80% at 0% 112%,rgba(212,175,55,.18) 0%,transparent 62%),
  linear-gradient(112deg,transparent 0%,rgba(255,236,170,.04) 30%,rgba(255,244,205,.13) 43%,rgba(255,232,160,.04) 52%,transparent 66%),
  repeating-linear-gradient(114deg,rgba(247,226,160,.065) 0 1px,transparent 1px 7px)}
.hero.hero-slim .hero-bg::after{background:linear-gradient(90deg,rgba(7,8,12,.94) 0%,rgba(8,10,15,.82) 44%,rgba(9,11,16,.40) 74%,rgba(9,11,16,.50) 100%),linear-gradient(180deg,rgba(6,7,11,.42) 0%,rgba(7,8,12,0) 34%,rgba(7,8,12,.66) 100%)}
html.is-archive .hero.hero-slim .hero-bg::after{background:linear-gradient(90deg,rgba(7,13,24,.95) 0%,rgba(8,16,30,.84) 44%,rgba(9,18,34,.42) 74%,rgba(9,18,34,.52) 100%),linear-gradient(180deg,rgba(7,13,24,.46) 0%,rgba(7,13,24,0) 34%,rgba(7,13,24,.70) 100%)}
.hero.hero-slim .hero-in,html.is-archive .hero.hero-slim .hero-in{z-index:3}
.hero-lux-frame{position:absolute;inset:5px 6px 4px;z-index:2;pointer-events:none;border-radius:7px}
.hero-lux-frame::before{content:"";position:absolute;inset:0;border-radius:7px;padding:1px;
  background:linear-gradient(135deg,rgba(255,246,214,.9) 0%,rgba(212,175,55,.55) 15%,rgba(120,88,20,.28) 33%,rgba(247,214,122,.78) 50%,rgba(120,88,20,.28) 67%,rgba(212,175,55,.6) 84%,rgba(255,246,214,.86) 100%);
  -webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;
  mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);mask-composite:exclude;
  filter:drop-shadow(0 0 2px rgba(245,200,90,.4))}
.hero-lux-frame::after{content:"";position:absolute;inset:3px;border-radius:4px;border:.6px solid rgba(247,230,174,.32);box-shadow:inset 0 0 14px rgba(212,175,55,.10)}
.hero-lux-frame .hlc{position:absolute;display:block;width:15px;height:15px;filter:drop-shadow(0 0 3px rgba(245,200,90,.8))}
.hero-lux-frame .hlc::before{content:"";position:absolute;inset:0;border:0 solid #FFE9A8}
.hero-lux-frame .hlc::after{content:"";position:absolute;width:4px;height:4px;background:linear-gradient(135deg,#FFF8DC,#D4AF37);transform:rotate(45deg);box-shadow:0 0 4px rgba(255,230,150,.9)}
.hero-lux-frame .hlc-tl{left:-2px;top:-2px}.hero-lux-frame .hlc-tl::before{border-left-width:2px;border-top-width:2px;border-top-left-radius:5px}.hero-lux-frame .hlc-tl::after{left:-3px;top:-3px}
.hero-lux-frame .hlc-tr{right:-2px;top:-2px}.hero-lux-frame .hlc-tr::before{border-right-width:2px;border-top-width:2px;border-top-right-radius:5px}.hero-lux-frame .hlc-tr::after{right:-3px;top:-3px}
.hero-lux-frame .hlc-bl{left:-2px;bottom:-2px}.hero-lux-frame .hlc-bl::before{border-left-width:2px;border-bottom-width:2px;border-bottom-left-radius:5px}.hero-lux-frame .hlc-bl::after{left:-3px;bottom:-3px}
.hero-lux-frame .hlc-br{right:-2px;bottom:-2px}.hero-lux-frame .hlc-br::before{border-right-width:2px;border-bottom-width:2px;border-bottom-right-radius:5px}.hero-lux-frame .hlc-br::after{right:-3px;bottom:-3px}
/* --- 見出し: 純金グラデ文字＋立体シャドウ＋右横に金箔ペガサス紋章メダル --- */
.hero.hero-slim .hero-title-row,html.is-archive .hero.hero-slim .hero-title-row{gap:6px}
.hero.hero-slim .hero-title-row h1,html.is-archive .hero.hero-slim .hero-title-row h1{font-size:clamp(17.5px,5.6vw,24px)}
.hero.hero-slim .hero-title-row h1 .h1-seg{background:linear-gradient(180deg,#FFFDF2 0%,#FFF6D0 18%,#F9E08A 40%,#D9A93C 58%,#A9761B 70%,#F2D375 84%,#8C6210 100%);-webkit-background-clip:text;background-clip:text;color:transparent;-webkit-text-fill-color:transparent;
  filter:drop-shadow(0 1px 0 rgba(92,62,10,.95)) drop-shadow(0 2px 0 rgba(46,30,4,.9)) drop-shadow(0 0 1px rgba(20,12,0,.95)) drop-shadow(0 4px 7px rgba(0,0,0,.85)) drop-shadow(0 0 12px rgba(245,200,90,.35))}
.hero-lux-crest{flex:0 0 auto;display:block;position:relative;width:34px;height:34px;margin-top:5px;border-radius:50%;border:1.5px solid transparent;overflow:hidden;box-sizing:border-box;
  background:radial-gradient(circle at 50% 42%,#2c2412 0%,#151008 56%,#070604 100%) padding-box,conic-gradient(from 210deg,#FFF6D2 0%,#D4AF37 18%,#7a5a12 36%,#F7E3A1 52%,#B8860B 70%,#FFF3C4 86%,#D4AF37 100%) border-box;
  box-shadow:0 2px 7px rgba(0,0,0,.65),0 0 10px rgba(245,200,90,.42),inset 0 1px 1px rgba(255,240,190,.3)}
.hero-lux-crest img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block;filter:saturate(1.12) contrast(1.08) brightness(1.08)}
/* --- バーチャルベットカード: 漆黒ラッカー×純金ダブルライン×光沢のラグジュアリー仕様 --- */
.hero.hero-slim .hero-vbet,html.is-archive .hero.hero-slim .hero-vbet{margin-top:7px;padding:6px 9px 7px;border-radius:13px;border:1.5px solid transparent;
  background:
    linear-gradient(180deg,rgba(255,238,180,.14) 0%,rgba(255,238,180,0) 18%) padding-box,
    radial-gradient(120% 160% at 100% 0%,rgba(255,214,110,.20) 0%,rgba(212,175,55,.06) 36%,transparent 62%) padding-box,
    radial-gradient(90% 120% at 0% 100%,rgba(212,175,55,.16) 0%,transparent 58%) padding-box,
    repeating-linear-gradient(115deg,rgba(247,226,160,.055) 0 1px,transparent 1px 8px) padding-box,
    linear-gradient(135deg,#1b1509 0%,#0e0b07 40%,#161109 56%,#090807 100%) padding-box,
    linear-gradient(135deg,#FFF8DC 0%,#D4AF37 14%,#6e5312 32%,#F7E3A1 50%,#B8860B 68%,#6e5312 84%,#FFF3C4 100%) border-box;
  box-shadow:inset 0 1px 0 rgba(255,246,214,.32),inset 0 0 0 1px rgba(255,240,190,.10),inset 0 -16px 22px -16px rgba(212,175,55,.3),0 6px 18px rgba(0,0,0,.55),0 0 16px rgba(212,175,55,.16)}
.hero.hero-slim .hero-vbet::before{left:18%;right:18%;top:0;height:1.5px;background:linear-gradient(90deg,transparent,#FFF3C4 30%,#FFFDF4 50%,#FFF3C4 70%,transparent);opacity:.9}
.hero.hero-slim .hero-vbet::after{content:"";position:absolute;inset:4px;border-radius:9px;pointer-events:none;opacity:.6;
  background:
    linear-gradient(#F7E3A1,#F7E3A1) left top/11px 1px no-repeat,linear-gradient(#F7E3A1,#F7E3A1) left top/1px 11px no-repeat,
    linear-gradient(#F7E3A1,#F7E3A1) right top/11px 1px no-repeat,linear-gradient(#F7E3A1,#F7E3A1) right top/1px 11px no-repeat,
    linear-gradient(#F7E3A1,#F7E3A1) left bottom/11px 1px no-repeat,linear-gradient(#F7E3A1,#F7E3A1) left bottom/1px 11px no-repeat,
    linear-gradient(#F7E3A1,#F7E3A1) right bottom/11px 1px no-repeat,linear-gradient(#F7E3A1,#F7E3A1) right bottom/1px 11px no-repeat}
.hv-head{align-items:center;gap:5px}
.hv-head::after{content:"";flex:1 1 auto;height:1px;margin-left:5px;background:linear-gradient(90deg,rgba(247,227,161,.7),rgba(247,227,161,0))}
.hv-coin{display:inline-flex;align-items:center;justify-content:center;flex:0 0 auto;width:22px;height:22px;border-radius:50%;font-size:13px;line-height:1;
  background:radial-gradient(circle at 38% 30%,#FFF6D2 0%,#F5D77F 42%,#B8860B 100%);border:1px solid #FFF3BE;box-shadow:0 0 0 1px rgba(90,62,8,.9),0 2px 5px rgba(0,0,0,.5),0 0 8px rgba(245,200,90,.55),inset 0 1px 1px rgba(255,255,255,.85)}
.hv-title{font-size:13.5px;font-weight:800;letter-spacing:.01em;white-space:nowrap;background:linear-gradient(180deg,#FFFCEB 0%,#FFEFA8 32%,#E7BC52 62%,#C18E26 80%,#F7E3A0 100%);-webkit-background-clip:text;background-clip:text;color:transparent;-webkit-text-fill-color:transparent;filter:drop-shadow(0 1px 1px rgba(0,0,0,.85)) drop-shadow(0 0 6px rgba(245,200,90,.25))}
.hv-ts{background:linear-gradient(180deg,#FFFFFF 0%,#FFF8E1 45%,#F1D88E 100%);-webkit-background-clip:text;background-clip:text;color:transparent;-webkit-text-fill-color:transparent}
.hv-mission{margin:2px 0 0;font-size:11px;line-height:1.38;letter-spacing:.01em;color:#E6DCC2}
.hv-mission .hv-m1{display:block;color:#FFE9A8;font-weight:700;text-shadow:0 1px 4px rgba(0,0,0,.7)}
.hv-mission .hv-m2{display:block;color:#E6DCC2}
.hv-info{gap:5px}
.hv-dot{color:#C9A64A;font-size:9px;line-height:1;opacity:.9}
.hv-bal b{font-family:var(--num);font-size:12.5px;font-weight:800;letter-spacing:.01em;background:linear-gradient(180deg,#FFF8E1 0%,#F7DF95 45%,#D9AE45 78%,#F3DD97 100%);-webkit-background-clip:text;background-clip:text;color:transparent;-webkit-text-fill-color:transparent;filter:drop-shadow(0 1px 2px rgba(0,0,0,.7))}
.hv-go{height:31px;margin-top:4px;border-radius:9px;border:1.5px solid #FFF8DC;color:#1E1303;text-shadow:0 1px 0 rgba(255,246,214,.55);
  background:linear-gradient(180deg,rgba(255,255,255,.62) 0%,rgba(255,255,255,.10) 42%,rgba(255,255,255,0) 56%),linear-gradient(180deg,#FFF2C2 0%,#F8DB82 28%,#DDAF42 60%,#B9871A 82%,#E9C765 100%);
  box-shadow:0 0 0 1px rgba(90,62,8,.9),0 4px 14px rgba(212,175,55,.45),0 0 14px rgba(255,220,120,.28),inset 0 1px 0 rgba(255,255,255,.85),inset 0 -3px 4px rgba(110,72,8,.45)}
.hv-sub{height:28px;margin-top:4px;border-radius:9px;border:1px solid transparent;color:#FFE9A8;
  background:linear-gradient(180deg,rgba(58,46,18,.96) 0%,rgba(26,20,9,.97) 52%,rgba(12,10,7,.98) 100%) padding-box,linear-gradient(135deg,#FFF3C4 0%,#D4AF37 22%,#5c450e 46%,#F7E3A1 68%,#B8860B 86%,#FFF3C4 100%) border-box;
  box-shadow:inset 0 1px 0 rgba(255,240,190,.35),0 2px 8px rgba(0,0,0,.4),0 0 10px rgba(212,175,55,.12)}
@media (max-width:359.98px){.hv-coin{width:20px;height:20px;font-size:12px}.hv-title{font-size:12px}.hv-mission{font-size:10.2px}.hv-go{font-size:11.5px}.hv-sub{font-size:10.5px}.hv-note{font-size:9px}.hero-lux-crest{width:28px;height:28px;margin-top:4px}.hero-lux-frame{inset:4px 5px 3px}}
@media (min-width:560px){.hero.hero-slim .hero-title-row,html.is-archive .hero.hero-slim .hero-title-row{justify-content:flex-start;gap:14px}}
html.is-archive .hero-lux-frame,html.is-archive .hero-lux-crest{filter:hue-rotate(178deg) saturate(.6)}
"""

VIP_ADMIN_CSS = r"""
/* ===== 53) 2026-12-29: VIPルーム 管理人ペガサス公式予想（専用マーク・一番上に📌固定） ===== */
.vr-card.is-admin{border:1.5px solid transparent;border-radius:16px;
  background:
    radial-gradient(130% 100% at 0% 0%,rgba(90,150,255,.10),transparent 55%) padding-box,
    linear-gradient(180deg,rgba(17,20,31,.98),rgba(6,8,13,.99)) padding-box,
    linear-gradient(120deg,#FFF6D8 0%,#E6C766 22%,#3b78d8 48%,#F9E7AD 74%,#D4AF37 100%) border-box;
  box-shadow:0 0 0 1px rgba(245,215,127,.2),0 0 26px rgba(245,200,90,.26),0 12px 28px rgba(0,0,0,.5),inset 0 1px 0 rgba(255,255,255,.14)}
.vr-card.is-admin::after{content:"";position:absolute;left:0;right:0;top:0;height:3px;pointer-events:none;
  background:linear-gradient(90deg,#FFF6D8,#D4AF37 28%,#4c8eee 50%,#D4AF37 72%,#FFF6D8);opacity:.92}
.vr-card.is-admin.is-hit{border:1.5px solid transparent;
  background:linear-gradient(180deg,rgba(60,46,15,.97),rgba(12,11,8,.985)) padding-box,linear-gradient(120deg,#FFF6D8 0%,#E6C766 24%,#3b78d8 48%,#F9E7AD 72%,#D4AF37 100%) border-box;
  box-shadow:0 0 0 1px rgba(245,215,127,.3),0 0 28px rgba(245,200,90,.5),0 12px 28px rgba(0,0,0,.45),inset 0 1px 0 rgba(255,255,255,.22)}
.vr-badge-admin{display:inline-flex;align-items:center;gap:4px;padding:1px 9px 1px 2px;border-radius:999px;border:1px solid #FFF3C4;
  color:#1a1405;font-weight:800;font-size:12px;letter-spacing:.05em;line-height:1.7;
  background:linear-gradient(115deg,#FFF8DC 0%,#F7E3A1 22%,#D4AF37 48%,#FFF0BC 66%,#CDA637 86%,#F9E7AD 100%);
  box-shadow:0 0 12px rgba(245,215,127,.6),inset 0 1px 0 rgba(255,255,255,.85)}
.vr-admin-crest{width:20px;height:20px;border-radius:50%;object-fit:cover;flex-shrink:0;background:#0b0d14;
  box-shadow:0 0 0 1px #8a6d1f,0 0 7px rgba(245,215,127,.85)}
.vr-badge-admin-en{font-family:var(--num);font-size:10.5px;letter-spacing:.1em;font-weight:800;color:#5a4208}
.vr-nick-admin{font-family:var(--serif);font-size:14px;font-weight:800;letter-spacing:.02em;line-height:1.45;
  background:linear-gradient(180deg,#FFFDF2 0%,#F7E3A1 55%,#CDA637 100%);-webkit-background-clip:text;background-clip:text;color:transparent;-webkit-text-fill-color:transparent;filter:drop-shadow(0 1px 1px rgba(0,0,0,.7))}
.vr-admin-pin{margin-left:auto;display:inline-flex;align-items:center;gap:2px;padding:1px 8px;border-radius:999px;font-size:11.5px;font-weight:800;letter-spacing:.03em;line-height:1.7;color:#FFF3C4;border:1px solid rgba(245,215,127,.68);
  background:linear-gradient(180deg,rgba(64,50,18,.96),rgba(16,13,6,.98));white-space:nowrap;box-shadow:0 0 10px rgba(245,200,90,.25),inset 0 1px 0 rgba(255,240,184,.2)}
.vr-admin-sub{margin:-2px 0 6px;font-size:11.5px;color:#C9C3B2;letter-spacing:.02em;line-height:1.5;position:relative;z-index:1}
.vr-admin-rows{display:flex;flex-direction:column;gap:5px;padding:7px 8px;border-radius:10px;border:1px solid rgba(245,215,127,.3);background:rgba(0,0,0,.3);margin-bottom:6px;position:relative;z-index:1}
.vr-admin-row{display:flex;align-items:center;gap:5px;min-width:0;flex-wrap:wrap}
.vr-admin-row .vr-fpos{flex:0 0 auto;padding:0 7px;border-radius:6px;line-height:1.55;font-size:12px;font-weight:800;letter-spacing:.04em}
.vr-admin-row.is-main .vr-fpos{color:#1b1404;background:linear-gradient(135deg,#F9E7AD,#D4AF37);box-shadow:0 2px 6px rgba(212,175,55,.3)}
.vr-admin-row.is-hole .vr-fpos{color:#fff;background:linear-gradient(135deg,#FF7A88,#D92B3E);box-shadow:0 2px 6px rgba(217,43,62,.3)}
.vr-admin-cmbs{display:flex;flex-wrap:wrap;gap:4px 5px;min-width:0}
.vr-admin-row .vr-fcnt{margin-left:auto}
.vr-card.is-admin .vr-cmb{border-color:rgba(245,215,127,.32);background:rgba(0,0,0,.3)}
.vr-card.is-admin .vr-reactrow{margin-top:1px}
@media (max-width:359.98px){.vr-nick-admin{font-size:12.5px}.vr-admin-sub{font-size:10.5px}}
"""
RELIABILITY_CSS = r"""
/* ===== 61) 2026-12-29: 信頼性向上5点改善（鮮度の相対時間・期待度の根拠・検索・運営表記・入れ子ボタン解消） ===== */
/* --- 緊急3タブ: 最終チェック時刻の横の「（◯分前に確認）」 --- */
.evr-ago{color:#FFE9A8;font-weight:700;letter-spacing:.01em}
html.is-archive .evr-ago{color:#dce9fb}
/* --- 期待度の根拠の一言注記（ピックアップパネル／レースカード） --- */
.pk-basis{margin:7px 0 0;padding:6px 9px;border-radius:9px;border:1px solid rgba(245,215,127,.3);background:rgba(20,16,10,.72);font-size:12px;line-height:1.65;color:#E6DCC2}
.pk-basis .ic{width:1.05em;height:1.05em;color:var(--gold-hi);vertical-align:-.14em}
.pk-basis b{color:var(--gold-pale)}
.rc-basis{margin:5px 0 0;padding:5px 8px;border-radius:8px;border:1px solid rgba(245,215,127,.26);background:rgba(20,16,10,.6);font-size:12px;line-height:1.6;color:#E6DCC2}
.rc-basis .ic{width:1.05em;height:1.05em;margin-right:2px;color:var(--gold-hi);vertical-align:-.14em}
.rc-basis b{color:var(--gold-pale)}
html.is-archive .pk-basis,html.is-archive .rc-basis{border-color:rgba(160,200,240,.3);background:rgba(9,18,34,.6);color:#dce9fb}
html.is-archive .pk-basis b,html.is-archive .rc-basis b{color:#eaf3ff}
/* --- ピックアップ行: 入れ子ボタン解消（行全体は透明ボタン .pk-go を重ね、VIPボタンはその上に載せる） --- */
.pk-item{position:relative}
.pk-go{position:absolute;inset:0;z-index:1;display:block;width:100%;height:100%;margin:0;padding:0;border:0;border-radius:inherit;background:transparent;cursor:pointer;-webkit-tap-highlight-color:transparent}
.pk-go:focus-visible{outline:2px solid #F5D77F;outline-offset:-2px}
.pk-item .pk-vipgo{position:relative;z-index:2}
/* --- ランキング: プレイヤー名で検索 --- */
.rk-search{margin:0 0 7px;padding:7px 8px 6px;border-radius:11px;border:1px solid rgba(245,215,127,.34);background:linear-gradient(180deg,rgba(26,22,12,.86),rgba(10,11,16,.94))}
.rk-search-l{display:flex;align-items:center;gap:4px;font-size:12.5px;font-weight:700;letter-spacing:.03em;color:var(--gold-pale);line-height:1.4;margin-bottom:4px}
.rk-search-ic{font-size:14px;line-height:1}
.rk-search-row{display:flex;gap:5px;align-items:stretch}
.rk-search-in{flex:1 1 auto;min-width:0;height:40px;border-radius:9px;border:1px solid var(--line-2);background:rgba(9,11,16,.85);color:var(--ink);padding:0 10px;font-size:16px;line-height:1.2;letter-spacing:.02em}
.rk-search-in::placeholder{color:var(--muted-2);font-size:12.5px}
.rk-search-in:focus{outline:none;border-color:var(--gold-hi);box-shadow:0 0 0 2px rgba(245,215,127,.25)}
.rk-search-clear{flex:0 0 auto;min-width:44px;height:40px;padding:0 10px;border-radius:9px;border:1px solid var(--line-2);background:rgba(255,255,255,.06);color:var(--gold-pale);font-size:18px;font-weight:700;line-height:1;cursor:pointer}
.rk-search-clear:active{transform:scale(.97)}
.rk-search-msg{margin:5px 0 0;font-size:12px;line-height:1.5;color:var(--gold-pale);font-weight:600}
.rk-search-msg.is-none{color:#FFB3BD}
html.is-archive .rk-search{border-color:rgba(160,200,240,.34);background:linear-gradient(180deg,rgba(16,29,48,.86),rgba(8,15,26,.94))}
html.is-archive .rk-search-l,html.is-archive .rk-search-msg{color:#dce9fb}
/* --- フッター: 運営・公式X（問い合わせ先） --- */
.foot-op{margin:6px 0 0;font-size:12px;line-height:1.7;color:var(--gold-pale);letter-spacing:.02em;overflow-wrap:anywhere}
.foot-op b{color:var(--gold-hi);font-weight:700}
.foot-op-sep{margin:0 2px;opacity:.8}
.foot-op a{color:var(--gold-hi);font-weight:700;text-decoration:underline;text-underline-offset:2px}
html.is-archive .foot-op{color:#dce9fb}
html.is-archive .foot-op a,html.is-archive .foot-op b{color:#eaf3ff}
"""
PC_POLISH_CSS = r"""
/* ===== 62) 2026-12-29: PC幅（640px〜）レイアウト総点検 ===== */
/* --- 62-a) バーチャルベット（.airbet）: PCでは中央寄せの1カラム（内寸560px）に整え、
       金ボタン（.ab-go）・フリープレイボタン（.ab-free）・注記（.ab-free-note）・警告を完全に同じ幅・中央揃えに揃える --- */
@media (min-width:640px){
  .airbet{max-width:586px;margin-left:auto;margin-right:auto}
  .ab-form .ab-calc,.ab-form .ab-go-form,.ab-form .ab-free,.ab-form .ab-free-note,.ab-form .ab-free-warn,.ab-form .ab-warn,
  .ab-quick .ab-go,.ab-quick .ab-free,.ab-quick .ab-free-note,.ab-quick .ab-warn{max-width:560px;margin-left:auto;margin-right:auto}
}
/* --- 62-b) 緊急3タブ（妙味R／前付R／チルトR）のカード内ボタン: PCでの「片方だけ横伸び」「最終行に1個だけ半分で残る」を解消 --- */
@media (min-width:640px){
  .evr-btns > :only-child{grid-column:1 / -1}
  .evr-btns > .evr-betmain + .evr-gobtn{grid-column:1 / -1}
  .evr-btns > .tilt-betbtn{grid-column:1 / -1}
  /* チルトRの「直前情報 ↗」（<a>）だけ枠が無く裸のテキストに見えていたのを、他の副ボタンと同じ枠付きに（PCのみ） */
  #panel-tilt .evr-btn.tilt-infobtn{border:1px solid rgba(110,231,183,.45);background:linear-gradient(135deg,rgba(16,185,129,.16),rgba(5,46,32,.10));color:#D1FAE5}
}
/* --- 62-c) ピックアップ「並び替え」下の絞り込み（すべて／鉄板／波乱）: 4列グリッドのまま3ボタンで右端に1列分の余白を残していたのを3等分に --- */
.rr-filt{grid-template-columns:repeat(3,1fr)}
"""
POP_CSS = r"""

/* ===== 63) 2026-12-30: 3連単「◯番人気」表示（的中結果・確定結果） ===== */
/* 人気順位は results.json の pop（公式 raceresult の3連単払戻表 人気順位列）。未取得のデータでは要素自体を出さない */
.pop-pill{display:inline-flex;align-items:center;font-family:var(--sans);font-size:11.5px;font-weight:700;letter-spacing:.02em;line-height:1.5;padding:0 6px;border-radius:999px;color:#FFE9BE;background:rgba(212,175,55,.16);border:1px solid rgba(212,175,55,.48);white-space:nowrap;vertical-align:middle}
.rr-res .pop-pill{font-size:11.5px;padding:1px 6px;line-height:1.45}
.evr-res.is-ana .pop-pill{color:#C9F5D8;background:rgba(52,208,122,.14);border-color:rgba(125,240,170,.42)}
.evr-res.is-manbari .pop-pill,.evr-res.is-oudou .pop-pill,.evr-res.is-hit.is-manbari .pop-pill{color:#1B1204;background:linear-gradient(115deg,#FFF1BE,#F5D77F 45%,#D4AF37);border-color:#fff3c4}
.rb-resbox .pop-pill{font-size:11px;padding:1px 7px;line-height:1.45}
/* レースカードの1行確定結果バー: 「3連単 ◯番人気」を上段・払戻金額を下段に重ねて横幅を増やさない（390pxでも1行に収める） */
.rc-result .rr-paycol{display:inline-flex;flex-direction:column;align-items:flex-start;justify-content:center;flex-shrink:0;line-height:1.05;min-width:0;gap:1px}
.rc-result .rr-gt{display:inline-flex;align-items:center;gap:3px;line-height:1.15;min-width:0}
.rc-result .rr-paycol .rr-g{font-size:8.5px;line-height:1.15;color:var(--gold-lo);letter-spacing:0}
.rc-result .rr-pop{font-family:var(--sans);font-size:8.5px;font-weight:700;letter-spacing:.01em;line-height:1.35;color:#FFE9BE;background:rgba(212,175,55,.16);border:1px solid rgba(212,175,55,.45);border-radius:999px;padding:0 4px;white-space:nowrap}
.rc-result .rr-paycol .rr-pay{line-height:1.05}
@media (min-width:640px){
  .rc-result .rr-paycol .rr-g,.rc-result .rr-pop{font-size:10px}
  .rc-result .rr-gt{gap:4px}
}
/* チルトR結果行・VIPルームの確定結果ヘッダ */
.tilt-res-pop{color:#FFE9BE;font-weight:700;white-space:nowrap}
.vr-head-pop{font-family:var(--sans);font-size:11.5px;font-weight:700;line-height:1.5;padding:0 6px;border-radius:999px;color:#FFE9BE;background:rgba(212,175,55,.16);border:1px solid rgba(212,175,55,.45);white-space:nowrap;margin-left:3px}
/* 過去日アーカイブ（シルバーブルー基調）では人気ピルも銀青へ */
html.is-archive .pop-pill,html.is-archive .rc-result .rr-pop,html.is-archive .vr-head-pop{color:#E6F2FF;background:rgba(120,170,230,.16);border-color:rgba(160,200,240,.5)}
"""

FIX0101_CSS = r"""

/* ===== 64) 2027-01-01: 中止・順延の可視バナー（全場データ上部）・「中止順延」表示 ===== */
.cxl-note{display:flex;flex-wrap:wrap;align-items:center;gap:4px 8px;margin:8px 0 2px;padding:8px 10px;border-radius:10px;border:1px solid rgba(240,168,176,.45);background:linear-gradient(180deg,rgba(56,26,32,.92) 0%,rgba(20,12,15,.96) 100%);color:#FFE3E6;font-size:11.5px;line-height:1.6;letter-spacing:.02em}
.cxl-note[hidden]{display:none}
.cxl-note b{flex-shrink:0;font-size:11px;font-weight:800;letter-spacing:.06em;padding:1px 8px;border-radius:999px;color:#2a0d12;background:linear-gradient(135deg,#F5CDD2,#C56B78)}
.cxl-note span{min-width:0;overflow-wrap:anywhere}
.cxl-note .cxl-total{display:block;width:100%;color:#FFD9DC;font-weight:700}
/* 中止・順延カードはリプレイ導線（BOATCAST）を外すので、残る「展示・直前情報」を1列で広げる */
.rc-extbar.is-cxl{grid-template-columns:1fr}
/* 会場タイルの中止ラベル: 「4R以降中止順延」のような長い理由も 390px 幅でタイルからはみ出さないよう調整 */
.vtile .vt-cxl{font-size:10px;letter-spacing:0}
@media (min-width:640px){.vtile .vt-cxl{font-size:11.5px}}
"""
FOOT_PAGES_CSS = r"""

/* ===== 65) 2027-01-02: フッターにサイト情報4ページ（運営者情報／利用規約・免責事項／プライバシーポリシー／お問い合わせ）への導線 ===== */
.foot-pages{margin:10px 0 2px;display:flex;flex-wrap:wrap;justify-content:center;gap:6px}
.foot-pages a{display:inline-flex;align-items:center;min-height:30px;padding:3px 11px;border-radius:999px;border:1px solid rgba(212,175,55,.32);background:rgba(212,175,55,.06);color:var(--gold-pale);font-size:11px;font-weight:600;letter-spacing:.04em;line-height:1.4;text-decoration:none;white-space:nowrap}
.foot-pages a:hover,.foot-pages a:focus-visible{color:#1a1405;background:linear-gradient(135deg,#F7E3A0,#D4A93C 55%,#A97C1E);border-color:#F5D77F}
html.is-archive .foot-pages a{border-color:rgba(160,200,240,.36);background:rgba(120,170,230,.08);color:#dce9fb}
@media (min-width:640px){.foot-pages a{font-size:12px;padding:4px 16px}}
"""

t = t[:_sb_end] + '\n/* ===== 52) 2026-12-28: 過去日アーカイブ（html.is-archive）全体をシルバーブルー基調に統一（金→銀青の自動リカラー） ===== */\n' + _arch_auto + '\n' + _arch_manual + hero_fix_css + chip_fit_css + BAND_CSS + FREE_CSS + VIPFINAL_CSS + HIT_NEON_CSS + SINGLE_TABFIX_CSS + TILT_HERO_CSS + HERO_LUX_CSS + VIP_ADMIN_CSS + RELIABILITY_CSS + PC_POLISH_CSS + POP_CSS + FIX0101_CSS + FOOT_PAGES_CSS + t[_sb_end:]


open(DST, 'w', encoding='utf-8').write(t)
print('wrote', DST, len(t))
