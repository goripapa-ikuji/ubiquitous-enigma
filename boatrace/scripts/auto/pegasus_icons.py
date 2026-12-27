"""競艇ペガサス: 100%オリジナル・シャンパンゴールド基調のインラインSVGアイコン集.

all_script.js の IC_PATHS / ic() と同じ図形を、ビルド時の静的HTML埋め込み用に持つ。
外部フォント・絵文字・ストック画像は使わず、すべて自作のベクター図形（stroke=currentColor）。
"""


def svg(inner, cls='ic'):
    return ('<svg class="%s" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">%s</svg>') % (cls, inner)


IC = {
    'flag': svg('<path d="M5.2 21.4V3.1"/><path d="M5.2 3.9h13.6v9.2H5.2z"/><path d="M5.2 3.9h3.4v3.1H5.2zM12 3.9h3.4v3.1H12zM8.6 7h3.4v3.1H8.6zM15.4 7h3.4v3.1h-3.4zM5.2 10.1h3.4V13H5.2zM12 10.1h3.4V13H12z" fill="currentColor" stroke="none"/>'),
    'target': svg('<circle cx="12" cy="12" r="8.3"/><circle cx="12" cy="12" r="4.5"/><circle cx="12" cy="12" r="1.1" fill="currentColor" stroke="none"/><path d="M12 1.8v2.4M12 19.8v2.4M1.8 12h2.4M19.8 12h2.4"/>'),
    'wave': svg('<path d="M2.5 8.6c1.6-1.6 3.2-1.6 4.8 0s3.2 1.6 4.8 0 3.2-1.6 4.8 0 3.2 1.6 4.8 0"/><path d="M2.5 13c1.6-1.6 3.2-1.6 4.8 0s3.2 1.6 4.8 0 3.2-1.6 4.8 0 3.2 1.6 4.8 0"/><path d="M2.5 17.4c1.6-1.6 3.2-1.6 4.8 0s3.2 1.6 4.8 0 3.2-1.6 4.8 0 3.2 1.6 4.8 0"/>'),
    'gem': svg('<path d="M7.2 4.2h9.6L21 9.6 12 20.8 3 9.6l4.2-5.4z"/><path d="M3 9.6h18M9.4 4.2 8 9.6 12 20.8l4-11.2-1.4-5.4"/>'),
    'flame': svg('<path d="M12 21.2c3.3 0 5.5-2.5 5.5-5.7 0-2.4-1.5-4-3-5.4-.6 1-1.3 1.7-2.2 2.1.2-2.6-.6-5.2-2.3-7.8-1 2.8-3.4 4.4-3.4 7.6 0 4.6 2.1 9.2 5.4 9.2z"/>'),
    'crown': svg('<path d="M3.4 8.2 7.9 12 12 5.6 16.1 12l4.5-3.8-1.6 9.8H5L3.4 8.2z"/><path d="M5.6 20.4h12.8"/>'),
    'bolt': svg('<path d="M13.4 2.4 5.6 13.4h5.2L10.2 21.6l8.2-11.4h-5.3l.3-7.8z"/>'),
    'bars': svg('<path d="M3.8 20.4h16.4"/><path d="M7 20.4v-6M12 20.4V9.6M17 20.4V4.4" stroke-width="2.6"/>'),
    'rocket': svg('<path d="M14.6 3.8c3.2 0 5.6 2.4 5.6 5.6 0 4.8-4.4 8.8-9 10.6l-2.6-2.6c1.8-4.6 5.6-9.3 6-13.6z"/><circle cx="15.6" cy="8.4" r="1.6"/><path d="M8.6 14.6 4.8 15.6l2.2-4.4M10.4 18l-1 3.8 4.4-2.2"/>'),
    'cal': svg('<rect x="3.6" y="5.2" width="16.8" height="15" rx="2.6"/><path d="M3.6 10.2h16.8M8 3.2v4M16 3.2v4"/>'),
    'list': svg('<rect x="4.6" y="4.9" width="14.8" height="15.7" rx="2.4"/><path d="M9 3.4h6v2.6H9zM8.2 10.4h7.6M8.2 14h7.6M8.2 17.6h4.6"/>'),
    'trend': svg('<path d="M3.4 17.2 9 11.4l4 3.6 7.4-8"/><path d="M15.4 7h5v5"/>'),
    'gear': svg('<circle cx="12" cy="12" r="3.1"/><circle cx="12" cy="12" r="6.4" opacity=".45"/><path d="M12 2.6v2.8M12 18.6v2.8M2.6 12h2.8M18.6 12h2.8M5.4 5.4l2 2M16.6 16.6l2 2M18.6 5.4l-2 2M7.4 16.6l-2 2"/>'),
    'coin': svg('<circle cx="12" cy="12" r="8.6"/><circle cx="12" cy="12" r="6.5" opacity=".35"/><path d="M9.6 16.8V7.4h3.1a2.9 2.9 0 0 1 0 5.8H9.6"/>'),
    'warn': svg('<path d="M12 3.4 21.8 20H2.2L12 3.4z"/><path d="M12 9.4v4.4"/><circle cx="12" cy="16.9" r="1" fill="currentColor" stroke="none"/>'),
    'star': svg('<path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9L12 3z"/>'),
    'sun': svg('<circle cx="12" cy="12" r="4"/><path d="M12 2.4v2.4M12 19.2v2.4M2.4 12h2.4M19.2 12h2.4M5.3 5.3l1.7 1.7M17 17l1.7 1.7M18.7 5.3 17 7M7 17l-1.7 1.7"/>'),
    'sunrise': svg('<path d="M2.6 18.4h18.8"/><path d="M6.6 18.4a5.4 5.4 0 0 1 10.8 0"/><path d="M12 5.4V8M4.8 10.6l1.8 1.8M19.2 10.6l-1.8 1.8"/>'),
    'moon': svg('<path d="M20.2 14.6A8.4 8.4 0 0 1 9.4 3.8a8.6 8.6 0 1 0 10.8 10.8z"/>'),
    'refresh': svg('<path d="M20 12a8 8 0 1 1-2.4-5.7"/><path d="M20 3.6v5h-5"/>'),
    'ticket': svg('<path d="M3.6 6.4h16.8v2.8a2.4 2.4 0 0 0 0 4.8v3.6H3.6v-3.6a2.4 2.4 0 0 0 0-4.8V6.4z"/><path d="M14.6 6.8v10.4" stroke-dasharray="2 2.2"/>'),
    'lock': svg('<rect x="5" y="10.5" width="14" height="10" rx="2.4"/><path d="M8 10.5V7.8a4 4 0 0 1 8 0v2.7"/>'),
    'help': svg('<circle cx="12" cy="12" r="9"/><path d="M9.3 9.3a2.8 2.8 0 1 1 4.3 2.4c-.9.5-1.6 1.1-1.6 2.2"/><circle cx="12" cy="17.3" r="1.1" fill="currentColor" stroke="none"/>'),
    'trophy': svg('<path d="M7.4 4.2h9.2v2.6a4.6 4.6 0 0 1-9.2 0V4.2z"/><path d="M7.4 5.2H4.6v1.6a2.8 2.8 0 0 0 2.8 2.8M16.6 5.2h2.8v1.6a2.8 2.8 0 0 1-2.8 2.8"/><path d="M12 11.4v3.4M8.6 18.8h6.8l-1-4H9.6l-1 4z"/><path d="M7.2 20.6h9.6"/>'),
    # VIPルーム: 乗ります（挙手）／投稿する（紙飛行機）
    'ride': svg('<path d="M8.2 12.6V6.4a1.4 1.4 0 0 1 2.8 0v4.8"/><path d="M11 11.2V4.8a1.4 1.4 0 0 1 2.8 0v6.2"/><path d="M13.8 11V5.8a1.4 1.4 0 0 1 2.8 0v5.4"/><path d="M16.6 11.6v4.6c0 3.2-2.4 5.2-5.6 5.2h-1.4c-2.2 0-3.8-1.1-4.9-3l-2.2-3.9a1.4 1.4 0 0 1 2.4-1.4l1.7 2.1"/>'),
    'send': svg('<path d="M21.2 3.4 2.8 10.6l6.4 2.6 2.6 6.4 9.4-16.2z"/><path d="M9.2 13.2 21.2 3.4"/>'),
    # 🚨 緊急・妙味レース: パトランプ（siren）／オッズ発売待ち（hourglass）
    'siren': svg('<path d="M5.6 16.2a6.4 6.4 0 0 1 12.8 0z"/><path d="M12 3.4v2.8M4.2 7.6l1.9 1.9M19.8 7.6l-1.9 1.9"/><path d="M3.4 19.6h17.2"/><path d="M9.4 16.2h5.2"/>'),
    # 🚨 パトランプ（回転灯）: 現行sirenドーム＋台座をベースに、回転する光条(.pl-beam)＋点滅ドーム(.pl-dome)を追加（CSSアニメ plSpin / plBlink / plGlowRed・plGlowBlue）
    'patrol': svg('<g class="pl-beam"><path d="M12 14.6V3.4"/></g><path class="pl-dome" d="M5.6 16.2a6.4 6.4 0 0 1 12.8 0z" fill="currentColor" fill-opacity=".26"/><path d="M3.4 19.6h17.2"/><path d="M9.4 16.2h5.2"/>', cls='ic pl-ic'),
    'hourglass': svg('<path d="M6.2 3.8h11.6M6.2 20.2h11.6"/><path d="M7.8 3.8v3.6l4.2 4.4 4.2-4.4V3.8M7.8 20.2v-3.6l4.2-4.4 4.2 4.4v3.6"/>'),
    # 2026-12-27 夜: 過去の結果ピッカー用（フォルダ／下向き矢印／チェック）
    'folder': svg('<path d="M3.4 6.9a2 2 0 0 1 2-2h4.1l2.1 2.3h6.9a2 2 0 0 1 2 2v8.1a2 2 0 0 1-2 2H5.4a2 2 0 0 1-2-2V6.9z"/><path d="M3.6 10.2h16.8"/>'),
    # 2026-12-27 深夜: 過去日アーカイブの追従ヘッダー用（巻物スクロール）
    'scroll': svg('<path d="M7.6 4.8h9.6a2.4 2.4 0 0 1 2.4 2.4v1.4H8.8"/><path d="M5.2 18.4V6.8a2 2 0 0 1 2-2"/><path d="M5.2 18.4a2.4 2.4 0 0 0 2.4 2.4h8.8a2.4 2.4 0 0 0 2.4-2.4v-2.4H8.8"/><path d="M10.6 11.4h6.2M10.6 14.6h4.4"/>'),
    'chevron': svg('<path d="m6.2 9.2 5.8 5.8 5.8-5.8"/>'),
    'check': svg('<path d="m4.8 12.5 4.6 4.6L19.3 6.9"/>'),
}

# 一般絵文字 → 自作SVGアイコン（静的HTMLの一括置換用）
EMOJI_MAP = {
    '🏁': IC['flag'],
    '🎯': IC['target'],
    '🌊': IC['wave'],
    '💎': IC['gem'],
    '🔥': IC['flame'],
    '👑': IC['crown'],
    '⚡': IC['bolt'],
    '📊': IC['bars'],
    '🚀': IC['rocket'],
    '🗓': IC['cal'],
    '📋': IC['list'],
    '📈': IC['trend'],
    '⚙': IC['gear'],
    '💰': IC['coin'],
    '⚠': IC['warn'],
    '★': IC['star'],
    '☀': IC['sun'],
    '🌅': IC['sunrise'],
    '🌙': IC['moon'],
}
