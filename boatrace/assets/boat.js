
(function () {
  // iPhone Safari: ピンチズーム（gesturestart系）・ダブルタップ拡大を抑止
  ['gesturestart', 'gesturechange', 'gestureend'].forEach(function (ev) {
    document.addEventListener(ev, function (e) { if (e.cancelable) e.preventDefault(); }, { passive: false });
  });
  (function () {
    var lastEnd = 0, lx = 0, ly = 0;
    document.addEventListener('touchend', function (e) {
      var t = e.changedTouches && e.changedTouches[0];
      var now = Date.now();
      if (t && now - lastEnd <= 320 && Math.abs(t.clientX - lx) < 32 && Math.abs(t.clientY - ly) < 32) {
        if (e.cancelable) e.preventDefault();
      }
      lastEnd = now; lx = t ? t.clientX : 0; ly = t ? t.clientY : 0;
    }, { passive: false });
  })();
  // ページ（開催日）ごとの設定: build_site_all.py が <script id="pg-day-json"> に埋め込む。
  //  index.html=最新日（./data/）, 前日アーカイブ {date}.html=（./data/archive/{date}/）
  var DAY = (function () {
    var el = document.getElementById('pg-day-json');
    if (!el) return {};
    try { return JSON.parse(el.textContent || '{}') || {}; } catch (e) { return {}; }
  })();
  var DATA_BASE = DAY.dataBase || './data/';
  var HD = String(DAY.hd || '20261226');
  var DEFAULT_JCD = String(DAY.defaultJcd || '23');
  var cache = {};
  var currentMain = 'all';
  var RESULTS = null;   // ./data/results.json（10分おき自動反映のレース結果）
  var ODDS = null;      // ./data/odds.json（10分おき自動反映の厳選10R 3連単オッズ）
  var ODDS_RAW = '';
  // 枠別データ（./data/kimarite_venue.json・登録番号キー）: 全国／当地（開催場） × 4期間（1ヶ月・3ヶ月・6ヶ月・1年）
  //   racers[reg] = [期間 0=1m,1=3m,2=6m,3=1y][進入コース 1C..6C][16値]。venues[jcd].racers[reg] = 当地のみの同じ形
  var KIMV = null;
  var KIMV_PROMISE = null;
  // 枠別データ共通連動スイッチの選択状態（全レース共通・既定: 全国＋1年）
  var KIMV_SEL = { scope: 'all', period: 3 };
  // 直近10走（./data/recent10_1y.json）: recent[登録番号] = [コース1〜6の配列]（各最大10走・新しい順）
  //   各走 = [yymmdd, 枠番, ST(1/100秒 or null), 着順]
  var REC10 = null;
  var REC10_PROMISE = null;
  // 荒れ度スコア（イン逃げ期待度／波乱度）: ビルド時に build_site_all.py が算出した全180R分の目安（#pg-score-json）
  var SCORES = null;
  (function () {
    var el = document.getElementById('pg-score-json');
    if (!el) return;
    try { SCORES = JSON.parse(el.textContent || 'null'); } catch (e) { SCORES = null; }
  })();

  var mainTabs = Array.prototype.slice.call(document.querySelectorAll('.mtab[data-maintab]'));
  var panels = Array.prototype.slice.call(document.querySelectorAll('.m-panel[data-panel]'));
  var bar = document.querySelector('.mtab-bar');
  var pills = Array.prototype.slice.call(document.querySelectorAll('.rpill[data-jcd]'));
  var tiles = Array.prototype.slice.call(document.querySelectorAll('.vtile'));

  function makeView(name) {
    var area = document.querySelector('.race-area[data-view="' + name + '"]');
    if (!area) return null;
    return {
      name: name,
      area: area,
      rnav: area.querySelector('.rnav'),
      rnavJcd: area.querySelector('.rnav-jcd'),
      rnavName: area.querySelector('.rnav-name'),
      rnavGrd: area.querySelector('.rnav-grd'),
      rnavMeet: area.querySelector('.rnav-meet'),
      r12: area.querySelector('.r12'),
      card: area.querySelector('.rcard-host'),
      loading: area.querySelector('.rloading'),
      error: area.querySelector('.rerror'),
      retry: area.querySelector('.rretry'),
      jcd: null, rno: null, tab: null
    };
  }
  var views = { all: makeView('all'), free: makeView('free') };

  // ---------------------------------------------------------------- utils
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function gradeKey(g) {
    var u = String(g == null ? '' : g).trim().toUpperCase();
    if (u.indexOf('SG') === 0) return 'sg';
    if (u.indexOf('PG1') === 0 || u === 'G1') return 'g1';
    if (u.indexOf('PG2') === 0 || u === 'G2') return 'g2';
    if (u.indexOf('G3') === 0) return 'g3';
    return 'ippan';
  }
  function gradeLabel(g) {
    var u = String(g == null ? '' : g).trim().toUpperCase();
    if (u.indexOf('SG') === 0) return 'SG';
    if (u.indexOf('PG1') === 0) return 'G1';
    if (u.indexOf('PG2') === 0) return 'G2';
    if (u === 'G1' || u === 'G2' || u === 'G3') return u;
    return '一般';
  }
  function gradeBadge(g, extraCls) {
    return '<span class="grd grd-' + gradeKey(g) + (extraCls ? ' ' + extraCls : '') + '">' + esc(gradeLabel(g)) + '</span>';
  }
  function num(v) {
    if (v === null || v === undefined || v === '') return null;
    var n = Number(v);
    return isNaN(n) ? null : n;
  }
  function fmt(v, d, suf) {
    var n = num(v);
    if (n === null) return '—';
    return n.toFixed(d) + (suf || '');
  }
  function boat(no, cls) {
    return '<span class="boat b' + no + (cls ? ' ' + cls : '') + '">' + no + '</span>';
  }

  // ---------------------------------------------------------------- champagne-gold inline SVG icons (100% original vector shapes)
  var IC_PATHS = {
    globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3c2.8 2.6 4.2 5.6 4.2 9s-1.4 6.4-4.2 9c-2.8-2.6-4.2-5.6-4.2-9S9.2 5.6 12 3z"/>',
    flag: '<path d="M5.2 21.4V3.1"/><path d="M5.2 3.9h13.6v9.2H5.2z"/><path d="M5.2 3.9h3.4v3.1H5.2zM12 3.9h3.4v3.1H12zM8.6 7h3.4v3.1H8.6zM15.4 7h3.4v3.1h-3.4zM5.2 10.1h3.4V13H5.2zM12 10.1h3.4V13H12z" fill="currentColor" stroke="none"/>',
    target: '<circle cx="12" cy="12" r="8.3"/><circle cx="12" cy="12" r="4.5"/><circle cx="12" cy="12" r="1.1" fill="currentColor" stroke="none"/><path d="M12 1.8v2.4M12 19.8v2.4M1.8 12h2.4M19.8 12h2.4"/>',
    wave: '<path d="M2.5 8.6c1.6-1.6 3.2-1.6 4.8 0s3.2 1.6 4.8 0 3.2-1.6 4.8 0 3.2 1.6 4.8 0"/><path d="M2.5 13c1.6-1.6 3.2-1.6 4.8 0s3.2 1.6 4.8 0 3.2-1.6 4.8 0 3.2 1.6 4.8 0"/><path d="M2.5 17.4c1.6-1.6 3.2-1.6 4.8 0s3.2 1.6 4.8 0 3.2-1.6 4.8 0 3.2 1.6 4.8 0"/>',
    gem: '<path d="M7.2 4.2h9.6L21 9.6 12 20.8 3 9.6l4.2-5.4z"/><path d="M3 9.6h18M9.4 4.2 8 9.6 12 20.8l4-11.2-1.4-5.4"/>',
    flame: '<path d="M12 21.2c3.3 0 5.5-2.5 5.5-5.7 0-2.4-1.5-4-3-5.4-.6 1-1.3 1.7-2.2 2.1.2-2.6-.6-5.2-2.3-7.8-1 2.8-3.4 4.4-3.4 7.6 0 4.6 2.1 9.2 5.4 9.2z"/><path d="M12 21.2c-1.7 0-2.9-1.3-2.9-3 0-1.2.9-2.1 1.8-3.2 1 1.1 1.8 2 1.8 3.2.1 1.7-.9 3-1.7 3z" opacity=".8"/>',
    crown: '<path d="M3.4 8.2 7.9 12 12 5.6 16.1 12l4.5-3.8-1.6 9.8H5L3.4 8.2z"/><path d="M5.6 20.4h12.8"/>',
    bolt: '<path d="M13.4 2.4 5.6 13.4h5.2L10.2 21.6l8.2-11.4h-5.3l.3-7.8z"/>',
    bars: '<path d="M3.8 20.4h16.4"/><path d="M7 20.4v-6M12 20.4V9.6M17 20.4V4.4" stroke-width="2.6"/>',
    rocket: '<path d="M14.6 3.8c3.2 0 5.6 2.4 5.6 5.6 0 4.8-4.4 8.8-9 10.6l-2.6-2.6c1.8-4.6 5.6-9.3 6-13.6z"/><circle cx="15.6" cy="8.4" r="1.6"/><path d="M8.6 14.6 4.8 15.6l2.2-4.4M10.4 18l-1 3.8 4.4-2.2"/>',
    cal: '<rect x="3.6" y="5.2" width="16.8" height="15" rx="2.6"/><path d="M3.6 10.2h16.8M8 3.2v4M16 3.2v4"/>',
    list: '<rect x="4.6" y="4.9" width="14.8" height="15.7" rx="2.4"/><path d="M9 3.4h6v2.6H9zM8.2 10.4h7.6M8.2 14h7.6M8.2 17.6h4.6"/>',
    trend: '<path d="M3.4 17.2 9 11.4l4 3.6 7.4-8"/><path d="M15.4 7h5v5"/>',
    gear: '<circle cx="12" cy="12" r="3.1"/><circle cx="12" cy="12" r="6.4" opacity=".45"/><path d="M12 2.6v2.8M12 18.6v2.8M2.6 12h2.8M18.6 12h2.8M5.4 5.4l2 2M16.6 16.6l2 2M18.6 5.4l-2 2M7.4 16.6l-2 2"/>',
    coin: '<circle cx="12" cy="12" r="8.6"/><circle cx="12" cy="12" r="6.5" opacity=".35"/><path d="M9.6 16.8V7.4h3.1a2.9 2.9 0 0 1 0 5.8H9.6"/>',
    warn: '<path d="M12 3.4 21.8 20H2.2L12 3.4z"/><path d="M12 9.4v4.4"/><circle cx="12" cy="16.9" r="1" fill="currentColor" stroke="none"/>',
    star: '<path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9L12 3z"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2.4v2.4M12 19.2v2.4M2.4 12h2.4M19.2 12h2.4M5.3 5.3l1.7 1.7M17 17l1.7 1.7M18.7 5.3 17 7M7 17l-1.7 1.7"/>',
    sunrise: '<path d="M2.6 18.4h18.8"/><path d="M6.6 18.4a5.4 5.4 0 0 1 10.8 0"/><path d="M12 5.4V8M4.8 10.6l1.8 1.8M19.2 10.6l-1.8 1.8"/>',
    moon: '<path d="M20.2 14.6A8.4 8.4 0 0 1 9.4 3.8a8.6 8.6 0 1 0 10.8 10.8z"/>',
    refresh: '<path d="M20 12a8 8 0 1 1-2.4-5.7"/><path d="M20 3.6v5h-5"/>',
    tv: '<rect x="2.6" y="5.2" width="18.8" height="12.4" rx="2.4"/><path d="M8.4 21.4h7.2M12 17.6v3.8"/><path d="M10.2 8.9 15 11.4l-4.8 2.5z" fill="currentColor" stroke="none"/>',
    ticket: '<path d="M3.6 6.4h16.8v2.8a2.4 2.4 0 0 0 0 4.8v3.6H3.6v-3.6a2.4 2.4 0 0 0 0-4.8V6.4z"/><path d="M14.6 6.8v10.4" stroke-dasharray="2 2.2"/>',
    airtkt: '<g transform="rotate(-18 9.5 13.8)"><path d="M2.6 9.4h13.8v2.6a1.7 1.7 0 0 0 0 3.4v2.8H2.6v-2.8a1.7 1.7 0 0 0 0-3.4V9.4z"/><path d="M12.4 9.8v10.2" stroke-dasharray="2 2.2"/></g><path d="M19 1.7l.8 2.3 2.3.8-2.3.8-.8 2.3-.8-2.3-2.3-.8 2.3-.8.8-2.3z" fill="currentColor" stroke="none"/>',
    lock: '<rect x="5" y="10.5" width="14" height="10" rx="2.4"/><path d="M8 10.5V7.8a4 4 0 0 1 8 0v2.7"/>',
    chat: '<path d="M5 4.6h14a2 2 0 0 1 2 2v8.2a2 2 0 0 1-2 2h-7.2L7 20.4v-3.6H5a2 2 0 0 1-2-2V6.6a2 2 0 0 1 2-2z"/><path d="M7.6 8.6h8.8M7.6 12h5.8"/>',
    grid: '<rect x="3.6" y="3.6" width="7.2" height="7.2" rx="1.4"/><rect x="13.2" y="3.6" width="7.2" height="7.2" rx="1.4"/><rect x="3.6" y="13.2" width="7.2" height="7.2" rx="1.4"/><rect x="13.2" y="13.2" width="7.2" height="7.2" rx="1.4"/>',
    help: '<circle cx="12" cy="12" r="9"/><path d="M9.3 9.3a2.8 2.8 0 1 1 4.3 2.4c-.9.5-1.6 1.1-1.6 2.2"/><circle cx="12" cy="17.3" r="1.1" fill="currentColor" stroke="none"/>',
    trophy: '<path d="M7.4 4.2h9.2v2.6a4.6 4.6 0 0 1-9.2 0V4.2z"/><path d="M7.4 5.2H4.6v1.6a2.8 2.8 0 0 0 2.8 2.8M16.6 5.2h2.8v1.6a2.8 2.8 0 0 1-2.8 2.8"/><path d="M12 11.4v3.4M8.6 18.8h6.8l-1-4H9.6l-1 4z"/><path d="M7.2 20.6h9.6"/>',
    medal: '<circle cx="12" cy="10.4" r="5.6"/><path d="M8.6 15.2 7.2 21l4.8-2.2L16.8 21l-1.4-5.8"/><path d="m12 7.8.8 1.6 1.8.3-1.3 1.2.3 1.8-1.6-.8-1.6.8.3-1.8-1.3-1.2 1.8-.3.8-1.6z" fill="currentColor" stroke="none"/>',
    check: '<path d="M4.6 12.7l4.6 4.6L19.4 6.6"/>',
    // VIPルーム: 乗ります（挙手）／投稿する（紙飛行機）
    ride: '<path d="M8.2 12.6V6.4a1.4 1.4 0 0 1 2.8 0v4.8"/><path d="M11 11.2V4.8a1.4 1.4 0 0 1 2.8 0v6.2"/><path d="M13.8 11V5.8a1.4 1.4 0 0 1 2.8 0v5.4"/><path d="M16.6 11.6v4.6c0 3.2-2.4 5.2-5.6 5.2h-1.4c-2.2 0-3.8-1.1-4.9-3l-2.2-3.9a1.4 1.4 0 0 1 2.4-1.4l1.7 2.1"/>',
    send: '<path d="M21.2 3.4 2.8 10.6l6.4 2.6 2.6 6.4 9.4-16.2z"/><path d="M9.2 13.2 21.2 3.4"/>',
    // 緊急・妙味レース: パトランプ（siren）／オッズ発売待ち（hourglass）
    siren: '<path d="M5.6 16.2a6.4 6.4 0 0 1 12.8 0z"/><path d="M12 3.4v2.8M4.2 7.6l1.9 1.9M19.8 7.6l-1.9 1.9"/><path d="M3.4 19.6h17.2"/><path d="M9.4 16.2h5.2"/>',
    hourglass: '<path d="M6.2 3.8h11.6M6.2 20.2h11.6"/><path d="M7.8 3.8v3.6l4.2 4.4 4.2-4.4V3.8M7.8 20.2v-3.6l4.2-4.4 4.2 4.4v3.6"/>',
    folder: '<path d="M3.4 6.9a2 2 0 0 1 2-2h4.1l2.1 2.3h6.9a2 2 0 0 1 2 2v8.1a2 2 0 0 1-2 2H5.4a2 2 0 0 1-2-2V6.9z"/><path d="M3.6 10.2h16.8"/>',
    chevron: '<path d="m6.2 9.2 5.8 5.8 5.8-5.8"/>',
    // トップバー会員バッジ: ダイヤ（1位 DIAMOND）／宝石＋点（2〜5位 PLATINUM）
    diamond: '<path d="M7.2 4.6h9.6L21 9.6 12 20.6 3 9.6l4.2-5z"/><path d="M3 9.6h18M9.4 4.6 8 9.6l4 11 4-11-1.4-5"/><path d="M19.2 2.2v3.2M17.6 3.8h3.2" stroke-width="1.5"/>',
    gemdot: '<path d="M7.8 4.8h8.4L20 9.4 12 20.2 4 9.4l3.8-4.6z"/><path d="M4 9.4h16"/><path d="M12 11.6l1.9 2.4-1.9 2.9-1.9-2.9 1.9-2.4z" fill="currentColor" stroke="none"/>'
  };
  function ic(name, cls) {
    var p = IC_PATHS[name] || '';
    return '<svg class="ic' + (cls ? ' ' + cls : '') + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">' + p + '</svg>';
  }

  // ---------------------------------------------------------------- 用語タップミニ辞典（1行でわかる競艇用語）
  var GLOSSARY = {
    '全国勝率': 'レース成績を点数にしたもの（1着＝1点・2着＝0.5点・3着＝0.3点の平均）。高いほど強い選手。',
    '当地勝率': 'この会場での勝率。水が合う選手ほど高くなり、全国勝率より高ければ好相性のサイン。',
    '2連対率': '1着か2着に入る割合。「連対」＝2着以内のこと。高いほど安定して上位に来る。',
    '3連対率': '3着以内に入る割合。3連単の3着候補として安心できるかの目安。',
    '平均ST': 'スタートの平均タイム。0.01秒きざみで、小さいほどスタートが鋭い（0.10台は速い）。',
    'モーター2連': 'そのモーターが2着以内に入った割合。高いほどエンジンの調子がいい。',
    'モーター3連': 'そのモーターが3着以内に入った割合。',
    'ボート2連': 'そのボートが2着以内に入った割合。',
    'ボート3連': 'そのボートが3着以内に入った割合。',
    '期別勝率': '今期（半年ごと）の勝率。最近の調子を見る数字。',
    'F・L': 'Fはフライング、Lは出遅れの回数。「F0 L0」は失格なしのきれいなスタート型。',
    '進入': 'レースで走るコースのこと。枠番どおりなら1号艇＝1コース。',
    '合成オッズ': '買い目全体を1つのくじと見たときのオッズ。1÷（各オッズの逆数の合計）で計算。',
    'トリガミ': '的中しても払戻が購入金額より少なくなること。合成オッズ1.0倍未満が目安。',
    'イン逃げ期待度': '出走表の数字から「1コースの艇が逃げ切れるか」を0〜100%で表した当サイト独自の目安。高いほど堅いレース。',
    '波乱度': '番狂わせの起きやすさ。イン逃げ期待度が低い（40%以下）ほど「波乱」寄りになる。',
    '波乱期待度': '1号艇以外（差し・まくり）で決着する期待度。イン逃げ期待度の反対（100 − イン逃げ期待度）で、高いほど穴レース向き。',
    '1C1着率': '1コースから走ったときに1着になる割合。',
    '今節ST': 'この開催（今節）での平均スタートタイム。',
    '平均進入': 'この開催（今節）での進入コースの平均。小さいほどイン寄り（1コース側）。',
    '順位P': '（進入コース − 着順）の今節平均。プラスが大きいほど、コースより良い着順を取っている。',
    '今節順位': 'この開催（今節）の6艇内順位。得点率（着順点の平均）が高い順で、同率は勝数・3連対・今節STで判定。',
    '逃げ': '1コースから先頭のままゴールする決まり手。',
    '逃げ率': 'その進入コースから走ったとき、逃げで1着になった割合（主に1コース）。',
    '差し率': 'その進入コースから走ったとき、差しで1着になった割合。',
    'まくり率': 'その進入コースから走ったとき、まくりで1着になった割合。',
    'まくり差し': '外からまくってきた艇が、さらに内側のすき間をぬう決まり手。',
    'まくり差し率': 'その進入コースから走ったとき、まくり差しで1着になった割合。',
    '差され率': 'そのコース（主に1コース）から走って、差しで抜かれて負けた割合。低いほどそのコースで強い。',
    'まくられ率': 'そのコース（主に1コース）から走って、まくりで抜かれて負けた割合。低いほどそのコースで強い。',
    'まくられ差し率': 'そのコース（主に1コース）から走って、まくり差しで抜かれて負けた割合。低いほどそのコースで強い。',
    'まくり': '外側の艇が内側を勢いよく抜いていく決まり手。',
    '差し': '内側の艇のすき間をぬっていく決まり手。'
  };
  function gl(term, label, withQ) {
    if (!GLOSSARY[term]) return esc(label || term);
    return '<button type="button" class="gl' + (withQ ? ' gl-q' : '') + '" data-gloss="' + esc(term) + '" aria-label="' + esc(term + 'の用語解説を開く') + '">' + esc(label || term) + (withQ ? ic('help', 'gl-i') : '') + '</button>';
  }
  function glText(label) { return GLOSSARY[label] ? gl(label, label, false) : esc(label); }
  function glify(text) {
    var out = esc(text);
    Object.keys(GLOSSARY).sort(function (a, b) { return b.length - a.length; }).forEach(function (k) {
      var ek = esc(k);
      if (out.indexOf(ek) >= 0) out = out.split(ek).join(gl(k, k, false));
    });
    return out;
  }

  // 2026-12-26: 各サブタブ下部の説明文（.mx-note）をデフォルト閉じの折りたたみアコーディオンに包む（ユーザー：決まり手表の下が間延びしないように）
  function mxAcc(html) {
    return '<details class="mx-acc"><summary class="mx-acc-sum"><span class="mx-acc-tri" aria-hidden="true">▼</span><span class="mx-acc-txt">データの算出方法</span></summary><div class="mx-acc-body">' + html + '</div></details>';
  }
  var glReturn = null;
  function glossOpen(term, fromBtn) {
    var def = GLOSSARY[term];
    var pop = document.getElementById('gl-pop');
    if (!def || !pop) return;
    var tEl = document.getElementById('gl-term');
    var dEl = document.getElementById('gl-def');
    var mask = document.getElementById('gl-mask');
    if (!pop.hasAttribute('hidden') && tEl && tEl.textContent === term) { glossClose(); return; }
    if (tEl) tEl.textContent = term;
    if (dEl) dEl.textContent = def;
    pop.removeAttribute('hidden');
    if (mask) mask.removeAttribute('hidden');
    glReturn = fromBtn || null;
    var x = document.getElementById('gl-close');
    if (x) { try { x.focus({ preventScroll: true }); } catch (e) { try { x.focus(); } catch (e2) {} } }
  }
  function glossClose() {
    var pop = document.getElementById('gl-pop');
    var mask = document.getElementById('gl-mask');
    if (!pop || pop.hasAttribute('hidden')) return;
    pop.setAttribute('hidden', '');
    if (mask) mask.setAttribute('hidden', '');
    if (glReturn && glReturn.focus) { try { glReturn.focus({ preventScroll: true }); } catch (e) {} }
    glReturn = null;
  }
  var vgReturn = null;
  function vipGuideOpen() {
    var pop = document.getElementById('vip-guide');
    var mask = document.getElementById('vip-guide-mask');
    if (!pop) return;
    if (!pop.hasAttribute('hidden')) { vipGuideClose(); return; }
    pop.removeAttribute('hidden');
    if (mask) mask.removeAttribute('hidden');
    vgReturn = document.activeElement;
    var x = document.getElementById('vip-guide-close');
    if (x) { try { x.focus({ preventScroll: true }); } catch (e) { try { x.focus(); } catch (e2) {} } }
  }
  function vipGuideClose() {
    var pop = document.getElementById('vip-guide');
    var mask = document.getElementById('vip-guide-mask');
    if (!pop || pop.hasAttribute('hidden')) return;
    pop.setAttribute('hidden', '');
    if (mask) mask.setAttribute('hidden', '');
    if (vgReturn && vgReturn.focus) { try { vgReturn.focus({ preventScroll: true }); } catch (e) {} }
    vgReturn = null;
  }

  // ---------------------------------------------------------------- ② 荒れ度バッジ（イン逃げ期待度／波乱度）
  // 2026-12-26: 診断バッジは 4段階・すべて4文字（70%〜 鉄板期待／55〜69% 本命期待／40〜54% 中穴期待／〜39% 波乱期待）
  var LV_CLS = { '鉄板期待': 'katai', '本命期待': 'yayakatai', '中穴期待': 'chuana', '波乱期待': 'haran', '堅い': 'katai', 'やや堅い': 'yayakatai', '中穴': 'chuana', '波乱': 'haran' };
  function raceScore(jcd, rno) {
    if (!SCORES) return null;
    var s = SCORES[String(jcd) + '-' + rno];
    return (s && typeof s.s === 'number') ? s : null;
  }
  function raceBadgeHtml(d, rno) {
    var sc = raceScore(d.jcd, rno);
    if (!sc) return '';
    var cls = LV_CLS[sc.lv] || 'chuana';
    var why = '（' + sc.w + '）';
    return '<div class="rbg rb-' + cls + '" role="note" data-level="' + esc(sc.lv) + '" data-score="' + sc.s + '" aria-label="' + esc(sc.lv + ' ／ イン逃げ期待度 ' + sc.s + '% ' + why) + '">' +
      '<span class="rbg-lv">' + esc(sc.lv) + '</span>' +
      '<span class="rbg-main">イン逃げ期待度 <b>' + sc.s + '<small>%</small></b></span>' +
      '<span class="rbg-why">' + esc(why) + '</span>' +
      '</div>';
  }

  // ---------------------------------------------------------------- 展開予想コメントの折り返し表記補正（2026-12-26）
  //  「1＝6の折り返しを本線に」「1＝3を軸に」のような表記を、実際の本線3点（feat.tickets）と照合する。
  //  a-b-○とb-a-○の両方が本線にあるときだけ「折り返し」、片方向のみ（本命頭だけ等）なら「a-bを軸に」へ。
  function fixFeatComment(txt, feat) {
    if (!txt || !feat) return txt;
    var tickets = (feat.tickets || []).map(function (x) { return String(x); });
    var p = feat.picks || {};
    var hon = (p.honmei != null) ? String(p.honmei) : '';
    return String(txt).replace(/(\d)＝(\d)(の折り返し)?を(本線に|軸に)/g, function (m, a, b, fold) {
      var ab = tickets.some(function (t) { var q = t.split('-'); return q[0] === a && q[1] === b; });
      var ba = tickets.some(function (t) { var q = t.split('-'); return q[0] === b && q[1] === a; });
      if (fold && ab && ba) return m;   // 本当に両方向の買い目がある＝折り返しで正しい
      var ord = a + '-' + b;
      if (hon) {
        if (a === hon) ord = a + '-' + b;
        else if (b === hon) ord = b + '-' + a;
      }
      return ord + 'を軸に';
    });
  }

  // ---------------------------------------------------------------- ③ なぜこの5点？（3行解説）
  function why5Html(d, race, E, feat) {
    if (!feat || !feat.picks) return '';
    var by = {};
    E.forEach(function (e) { by[e.no] = e; });
    var p = feat.picks || {};
    var hon = by[p.honmei], tai = by[p.taikou], tan = by[p.tanka], osa = by[p.osae];
    if (!hon) return '';
    function val(e, key) {
      if (!e) return null;
      if (key === 'st') {
        var s = num(e.st);
        if (s !== null) return s;
        return (e.se && e.se[3] != null) ? num(e.se[3]) : null;
      }
      if (key === 'm2') { var m = num(e.m2); return (m !== null && m > 0) ? m : null; }
      if (key === 'lr') { var l = num(e.lr); return (l !== null && l > 0) ? l : null; }
      return num(e[key]);
    }
    function rankOf(no, key, dir) {
      var v = val(by[no], key);
      if (v === null) return null;
      var better = 0, tie = 0;
      E.forEach(function (e) {
        var x = val(e, key);
        if (x === null) return;
        if (dir < 0 ? x < v : x > v) better++;
        if (Math.abs(x - v) < 1e-9) tie++;
      });
      return { r: 1 + better, tie: tie };
    }
    function t(e, key, dg, suf) {
      var v = val(e, key);
      return v === null ? '—' : v.toFixed(dg) + (suf || '');
    }
    // 1行目: 本命（軸）の理由
    var L1 = '◎本命' + hon.no + '号' + hon.nm + 'は全国勝率' + t(hon, 'nr', 2) + '・当地勝率' + t(hon, 'lr', 2) + '。';
    var bits = [];
    var rN = rankOf(hon.no, 'nr', 1), rL = rankOf(hon.no, 'lr', 1), rM = rankOf(hon.no, 'm2', 1), rS = rankOf(hon.no, 'st', -1);
    if (rN && rN.r === 1) bits.push('全国勝率が6艇中' + (rN.tie > 1 ? 'トップタイ' : 'トップ'));
    else if (rL && rL.r === 1) bits.push('当地勝率が6艇中' + (rL.tie > 1 ? 'トップタイ' : 'トップ'));
    if (rM && rM.r === 1) bits.push('モーター2連' + t(hon, 'm2', 1, '%') + (bits.length ? 'も6艇中' : 'が6艇中') + (rM.tie > 1 ? 'トップタイ' : 'トップ'));
    if (rS && rS.r === 1) bits.push('平均ST' + t(hon, 'st', 2) + 'が6艇中最速' + (rS.tie > 1 ? 'タイ' : ''));
    if (bits.length) L1 += bits.slice(0, 2).join('・') + 'で、まずはこの艇を軸に。';
    else {
      var cand = [['全国勝率', rN, 'nr', 2, ''], ['当地勝率', rL, 'lr', 2, ''], ['モーター2連', rM, 'm2', 1, '%'], ['平均ST', rS, 'st', 2, '']].filter(function (x) { return x[1]; })
        .sort(function (a, b) { return a[1].r - b[1].r; });
      if (cand.length && cand[0][1].r <= 4) {
        var c0 = cand[0];
        L1 += c0[0] + t(hon, c0[2], c0[3], c0[4]) + 'が6艇中' + c0[1].r + '位と上位で、まずはこの艇を軸に。';
      } else {
        L1 += '安定した成績で、まずはこの艇を軸に。';
      }
    }
    // 2行目: 相手・対抗の根拠（本線3点の形）
    var tickets = feat.tickets || [];
    var pairCount = {}, pairOrder = [];
    tickets.forEach(function (tk) {
      var a = String(tk).split('-');
      if (a.length < 2) return;
      var x = a[0] < a[1] ? a[0] : a[1], y = a[0] < a[1] ? a[1] : a[0];
      var k = x + '-' + y;
      if (!pairCount[k]) { pairCount[k] = 0; pairOrder.push(k); }
      pairCount[k]++;
    });
    var bestPair = pairOrder.sort(function (a, b) { return pairCount[b] - pairCount[a]; })[0] || '';
    var L2 = '';
    if (tai) L2 += '相手は○対抗' + tai.no + '号' + tai.nm + '（全国' + t(tai, 'nr', 2) + '・平均ST' + t(tai, 'st', 2) + '）';
    if (tan) L2 += (L2 ? '、' : '相手は') + '▲単穴' + tan.no + '号' + tan.nm;
    if (osa) L2 += '、注' + osa.no + '号' + osa.nm;
    L2 += '。';
    if (bestPair && pairCount[bestPair]) {
      // 2026-12-26: 実際の本線3点に「対抗頭（例 6-1-○）」と「本命頭（例 1-6-○）」の両方が入っているときだけ「折り返し」。
      //   本命頭だけ（例 1-6-○ のみ）のときは「1-6を軸に」と書き、買い目と100%一致させる。
      var bp = bestPair.split('-');
      var dirAB = 0, dirBA = 0;
      tickets.forEach(function (tk) {
        var q = String(tk).split('-');
        if (q.length < 2) return;
        if (q[0] === bp[0] && q[1] === bp[1]) dirAB++;
        if (q[0] === bp[1] && q[1] === bp[0]) dirBA++;
      });
      var hasFold = dirAB > 0 && dirBA > 0;
      if (hasFold) {
        var honS = String(hon.no);
        var pA = (honS === bp[0] || honS === bp[1]) ? honS : bp[0];
        var pB = (pA === bp[0]) ? bp[1] : bp[0];
        L2 += '本線' + tickets.length + '点のうち' + pairCount[bestPair] + '点が' + pA + '＝' + pB + 'の折り返し。';
      } else {
        var ord = dirAB >= dirBA ? (bp[0] + '-' + bp[1]) : (bp[1] + '-' + bp[0]);
        L2 += '本線' + tickets.length + '点は' + ord + 'を軸に。';
      }
    }
    // 3行目: 穴2点の狙い
    var ana = feat.ana || [];
    var pairSet = bestPair ? bestPair.split('-') : [];
    var extras = [], seen = {};
    ana.forEach(function (tk) {
      String(tk).split('-').forEach(function (x) {
        if (pairSet.indexOf(x) < 0 && !seen[x]) { seen[x] = 1; extras.push(parseInt(x, 10)); }
      });
    });
    if (!extras.length) {
      tickets.concat(ana).forEach(function (tk) {
        String(tk).split('-').forEach(function (x) { if (!seen[x]) { seen[x] = 1; extras.push(parseInt(x, 10)); } });
      });
    }
    function bitFor(no) {
      var e = by[no];
      if (!e) return no + '号';
      var attr = '';
      var rs = rankOf(no, 'st', -1), rl = rankOf(no, 'lr', 1), rm = rankOf(no, 'm2', 1);
      if (rs && rs.r === 1 && val(e, 'st') !== null) attr = '平均ST' + t(e, 'st', 2) + (rs.tie > 1 ? 'が最速タイ' : 'が最速');
      else if (rl && rl.r === 1 && val(e, 'lr') !== null) attr = '当地勝率' + t(e, 'lr', 2) + (rl.tie > 1 ? 'がトップタイ' : 'がトップ');
      else if (rm && rm.r <= 2 && val(e, 'm2') !== null) attr = 'モーター2連' + t(e, 'm2', 1, '%');
      else if (val(e, 'lr') !== null) attr = '当地勝率' + t(e, 'lr', 2);
      else attr = '全国勝率' + t(e, 'nr', 2);
      return e.no + '号' + e.nm + '（' + attr + '）';
    }
    var L3 = '';
    if (ana.length) {
      L3 = '穴は' + ana.join('・') + 'の' + ana.length + '点。';
      if (extras.length) L3 += extras.slice(0, 2).map(bitFor).join('・') + 'が絡む高配当を狙い足す。';
      else L3 += '配当を大きく狙う目を増やす。';
    } else {
      L3 = '穴はなし。';
    }
    var rows = [['軸', L1], ['相手', L2], ['穴', L3]];
    var li = '';
    for (var i = 0; i < rows.length; i++) {
      li += '<li class="why5-li"><span class="why5-n" aria-hidden="true">' + (i + 1) + '</span><span class="why5-kd">' + rows[i][0] + '</span><span class="why5-tx">' + glify(rows[i][1]) + '</span></li>';
    }
    return '<section class="why5" aria-label="なぜこの5点？ 3行解説">' +
      '<div class="why5-head"><span class="why5-title">' + ic('help') + ' なぜこの5点？</span><span class="why5-sub">データから自動解説・3行</span></div>' +
      '<ol class="why5-list">' + li + '</ol></section>';
  }

  // ---------------------------------------------------------------- race results (10分おき自動反映)
  function fmtInt(n) {
    return String(Math.round(Number(n))).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  }
  // 数字が大きくなってもはみ出さないよう、収まらない時だけフォントを 1px ずつ縮める（枠は最初から広め・通常は縮まない）
  function fitShrink(el, box, maxPx, minPx) {
    if (!el || !box) return;
    var px = maxPx;
    el.style.fontSize = px + 'px';
    // 2026-12-27: 横並びの行（ラベル＋値）では、同じ行にある他要素（ラベル）の幅と隙間を差し引いた実効幅で判定する（値がラベルに重ならないよう）
    var wrap = el.parentNode, used = 0;
    if (wrap && wrap !== box && wrap.getBoundingClientRect) {
      var wr = wrap.getBoundingClientRect(), kids = box.children || [];
      for (var i = 0; i < kids.length; i++) {
        var k = kids[i];
        if (k === wrap || (k.contains && k.contains(el))) continue;
        var kr = k.getBoundingClientRect();
        if (kr.width > 0 && kr.bottom > wr.top + 1 && kr.top < wr.bottom - 1 && kr.right <= wr.left + 1) used += kr.width + 4;
      }
    }
    function tooWide() {
      if (used > 0) {
        var w = 0, ch = wrap.children || [];
        for (var j = 0; j < ch.length; j++) w += ch[j].getBoundingClientRect().width + (j ? 2 : 0);
        if (w > (box.clientWidth - used) + 0.5) return true;
      }
      return box.scrollWidth > box.clientWidth + 0.5;
    }
    var guard = 0;
    while (guard < 16 && tooWide() && px > minPx) {
      px -= 1; el.style.fontSize = px + 'px'; guard++;
    }
  }
  // 場データ d(venue json) のレース rno の確定結果（無ければ null）。日付が違う results.json は無視する。
  function resFor(d, rno) {
    if (!RESULTS || !RESULTS.venues || !d) return null;
    if (d.date && RESULTS.date && String(RESULTS.date) !== String(d.date)) return null;
    var v = RESULTS.venues[String(d.jcd)];
    if (!v) return null;
    var r = v[String(rno)];
    if (!r || !r.o || r.o.length < 3) return null;
    return r;
  }
  // results.json のレース記録そのもの（確定・中止・不成立のどれでも返す。記録なしは null）
  function resEntry(d, rno) {
    if (!RESULTS || !RESULTS.venues || !d) return null;
    if (d.date && RESULTS.date && String(RESULTS.date) !== String(d.date)) return null;
    var v = RESULTS.venues[String(d.jcd)];
    if (!v) return null;
    var r = v[String(rno)];
    if (!r || typeof r !== 'object') return null;
    return r;
  }
  // 中止（返還）または不成立（返還）のレースならその記録を返す
  function resRefund(d, rno) {
    var r = resEntry(d, rno);
    if (r && (r.status === 'canceled' || r.status === 'void')) return r;
    // 2027-01-01: results.json が未取得でも、個別場JSON（data/{jcd}.json）側の cxl フラグがあれば中止として扱う
    if (!RESULTS || !RESULTS.venues) {
      var rr = d && d.races ? d.races[rno - 1] : null;
      if (rr && rr.cxl) return { status: 'canceled', reason: String(rr.cxl) };
    }
    return null;
  }
  // 2027-01-01: 中止の理由（中止順延／中止／不成立）を results.json の reason から返す
  function cxlReasonText(r) {
    if (!r) return '中止';
    if (r.status === 'void' || r.reason === '不成立') return '不成立';
    var why = r.reason ? String(r.reason) : '';
    return why || '中止';
  }
  function refundLabel(r) {
    return (r && r.status === 'void') ? '不成立' : '中止';
  }
  // 場の開催中止・打ち切り情報（results.json の canceled サマリ。無ければレース単位の canceled から導出）
  function venueCanceled(jcd, date) {
    if (!RESULTS || !RESULTS.venues) return null;
    if (date && RESULTS.date && String(RESULTS.date) !== String(date)) return null;
    var s = RESULTS.canceled && RESULTS.canceled[String(jcd)];
    if (s && typeof s === 'object') return s;
    var v = RESULTS.venues[String(jcd)];
    if (!v) return null;
    var from = 0, n = 0;
    for (var k = 1; k <= 12; k++) {
      var e = v[String(k)];
      if (e && e.status === 'canceled') { n++; if (!from) from = k; }
    }
    if (n) return { from: from, label: (from > 1 ? from + 'R以降中止' : '中止') };
    return null;
  }
  // 厳選10R（5点＝tickets+ana）の的中判定
  function resHit(d, rno, res) {
    if (!res) return false;
    if (res.hit === true) return true;
    if (d && d.feat && d.feat.r === rno) {
      var key = res.o.slice(0, 3).join('-');
      var list = (d.feat.tickets || []).concat(d.feat.ana || []);
      return list.indexOf(key) >= 0;
    }
    return false;
  }
  // 2026-12-30: 3連単の人気順位（results.json の pop）。未取得・古いデータは null（表示は何も出さない）
  function resPop(res) {
    if (!res) return null;
    var v = res.pop;
    if (v === null || v === undefined || v === '') return null;
    var n = Number(v);
    if (!isFinite(n) || n < 1) return null;
    return Math.round(n);
  }
  function popTxt(res) {
    var p = resPop(res);
    return p === null ? '' : (p + '番人気');
  }
  function popNumTxt(p) {
    return (p === null || p === undefined) ? '' : (p + '番人気');
  }
  // 保存済みチケット/ログの result から人気順位を引く（result に無ければ当日 RESULTS から補完。無ければ null）
  function resPopFor(result, date, jcd, rno) {
    var p = resPop(result);
    if (p !== null) return p;
    if (RESULTS && RESULTS.venues && (!date || !RESULTS.date || String(RESULTS.date) === String(date))) {
      var v = RESULTS.venues[String(jcd)];
      var e = v && v[String(rno)];
      return resPop(e);
    }
    return null;
  }
  // レースカード内の1行コンパクト結果バー（確定したR・中止/不成立のRのみ。未終了Rは空文字＝UIゼロ邪魔）
  function resultBarHtml(d, rno) {
    var res = resFor(d, rno);
    if (!res) {
      var rfd = resRefund(d, rno);
      if (!rfd) return '';
      var isVoid = rfd.status === 'void';
      var cxlWhy = cxlReasonText(rfd);
      // 2027-01-01: 390px幅で省略されないよう、中止順延は「中止順延（返還）となりました」の短い文言にする
      var cxlLabel = isVoid ? 'このレースは不成立（返還）となりました' : (cxlWhy === '中止順延' ? '中止順延（返還）となりました' : ('このレースは' + cxlWhy + '（返還）となりました'));
      return '<div class="rc-result is-canceled' + (isVoid ? ' is-void' : '') + (cxlWhy === '中止順延' ? ' is-postponed' : '') + '" role="status" aria-label="' + esc(cxlLabel) + '">' +
        '<span class="rr-kon">' + esc(cxlWhy) + '</span>' +
        '<span class="rr-cxl-tx">' + esc(cxlLabel) + '</span>' +
        '</div>';
    }
    var hit = resHit(d, rno, res);
    var o = res.o.slice(0, 3);
    var order = o.map(function (n) { return boat(n, 'xs'); }).join('<span class="rr-dash">-</span>');
    var hasPay = res.p !== null && res.p !== undefined && res.p !== '';
    var pay = hasPay ? fmtInt(res.p) + '<small>円</small>' : '—';
    var kimari = (typeof res.k === 'string' && res.k) ? res.k : '';
    var pop = popTxt(res);
    var aria = '確定 ' + o.join('-') + (pop ? '（' + pop + '）' : '') + ' ／ 3連単 ' + (hasPay ? fmtInt(res.p) + '円' : '—') + (kimari ? ' ／ 決まり手 ' + kimari : '') + (hit ? ' 的中' : '');
    return '<div class="rc-result' + (hit ? ' is-hit' : '') + '" role="status" aria-label="' + esc(aria) + '">' +
      '<span class="rr-kon">確定</span>' +
      '<span class="rr-order">' + order + '</span>' +
      (kimari ? '<span class="rr-kimari" title="決まり手">' + esc(kimari) + '</span>' : '') +
      (pop
        ? '<span class="rr-paycol"><span class="rr-gt"><span class="rr-g">3連単</span><span class="rr-pop">' + pop + '</span></span><span class="rr-pay">' + pay + '</span></span>'
        : '<span class="rr-slash">／</span><span class="rr-g">3連単</span><span class="rr-pay">' + pay + '</span>') +
      (hit ? '<span class="rr-hit hit-badge">' + ic('crown') + ' 的中！</span>' : '') +
      '</div>';
  }
  function applyPills() {
    pills.forEach(function (p) {
      var old = p.querySelector('.rp-res');
      if (old) old.parentNode.removeChild(old);
      // 結果バッジ（的中／不的中／中止）は時刻（右端）のすぐ左に右寄せで縦一列に揃える。
      // 未確定の間も空の行（.is-wait）を置いて10ボタンの高さ・列を揃える。
      var b = document.createElement('span');
      b.className = 'rp-res is-wait';
      b.setAttribute('aria-hidden', 'true');
      var ready = false;
      if (RESULTS && RESULTS.venues) {
        var jcd = p.getAttribute('data-jcd');
        var fr = parseInt(p.getAttribute('data-feat-r') || '12', 10) || 12;
        var date = p.getAttribute('data-date') || '';
        var dateOk = !(date && RESULTS.date && String(RESULTS.date) !== date);
        var v = dateOk ? RESULTS.venues[jcd] : null;
        var res = v && v[String(fr)];
        if (res && (res.status === 'canceled' || res.status === 'void')) {
          var rpWhy = cxlReasonText(res);
          b.className = 'rp-res is-cxl' + (res.status === 'void' ? ' is-void' : '') + (rpWhy === '中止順延' ? ' is-postponed' : '');
          b.textContent = rpWhy;
          b.setAttribute('aria-hidden', 'false');
          ready = true;
        } else if (res && res.o && res.o.length >= 3) {
          var key = res.o.slice(0, 3).join('-');
          var tickets = (p.getAttribute('data-tickets') || '').split(',').filter(Boolean);
          if (!tickets.length && res.hit !== true) {
            // 予想が無いレースは 不的中 と出さず ニュートラルに「締切済」
            b.className = 'rp-res is-closednote';
            b.textContent = '締切済';
          } else {
            var hit = res.hit === true || tickets.indexOf(key) >= 0;
            b.className = 'rp-res ' + (hit ? 'is-hit' : 'is-miss');
            b.textContent = hit ? '的中' : '不的中';
          }
          b.setAttribute('aria-hidden', 'false');
          ready = true;
        }
      }
      if (!ready) {
        b.className = 'rp-res is-wait';
        b.textContent = '';
      }
      p.appendChild(b);
    });
  }
  function applyResults() {
    if (!RESULTS || !RESULTS.venues) return;
    tiles.forEach(function (t) {
      if (t.classList.contains('is-off')) return;
      var jcd = t.getAttribute('data-jcd');
      var v = RESULTS.venues[jcd];
      var date = t.getAttribute('data-date') || '';
      var dateOk = (!date || !RESULTS.date || String(RESULTS.date) === date);
      var done = false, cxlN = 0, settledN = 0;
      if (v && dateOk) {
        for (var k in v) {
          var e = v[k];
          if (!e || typeof e !== 'object') continue;
          if (e.status === 'canceled') cxlN++;
          else if (e.status === 'void' || (e.o && e.o.length >= 3)) settledN++;
        }
        done = settledN >= 12;
      }
      var vc = dateOk ? venueCanceled(jcd, date) : null;
      var canceled = (cxlN > 0 || !!vc);
      var was = t.classList.contains('is-done');
      t.classList.toggle('is-canceled', canceled);
      t.classList.toggle('is-done', done && !canceled);
      if (canceled) {
        t.classList.remove('dl-warn', 'dl-urgent');
        var dEl = t.querySelector('.vt-dl');
        if (dEl) dEl.textContent = '';
        var cxlTag = t.querySelector('.vt-cxl');
        // 2027-01-01: タイルも「中止順延」「4R以降中止順延」など実際の理由を出す（全R中止の場だけ紫タイルではなく中止表示）
        if (cxlTag) cxlTag.textContent = (vc && vc.label) ? String(vc.label) : '中止';
        var al0 = t.getAttribute('aria-label') || '';
        if (al0.indexOf('中止') < 0) t.setAttribute('aria-label', al0 + ' ' + ((vc && vc.label) ? vc.label : '中止（返還）'));
      } else if (done) {
        t.classList.remove('dl-warn', 'dl-urgent');
        var dEl2 = t.querySelector('.vt-dl');
        if (dEl2) dEl2.textContent = '';
        if (!was) {
          var al = t.getAttribute('aria-label') || '';
          if (al.indexOf('全R終了') < 0) t.setAttribute('aria-label', al + ' 全R終了');
        }
      }
    });
    applyPills();
    applyRankResults();
    ['all', 'free'].forEach(function (k) {
      var v = views[k];
      if (!v || !v.jcd) return;
      var d = cache[v.jcd];
      if (!d) return;
      renderNav(v, d, v.rno || 12);
      renderCard(v, d, v.rno || 12, v.tab);
    });
    refreshTileTimes();
  }

  // ---------------------------------------------------------------- おすすめ: 鉄板・波乱レースランキング（TOP20）
  //  並び替え: 期待度順（既定・data-rank順）｜締切時間順（data-time昇順）
  //  絞り込み: すべて｜鉄板（堅い+やや堅い）｜波乱（中穴ボタンは 2026-12-26 に削除）
  //  確定後: results.json から 的中/不的中 ＋ 3連単配当 を自動表示
  //   （鉄板=1着が1号艇で的中／波乱=1着が2〜6号艇で的中。波乱的中で配当1万円以上は万舟として強調）
  var RR = { sort: 'score', filter: 'all' };
  var RR_FILTER_LABEL = { all: 'すべて', katai: '鉄板', haran: '波乱' };
  function rrMatchFilter(it, f) {
    if (f === 'all') return true;
    var c = it.getAttribute('data-cls') || '';
    if (f === 'katai') return c === 'katai' || c === 'yayakatai';
    return c === f;
  }
  function rrApply() {
    var lists = Array.prototype.slice.call(document.querySelectorAll('.rr-list[data-rr-mode]'));
    if (!lists.length) return;
    // 絞り込みに応じて該当しない方のランキングセクション箱ごと隠す（CSS: #panel-pick[data-rrfilter=...]）
    var pickPanel = document.getElementById('panel-pick');
    if (pickPanel) pickPanel.setAttribute('data-rrfilter', RR.filter || 'all');
    var total = 0;
    lists.forEach(function (list) {
      var mode = list.getAttribute('data-rr-mode');
      var items = Array.prototype.slice.call(list.querySelectorAll('.rr-item'));
      items.sort(function (a, b) {
        if (RR.sort === 'time') {
          var ta = a.getAttribute('data-time') || '', tb = b.getAttribute('data-time') || '';
          if (ta !== tb) return ta < tb ? -1 : 1;
        }
        return (+a.getAttribute('data-rank') || 0) - (+b.getAttribute('data-rank') || 0);
      });
      var shown = 0;
      items.forEach(function (it) {
        list.appendChild(it);
        var ok = rrMatchFilter(it, RR.filter);
        it.style.display = ok ? '' : 'none';
        it.setAttribute('aria-hidden', ok ? 'false' : 'true');
        if (ok) shown++;
      });
      var emp = document.querySelector('[data-rr-empty="' + mode + '"]');
      if (emp) { if (shown) emp.setAttribute('hidden', ''); else emp.removeAttribute('hidden'); }
      total += shown;
    });
    var cnt = document.getElementById('rr-count');
    if (cnt) {
      var fl = RR_FILTER_LABEL[RR.filter] || 'すべて';
      cnt.textContent = (RR.filter === 'all' ? '' : ('「' + fl + '」で絞り込み：')) + '該当 ' + total + 'R（鉄板・波乱 各TOP20）';
    }
    Array.prototype.forEach.call(document.querySelectorAll('.rr-seg-btn[data-rr-sort]'), function (b) {
      var on = b.getAttribute('data-rr-sort') === RR.sort;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    Array.prototype.forEach.call(document.querySelectorAll('.rr-filt-btn[data-rr-filter]'), function (b) {
      var on = b.getAttribute('data-rr-filter') === RR.filter;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
  }

  // ---------------------------------------------------------------- ピックアップ: サブタブ（すべて／鉄板／波乱）
  //  #panel-pick の data-pksub を切り替え、CSS で表示セクションを出し分ける
  var PKSUB = 'all';
  var PKSUB_LABEL = { all: 'すべて', katai: '鉄板', haran: '波乱' };
  function pkSubSet(name) {
    if (!PKSUB_LABEL[name]) name = 'all';
    PKSUB = name;
    var panel = document.getElementById('panel-pick');
    if (panel) panel.setAttribute('data-pksub', name);
    Array.prototype.forEach.call(document.querySelectorAll('.pksub-btn[data-pksub]'), function (b) {
      var on = b.getAttribute('data-pksub') === name;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    // サブタブ（すべて/鉄板/波乱）と TOP20 の絞り込み（RR.filter）は同じ絞り込み → 常に同期する。
    //   片方だけ「波乱」・もう片方が「鉄板」のままだと、CSS の [data-pksub] と [data-rrfilter] が
    //   それぞれ逆側のランキング箱を隠して両方消える（鉄板ランキングが表示されないバグ）→ 同期で防止。
    if (RR.filter !== name) { RR.filter = name; rrApply(); }
  }
  // 締切前の有効な「緊急・妙味レース」か（closed フラグ・確定結果・締切時刻で判定）
  function evrIsOpen(r) {
    if (!r || !r.jcd || !r.rno) return false;
    if (r.closed === true || r.closed === 'true') return false;
    if (evrResultFor(r.jcd, r.rno)) return false;
    var now = jstNow();
    if (now && now.date && DAY && DAY.date) {
      if (now.date > String(DAY.date)) return false;
      if (now.date === String(DAY.date)) {
        var m = raceMinutes(r.time);
        if (m !== null && now.mins >= m) return false;
      }
    }
    return true;
  }
  function valueOpenCount() {
    if (!VALUE || !Array.isArray(VALUE.races)) return 0;
    if (DAY && DAY.isCurrent === false) return 0;
    if (DAY && DAY.date && VALUE.date && String(VALUE.date) !== String(DAY.date)) return 0;
    var n = 0;
    VALUE.races.forEach(function (r) { if (evrIsOpen(r)) n++; });
    return n;
  }
  function syncMtabBarH() {
    var b = document.querySelector('.mtab-bar');
    if (b && b.offsetHeight) document.documentElement.style.setProperty('--mtabbar-h', b.offsetHeight + 'px');
    var a = document.getElementById('archbar');
    if (a && a.offsetHeight) document.documentElement.style.setProperty('--archbar-h', a.offsetHeight + 'px');
  }
  function updateEvrAlert() {
    var n = valueOpenCount();
    var on = n > 0;
    // 上段「緊急・妙味」メインタブ: 赤点滅＋件数バッジ
    var evrTab = document.querySelector('.mtab[data-maintab="evr"]');
    if (evrTab) {
      evrTab.classList.toggle('has-evr-alert', on);
      evrTab.classList.toggle('has-evr-badge', on);
      if (on) evrTab.setAttribute('data-evr-count', String(n)); else evrTab.removeAttribute('data-evr-count');
      evrTab.setAttribute('aria-label', '緊急妙味R' + (on ? '（発生中 ' + n + '件）' : ''));
    }
    // 上段「ピックアップ」メインタブ: バッジ・点滅なし（赤バッジ／赤点滅は「緊急・妙味」タブのみ）
    var pickTab = document.querySelector('.mtab[data-maintab="pick"]');
    if (pickTab) {
      pickTab.classList.remove('has-evr-badge', 'has-evr-alert');
      pickTab.removeAttribute('data-evr-count');
    }
    // メインタブバー直下の1タップ直行バナー（0件なら非表示）
    var banner = document.getElementById('evr-banner');
    if (banner) {
      if (on) banner.removeAttribute('hidden'); else banner.setAttribute('hidden', '');
      var bn = document.getElementById('evr-banner-n');
      if (bn) bn.textContent = String(n);
    }
    // 上段「<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M12 21.2c3.3 0 5.5-2.5 5.5-5.7 0-2.4-1.5-4-3-5.4-.6 1-1.3 1.7-2.2 2.1.2-2.6-.6-5.2-2.3-7.8-1 2.8-3.4 4.4-3.4 7.6 0 4.6 2.1 9.2 5.4 9.2z"/></svg> 緊急前付R」メインタブ: 青点滅＋件数バッジ、青テロップ（#mae-banner）
    var mn = maeOpenCount();
    var mOn = mn > 0;
    var maeTab = document.querySelector('.mtab[data-maintab="mae"]');
    if (maeTab) {
      maeTab.classList.toggle('has-mae-alert', mOn);
      maeTab.classList.toggle('has-mae-badge', mOn);
      if (mOn) maeTab.setAttribute('data-mae-count', String(mn)); else maeTab.removeAttribute('data-mae-count');
      maeTab.setAttribute('aria-label', '緊急前付R' + (mOn ? '（発生中 ' + mn + '件）' : ''));
    }
    var mBanner = document.getElementById('mae-banner');
    if (mBanner) {
      if (mOn) mBanner.removeAttribute('hidden'); else mBanner.setAttribute('hidden', '');
      var mbn = document.getElementById('mae-banner-n');
      if (mbn) mbn.textContent = String(mn);
    }
    // 上段「🟢 緊急チルトR」メインタブ: 緑点滅＋件数バッジ、緑テロップ（#tilt-banner）
    var tn = tiltOpenCount();
    var tOn = tn > 0;
    var tiltTab = document.querySelector('.mtab[data-maintab="tilt"]');
    if (tiltTab) {
      tiltTab.classList.toggle('has-tilt-alert', tOn);
      tiltTab.classList.toggle('has-tilt-badge', tOn);
      if (tOn) tiltTab.setAttribute('data-tilt-count', String(tn)); else tiltTab.removeAttribute('data-tilt-count');
      tiltTab.setAttribute('aria-label', '緊急チルトR' + (tOn ? '（発生中 ' + tn + '件）' : ''));
    }
    var tBanner = document.getElementById('tilt-banner');
    if (tBanner) {
      if (tOn) tBanner.removeAttribute('hidden'); else tBanner.setAttribute('hidden', '');
      var tbn = document.getElementById('tilt-banner-n');
      if (tbn) tbn.textContent = String(tn);
    }
    updateEvrCountdowns();
    syncMtabBarH();
  }
  // 緊急・妙味カードの締切カウントダウン（締切 15:38 の横に「あと5分」／1分未満は「あと◯秒」／締切で「まもなく」）
  function evrCountdownText(date, hhmm) {
    var m = /^(\d{1,2}):(\d{2})$/.exec(String(hhmm || ''));
    if (!m) return '';
    var nowJst = new Date(Date.now() + 9 * 3600 * 1000);
    var today = nowJst.toISOString().slice(0, 10);
    if (date) {
      if (today < String(date)) return '';
      if (today > String(date)) return '';
    }
    var close = parseInt(m[1], 10) * 3600 + parseInt(m[2], 10) * 60;
    var nowSec = nowJst.getUTCHours() * 3600 + nowJst.getUTCMinutes() * 60 + nowJst.getUTCSeconds();
    var rem = close - nowSec;
    if (rem <= 0) return 'まもなく';
    if (rem < 60) return 'あと' + rem + '秒';
    var mins = Math.floor(rem / 60);
    if (mins >= 60) return 'あと' + Math.floor(mins / 60) + '時間' + (mins % 60) + '分';
    return 'あと' + mins + '分';
  }
  // 緊急・妙味カードの並び順：締切時刻が近い順（昇順）→ 同じ時刻なら場コード→R番号
  function evrTimeAsc(a, b) {
    var ma = raceMinutes(a.time), mb = raceMinutes(b.time);
    var va = ma == null ? 9999 : ma, vb = mb == null ? 9999 : mb;
    if (va !== vb) return va - vb;
    var ja = String(a.jcd || ''), jb = String(b.jcd || '');
    if (ja !== jb) return ja < jb ? -1 : 1;
    return (parseInt(a.rno, 10) || 0) - (parseInt(b.rno, 10) || 0);
  }
  var EVR_RERENDER_T = 0;
  function updateEvrCountdowns() {
    var els = document.querySelectorAll('.evr-cd[data-close], .mae-cd[data-close], .tilt-cd[data-close]');
    if (!els.length) return;
    var closedNow = false;
    Array.prototype.forEach.call(els, function (el) {
      var t = evrCountdownText(el.getAttribute('data-date') || '', el.getAttribute('data-close') || '');
      if (el.textContent !== t) el.textContent = t;
      if (t === 'まもなく') closedNow = true;
    });
    // 発生中カードの締切時刻を過ぎたら（カウントダウンが「まもなく」になったら）、
    // 下の「本日の履歴・確定結果」へ移すため再描画する（1回だけ・0.8秒後）。
    if (closedNow && !EVR_RERENDER_T) {
      EVR_RERENDER_T = setTimeout(function () { EVR_RERENDER_T = 0; if (typeof renderValueRaces === 'function') renderValueRaces(); if (typeof renderMaeRaces === 'function') renderMaeRaces(); if (typeof renderTiltRaces === 'function') renderTiltRaces(); }, 800);
    }
  }
  function applyRankResults() {
    var items = Array.prototype.slice.call(document.querySelectorAll('.rr-item[data-jcd]'));
    if (!items.length) return;
    items.forEach(function (it) {
      var slot = it.querySelector('[data-res-slot]');
      if (!slot) return;
      slot.className = 'rr-res';
      var jcd = it.getAttribute('data-jcd');
      var rno = parseInt(it.getAttribute('data-rno'), 10) || 0;
      var mode = it.getAttribute('data-rr-mode') || '';
      var e = null;
      if (RESULTS && RESULTS.venues && (!RESULTS.date || !DAY.date || String(RESULTS.date) === String(DAY.date))) {
        var v = RESULTS.venues[String(jcd)];
        e = v ? v[String(rno)] : null;
      }
      if (!e || typeof e !== 'object') { slot.innerHTML = ''; return; }
      if (e.status === 'canceled' || e.status === 'void') {
        slot.innerHTML = '<span class="rr-cxl">' + esc(cxlReasonText(e)) + '</span>';
        return;
      }
      if (!e.o || e.o.length < 3) { slot.innerHTML = ''; return; }
      var o = e.o.slice(0, 3);
      var hit = (mode === 'katai') ? (o[0] === 1) : (o[0] !== 1);
      var pay = (e.p !== null && e.p !== undefined && e.p !== '') ? Number(e.p) : null;
      var manbari = !!(hit && mode === 'haran' && pay !== null && isFinite(pay) && pay >= 10000);
      slot.className = 'rr-res' + (manbari ? ' is-manbari' : '');
      var html = hit
        ? '<span class="rr-hit">' + (manbari ? '的中・万舟' : '的中') + '</span>'
        : '<span class="rr-miss">不的中</span>';
      // 確定結果 3-1-4 は色付き艇番ピル（.tb b3 / b1 / b4）で表示
      html += '<span class="rr-ord" aria-label="確定 ' + esc(o.join('-')) + '">' +
        o.map(function (b) { return '<span class="tb b' + esc(b) + '">' + esc(b) + '</span>'; }).join('<span class="rr-dash" aria-hidden="true">-</span>') +
        '</span>';
      var pop = popTxt(e);
      if (pop) html += '<span class="pop-pill rr-pop">' + pop + '</span>';
      if (pay !== null && isFinite(pay)) html += '<span class="rr-pay">' + fmtInt(pay) + '円</span>';
      slot.innerHTML = html;
    });
  }

  // ページ表示時に ./data/results.json?t=... を非同期取得。ファイル無し／未開催時間帯でもエラーにせず通常表示のまま。
  function loadResults() {
    return fetch(DATA_BASE + 'results.json?t=' + Date.now(), { cache: 'no-store' })
      .then(function (res) {
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.json();
      })
      .then(function (j) {
        if (j && typeof j === 'object' && j.venues && typeof j.venues === 'object') {
          RESULTS = j;
          pgReconcile();
          pgFreeReconcile();
          vrLogReconcile();
          applyResults();
          applyDayCounts();
          applyValueResults();
          pgRenderAll();
          renderStats();
          vrOnResults();
          hitUnreadAutoClear();
          hitUnreadSync();
          if (typeof renderMaeRaces === 'function') renderMaeRaces();
          if (typeof renderTiltRaces === 'function') renderTiltRaces();
        }
      })
      .catch(function () { /* 無ければ通常表示のまま */ });
  }

  // ---------------------------------------------------------------- 2027-01-01: 中止・順延の件数連動
  //   results.json の canceled から「実際の開催場数・レース数・中止順延場」を算出し、
  //   タイトル・meta・ヒーロー・フッター・全場データのaria・中止バナー・水面データ節へ反映する。
  function dayCountInfo() {
    var tv = 0, tr = 0, cr = 0, fv = 0, cv = 0, items = [];
    tiles.forEach(function (t) {
      if (t.classList.contains('is-off')) return;
      var jcd = t.getAttribute('data-jcd');
      if (!jcd) return;
      var times = tileTimes(t) || [];
      var n = times.length || 12;
      tv += 1; tr += n;
      var date = t.getAttribute('data-date') || '';
      if (!RESULTS || !RESULTS.venues) return;
      if (date && RESULTS.date && String(RESULTS.date) !== String(date)) return;
      var v = RESULTS.venues[String(jcd)] || {};
      var cxl = {};
      for (var k in v) {
        if (!Object.prototype.hasOwnProperty.call(v, k)) continue;
        var e = v[k]; var rn = Number(k);
        if (e && typeof e === 'object' && e.status === 'canceled' && rn >= 1 && rn <= n) cxl[rn] = e.reason || '中止';
      }
      var vc = venueCanceled(jcd, date);
      if (vc && vc.from) {
        for (var r = Number(vc.from); r <= n; r++) if (!cxl[r]) cxl[r] = (String(vc.label || '').indexOf('順延') >= 0 ? '中止順延' : '中止');
      }
      var ks = Object.keys(cxl).map(Number).sort(function (a, b) { return a - b; });
      if (!ks.length) return;
      cr += ks.length; cv += 1;
      var isFull = ks.length >= n;
      if (isFull) fv += 1;
      var label = (vc && vc.label) ? String(vc.label) : '';
      if (!label) label = ks[0] > 1 ? (ks[0] + 'R以降' + cxl[ks[0]]) : cxl[ks[0]];
      var nmEl = t.querySelector('.vt-name');
      items.push({ jcd: String(jcd), name: nmEl ? nmEl.textContent : String(jcd), label: label, full: isFull, count: ks.length });
    });
    items.sort(function (a, b) { return (b.full ? 1 : 0) - (a.full ? 1 : 0) || a.jcd.localeCompare(b.jcd); });
    return { tv: tv, tr: tr, hv: tv - fv, hr: tr - cr, fv: fv, cv: cv, cr: cr, any: cr > 0, items: items };
  }

  function cxlNoteText(c) {
    return '中止・順延' + c.cr + 'R' + (c.fv ? '・全R中止' + c.fv + '場' : '');
  }
  function cxlShortText(c) {
    return c.fv ? ('中止・順延' + c.fv + '場') : ('中止・順延' + c.cr + 'R');
  }

  function applyWaterCounts(c) {
    var panel = document.querySelector('.m-panel[data-panel="water"]');
    if (!panel) return;
    var cards = Array.prototype.slice.call(panel.querySelectorAll('.wg-card'));
    if (!cards.length) return;
    var fullMap = {}, fullNames = {};
    (c.items || []).forEach(function (it) { if (it.full) { fullMap[it.jcd] = 1; fullNames[it.name] = 1; } });
    var shown = [];
    cards.forEach(function (card) {
      var j = String(card.id || '').replace(/^wg-/, '');
      var off = !!fullMap[j];
      card.style.display = off ? 'none' : '';
      if (!off) {
        var strong = card.querySelector('.wg-in strong');
        var v = strong ? parseFloat(String(strong.textContent).replace(/[^\d.]/g, '')) : NaN;
        shown.push({ card: card, in1: isFinite(v) ? v : -1 });
      }
    });
    var n = shown.length;
    shown.forEach(function (x) {
      var rank = 1 + shown.filter(function (y) { return y.in1 > x.in1; }).length;
      var foot = x.card.querySelector('.wg-in-foot span');
      if (foot) foot.textContent = String(foot.textContent).replace(/^\d+場中\s*\d+位/, n + '場中 ' + rank + '位');
    });
    panel.setAttribute('aria-label', n + '場 水面データ');
    var h2 = panel.querySelector('h2.blk-title');
    if (h2) h2.innerHTML = h2.innerHTML.replace(/\d+場\s*水面データ/, n + '場 水面データ');
    Array.prototype.slice.call(panel.querySelectorAll('.wg-panel-head span')).forEach(function (sp) {
      if (/場比較/.test(sp.textContent)) sp.textContent = sp.textContent.replace(/\d+場比較/, n + '場比較');
    });
    var k = 0;
    Array.prototype.slice.call(panel.querySelectorAll('.wg-rank-list .wg-rank-row')).forEach(function (li) {
      var nmEl = li.querySelector('.wg-rank-name');
      var nm = nmEl ? String(nmEl.textContent).trim() : '';
      if (fullNames[nm]) { li.style.display = 'none'; return; }
      k += 1;
      var no = li.querySelector('.wg-rank-no'); if (no) no.textContent = String(k);
      li.classList.remove('is-top3'); if (k <= 3) li.classList.add('is-top3');
    });
  }

  function applyDayCounts() {
    var c = dayCountInfo();
    if (!c || !c.tv) return;
    var fullCnt = '全' + c.tv + '場' + c.tr + 'レース';
    var heldCnt = '開催' + c.hv + '場' + c.hr + 'レース';
    var note = cxlNoteText(c), short = cxlShortText(c);
    var titleRe = /(?:全|開催)\d+場\d+レース出走表(?:（中止・順延\d+(?:場|R)）)?/;
    var titleNew = c.any ? (heldCnt + '出走表（' + short + '）') : (fullCnt + '出走表');
    try { document.title = String(document.title || '').replace(titleRe, titleNew); } catch (e) { /* ignore */ }
    function setAttr(sel, attr, fn) {
      var el = document.querySelector(sel);
      if (!el) return;
      var v = el.getAttribute(attr) || '';
      var nv = fn(v);
      if (nv !== v) el.setAttribute(attr, nv);
    }
    setAttr('meta[name="description"]', 'content', function (v) {
      return v.replace(/全\d+場(?:中\d+場)?・1R〜12R（(?:全)?\d+レース(?:\／[^）]*)?）/, c.any ? ('全' + c.tv + '場中' + c.hv + '場・1R〜12R（' + c.hr + 'レース／' + note + '）') : ('全' + c.tv + '場・1R〜12R（全' + c.tr + 'レース）'));
    });
    setAttr('meta[property="og:title"]', 'content', function (v) { return v.replace(titleRe, titleNew); });
    ['meta[property="og:description"]', 'meta[name="twitter:description"]'].forEach(function (sel) {
      setAttr(sel, 'content', function (v) {
        return v.replace(/全\d+場(?:中\d+場)?\d+R(?:（中止・順延\d+(?:場|R)）)?の公式出走表/, c.any ? ('全' + c.tv + '場中' + c.hv + '場' + c.hr + 'R（' + short + '）の公式出走表') : ('全' + c.tv + '場' + c.tr + 'Rの公式出走表'));
      });
    });
    var hvEl = document.querySelector('#hc-venues b'); if (hvEl) hvEl.textContent = String(c.hv);
    var hrEl = document.querySelector('#hc-races b'); if (hrEl) hrEl.textContent = String(c.hr);
    var hcCxl = document.getElementById('hc-cxl');
    if (c.any) {
      if (!hcCxl) {
        var hrLi = document.getElementById('hc-races');
        if (hrLi && hrLi.parentNode) {
          hcCxl = document.createElement('li'); hcCxl.id = 'hc-cxl'; hcCxl.className = 'hc-cxl';
          hrLi.parentNode.insertBefore(hcCxl, hrLi.nextSibling);
        }
      }
      if (hcCxl) { hcCxl.innerHTML = c.fv ? ('<b>' + c.fv + '</b>場中止・順延') : ('<b>' + c.cr + '</b>R中止・順延'); hcCxl.hidden = false; }
    } else if (hcCxl && hcCxl.parentNode) {
      hcCxl.parentNode.removeChild(hcCxl);
    }
    var allPanel = document.querySelector('.m-panel[data-panel="all"]');
    if (allPanel) allPanel.setAttribute('aria-label', '全場データ ' + (c.any ? (heldCnt + '（' + short + '）') : fullCnt));
    var noteEl = document.getElementById('cxl-note');
    if (noteEl) {
      if (c.any) {
        var parts = c.items.map(function (it) { return it.name + '（' + it.label + '）'; });
        noteEl.innerHTML = '<b>中止・順延</b><span class="cxl-total">' + c.cv + '場（うち全R中止' + c.fv + '場）・' + c.cr + 'R：' + esc(parts.join(' ／ ')) + '。開催は' + c.hv + '場' + c.hr + 'レースです。</span>';
        noteEl.hidden = false;
      } else {
        noteEl.hidden = true; noteEl.innerHTML = '';
      }
    }
    var fsEl = document.querySelector('.foot-src');
    if (fsEl) {
      var ft = fsEl.innerHTML;
      var f2 = ft.replace(/(?:全|開催)\d+場・1R〜12R＝\d+レース(?:\／[^、<]*)?/, c.any ? ('開催' + c.hv + '場・1R〜12R＝' + c.hr + 'レース／' + note) : ('全' + c.tv + '場・1R〜12R＝' + c.tr + 'レース'));
      if (f2 !== ft) fsEl.innerHTML = f2;
    }
    applyWaterCounts(c);
  }

  // ---------------------------------------------------------------- 厳選10Rオッズ（10分おき自動反映）
  function fmtOdds(v) {
    var n = num(v);
    if (n === null || n <= 0) return null;
    var r = Math.round(n * 10) / 10;
    return r % 1 === 0 ? String(r) : r.toFixed(1);
  }
  function oddsDateOk(d) {
    if (!ODDS || !ODDS.races) return false;
    if (d && d.date && ODDS.date && String(ODDS.date) !== String(d.date)) return false;
    return true;
  }
  // そのレースの5点買い目オッズ { "5-1-4": 146.1, ... }（無ければ null）
  function oddsFor(d, rno) {
    if (!oddsDateOk(d)) return null;
    var r = ODDS.races[String(d.jcd) + '-' + rno];
    if (!r || typeof r !== 'object') return null;
    var out = {}, any = false;
    for (var k in r) {
      if (!Object.prototype.hasOwnProperty.call(r, k)) continue;
      var v = num(r[k]);
      if (v !== null && v > 0) { out[k] = v; any = true; }
    }
    return any ? out : null;
  }
  function oddsUpdated() {
    if (!ODDS || !ODDS.updated) return '';
    var m = /(\d{1,2}:\d{2})/.exec(String(ODDS.updated));
    return m ? m[1] : '';
  }
  // ページ表示時・5分ごとに ./data/odds.json?t=... を非同期取得（無くても通常表示のまま）
  function loadOdds() {
    return fetch(DATA_BASE + 'odds.json?t=' + Date.now(), { cache: 'no-store' })
      .then(function (res) {
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.json();
      })
      .then(function (j) {
        if (!j || typeof j !== 'object' || !j.races || typeof j.races !== 'object') return;
        var raw = JSON.stringify(j);
        if (raw === ODDS_RAW) return;
        ODDS_RAW = raw; ODDS = j;
        ['all', 'free'].forEach(function (k) {
          var v = views[k];
          if (!v || !v.jcd) return;
          var d = cache[v.jcd];
          if (d) renderCard(v, d, v.rno || 12, v.tab);
        });
        refreshTileTimes();
      })
      .catch(function () { /* 無ければ通常表示のまま */ });
  }

  // ---------------------------------------------------------------- 枠別データ（./data/kimarite_venue.json）
  //  全国／当地（開催場）× 1ヶ月・3ヶ月・6ヶ月・1年を1ファイルに統合。ページ表示時に1回だけ取得し、
  //  読み込めたら表示中のレースカードだけ描き直す。
  function loadKimv() {
    if (KIMV_PROMISE) return KIMV_PROMISE;
    KIMV_PROMISE = fetch('./data/kimarite_venue.json?t=' + Date.now(), { cache: 'no-store' })
      .then(function (res) {
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.json();
      })
      .then(function (j) {
        if (!j || typeof j !== 'object' || !j.racers || typeof j.racers !== 'object') throw new Error('bad kimarite data');
        KIMV = j;
        ['all', 'free'].forEach(function (k) {
          var v = views[k];
          if (!v || !v.jcd) return;
          var d = cache[v.jcd];
          if (d && v.rno) renderCard(v, d, v.rno, v.tab);
        });
        refreshTileTimes();
      })
      .catch(function () { KIMV_PROMISE = null; /* 次の機会に再試行 */ });
    return KIMV_PROMISE;
  }

  // ---------------------------------------------------------------- 直近10走（./data/recent10_1y.json・約1.7MB）
  //  ページ表示時に1回だけ取得（決まり手と同じく、読めたら表示中のレースカードだけ描き直す）。
  function loadRec10() {
    if (REC10_PROMISE) return REC10_PROMISE;
    REC10_PROMISE = fetch('./data/recent10_1y.json?t=' + Date.now(), { cache: 'no-store' })
      .then(function (res) {
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.json();
      })
      .then(function (j) {
        if (!j || typeof j !== 'object' || !j.recent || typeof j.recent !== 'object') throw new Error('bad recent10 data');
        REC10 = j;
        ['all', 'free'].forEach(function (k) {
          var v = views[k];
          if (!v || !v.jcd) return;
          var d = cache[v.jcd];
          if (d && v.rno) renderCard(v, d, v.rno, v.tab);
        });
        refreshTileTimes();
      })
      .catch(function () { REC10_PROMISE = null; /* 次の機会に再試行 */ });
    return REC10_PROMISE;
  }

  // ---------------------------------------------------------------- 緊急・妙味レース（独自モデル期待値スコアの歪みを自動検知）
  //  GitHub Actions（Worker cron 10分おき dispatch ＋ GitHub schedule 15分保険）が約10分おきに ./data/value_races.json を更新（fetch_value.py）。
  //  中身: {date, updated, threshold, checked, evaluated, races:[{jcd,name,rno,time,ticket,o,p,ev,picks,at,closed}]}
  //  ・オッズ発売前（evaluated==0 やファイル未生成）は「本日のオッズ発売待ち」だけを出す（捏造しない）
  //  ・確定後は results.json と照合して 的中/不的中・決まり目・3連単配当（万舟は金強調）を自動表示
  //  ・前日アーカイブ（DAY.isCurrent=false）では静かに非表示
  var VALUE = null;
  var VALUE_RAW = '';
  var evrHistOpen = false;   // 2026-12-27: 「本日の履歴・確定結果」折りたたみの開閉（初期は閉・再描画でも保持）
  var maeHistOpen = false;   // 2026-12-27 深夜: 前付Rも同様に「本日の履歴・確定結果」折りたたみ（初期は閉・再描画でも保持）
  // 過去日アーカイブのシルバーブルー追従ヘッダーの高さ（無ければ0）
  function archH() { var a = document.getElementById('archbar'); return (a && a.offsetHeight) ? a.offsetHeight : 0; }
  function evrHm(s) {
    var m = /(\d{1,2}:\d{2})/.exec(String(s || ''));
    return m ? m[1] : '';
  }
  // 2026-12-29: 最終チェック時刻の横に「（◯分前に確認）」の相対時間を出す（データの鮮度が一目で分かる）。
  //   updated は JST の "YYYY-MM-DD HH:MM:SS"（タイムゾーン表記なし）なので UTC に +9h して解釈する。
  var EVR_WAIT_FOOT = '発売開始待ち（最初の自動チェック後に最終チェック時刻を表示します）';
  function evrAgoText(updated) {
    var m = /^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})(?::(\d{2}))?/.exec(String(updated || '').trim());
    if (!m) return '';
    var t = Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4] - 9, +m[5], +(m[6] || 0));
    if (!isFinite(t)) return '';
    var mins = Math.floor((Date.now() - t) / 60000);
    if (mins < 0) mins = 0;
    if (mins < 1) return 'たった今確認';
    if (mins < 60) return mins + '分前に確認';
    var hrs = Math.floor(mins / 60);
    if (hrs < 24) return hrs + '時間前に確認';
    return Math.floor(hrs / 24) + '日前に確認';
  }
  function evrFootHtml(bits, updated) {
    var h = '';
    bits.forEach(function (s, i) {
      if (i) h += ' ・ ';
      h += esc(String(s));
      if (i === 0) {
        var ago = evrAgoText(updated);
        if (ago) h += '<span class="evr-ago" data-evr-upd="' + esc(String(updated || '')) + '">（' + esc(ago) + '）</span>';
      }
    });
    return h;
  }
  function evrAgoRefresh() {
    Array.prototype.forEach.call(document.querySelectorAll('.evr-ago[data-evr-upd]'), function (el) {
      var ago = evrAgoText(el.getAttribute('data-evr-upd'));
      el.textContent = ago ? '（' + ago + '）' : '';
    });
  }
  function evrNum(v, d) {
    var n = num(v);
    if (n === null) return '—';
    return d ? n.toFixed(d) : String(Math.round(n));
  }
  function evrTkHtml(t) {
    var p = String(t || '').split('-');
    var out = [];
    p.forEach(function (x, i) {
      if (i) out.push('<span class="evr-dash" aria-hidden="true">-</span>');
      out.push('<span class="tb b' + esc(x) + '">' + esc(x) + '</span>');
    });
    return out.join('');
  }
  function evrWaitHtml(title, sub) {
    return '<p class="evr-wait"><span class="evr-wait-ic" aria-hidden="true">' + ic('hourglass') + '</span><span><b>' + esc(title) + '</b>（' + esc(sub) + '）</span></p>';
  }
  function evrCdDate() {
    return String((VALUE && VALUE.date) || (DAY && DAY.date) || '');
  }
  // 2026-12-27: 妙味期待度（<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9L12 3z"/></svg>3〜<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9L12 3z"/></svg>5）。ev の生%は前面に出さず星だけで表示（<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9L12 3z"/></svg>3未満は出さない・折り返し補充も<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9L12 3z"/></svg>3）。
  //  ※「<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9L12 3z"/></svg>」「☆」をソースに直書きするとテンプレートビルドの絵文字→SVG置換で消えるため fromCharCode で作る
  var EVR_ST_ON = String.fromCharCode(9733), EVR_ST_OFF = String.fromCharCode(9734);
  function evrStarCount(ev) {
    var n = num(ev);
    if (n === null) return 3;
    if (n >= 350) return 5;
    if (n >= 280) return 4;
    return 3;
  }
  function evrStarsHtml(ev) {
    var n = evrStarCount(ev), on = '', off = '';
    for (var i = 0; i < 5; i++) { if (i < n) on += EVR_ST_ON; else off += EVR_ST_OFF; }
    return '<span class="evr-stars" role="img" aria-label="妙味期待度 星5つ中' + n + 'つ">' +
      '<span class="evr-st-on" aria-hidden="true">' + on + '</span>' +
      '<span class="evr-st-off" aria-hidden="true">' + off + '</span></span>';
  }
  function evrMainPicksOf(r) {
    var mp = (r && Array.isArray(r.main_picks)) ? r.main_picks : [];
    var out = [];
    mp.forEach(function (x) {
      if (!x) return;
      if (typeof x === 'string') { out.push({ t: x, p: null }); return; }
      if (!x.t) return;
      out.push({ t: String(x.t), p: num(x.p) });
    });
    return out.slice(0, 5);
  }
  // 2026-12-27: 買い目は無料予想タブと同じチケットデザイン（.tkt）に統一。
  //   妙味（2点）／王道（3点 = 本命上位3点）／穴・波乱（2点 = 残り2点）の3区分。
  function evrTktInner(x, idx, kind) {
    var nums = String(x.t || '').split('-').map(function (n) {
      return '<span class="tb b' + esc(n) + '">' + esc(n) + '</span>';
    }).join('<span class="t-dash" aria-hidden="true">–</span>');
    var right = '';
    if (kind === 'miyo') {
      if (num(x.o) !== null) right = '<span class="tkt-odds">' + (fmtOdds(x.o) || '—') + '<small>倍</small></span>';
    } else if (x.p !== null && x.p !== undefined) {
      right = '<span class="tkt-odds evr-tk-p">' + evrNum(x.p, 1) + '<small>%</small></span>';
    }
    return '<span class="tkt-no" aria-hidden="true">' + (idx + 1) + '</span>' +
      '<span class="tkt-nums" aria-hidden="true">' + nums + '</span>' + right;
  }
  function evrMiyoTktHtml(x, idx, jcd, rno, closed) {
    var meta = '<span class="evr-tkt-meta">' +
      (x.rev ? '<span class="evr-rev">折り返し</span>' : '') +
      (num(x.p) !== null ? '<span class="evr-tk-pr">独自モデル確率 <b>' + evrNum(x.p, 1) + '</b>%</span>' : '') +
      (num(x.ev) !== null ? '<span class="evr-tk-ev"><em>妙味期待度</em>' + evrStarsHtml(x.ev) + '</span>' : '') +
      '</span>';
    var label = '妙味 ' + (idx + 1) + '点目 ' + x.t;
    // 2026-12-27 深夜: 進行中は妙味の買い目もタップでバーチャルベットにセットできる（確定・締切後は静的表示）
    if (closed) return '<div class="tkt evr-tkt evr-tkt-miyo is-static" aria-label="' + esc(label) + '">' +
      evrTktInner(x, idx, 'miyo') + meta + '</div>';
    return '<button type="button" class="tkt evr-tkt evr-tkt-miyo evr-miyo-i" data-evr-bet="' + esc(jcd + '-' + rno) + '" data-ticket="' + esc(x.t) + '" aria-label="' + esc(label + ' をバーチャルベットにセット') + '">' +
      evrTktInner(x, idx, 'miyo') + '<span class="evr-betmini" aria-hidden="true">' + ic('ticket') + 'BET</span>' + meta + '</button>';
  }
  function evrHonTktHtml(x, idx, jcd, rno, closed, grp) {
    var inner = evrTktInner(x, idx, 'hon');
    if (closed) return '<div class="tkt evr-tkt evr-hon-i is-static" aria-label="' + esc(grp) + ' ' + esc(x.t) + '">' + inner + '</div>';
    return '<button type="button" class="tkt evr-tkt evr-hon-i" data-evr-bet="' + esc(jcd + '-' + rno) + '" data-ticket="' + esc(x.t) + '" aria-label="' + esc(grp) + ' ' + esc(x.t) + ' をバーチャルベットにセット">' + inner + '<span class="evr-betmini" aria-hidden="true">' + ic('ticket') + 'BET</span></button>';
  }
  function evrCardHtml(r, i) {
    var jcd = String(r.jcd || '');
    var rno = parseInt(r.rno, 10) || 0;
    var ticket = String(r.ticket || '');
    var picks = (Array.isArray(r.picks) ? r.picks : []).filter(function (x) { return x && x.t; });
    if (!picks.length) picks = [{ t: ticket, o: r.o, p: r.p, ev: r.ev }];
    picks = picks.slice(0, 2);
    var p0 = picks[0];
    var mainPicks = evrMainPicksOf(r);
    var oudou = mainPicks.slice(0, 3);
    var ana = mainPicks.slice(3, 5);
    var closed = !!r.closed || r.closed === 'true';
    var ticketsAttr = picks.map(function (x) { return x.t; }).join(',');
    var mainAttr = mainPicks.map(function (x) { return x.t; }).join(',');
    var oudouAttr = oudou.map(function (x) { return x.t; }).join(',');
    var anaAttr = ana.map(function (x) { return x.t; }).join(',');
    var h = '<div class="evr-top">' +
        '<span class="evr-no" aria-hidden="true">' + (i + 1) + '</span>' +
        '<b class="evr-ven">' + esc(r.name || '') + '</b>' +
        '<span class="evr-r">' + rno + 'R</span>' +
        '<span class="evr-time">' + ic('cal') + '締切 ' + esc(r.time || '—') + '</span>' +
        (closed ? '<span class="evr-closed">締切済</span>' : '<span class="evr-cd" data-date="' + esc(evrCdDate()) + '" data-close="' + esc(r.time || '') + '" role="timer" aria-label="締切までの残り時間"></span>') +
      '</div>' +
      '<div class="routes evr-routes">' +
        '<div class="route route-miyo">' +
          '<div class="route-head"><span class="route-title">' + ic('flame') + ' 妙味</span>' +
            '<span class="route-pts">' + picks.length + '点</span>' +
            '<span class="evr-route-ev"><em>妙味期待度</em>' + evrStarsHtml(p0.ev) + '</span></div>' +
          '<p class="route-desc">公式30倍以上の妙味目（1点のときは2・3着折り返しで補充）</p>' +
          '<div class="tickets">' + picks.map(function (x, k) { return evrMiyoTktHtml(x, k, jcd, rno, closed); }).join('') + '</div>' +
        '</div>' +
        (oudou.length ? '<div class="route route-hon">' +
          '<div class="route-head"><span class="route-title">' + ic('crown') + ' 王道</span><span class="route-pts">' + oudou.length + '点</span></div>' +
          '<p class="route-desc">独自モデル確率の上位3点（本命5点のうち上位）</p>' +
          '<div class="tickets">' + oudou.map(function (x, k) { return evrHonTktHtml(x, k, jcd, rno, closed, '王道'); }).join('') + '</div>' +
        '</div>' : '') +
        (ana.length ? '<div class="route route-ana">' +
          '<div class="route-head"><span class="route-title">' + ic('bolt') + ' 穴・波乱</span><span class="route-pts">' + ana.length + '点</span></div>' +
          '<p class="route-desc">独自モデル確率の残り2点（本命5点のうち下位）</p>' +
          '<div class="tickets">' + ana.map(function (x, k) { return evrHonTktHtml(x, k, jcd, rno, closed, '穴・波乱'); }).join('') + '</div>' +
        '</div>' : '') +
      '</div>' +
      '<div class="evr-res" data-evr-res></div>' +
      '<div class="evr-btns">' +
        (closed ? '' : '<button type="button" class="evr-btn evr-betbtn evr-betmain" data-evr-bet="' + esc(jcd + '-' + rno) + '" data-ticket="' + esc(ticket) + '">' + ic('ticket') + '<span class="evr-betmain-tx"><span class="evr-betmain-l">この買い目でバーチャルベット</span><span class="evr-betmain-s">妙味 1点目 ' + esc(ticket) + ' をセット ・ 各買い目タップでも即BET</span></span></button>') +
        '<button type="button" class="evr-btn evr-gobtn" data-evr-go="' + esc(jcd + '-' + rno) + '">全場データで見る <span aria-hidden="true">→</span></button>' +
      '</div>';
    return '<li class="evr-card' + (closed ? ' is-closed' : '') + '" data-evr-jcd="' + esc(jcd) + '" data-evr-rno="' + rno + '" data-evr-ticket="' + esc(ticket) + '" data-evr-tickets="' + esc(ticketsAttr) + '" data-evr-main="' + esc(mainAttr) + '" data-evr-oudou="' + esc(oudouAttr) + '" data-evr-ana="' + esc(anaAttr) + '">' + h + '</li>';
  }
  function evrResultFor(jcd, rno) {
    if (!RESULTS || !RESULTS.venues) return null;
    if (RESULTS.date && DAY.date && String(RESULTS.date) !== String(DAY.date)) return null;
    var v = RESULTS.venues[String(jcd)];
    var e = v ? v[String(rno)] : null;
    return (e && typeof e === 'object') ? e : null;
  }
  function evrLockBets(card) {
    var b = card.querySelector('.evr-betbtn');
    if (b && b.parentNode) b.parentNode.removeChild(b);
    var hs = card.querySelectorAll('.evr-hon-i[data-evr-bet], .evr-miyo-i[data-evr-bet]');
    Array.prototype.forEach.call(hs, function (x) {
      x.removeAttribute('data-evr-bet');
      x.removeAttribute('data-ticket');
      if (x.tagName === 'BUTTON') { x.disabled = true; x.setAttribute('tabindex', '-1'); }
      x.classList.add('is-disabled');
    });
  }
  function applyValueResults() {
    var cards = Array.prototype.slice.call(document.querySelectorAll('.evr-card[data-evr-jcd]'));
    if (!cards.length) return;
    cards.forEach(function (card) {
      var slot = card.querySelector('[data-evr-res]');
      if (!slot) return;
      var jcd = card.getAttribute('data-evr-jcd');
      var rno = parseInt(card.getAttribute('data-evr-rno'), 10) || 0;
      var ticket = card.getAttribute('data-evr-ticket') || '';
      var tickets = (card.getAttribute('data-evr-tickets') || ticket).split(',').filter(function (x) { return !!x; });
      var oudou = (card.getAttribute('data-evr-oudou') || '').split(',').filter(function (x) { return !!x; });
      var ana = (card.getAttribute('data-evr-ana') || '').split(',').filter(function (x) { return !!x; });
      var e = evrResultFor(jcd, rno);
      slot.className = 'evr-res';
      if (!e) { slot.innerHTML = ''; return; }
      if (e.status === 'canceled' || e.status === 'void') {
        slot.className = 'evr-res is-cxl';
        slot.innerHTML = '<span class="evr-res-badge">' + (e.status === 'void' ? '不成立・返還' : '中止・返還') + '</span>';
        card.classList.add('is-closed');
        evrLockBets(card);
        return;
      }
      if (!e.o || e.o.length < 3) { slot.innerHTML = ''; return; }
      var o = e.o.slice(0, 3);
      var oStr = o.join('-');
      var miyoHit = tickets.indexOf(oStr) >= 0;
      var oudouHit = !miyoHit && oudou.indexOf(oStr) >= 0;
      var anaHit = !miyoHit && !oudouHit && ana.indexOf(oStr) >= 0;
      var anyHit = miyoHit || oudouHit || anaHit;
      var pay = (e.p !== null && e.p !== undefined && e.p !== '') ? Number(e.p) : null;
      var manbari = !!(pay !== null && isFinite(pay) && pay >= 10000);
      slot.className = 'evr-res ' + (miyoHit ? 'is-hit' : (oudouHit ? 'is-oudou' : (anaHit ? 'is-ana' : 'is-miss'))) + (manbari && anyHit ? ' is-manbari' : '');
      var h = '<span class="evr-res-badge">';
      if (miyoHit) h += ic('flame') + '<span>妙味的中！</span>';
      else if (oudouHit) h += ic('crown') + '<span>王道的中！</span>';
      else if (anaHit) h += ic('bolt') + '<span>穴・波乱的中！</span>';
      else h += '<span>不的中</span>';
      h += '</span>';
      if (manbari && anyHit) h += '<span class="evr-res-mb">万舟</span>';
      h += '<span class="evr-res-ord">決まり目 ' + evrTkHtml(oStr) + '</span>';
      var pop = popTxt(e);
      if (pop) h += '<span class="pop-pill evr-res-pop">' + pop + '</span>';
      if (pay !== null && isFinite(pay)) h += '<span class="evr-res-pay">3連単 <b>' + fmtInt(pay) + '</b><small>円</small></span>';
      slot.innerHTML = h;
      card.classList.add('is-closed');
      evrLockBets(card);
    });
  }
  function renderValueRaces() {
    var sec = document.getElementById('evr');
    if (!sec) return;
    var body = document.getElementById('evr-body');
    var foot = document.getElementById('evr-foot');
    var live = document.getElementById('evr-live');
    if (!body) return;
    if (DAY && DAY.isCurrent === false) { sec.setAttribute('hidden', ''); updateEvrAlert(); return; }
    sec.removeAttribute('hidden');
    var dstr = String(DAY.date || '');
    var v = (VALUE && VALUE.date && (!dstr || String(VALUE.date) === dstr)) ? VALUE : null;
    if (!v) {
      body.innerHTML = evrWaitHtml('本日のオッズ発売待ち', '発売開始後、約10分おきの自動更新で妙味期待度の高い妙味レースを自動検知します');
      if (foot) foot.textContent = EVR_WAIT_FOOT;
      if (live) live.setAttribute('hidden', '');
      updateEvrAlert();
      return;
    }
    var races = Array.isArray(v.races) ? v.races : [];
    var upd = evrHm(v.updated);
    if (!races.length) {
      if (!(Number(v.evaluated) > 0)) {
        body.innerHTML = evrWaitHtml('本日のオッズ発売待ち', '発売開始後、約10分おきの自動更新で妙味期待度の高い妙味レースを自動検知します');
      } else {
        body.innerHTML = '<p class="evr-none">' + ic('siren') + '<span>現在、妙味期待度3つ星以上の妙味レースは検知されていません。<br>約10分おきに自動で再チェックします。</span></p>';
      }
      if (live) live.setAttribute('hidden', '');
    } else {
      var openList = races.filter(evrIsOpen);
      // ユーザー：妙味レース（発生中）は締切時間が近い順に上から並べる。締切が過ぎたら下の履歴へ移る。
      openList.sort(evrTimeAsc);
      var histList = races.filter(function (r) { return !evrIsOpen(r); });
      histList.sort(evrTimeAsc);
      var h = '';
      if (openList.length) {
        h += '<div class="evr-grp evr-grp-open"><div class="evr-grp-h"><span class="evr-dot" aria-hidden="true"></span>発生中（締切前）<b>' + openList.length + '</b>件</div><ol class="evr-list">' + openList.map(evrCardHtml).join('') + '</ol></div>';
      } else {
        h += '<p class="evr-none">' + ic('siren') + '<span>現在、進行中（締切前）の妙味Rはありません。<br>約10分おきに自動で再チェックします。</span></p>';
      }
      if (histList.length) {
        // 2026-12-27: 確定済み（終了済み）のレースは折りたたみ（📂 本日の履歴・確定結果（○件）▾）にまとめる。初期は閉じた状態。
        h += '<div class="evr-grp evr-grp-hist">' +
          '<button type="button" class="evr-hist-btn" id="evr-hist-btn" data-evr-hist-toggle="1" aria-expanded="false" aria-controls="evr-hist-panel">' +
            '<span class="evr-hist-ic" aria-hidden="true">' + ic('folder') + '</span>' +
            '<span class="evr-hist-t">本日の履歴・確定結果（<b>' + histList.length + '</b>件）</span>' +
            '<span class="evr-hist-tri" aria-hidden="true">' + ic('chevron') + '</span>' +
          '</button>' +
          '<div class="evr-hist-panel" id="evr-hist-panel" hidden>' +
            '<ol class="evr-list is-hist">' + histList.map(evrCardHtml).join('') + '</ol>' +
          '</div>' +
        '</div>';
      }
      body.innerHTML = h;
      var evrHB = document.getElementById('evr-hist-btn');
      var evrHP = document.getElementById('evr-hist-panel');
      if (evrHB && evrHP) {
        if (evrHistOpen) {
          evrHP.removeAttribute('hidden');
          evrHB.setAttribute('aria-expanded', 'true');
          evrHB.classList.add('is-open');
        } else {
          evrHP.setAttribute('hidden', '');
          evrHB.setAttribute('aria-expanded', 'false');
          evrHB.classList.remove('is-open');
        }
      }
      if (live) { if (openList.length) live.removeAttribute('hidden'); else live.setAttribute('hidden', ''); }
      applyValueResults();
      updateEvrCountdowns();
    }
    if (foot) {
      // 2026-12-27: 「監視 7R（オッズ取得 0R）」と表示中の発生件数が矛盾して見える問題を修正。
      //   監視R数・オッズ取得数（0のときは出さない）・いま発生中の件数をそのまま組み合わせる。
      var bits = [];
      var openCnt = 0;
      if (Array.isArray(v.races)) v.races.forEach(function (r) { if (evrIsOpen(r)) openCnt++; });
      if (upd) {
        bits.push('最終チェック ' + upd);
        if (v.checked !== undefined && v.checked !== null) bits.push('監視 ' + v.checked + 'R');
        if (Number(v.evaluated) > 0) bits.push('オッズ取得 ' + v.evaluated + 'R');
        if (openCnt > 0) bits.push('発生中 ' + openCnt + '件');
        bits.push('しきい値 妙味期待度3つ星以上');
      }
      foot.innerHTML = evrFootHtml(bits, v.updated);
    }
    updateEvrAlert();
  }
  // ページ表示時・5分ごとに ./data/value_races.json?t=... を非同期取得（無くても通常表示のまま）
  function loadValueRaces() {
    // 前日アーカイブは対象外（セクション非表示）なので取得もしない（404 ノイズ回避）
    if (DAY && DAY.isCurrent === false) { renderValueRaces(); return Promise.resolve(); }
    return fetch(DATA_BASE + 'value_races.json?t=' + Date.now(), { cache: 'no-store' })
      .then(function (res) {
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.json();
      })
      .then(function (j) {
        if (!j || typeof j !== 'object' || !Array.isArray(j.races)) throw new Error('bad json');
        var raw = JSON.stringify(j);
        if (raw === VALUE_RAW) return;
        VALUE_RAW = raw; VALUE = j;
        renderValueRaces();
      })
      .catch(function () {
        // 未配信（404/HTMLフォールバック）でもエラーにせず「発売待ち」表示のまま
        if (!VALUE) { VALUE_RAW = ''; renderValueRaces(); }
      });
  }
  // 「この買い目でバーチャルベット」→ 1点の買い目をフォームにセットしてバーチャルベット（air）タブへ
  function evrBetOnCard(btn) {
    var parts = String(btn.getAttribute('data-evr-bet') || '').split('-');
    var jcd = parts[0] || '';
    var rno = parseInt(parts[1], 10) || 0;
    var tk = String(btn.getAttribute('data-ticket') || '').split('-').map(function (x) { return parseInt(x, 10); });
    if (!jcd || !rno || tk.length !== 3 || tk.some(function (x) { return !(x >= 1 && x <= 6); })) return;
    var savedY = window.pageYOffset || 0;
    loadVenue(jcd).then(function () {
      var st = pgFormState(jcd + '-' + rno);
      st.mode = 'form'; st.box = [];
      st.first = [tk[0]]; st.second = [tk[1]]; st.third = [tk[2]];
      selectRace(views.all, jcd, rno, { tab: 'air', scroll: false, hash: false });
      activateMain('all', { scroll: false, hash: false, skipAuto: true });
      writeHash('#race-' + jcd + '-' + rno);
      backNavShow({ tab: 'pick', scrollY: savedY, hash: '#tab-pick', label: 'ピックアップに戻る' });
      var tries = 0;
      (function waitAirbet() {
        var panel = document.querySelector('#all-area .rcard[data-jcd="' + jcd + '"][data-r="' + rno + '"] .airbet');
        if (panel) {
          scrollToAirbet(panel);
          panel.classList.add('vr-flash');
          setTimeout(function () { panel.classList.remove('vr-flash'); }, 2400);
          showToast('買い目をバーチャルベットにセットしました');
          return;
        }
        if (tries++ < 40) setTimeout(waitAirbet, 120);
      })();
    }).catch(function () { showToast('レースデータを読み込めませんでした'); });
  }

  // ---------------------------------------------------------------- <svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M12 21.2c3.3 0 5.5-2.5 5.5-5.7 0-2.4-1.5-4-3-5.4-.6 1-1.3 1.7-2.2 2.1.2-2.6-.6-5.2-2.3-7.8-1 2.8-3.4 4.4-3.4 7.6 0 4.6 2.1 9.2 5.4 9.2z"/></svg> 緊急・前付R（展示進入が枠なりからズレたレースを自動検知）
  //  GitHub Actions（Worker cron 10分おき dispatch ＋ GitHub schedule 15分保険）が約10分おきに ./data/maezuke_races.json を更新（fetch_maezuke.py）。
  //  中身: {date, updated, window, checked, races:[{jcd,name,rno,time,order,orderText,shifted,boats:[{no,course}],at,closed}]}
  //  ・締切前の前付レースがある間だけ、青点滅タブ＋件数バッジ＋青テロップ（#mae-banner）を表示
  //  ・カードから「枠別データで見る」（進入コースを前付の並びにセットして枠別データへ）／「バーチャルベット」へ1タップ
  var MAE = null;
  var MAE_RAW = '';
  function maeIsOpen(r) {
    if (!r || !r.jcd || !r.rno) return false;
    if (r.closed === true || r.closed === 'true') return false;
    if (evrResultFor(r.jcd, r.rno)) return false;
    var now = jstNow();
    if (now && now.date && DAY && DAY.date) {
      if (now.date > String(DAY.date)) return false;
      if (now.date === String(DAY.date)) {
        var m = raceMinutes(r.time);
        if (m !== null && now.mins >= m) return false;
      }
    }
    return true;
  }
  function maeOpenCount() {
    if (!MAE || !Array.isArray(MAE.races)) return 0;
    if (DAY && DAY.isCurrent === false) return 0;
    if (DAY && DAY.date && MAE.date && String(MAE.date) !== String(DAY.date)) return 0;
    var n = 0;
    MAE.races.forEach(function (r) { if (maeIsOpen(r)) n++; });
    return n;
  }
  function maeCardHtml(r, i) {
    var jcd = String(r.jcd || '');
    var rno = parseInt(r.rno, 10) || 0;
    var open = maeIsOpen(r);
    var boats = Array.isArray(r.boats) ? r.boats : [];
    var tags = boats.map(function (b) {
      var no = parseInt(b.no, 10) || 0, cs = parseInt(b.course, 10) || 0;
      var inn = cs < no;
      return '<span class="mae-tag' + (inn ? ' is-in' : ' is-out') + '"><span class="tb b' + esc(no) + '">' + esc(no) + '</span>号艇→<b>' + esc(cs) + 'C</b>' + (inn ? '<em>前付</em>' : '<em>押し出され</em>') + '</span>';
    }).join('');
    var ord = String(r.orderText || (Array.isArray(r.order) ? r.order.join('-') : '')).split('-').filter(function (x) { return x; });
    var ordHtml = ord.map(function (x) { return '<span class="tb b' + esc(x) + '">' + esc(x) + '</span>'; }).join('<i class="mae-dash" aria-hidden="true">-</i>');
    return '<li class="mae-card' + (open ? '' : ' is-closed') + '" data-mae-jcd="' + esc(jcd) + '" data-mae-rno="' + rno + '">' +
      '<div class="evr-top">' +
        '<span class="evr-no mae-no" aria-hidden="true">' + (i + 1) + '</span>' +
        '<b class="evr-ven">' + esc(r.name || '') + '</b>' +
        '<span class="evr-r">' + rno + 'R</span>' +
        '<span class="evr-time">' + ic('cal') + '締切 ' + esc(r.time || '—') + '</span>' +
        (open ? '<span class="mae-cd evr-cd" data-date="' + esc((MAE && MAE.date) || (DAY && DAY.date) || '') + '" data-close="' + esc(r.time || '') + '" role="timer" aria-label="締切までの残り時間"></span>' : '<span class="evr-closed">締切済</span>') +
      '</div>' +
      '<div class="mae-tags" aria-label="進入がズレた艇">' + tags + '</div>' +
      '<div class="mae-order"><span class="mae-order-k">進入順（1C→6C）</span><span class="mae-order-b" aria-label="進入順 ' + esc(ord.join('-')) + '">' + ordHtml + '</span></div>' +
      '<div class="evr-btns">' +
        '<button type="button" class="evr-btn mae-gobtn" data-mae-go="' + esc(jcd + '-' + rno) + '">枠別データで見る <span aria-hidden="true">→</span></button>' +
        (open ? '<button type="button" class="evr-btn mae-betbtn" data-mae-bet="' + esc(jcd + '-' + rno) + '">' + ic('ticket') + ' バーチャルベット</button>' : '') +
      '</div>' +
    '</li>';
  }
  function renderMaeRaces() {
    var sec = document.getElementById('mae');
    if (!sec) return;
    var body = document.getElementById('mae-body');
    var foot = document.getElementById('mae-foot');
    if (!body) return;
    if (DAY && DAY.isCurrent === false) { sec.setAttribute('hidden', ''); updateEvrAlert(); return; }
    sec.removeAttribute('hidden');
    var dstr = String(DAY.date || '');
    var v = (MAE && MAE.date && (!dstr || String(MAE.date) === dstr)) ? MAE : null;
    if (!v) {
      body.innerHTML = evrWaitHtml('本日の前付レースをチェック中', 'スタート展示の進入が枠なりからズレたレースを約10分おきに自動検知します');
      if (foot) foot.textContent = EVR_WAIT_FOOT;
      updateEvrAlert();
      return;
    }
    var races = Array.isArray(v.races) ? v.races : [];
    var upd = evrHm(v.updated);
    if (!races.length) {
      body.innerHTML = '<p class="evr-none mae-none">' + ic('flame') + '<span>現在、締切前の前付レース（展示進入が枠なりからズレたレース）は検知されていません。<br>約10分おきに自動で再チェックします。</span></p>';
    } else {
      var openList = races.filter(maeIsOpen);
      openList.sort(evrTimeAsc);
      var histList = races.filter(function (r) { return !maeIsOpen(r); });
      histList.sort(evrTimeAsc);
      var h = '';
      if (openList.length) {
        h += '<div class="evr-grp evr-grp-open mae-grp-open"><div class="evr-grp-h"><span class="evr-dot mae-dot" aria-hidden="true"></span>発生中（締切前）<b>' + openList.length + '</b>件</div><ol class="evr-list mae-list">' + openList.map(maeCardHtml).join('') + '</ol></div>';
      } else {
        h += '<p class="evr-none mae-none">' + ic('flame') + '<span>現在、締切前の前付レースは検知されていません。<br>約10分おきに自動で再チェックします。</span></p>';
      }
      if (histList.length) {
        // 2026-12-27 深夜: 前付Rも妙味Rと同じく確定済み（締切済み）は折りたたみ（📂 本日の履歴・確定結果（○件）▾）にまとめる。初期は閉じた状態。
        h += '<div class="evr-grp evr-grp-hist">' +
          '<button type="button" class="evr-hist-btn" id="mae-hist-btn" data-mae-hist-toggle="1" aria-expanded="false" aria-controls="mae-hist-panel">' +
            '<span class="evr-hist-ic" aria-hidden="true">' + ic('folder') + '</span>' +
            '<span class="evr-hist-t">本日の履歴・確定結果（<b>' + histList.length + '</b>件）</span>' +
            '<span class="evr-hist-tri" aria-hidden="true">' + ic('chevron') + '</span>' +
          '</button>' +
          '<div class="evr-hist-panel" id="mae-hist-panel" hidden>' +
            '<ol class="evr-list is-hist mae-list">' + histList.map(maeCardHtml).join('') + '</ol>' +
          '</div>' +
        '</div>';
      }
      body.innerHTML = h;
      var maeHB = document.getElementById('mae-hist-btn');
      var maeHP = document.getElementById('mae-hist-panel');
      if (maeHB && maeHP) {
        if (maeHistOpen) {
          maeHP.removeAttribute('hidden');
          maeHB.setAttribute('aria-expanded', 'true');
          maeHB.classList.add('is-open');
        } else {
          maeHP.setAttribute('hidden', '');
          maeHB.setAttribute('aria-expanded', 'false');
          maeHB.classList.remove('is-open');
        }
      }
    }
    if (foot) {
      var bits = [];
      if (upd) {
        bits.push('最終チェック ' + upd);
        if (v.checked !== undefined && v.checked !== null) bits.push('チェック ' + v.checked + 'R');
        bits.push('締切' + (v.window || 45) + '分以内を監視');
      }
      foot.innerHTML = evrFootHtml(bits, v.updated);
    }
    updateEvrCountdowns();
    updateEvrAlert();
  }
  function loadMaezuke() {
    if (DAY && DAY.isCurrent === false) { renderMaeRaces(); return Promise.resolve(); }
    return fetch(DATA_BASE + 'maezuke_races.json?t=' + Date.now(), { cache: 'no-store' })
      .then(function (res) {
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.json();
      })
      .then(function (j) {
        if (!j || typeof j !== 'object' || !Array.isArray(j.races)) throw new Error('bad json');
        var raw = JSON.stringify(j);
        if (raw === MAE_RAW) return;
        MAE_RAW = raw; MAE = j;
        renderMaeRaces();
      })
      .catch(function () {
        if (!MAE) { MAE_RAW = ''; renderMaeRaces(); }
      });
  }
  // 前付の進入（1C→6C の艇番配列）を、そのレースの e._kc に反映（枠別データが前付前提で再描画される）
  function maeApplyOrder(race, r) {
    if (!race || !Array.isArray(race.e) || !r || !Array.isArray(r.order)) return;
    var order = r.order;
    race.e.forEach(function (e) {
      var idx = order.indexOf(e.no);
      if (idx < 0) return;
      var c = idx + 1;
      if (c !== kimBaseCourse(e)) e._kc = c;
      else { try { delete e._kc; } catch (er) { e._kc = 0; } }
    });
  }
  function maeGo(btn, mode) {
    var attr = mode === 'air' ? 'data-mae-bet' : 'data-mae-go';
    var parts = String(btn.getAttribute(attr) || '').split('-');
    var jcd = parts[0] || '';
    var rno = parseInt(parts[1], 10) || 0;
    if (!jcd || !rno) return;
    var savedY = window.pageYOffset || 0;
    var rec = null;
    (MAE && MAE.races || []).forEach(function (r) { if (!rec && String(r.jcd) === jcd && Number(r.rno) === rno) rec = r; });
    loadVenue(jcd).then(function () {
      var d = cache[jcd];
      if (d && rec && d.races[rno - 1]) maeApplyOrder(d.races[rno - 1], rec);
      if (mode === 'air') {
        selectRace(views.all, jcd, rno, { tab: 'air', scroll: false, hash: false });
        activateMain('all', { scroll: false, hash: false, skipAuto: true });
        writeHash('#race-' + jcd + '-' + rno);
        backNavShow({ tab: 'mae', scrollY: savedY, hash: '#tab-mae', label: '緊急前付Rに戻る' });
        var tries = 0;
        (function waitAirbet() {
          var panel = document.querySelector('#all-area .rcard[data-jcd="' + jcd + '"][data-r="' + rno + '"] .airbet');
          if (panel) {
            scrollToAirbet(panel);
            panel.classList.add('vr-flash');
            setTimeout(function () { panel.classList.remove('vr-flash'); }, 2400);
            return;
          }
          if (tries++ < 40) setTimeout(waitAirbet, 120);
        })();
      } else {
        selectRace(views.all, jcd, rno, { tab: 'kimarite', scroll: false, hash: false });
        activateMain('all', { scroll: false, hash: false, skipAuto: true });
        writeHash('#race-' + jcd + '-' + rno);
        backNavShow({ tab: 'mae', scrollY: savedY, hash: '#tab-mae', label: '緊急前付Rに戻る' });
        var card = document.querySelector('#all-area .rcard[data-jcd="' + jcd + '"][data-r="' + rno + '"]');
        if (card) {
          var hdr2 = document.querySelector('.topbar');
          var hh2 = (hdr2 ? hdr2.offsetHeight : 0) + barH();
          var y2 = card.getBoundingClientRect().top + (window.pageYOffset || window.scrollY || 0) - hh2 - 4;
          try { window.scrollTo({ top: Math.max(0, y2), behavior: 'smooth' }); } catch (e) { window.scrollTo(0, Math.max(0, y2)); }
        }
      }
    }).catch(function () { showToast('レースデータを読み込めませんでした'); });
  }

  // ---------------------------------------------------------------- 🟢 緊急・チルトR（展示チルト +1.5以上の跳ね上げを自動検知）
  //  GitHub Actions（Worker cron 10分おき dispatch ＋ GitHub schedule 15分保険）が約10分おきに ./data/tilt_races.json を更新（fetch_tilt.py）。
  //  中身: {date, updated, window, checked, threshold, hot, races:[{jcd,name,rno,time,maxTilt,tiltText,hot,boats:[{no,name,gr,tilt,tiltText,ex}],at,closed}]}
  //  ・締切前のチルトRがある間だけ、緑点滅タブ＋件数バッジ＋緑テロップ（#tilt-banner）を表示
  //  ・カードから「直前情報 ↗」（公式）／「枠別データで見る」／「バーチャルベット」へ1タップ
  var TILT = null;
  var TILT_RAW = '';
  var tiltHistOpen = false;
  function tiltIsOpen(r) {
    if (!r || !r.jcd || !r.rno) return false;
    if (r.closed === true || r.closed === 'true') return false;
    if (evrResultFor(r.jcd, r.rno)) return false;
    var now = jstNow();
    if (now && now.date && DAY && DAY.date) {
      if (now.date > String(DAY.date)) return false;
      if (now.date === String(DAY.date)) {
        var m = raceMinutes(r.time);
        if (m !== null && now.mins >= m) return false;
      }
    }
    return true;
  }
  function tiltOpenCount() {
    if (!TILT || !Array.isArray(TILT.races)) return 0;
    if (DAY && DAY.isCurrent === false) return 0;
    if (DAY && DAY.date && TILT.date && String(TILT.date) !== String(DAY.date)) return 0;
    var n = 0;
    TILT.races.forEach(function (r) { if (tiltIsOpen(r)) n++; });
    return n;
  }
  function tiltInfoFor(jcd, rno) {
    if (!TILT || !Array.isArray(TILT.races)) return null;
    if (DAY && DAY.isCurrent === false) return null;
    var dstr = String((DAY && DAY.date) || '');
    if (TILT.date && dstr && String(TILT.date) !== dstr) return null;
    for (var i = 0; i < TILT.races.length; i++) {
      var r = TILT.races[i];
      if (String(r.jcd) === String(jcd) && Number(r.rno) === Number(rno)) return r;
    }
    return null;
  }
  function tiltBadgeHtml(r) {
    if (!r) return '';
    var tt = r.tiltText || (r.maxTilt != null ? ('+' + Number(r.maxTilt).toFixed(1)) : '');
    if (!tt) return '';
    var hot = !!r.hot || Number(r.maxTilt) >= 2;
    return '<span class="tilt-mini' + (hot ? ' is-hot' : '') + '" aria-label="チルト' + esc(tt) + (hot ? ' 激アツ大跳ね' : '') + '">チルト' + esc(tt) + (hot ? ' ' + ic('flame') : '') + '</span>';
  }
  function tiltResultHtml(r) {
    var e = evrResultFor(r.jcd, r.rno);
    if (!e) return '';
    if (e.status === 'canceled' || e.status === 'void') {
      return '<div class="tilt-res"><span class="is-miss">' + esc(cxlReasonText(e)) + '（返還）</span></div>';
    }
    if (!e.o || e.o.length < 3) return '';
    var o = e.o.slice(0, 3);
    var ord = o.map(function (x) { return '<span class="tb b' + esc(x) + '">' + esc(x) + '</span>'; }).join('<i aria-hidden="true" style="font-style:normal;color:#57708f;margin:0 1px">-</i>');
    var boats = Array.isArray(r.boats) ? r.boats : [];
    var bits = boats.map(function (b) {
      var no = parseInt(b.no, 10) || 0;
      var pos = o.indexOf(no);
      var rank = pos >= 0 ? (pos + 1) + '着' : '圏外';
      return '<span class="' + (pos >= 0 && pos < 3 ? 'is-hit' : 'is-miss') + '">' + no + '号艇 ' + rank + '</span>';
    }).join(' / ');
    var pay = (e.p !== null && e.p !== undefined && e.p !== '') ? ' ・ ' + fmtInt(Number(e.p)) + '円' : '';
    var pop = popTxt(e);
    return '<div class="tilt-res"><span>結果</span>' + ord + (e.k ? '<span>' + esc(e.k) + '</span>' : '') + '<span>' + bits + '</span>' + (pop ? '<span class="tilt-res-pop">' + pop + '</span>' : '') + '<span>' + pay + '</span></div>';
  }
  function tiltCardHtml(r, i) {
    var jcd = String(r.jcd || '');
    var rno = parseInt(r.rno, 10) || 0;
    var open = tiltIsOpen(r);
    var hot = !!r.hot || Number(r.maxTilt) >= 2;
    var tt = r.tiltText || (r.maxTilt != null ? ('+' + Number(r.maxTilt).toFixed(1)) : '');
    var boats = Array.isArray(r.boats) ? r.boats : [];
    var tags = boats.map(function (b) {
      var no = parseInt(b.no, 10) || 0;
      var bt = b.tiltText || (b.tilt != null ? ('+' + Number(b.tilt).toFixed(1)) : '');
      var hb = (b.tilt != null && Number(b.tilt) >= 2);
      return '<span class="tilt-tag' + (hb ? ' is-hot' : '') + '"><span class="tb b' + esc(no) + '">' + esc(no) + '</span>号艇<b>' + esc(bt) + '</b>' + (b.gr ? '<em>' + esc(b.gr) + '</em>' : '') + (b.ex ? '<small>展示' + esc(b.ex) + '</small>' : '') + '</span>';
    }).join('');
    var hd = (DAY && DAY.hd) || String((DAY && DAY.date) || '').replace(/-/g, '');
    var infoUrl = 'https://www.boatrace.jp/owpc/pc/race/beforeinfo?rno=' + encodeURIComponent(rno) + '&jcd=' + encodeURIComponent(jcd) + '&hd=' + encodeURIComponent(hd);
    return '<li class="evr-card tilt-card' + (open ? '' : ' is-closed') + (hot ? ' is-hot' : '') + '" data-tilt-jcd="' + esc(jcd) + '" data-tilt-rno="' + rno + '">' +
      '<div class="evr-top">' +
        '<span class="evr-no tilt-no" aria-hidden="true">' + (i + 1) + '</span>' +
        '<b class="evr-ven">' + esc(r.name || '') + '</b>' +
        '<span class="evr-r">' + rno + 'R</span>' +
        '<span class="evr-time">' + ic('cal') + '締切 ' + esc(r.time || '—') + '</span>' +
        (open ? '<span class="tilt-cd evr-cd" data-date="' + esc((TILT && TILT.date) || (DAY && DAY.date) || '') + '" data-close="' + esc(r.time || '') + '" role="timer" aria-label="締切までの残り時間"></span>' : '<span class="evr-closed">締切済</span>') +
      '</div>' +
      (hot ? '<div class="tilt-hotrow"><span class="tilt-hot"><svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M12 21.2c3.3 0 5.5-2.5 5.5-5.7 0-2.4-1.5-4-3-5.4-.6 1-1.3 1.7-2.2 2.1.2-2.6-.6-5.2-2.3-7.8-1 2.8-3.4 4.4-3.4 7.6 0 4.6 2.1 9.2 5.4 9.2z"/></svg> 激アツ大跳ね ' + esc(tt) + '</span></div>' : '') +
      '<div class="tilt-tags" aria-label="チルトを跳ね上げている艇">' + tags + '</div>' +
      tiltResultHtml(r) +
      '<div class="evr-btns">' +
        '<a class="evr-btn tilt-infobtn" href="' + infoUrl + '" target="_blank" rel="noopener noreferrer" aria-label="' + esc((r.name || '') + ' ' + rno + 'R') + 'の直前情報をボートレース公式で開く（新しいタブで開く）">' + ic('list') + ' 直前情報 <span aria-hidden="true">↗</span></a>' +
        '<button type="button" class="evr-btn tilt-gobtn" data-tilt-go="' + esc(jcd + '-' + rno) + '">枠別データで見る <span aria-hidden="true">→</span></button>' +
        (open ? '<button type="button" class="evr-btn tilt-betbtn" data-tilt-bet="' + esc(jcd + '-' + rno) + '">' + ic('ticket') + ' バーチャルベット</button>' : '') +
      '</div>' +
    '</li>';
  }
  function renderTiltRaces() {
    var sec = document.getElementById('tilt');
    if (!sec) return;
    var body = document.getElementById('tilt-body');
    var foot = document.getElementById('tilt-foot');
    var live = document.getElementById('tilt-live');
    if (!body) return;
    if (DAY && DAY.isCurrent === false) { sec.setAttribute('hidden', ''); updateEvrAlert(); return; }
    sec.removeAttribute('hidden');
    var dstr = String(DAY.date || '');
    var v = (TILT && TILT.date && (!dstr || String(TILT.date) === dstr)) ? TILT : null;
    if (!v) {
      body.innerHTML = evrWaitHtml('現在チルト+1.5以上の跳ね上げは未検知です', '展示後の直前情報で約10分おきに自動検知します');
      if (foot) foot.textContent = EVR_WAIT_FOOT;
      if (live) live.setAttribute('hidden', '');
      updateEvrAlert();
      return;
    }
    var races = Array.isArray(v.races) ? v.races : [];
    var upd = evrHm(v.updated);
    if (!races.length) {
      body.innerHTML = '<p class="evr-none tilt-none">' + ic('patrol') + '<span>現在チルト+1.5以上の跳ね上げは未検知です（展示後の直前情報で約10分おきに自動検知します）。</span></p>';
      if (live) live.setAttribute('hidden', '');
    } else {
      var openList = races.filter(tiltIsOpen);
      openList.sort(evrTimeAsc);
      var histList = races.filter(function (r) { return !tiltIsOpen(r); });
      histList.sort(evrTimeAsc);
      var h = '';
      if (openList.length) {
        h += '<div class="evr-grp evr-grp-open tilt-grp-open"><div class="evr-grp-h"><span class="evr-dot tilt-dot" aria-hidden="true"></span>発生中（締切前）<b>' + openList.length + '</b>件</div><ol class="evr-list tilt-list">' + openList.map(tiltCardHtml).join('') + '</ol></div>';
      } else {
        h += '<p class="evr-none tilt-none">' + ic('patrol') + '<span>現在チルト+1.5以上の跳ね上げは未検知です（展示後の直前情報で約10分おきに自動検知します）。</span></p>';
      }
      if (histList.length) {
        h += '<div class="evr-grp evr-grp-hist">' +
          '<button type="button" class="evr-hist-btn" id="tilt-hist-btn" data-tilt-hist-toggle="1" aria-expanded="false" aria-controls="tilt-hist-panel">' +
            '<span class="evr-hist-ic" aria-hidden="true">' + ic('folder') + '</span>' +
            '<span class="evr-hist-t">本日の履歴・確定結果（<b>' + histList.length + '</b>件）</span>' +
            '<span class="evr-hist-tri" aria-hidden="true">' + ic('chevron') + '</span>' +
          '</button>' +
          '<div class="evr-hist-panel" id="tilt-hist-panel" hidden>' +
            '<ol class="evr-list is-hist tilt-list">' + histList.map(tiltCardHtml).join('') + '</ol>' +
          '</div>' +
        '</div>';
      }
      body.innerHTML = h;
      var tHB = document.getElementById('tilt-hist-btn');
      var tHP = document.getElementById('tilt-hist-panel');
      if (tHB && tHP) {
        if (tiltHistOpen) {
          tHP.removeAttribute('hidden');
          tHB.setAttribute('aria-expanded', 'true');
          tHB.classList.add('is-open');
        } else {
          tHP.setAttribute('hidden', '');
          tHB.setAttribute('aria-expanded', 'false');
          tHB.classList.remove('is-open');
        }
      }
      if (live) { if (openList.length) live.removeAttribute('hidden'); else live.setAttribute('hidden', ''); }
      updateEvrCountdowns();
    }
    if (foot) {
      var bits = [];
      if (upd) {
        bits.push('最終チェック ' + upd);
        if (v.checked !== undefined && v.checked !== null) bits.push('チェック ' + v.checked + 'R');
        bits.push('＋' + (v.threshold || 1.5) + '以上を監視');
      }
      foot.innerHTML = evrFootHtml(bits, v.updated);
    }
    updateEvrCountdowns();
    updateEvrAlert();
  }
  function loadTiltRaces() {
    if (DAY && DAY.isCurrent === false) { renderTiltRaces(); return Promise.resolve(); }
    return fetch(DATA_BASE + 'tilt_races.json?t=' + Date.now(), { cache: 'no-store' })
      .then(function (res) {
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.json();
      })
      .then(function (j) {
        if (!j || typeof j !== 'object' || !Array.isArray(j.races)) throw new Error('bad json');
        var raw = JSON.stringify(j);
        if (raw === TILT_RAW) return;
        TILT_RAW = raw; TILT = j;
        renderTiltRaces();
        tiltApplyBadges();
      })
      .catch(function () {
        if (!TILT) { TILT_RAW = ''; renderTiltRaces(); }
      });
  }
  // レース一覧（1R〜12Rピル・無料予想ピル）と出走表（レースカード）に小さな緑の「チルト+1.5」バッジを出す
  function tiltApplyBadges() {
    // 1) 1R〜12R ナビ（全場データ／無料予想）: 隅に小さな緑ドット（タイトル・aria-labelで値を告知）
    ['all', 'free'].forEach(function (k) {
      var v = views[k];
      if (!v || !v.r12 || !v.jcd) return;
      var btns = v.r12.querySelectorAll('.r12b[data-r]');
      Array.prototype.forEach.call(btns, function (b) {
        var rno = parseInt(b.getAttribute('data-r'), 10) || 0;
        var tr = tiltInfoFor(v.jcd, rno);
        var old = b.querySelector('.r12-tiltdot');
        if (old) old.parentNode.removeChild(old);
        if (tr) {
          var d = document.createElement('span');
          d.className = 'r12-tiltdot' + ((tr.hot || Number(tr.maxTilt) >= 2) ? ' is-hot' : '');
          d.setAttribute('aria-hidden', 'true');
          d.setAttribute('title', 'チルト' + (tr.tiltText || ''));
          b.appendChild(d);
        }
      });
    });
    // 2) 無料予想ピル（rpill）: 小さな緑バッジ
    Array.prototype.forEach.call(pills, function (p) {
      var jcd = p.getAttribute('data-jcd');
      var fr = parseInt(p.getAttribute('data-feat-r') || '12', 10) || 12;
      var old = p.querySelector('.rp-tilt');
      if (old) old.parentNode.removeChild(old);
      var tr = tiltInfoFor(jcd, fr);
      if (tr) {
        var s = document.createElement('span');
        s.className = 'tilt-mini rp-tilt' + ((tr.hot || Number(tr.maxTilt) >= 2) ? ' is-hot' : '');
        s.textContent = 'チルト' + (tr.tiltText || '');
        p.appendChild(s);
      }
    });
    // 3) 出走表（レースカード）のヘッダー: 緑バッジ＋直前情報リンク強調
    Array.prototype.forEach.call(document.querySelectorAll('.rcard[data-jcd][data-r]'), function (card) {
      var jcd = card.getAttribute('data-jcd');
      var rno = parseInt(card.getAttribute('data-r'), 10) || 0;
      var h3 = card.querySelector('.rc-head h3');
      var old = card.querySelector('.rc-head .tilt-mini');
      if (old) old.parentNode.removeChild(old);
      var tr = tiltInfoFor(jcd, rno);
      if (tr && h3) {
        var s2 = document.createElement('span');
        s2.className = 'tilt-mini' + ((tr.hot || Number(tr.maxTilt) >= 2) ? ' is-hot' : '');
        s2.textContent = 'チルト' + (tr.tiltText || '') + ((tr.hot || Number(tr.maxTilt) >= 2) ? ' 激アツ' : '');
        h3.appendChild(s2);
        var xl = card.querySelector('.rc-xinfo');
        if (xl) xl.classList.add('is-tilt');
      }
    });
  }
  function tiltGo(btn, mode) {
    var attr = mode === 'air' ? 'data-tilt-bet' : 'data-tilt-go';
    var parts = String(btn.getAttribute(attr) || '').split('-');
    var jcd = parts[0] || '';
    var rno = parseInt(parts[1], 10) || 0;
    if (!jcd || !rno) return;
    var savedY = window.pageYOffset || 0;
    loadVenue(jcd).then(function () {
      if (mode === 'air') {
        selectRace(views.all, jcd, rno, { tab: 'air', scroll: false, hash: false });
        activateMain('all', { scroll: false, hash: false, skipAuto: true });
        writeHash('#race-' + jcd + '-' + rno);
        backNavShow({ tab: 'tilt', scrollY: savedY, hash: '#tab-tilt', label: '緊急チルトRに戻る' });
        var tries = 0;
        (function waitAirbet() {
          var panel = document.querySelector('#all-area .rcard[data-jcd="' + jcd + '"][data-r="' + rno + '"] .airbet');
          if (panel) {
            scrollToAirbet(panel);
            panel.classList.add('vr-flash');
            setTimeout(function () { panel.classList.remove('vr-flash'); }, 2400);
            return;
          }
          if (tries++ < 40) setTimeout(waitAirbet, 120);
        })();
      } else {
        selectRace(views.all, jcd, rno, { tab: 'kimarite', scroll: false, hash: false });
        activateMain('all', { scroll: false, hash: false, skipAuto: true });
        writeHash('#race-' + jcd + '-' + rno);
        backNavShow({ tab: 'tilt', scrollY: savedY, hash: '#tab-tilt', label: '緊急チルトRに戻る' });
        var card = document.querySelector('#all-area .rcard[data-jcd="' + jcd + '"][data-r="' + rno + '"]');
        if (card) {
          var hdr2 = document.querySelector('.topbar');
          var hh2 = (hdr2 ? hdr2.offsetHeight : 0) + barH();
          var y2 = card.getBoundingClientRect().top + (window.pageYOffset || window.scrollY || 0) - hh2 - 4;
          try { window.scrollTo({ top: Math.max(0, y2), behavior: 'smooth' }); } catch (e) { window.scrollTo(0, Math.max(0, y2)); }
        }
      }
    }).catch(function () { showToast('レースデータを読み込めませんでした'); });
  }
  // ヒーロー「直近のレースで今すぐバーチャルベット →」: 直近締切のレースのバーチャルベットを開く（終了後はVIPルームへ）
  function heroVbetGo() {
    var nd = nearestUpcomingVenue();
    if (nd) {
      loadVenue(nd.jcd).then(function () {
        selectRace(views.all, nd.jcd, nd.rno, { tab: 'air', scroll: false, hash: false });
        activateMain('all', { scroll: false, hash: false });
        writeHash('#race-' + nd.jcd + '-' + nd.rno);
        var tries = 0;
        (function waitAirbetH() {
          var panel = document.querySelector('#all-area .rcard[data-jcd="' + nd.jcd + '"][data-r="' + nd.rno + '"] .airbet');
          if (panel) {
            scrollToAirbet(panel);
            panel.classList.add('vr-flash');
            setTimeout(function () { panel.classList.remove('vr-flash'); }, 2400);
            return;
          }
          if (tries++ < 40) setTimeout(waitAirbetH, 120);
        })();
      }).catch(function () { showToast('レースデータを読み込めませんでした'); });
    } else {
      activateMain('vip', { scroll: true });
    }
  }

  // 収支・順位タブの先頭にある VIP PEGASUS CARD へスクロール（ヘッダー「名前を登録」・バーチャルベット枠の「VIPカード」ボタン用）
  function goRankVipCard() {
    if (currentMain !== 'rank') { activateMain('rank', { scroll: false, hash: false }); rankOnShow(); }
    writeHash('#tab-rank');
    setTimeout(function () {
      var vc2 = document.getElementById('vip-card');
      if (!vc2) return;
      var hdr = document.querySelector('.topbar');
      var bar = document.querySelector('.mtab-bar');
      var off = (hdr ? hdr.offsetHeight : 0) + (bar ? bar.offsetHeight : 0) + 4;
      var y = vc2.getBoundingClientRect().top + (window.pageYOffset || window.scrollY || 0) - off;
      y = Math.max(0, y);
      try { window.scrollTo({ top: y, behavior: 'smooth' }); } catch (err) { window.scrollTo(0, y); }
    }, 60);
  }
  // ---------------------------------------------------------------- 配分シミュレーション（参考）
  var SIM_KEY_BUDGET = 'mansyu_br_sim_budget';
  var SIM_KEY_MODE = 'mansyu_br_sim_mode';
  var simState = { budget: 1000, mode: 'even' };
  try {
    var sb = parseInt(localStorage.getItem(SIM_KEY_BUDGET) || '', 10);
    if (isFinite(sb) && sb >= 100) simState.budget = Math.floor(sb / 100) * 100;
    var sm = localStorage.getItem(SIM_KEY_MODE);
    if (sm === 'even' || sm === 'flat') simState.mode = sm;
  } catch (e) {}
  function saveSimState() {
    try {
      localStorage.setItem(SIM_KEY_BUDGET, String(simState.budget));
      localStorage.setItem(SIM_KEY_MODE, simState.mode);
    } catch (e) {}
  }
  function clampBudget(v) {
    var n = Math.floor(Number(v) / 100) * 100;
    if (!isFinite(n) || n < 0) n = 0;
    if (n > 1000000) n = 1000000;
    return n;
  }
  function simTickets(feat) {
    return (feat.tickets || []).concat(feat.ana || []);
  }
  function simOddsReady(feat, oddsMap) {
    if (!oddsMap) return false;
    var tk = simTickets(feat);
    if (!tk.length) return false;
    return tk.every(function (t) { return oddsMap[t] != null; });
  }
  // 100円単位の配分を計算。mode='even' 均等払戻（トリガミ防止） / mode='flat' 均等買い
  function simAlloc(tickets, oddsMap, budget, mode) {
    var items = tickets.map(function (t) { return { t: t, odds: oddsMap[t] }; });
    var n = items.length;
    var totalUnits = Math.floor(budget / 100);
    var units = items.map(function () { return 0; });
    var i, k;
    if (mode === 'flat') {
      var base = Math.floor(totalUnits / n), rem = totalUnits % n;
      for (i = 0; i < n; i++) units[i] = base + (i < rem ? 1 : 0);
    } else {
      var left = totalUnits;
      if (totalUnits >= n) {
        for (i = 0; i < n; i++) units[i] = 1;      // まず各点100円を確保
        left = totalUnits - n;
      }
      for (k = 0; k < left; k++) {
        var best = -1, bestVal = Infinity;
        for (i = 0; i < n; i++) {
          var nxt = (units[i] + 1) * items[i].odds;  // 1単位足したときの払戻
          if (nxt < bestVal - 1e-9) { bestVal = nxt; best = i; }
        }
        if (best < 0) break;
        units[best]++;
      }
    }
    var total = 0;
    var rows = items.map(function (it, idx) {
      var amt = units[idx] * 100;
      total += amt;
      return { t: it.t, odds: it.odds, amt: amt, payout: amt > 0 ? Math.round(amt * it.odds) : 0 };
    });
    var inv = 0;
    items.forEach(function (it) { inv += 1 / it.odds; });
    var synth = inv > 0 ? 1 / inv : null;
    var minPayout = null;
    rows.forEach(function (r) { if (r.amt > 0 && (minPayout === null || r.payout < minPayout)) minPayout = r.payout; });
    return { rows: rows, total: total, synth: synth, minPayout: minPayout };
  }
  function oddsBadgeHtml(synth) {
    if (synth === null || synth === undefined) return '';
    if (synth < 1.0) return '<span class="sim-badge is-bad" role="status">' + ic('warn') + ' トリガミ（元割れ）</span>';
    if (synth < 1.2) return '<span class="sim-badge is-warn" role="status">' + ic('warn') + ' トリガミ注意</span>';
    return '<span class="sim-badge is-ok">◎ トリガミなし</span>';
  }
  function simKpiHtml(alloc) {
    var s = alloc.synth;
    var cls = (s !== null && s < 1.0) ? ' is-bad' : ((s !== null && s < 1.2) ? ' is-warn' : '');
    return '<span class="sim-synth' + cls + '">合成オッズ <b>' + (s != null ? s.toFixed(2) : '—') + '</b><small>倍</small></span>' + oddsBadgeHtml(s);
  }
  function simBodyHtml(alloc, mode, budget) {
    var h = '<div class="sim-hd" aria-hidden="true"><span></span><span>買い目</span><span>オッズ</span><span>配分</span><span>払戻見込</span></div><ol class="sim-rows">';
    h += alloc.rows.map(function (r, i) {
      var p = String(r.t).split('-');
      return '<li class="sim-row">' +
        '<span class="sim-i">' + (i + 1) + '</span>' +
        '<span class="sim-tk">' + p.map(function (x) { return '<span class="tb b' + x + '">' + x + '</span>'; }).join('<span class="t-dash">-</span>') + '</span>' +
        '<span class="sim-od">' + fmtOdds(r.odds) + '<small>倍</small></span>' +
        '<span class="sim-am' + (r.amt > 0 ? '' : ' is-zero') + '">' + fmtInt(r.amt) + '<small>PGcoin</small></span>' +
        '<span class="sim-pay">' + (r.amt > 0 ? fmtInt(r.payout) + '<small>PGcoin</small>' : '—') + '</span>' +
        '</li>';
    }).join('') + '</ol>' +
      '<div class="sim-total"><span>合計 <b>' + fmtInt(alloc.total) + '</b><small>PGcoin</small></span>' +
      (alloc.minPayout !== null ? '<span class="sim-min">最低払戻見込 <b>' + fmtInt(alloc.minPayout) + '</b><small>PGcoin</small></span>' : '') +
      '<span class="sim-mode-tag">' + (mode === 'even' ? '均等払戻（トリガミ防止）' : '均等買い（各同額）') + '</span></div>';
    if (budget < 500) h += '<p class="sim-note is-warn">※5点への配分には500 PGcoin以上が必要です。配分額を増やすか点数を絞ってください。</p>';
    return h;
  }
  function renderSim(simEl) {
    if (!simEl) return;
    var jcd = simEl.getAttribute('data-jcd');
    var rno = parseInt(simEl.getAttribute('data-rno'), 10) || 0;
    var d = cache[jcd];
    if (!d) return;
    var feat = (d.feat && d.feat.r === rno) ? d.feat : null;
    if (!feat) return;
    var oddsMap = oddsFor(d, rno);
    if (!simOddsReady(feat, oddsMap)) return;
    var tickets = simTickets(feat);
    var alloc = simAlloc(tickets, oddsMap, simState.budget, simState.mode);
    var kpi = simEl.querySelector('.sim-kpi');
    if (kpi) kpi.innerHTML = simKpiHtml(alloc);
    var body = simEl.querySelector('.sim-body');
    if (body) body.innerHTML = simBodyHtml(alloc, simState.mode, simState.budget);
    Array.prototype.forEach.call(simEl.querySelectorAll('.sim-bbtn'), function (b) {
      var on = parseInt(b.getAttribute('data-budget'), 10) === simState.budget;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    var inp = simEl.querySelector('.sim-bin');
    if (inp && document.activeElement !== inp) inp.value = String(simState.budget);
    Array.prototype.forEach.call(simEl.querySelectorAll('.sim-mbtn'), function (b) {
      var on = b.getAttribute('data-mode') === simState.mode;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
  }
  function simCopyText(d, feat, oddsMap) {
    var tickets = simTickets(feat);
    var lines = [];
    lines.push('【競艇データバンク ペガサス】' + (d.name || '') + ' ' + feat.r + 'R 厳選5点' + (d.date ? '（' + d.date + '）' : ''));
    if (simOddsReady(feat, oddsMap)) {
      var alloc = simAlloc(tickets, oddsMap, simState.budget, simState.mode);
      alloc.rows.forEach(function (r, i) {
        lines.push((i + 1) + '. ' + r.t + '　オッズ' + fmtOdds(r.odds) + '倍　' + fmtInt(r.amt) + ' PGcoin');
      });
      lines.push('合計 ' + fmtInt(alloc.total) + ' PGcoin（' + (simState.mode === 'even' ? '均等払戻' : '均等買い') + '）／合成オッズ ' + (alloc.synth != null ? alloc.synth.toFixed(2) : '—') + '倍');
    } else {
      tickets.forEach(function (t, i) { lines.push((i + 1) + '. ' + t); });
    }
    lines.push('※オッズは変動します（参考配分の計算です。舟券の購入は行いません）');
    return lines.join('\n');
  }
  function copyText(text) {
    function fallback() {
      try {
        var ta = document.createElement('textarea');
        ta.value = text;
        ta.setAttribute('readonly', '');
        ta.style.position = 'fixed'; ta.style.top = '-1000px'; ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.select(); ta.setSelectionRange(0, text.length);
        var ok = document.execCommand('copy');
        document.body.removeChild(ta);
        return ok;
      } catch (e) { return false; }
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text).then(function () { return true; }).catch(function () { return fallback(); });
    }
    return Promise.resolve(fallback());
  }
  function showToast(msg) {
    var el = document.getElementById('sim-toast');
    if (!el) {
      el = document.createElement('div');
      el.id = 'sim-toast';
      el.className = 'sim-toast';
      el.setAttribute('role', 'status');
      el.setAttribute('aria-live', 'polite');
      document.body.appendChild(el);
    }
    el.className = 'sim-toast';
    el.textContent = msg;
    el.classList.add('is-on');
    clearTimeout(showToast._t);
    showToast._t = setTimeout(function () { el.classList.remove('is-on'); }, 2400);
  }
  // バーチャルベット確定後の完了通知: 黒×金のラグジュアリーな2行トースト（折り返し崩れなし）
  //   上段: BET ACCEPTED · HAVE A NICE RACE. ／ 下段: 徳山 5R · 4点 · 40,000 PGcoin
  function showBetDoneToast(venue, rno, nPts, total) {
    var el = document.getElementById('sim-toast');
    if (!el) {
      el = document.createElement('div');
      el.id = 'sim-toast';
      el.setAttribute('role', 'status');
      el.setAttribute('aria-live', 'polite');
      document.body.appendChild(el);
    }
    el.className = 'sim-toast is-bet';
    el.innerHTML = '<span class="bt-ic" aria-hidden="true">' + ic('check') + '</span>' +
      '<span class="bt-tx"><span class="bt-top"><span class="bt-k">BET ACCEPTED ·</span> <span class="bt-hn">HAVE A NICE RACE.</span></span>' +
      '<span class="bt-dv" aria-hidden="true"></span>' +
      '<span class="bt-main">' + esc(venue || '') + ' ' + rno + 'R · ' + nPts + '点 · ' + fmtInt(total) + ' PGcoin</span></span>';
    el.classList.add('is-on');
    clearTimeout(showToast._t);
    showToast._t = setTimeout(function () { el.classList.remove('is-on'); }, 3000);
  }

  // フリープレイ確定後の完了通知（通常ベットとは別トースト・PGcoin残高に触れないことを明示）
  function showFreeBetDoneToast(venue, rno, nPts, total) {
    var el = document.getElementById('sim-toast');
    if (!el) {
      el = document.createElement('div');
      el.id = 'sim-toast';
      el.setAttribute('role', 'status');
      el.setAttribute('aria-live', 'polite');
      document.body.appendChild(el);
    }
    el.className = 'sim-toast is-bet is-free';
    el.innerHTML = '<span class="bt-ic" aria-hidden="true">' + ic('check') + '</span>' +
      '<span class="bt-tx"><span class="bt-top"><span class="bt-k">' + PG_EMOJI_COIN + ' FREE PLAY ·</span> <span class="bt-hn">HAVE A NICE RACE.</span></span>' +
      '<span class="bt-dv" aria-hidden="true"></span>' +
      '<span class="bt-main">' + esc(venue || '') + ' ' + rno + 'R · ' + nPts + '点 × 10,000（マンバリ）＝ ' + fmtInt(total) + ' PGcoin</span>' +
      '<span class="bt-free">' + PG_EMOJI_COIN + ' フリープレイで受付 ・ コイン消費なし・ランキング対象外</span></span>';
    el.classList.add('is-on');
    clearTimeout(showToast._t);
    showToast._t = setTimeout(function () { el.classList.remove('is-on'); }, 3200);
  }

  // ---------------------------------------------------------------- VIP PEGASUS CARD / PGcoin バーチャルベット
  var PG_KEY = 'pegasus_pgx_wallet_v1';
  // 🪙 フリープレイ（PGcoin消費なし・成績反映なし）: 通常ウォレット（pg）とは完全に別キーで保存し、
  //   残高・weeklyNet・累計資産・ランキング送信（rankWalletProof）・収支成績・通常ベット履歴へ一切干渉させない。
  var PG_FREE_KEY = 'pegasus_pgx_free_v1';
  var PG_FREE_AMT = 10000; // フリープレイの掛け金は1点 10,000 PGcoin（マンバリ）固定・最大12点=120,000相当
  var pgFree = null;
  var PG_START = 1000000, PG_REVIVE = 100000, PG_MIN_BET = 100;
  // 1点あたりの上限は撤廃（100 PGcoin単位・最小100・上限は保有残高まで無制限＝オールイン可）。
  // 異常な桁の入力だけは残高の上限に丸める。
  function pgMaxBet() {
    var b = pg ? Math.floor((Number(pg.balance) || 0) / 100) * 100 : PG_START;
    return Math.max(PG_MIN_BET, b);
  }
  var PG_MANBARI_P = 10000, PG_MANBARI_BONUS = 100000;
  var PG_SITE = 'https://boat-pegasus.pages.dev/';
  // Xでインプが伸びやすい黄金バランスの4タグ（#PGcoin #マンバリ などの内輪タグは使わない）＋固有タグ #DBペガサス（2026-12-27 追加）
  var PG_TAGS = '#競艇 #ボートレース #競艇予想 #競艇ペガサス #DBペガサス';
  var PG_LEAD = '無料のバーチャルベットバトル参戦中👇';
  // 絵文字はテンプレートの絵文字→SVG置換に巻き込まれないようコードポイントから生成する
  var PG_EMOJI_TARGET = String.fromCodePoint(0x1F3AF);
  var PG_EMOJI_TROPHY = String.fromCodePoint(0x1F3C6);
  var PG_EMOJI_COIN = String.fromCodePoint(0x1FA99);   // ペガコインのコイン絵文字（U+1FA99）
  // 会場名・レース名のハッシュタグ（例：#蒲郡 #蒲郡5R）を基本4タグの前に並べる（2026-12-26）
  function pgRaceTags(venue, rno) {
    var v = String(venue || '').replace(/[\s\u3000]+/g, '');
    var out = [];
    if (v) out.push('#' + v);
    if (v && rno) out.push('#' + v + rno + 'R');
    return out.join(' ');
  }
  function pgTagsWithRace(venue, rno) {
    var rt = pgRaceTags(venue, rno);
    return rt ? rt + ' ' + PG_TAGS : PG_TAGS;
  }
  var VIP_COMPACT_KEY = 'pegasus_vip_compact_v1';
  // ---------------------------------------------------------------- 🔔 的中ネオン通知（未確認の的中）
  //   VIPルーム的中＝赤ネオン／通常バーチャルベット的中＝赤ネオン／フリープレイ的中＝青ネオン。
  //   精算で「新たに的中（won）」になったものだけを localStorage の未確認リストへ積む（既読・過去の的中には反応しない）。
  //   該当画面（VIPルームタブ・VIPルーム収支・通常ベット履歴・フリープレイ履歴）を開いている間に確定した場合は即既読。
  var HIT_UNREAD_KEY = 'pegasus_pgx_hit_unread_v1';
  var hitUnreadState = null;
  function hitUnreadLoad() {
    if (hitUnreadState) return hitUnreadState;
    var o = null;
    try { o = JSON.parse(localStorage.getItem(HIT_UNREAD_KEY) || 'null'); } catch (e) { o = null; }
    if (!o || typeof o !== 'object') o = {};
    hitUnreadState = {
      v: 1,
      vip: Array.isArray(o.vip) ? o.vip.map(String) : [],
      normal: Array.isArray(o.normal) ? o.normal.map(String) : [],
      free: Array.isArray(o.free) ? o.free.map(String) : []
    };
    return hitUnreadState;
  }
  function hitUnreadSave() {
    try { localStorage.setItem(HIT_UNREAD_KEY, JSON.stringify(hitUnreadState)); } catch (e) {}
  }
  function hitUnreadViewing(kind) {
    if (kind === 'vip') return currentMain === 'vip' || (currentMain === 'rank' && RANK && RANK.sub === 'vip');
    if (kind === 'normal') return currentMain === 'rank' && RANK && RANK.sub === 'tickets' && RANK.betSrc !== 'free';
    if (kind === 'free') return currentMain === 'rank' && RANK && RANK.sub === 'tickets' && RANK.betSrc === 'free';
    return false;
  }
  function hitUnreadSync() {
    var u = hitUnreadLoad();
    var v = u.vip.length > 0, n = u.normal.length > 0, f = u.free.length > 0;
    var vipTab = document.querySelector('.mtab[data-maintab="vip"]');
    if (vipTab) vipTab.classList.toggle('has-hit-vip', v);
    var rankTab = document.querySelector('.mtab[data-maintab="rank"]');
    if (rankTab) { rankTab.classList.toggle('has-hit-normal', n); rankTab.classList.toggle('has-hit-free', f); }
    Array.prototype.forEach.call(document.querySelectorAll('.rk-subtab[data-rk-view="tickets"]'), function (b) {
      b.classList.toggle('has-hit-normal', n); b.classList.toggle('has-hit-free', f);
    });
    var pn = document.querySelector('.rb-src-btn[data-rb-src="normal"]');
    if (pn) pn.classList.toggle('has-hit-normal', n);
    var pf = document.querySelector('.rb-src-btn[data-rb-src="free"]');
    if (pf) pf.classList.toggle('has-hit-free', f);
  }
  // 対象ボタンへ .hit-neon スパン（赤・青）を一度だけ挿入する
  function hitNeonInit() {
    function add(sel, kinds) {
      Array.prototype.forEach.call(document.querySelectorAll(sel), function (el) {
        if (el.getAttribute('data-hit-neon') === '1') return;
        kinds.forEach(function (k) {
          var s = document.createElement('span');
          s.className = 'hit-neon hit-neon-' + k;
          s.setAttribute('aria-hidden', 'true');
          el.appendChild(s);
        });
        el.setAttribute('data-hit-neon', '1');
      });
    }
    add('.mtab[data-maintab="vip"]', ['red']);
    add('.mtab[data-maintab="rank"]', ['red', 'blue']);
    add('.rk-subtab[data-rk-view="tickets"]', ['red', 'blue']);
    add('.rb-src-btn[data-rb-src="normal"]', ['red']);
    add('.rb-src-btn[data-rb-src="free"]', ['blue']);
  }
  function hitUnreadAdd(kind, id) {
    if (!id || !kind) return;
    var u = hitUnreadLoad();
    if (!u[kind]) u[kind] = [];
    id = String(id);
    if (u[kind].indexOf(id) >= 0) return;
    if (hitUnreadViewing(kind)) return;   // いまその画面を開いている → 即既読（バッジを付けない）
    u[kind].push(id);
    if (u[kind].length > 100) u[kind] = u[kind].slice(-100);
    hitUnreadSave();
    hitUnreadSync();
  }
  function hitUnreadClear(kind) {
    var u = hitUnreadLoad();
    if (!u[kind] || !u[kind].length) return;
    u[kind] = [];
    hitUnreadSave();
    hitUnreadSync();
  }
  function hitUnreadAutoClear() {
    if (hitUnreadViewing('vip')) hitUnreadClear('vip');
    if (hitUnreadViewing('normal')) hitUnreadClear('normal');
    if (hitUnreadViewing('free')) hitUnreadClear('free');
  }
  var pg = null;
  var pgForm = {};
  // 無料予想でチャレンジ！（buy ペインの1タップ発券バー）でこのセッション発券した控え: jcd-rno -> ticket id
  var pgChalDone = {};

  function pgToday() { return jstNow().date; }

  function pgLoad() {
    var base = null;
    try {
      var raw = localStorage.getItem(PG_KEY);
      if (raw) base = JSON.parse(raw);
    } catch (e) { base = null; }
    if (!base || typeof base !== 'object' || typeof base.balance !== 'number' || !isFinite(base.balance)) {
      base = { v: 1, balance: PG_START, tickets: [], seq: 0, bonusDate: '', bonusAwarded: {}, revives: [] };
    }
    if (!Array.isArray(base.tickets)) base.tickets = [];
    if (!base.bonusAwarded || typeof base.bonusAwarded !== 'object') base.bonusAwarded = {};
    if (!Array.isArray(base.revives)) base.revives = [];
    if (typeof base.seq !== 'number') base.seq = 0;
    if (typeof base.bonusDate !== 'string') base.bonusDate = '';
    if (!base.vrBonus || typeof base.vrBonus !== 'object') base.vrBonus = {};
    if (!Array.isArray(base.vrLog)) base.vrLog = [];
    // 累計資産・週次リセット（2026-12-26）: 毎週月曜0:00 JSTに利用可能額を100万へ戻し、前週までの確定純収支を累計資産へ
    if (typeof base.cumulative !== 'number' || !isFinite(base.cumulative)) base.cumulative = 0;
    if (!Array.isArray(base.weekHistory)) base.weekHistory = [];
    if (typeof base.since !== 'string') base.since = '';
    if (typeof base.weekKey !== 'string') base.weekKey = '';
    pg = base;
    pgRolloverWeek(pg);
    return pg;
  }
  function pgSave() {
    try { localStorage.setItem(PG_KEY, JSON.stringify(pg)); } catch (e) {}
  }
  // ---------------------------------------------------------------- 🪙 フリープレイ用ウォレット（完全分離）
  //   通常ウォレット（PG_KEY）には一切触れない。専用キー PG_FREE_KEY に freeTickets を保存する。
  function pgFreeLoad() {
    var base = null;
    try {
      var raw = localStorage.getItem(PG_FREE_KEY);
      if (raw) base = JSON.parse(raw);
    } catch (e) { base = null; }
    if (!base || typeof base !== 'object') base = { v: 1, seq: 0, tickets: [] };
    if (!Array.isArray(base.tickets)) base.tickets = [];
    if (typeof base.seq !== 'number') base.seq = 0;
    pgFree = base;
    return pgFree;
  }
  function pgFreeSave() {
    if (!pgFree) pgFreeLoad();
    try { localStorage.setItem(PG_FREE_KEY, JSON.stringify(pgFree)); } catch (e) {}
  }
  function pgFreeTicketList() {
    if (!pgFree) pgFreeLoad();
    return (pgFree && pgFree.tickets) || [];
  }
  // 🪙 フリープレイの点数上限: 1レース12点まで（VIPルーム投稿の VR_MAX_COMBOS=12 と同じ条件・12点超は警告＋実行不可）
  var PG_FREE_MAX_PTS = 12;
  // 週替わり（月曜0:00 JST）: 前週までの確定純収支（残高 − 100万）を累計資産へ繰り越し、利用可能額は100万へ公平リセット
  function pgRolloverWeek(w) {
    if (!w) return false;
    var wk = '';
    try { wk = rankCurWeekKey(); } catch (e) { wk = ''; }
    if (!wk) return false;
    if (typeof w.cumulative !== 'number' || !isFinite(w.cumulative)) w.cumulative = 0;
    if (!Array.isArray(w.weekHistory)) w.weekHistory = [];
    if (!w.weekKey) { w.weekKey = wk; pgSave(); return false; }
    if (w.weekKey === wk) return false;
    var prevNet = Math.round((Number(w.balance) || 0) - PG_START);
    w.cumulative = Math.round((Number(w.cumulative) || 0) + prevNet);
    w.weekHistory.push({ weekKey: w.weekKey, net: prevNet });
    if (w.weekHistory.length > 60) w.weekHistory = w.weekHistory.slice(-60);
    w.balance = PG_START;
    w.weekKey = wk;
    try { pgSave(); } catch (e) {}
    return true;
  }
  // 累計資産 = 過去週までの確定純収支の累計 + 今週の途中経過（残高 − 100万）
  function pgCumulative() {
    if (!pg) return 0;
    var c = Number(pg.cumulative) || 0;
    return Math.round(c + ((Number(pg.balance) || 0) - PG_START));
  }
  function pgSince() {
    if (!pg) return '';
    if (pg.since) return pg.since;
    var d = '';
    (pg.tickets || []).forEach(function (t) { if (t && t.date && (!d || t.date < d)) d = t.date; });
    if (!d) d = jstNow().date || '';
    pg.since = d;
    try { pgSave(); } catch (e) {}
    return d;
  }
  // 会員ごとの固有カード番号（clientId から決定的に生成: PGX 4829 •••• •••• 7319）
  function pgCardNo() {
    var cid = rankCid();
    var h1 = 2166136261, h2 = 0x811c9dc5;
    for (var i = 0; i < cid.length; i++) {
      h1 = Math.imul(h1 ^ cid.charCodeAt(i), 16777619) >>> 0;
      h2 = (Math.imul(h2 ^ cid.charCodeAt(cid.length - 1 - i), 2246822519) + 0x9e3779b9) >>> 0;
    }
    return 'PGX ' + (1000 + (h1 % 9000)) + ' •••• •••• ' + (1000 + (h2 % 9000));
  }
  function pgStats() {
    var today = pgToday();
    var st = { today: today, stake: 0, payout: 0, todayStake: 0, todayPayout: 0, settled: 0, hits: 0, manbari: 0, open: 0 };
    var mbSeen = {};
    (pg.tickets || []).forEach(function (t) {
      st.stake += Number(t.stake) || 0;
      if (t.date === today) st.todayStake += Number(t.stake) || 0;
      if (t.status === 'open') { st.open++; return; }
      if (t.status === 'settled') {
        var pay = (Number(t.payout) || 0) + (Number(t.bonus) || 0);
        st.payout += pay;
        if (t.date === today) st.todayPayout += pay;
        // 中止・不成立の返還（refunded）は払戻＝掛け金で収支±0。的中率の分母には含めない。
        if (t.refunded) return;
        st.settled++;
        if (t.hit) st.hits++;
        if (t.hit && t.manbari) {
          var mk = (t.date || '') + ':' + t.jcd + '-' + t.rno;
          if (!mbSeen[mk]) { mbSeen[mk] = 1; st.manbari++; }
        }
      }
    });
    (pg.revives || []).forEach(function (r) {
      var a = Number(r.amt) || 0;
      st.payout += a;
      if (r.date === today) st.todayPayout += a;
    });
    // 2026-12-28: VIPルーム的中ボーナスは4つ目のサブタブ「<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M7.2 4.2h9.6L21 9.6 12 20.8 3 9.6l4.2-5.4z"/><path d="M3 9.6h18M9.4 4.2 8 9.6 12 20.8l4-11.2-1.4-5.4"/></svg> VIPルーム収支」へ独立。
    //   ここ（収支成績・MY RECORD）は通常のバーチャルベット分のみで集計する。
    st.todayPl = st.todayPayout - st.todayStake;
    st.pl = st.payout - st.stake;
    st.hitRate = st.settled > 0 ? (st.hits / st.settled * 100) : null;
    st.roi = st.stake > 0 ? (st.payout / st.stake * 100) : null;
    return st;
  }
  function pgSigned(v) {
    var n = Math.round(v);
    if (n > 0) return '+' + fmtInt(n);
    if (n < 0) return '-' + fmtInt(Math.abs(n));
    return '±0';
  }
  function pgShareUrl() {
    var st = pgStats();
    // 2026-12-26: 戦績全体でもコイン絵文字付きの見栄えへ。通算収支がマイナスのときは「収支」を出さず累計払戻を表記
    var plLine = st.pl > 0
      ? '通算収支：' + pgSigned(st.pl) + ' ' + PG_EMOJI_COIN + 'PGcoin'
      : '累計払戻：' + fmtInt(st.payout) + ' ' + PG_EMOJI_COIN + 'PGcoin';
    var txt = '【競艇データバンク ペガサス ' + PG_EMOJI_TROPHY + ' バーチャルベット戦績】\n' +
      'PGcoin残高：' + fmtInt(pg.balance) + ' ' + PG_EMOJI_COIN + 'PGcoin\n' +
      plLine + '\n' +
      '回収率：' + (st.roi == null ? '—' : st.roi.toFixed(1) + '%') + '\n' +
      '万舟的中：' + st.manbari + '回\n\n' +
      PG_LEAD + '\n' + PG_SITE + '\n' + PG_TAGS;
    return 'https://twitter.com/intent/tweet?text=' + encodeURIComponent(txt);
  }
  function pgHitShareUrl(t) {
    var ord = t.result && t.result.o ? t.result.o.join('-') : '';
    var stake = Number(t.stake) || 0;
    var payout = Number(t.payout) || 0;
    var bonus = Number(t.bonus) || 0;
    var pay = payout + bonus;
    var net = pay - stake;
    var head = t.manbari ? '【競艇データバンク ペガサス ' + PG_EMOJI_TARGET + ' バーチャルベット万舟的中！】' : '【競艇データバンク ペガサス ' + PG_EMOJI_TARGET + ' バーチャルベット的中】';
    var popS = popTxt(t.result);
    var payS = (t.result && t.result.p != null) ? ('払戻 ' + fmtInt(t.result.p) + '円') : '';
    var metaS = (popS && payS) ? ('（' + popS + '・' + payS + '）') : (popS ? ('（' + popS + '）') : (payS ? ('（' + payS + '）') : ''));
    var raceLine = (t.venue || '') + ' ' + t.rno + 'R 3連単 ' + ord + metaS + 'を的中！';
    // 2026-12-26: トリガミ・マイナス（net <= 0）のときは「純収支」「トリガミ」を出さず、払戻額だけをポジティブに表記
    var payLine = net > 0
      ? '純収支：+' + fmtInt(net) + ' ' + PG_EMOJI_COIN + 'PGcoin（払戻 ' + fmtInt(pay) + ' ' + PG_EMOJI_COIN + 'PGcoin' +
          (bonus ? '・万舟祝儀 +' + fmtInt(bonus) + '込み' : '') + '）'
      : '払戻：+' + fmtInt(pay) + ' ' + PG_EMOJI_COIN + 'PGcoin 獲得！';
    var txt = head + '\n' + raceLine + '\n' + payLine + '\n\n' +
      PG_LEAD + '\n' + PG_SITE + '\n' + pgTagsWithRace(t.venue, t.rno);
    return 'https://twitter.com/intent/tweet?text=' + encodeURIComponent(txt);
  }
  // VIPカード左側: カード名義（全角10文字が1行で収まる最大サイズ）＋カード番号（左枠いっぱいに拡大）。
  // 既存の11〜12文字データだけは文字数に応じて自動縮小する保険つき。
  function fitVipLeftText() {
    var hn = document.getElementById('vip-holder-name');
    if (hn) {
      hn.style.fontSize = '';
      var avail = hn.clientWidth || 0;
      if (avail > 0) {
        var cs = getComputedStyle(hn);
        var probe = document.createElement('span');
        probe.style.cssText = 'position:absolute;left:-9999px;top:-9999px;visibility:hidden;white-space:nowrap;font-weight:800;font-family:' + cs.fontFamily + ';letter-spacing:' + cs.letterSpacing + ';font-size:100px';
        probe.textContent = '競艇データバンクペガ';
        document.body.appendChild(probe);
        var w100 = probe.getBoundingClientRect().width || 1;
        document.body.removeChild(probe);
        var px = Math.min(26, Math.max(14, Math.floor(100 * avail / w100)));
        hn.style.fontSize = px + 'px';
        var guard = 0;
        while (guard < 20 && hn.scrollWidth > hn.clientWidth + 0.5 && px > 9) { px -= 1; hn.style.fontSize = px + 'px'; guard++; }
      }
    }
    var cno = document.getElementById('vc-cno');
    if (cno) {
      cno.style.fontSize = '';
      var cw = cno.clientWidth || 0;
      if (cw > 0) {
        // 2026-12-27: カード番号は名義(16px前後)より控えめに。11.5〜12px 目安（390/360で収まる最大サイズ・0.5刻みで縮小）
        var px2 = 12;
        cno.style.fontSize = px2 + 'px';
        var g2 = 0;
        while (g2 < 12 && cno.scrollWidth > cno.clientWidth + 0.5 && px2 > 9.5) { px2 -= 0.5; cno.style.fontSize = px2 + 'px'; g2++; }
      }
    }
    try { fitVipKicker(); } catch (e) {}
  }
  // 2026-12-28: VIPカード上部タイトル（PLATINUM VIP PEGASUS CARD 等）を、左の宝石マークと右上「🏆順位確認」チップの間の実幅いっぱいに最大化。
  //   CSS の幅別サイズ（常に収まるベース）を起点に、端末フォントが細い場合（iPhoneのHiragino明朝など）は cap まで自動で大きくする。
  //   実測ガード（右端がチップに当たる・scrollWidth が clientWidth を超える）で 0.5px ずつ縮め、はみ出し・干渉を絶対に起さない。
  function fitVipKicker() {
    var card = document.getElementById('vip-card');
    var k = document.getElementById('vip-kicker');
    if (!card || !k) return;
    var titles = k.closest ? k.closest('.vc-titles') : null;
    var chip = card.querySelector('.vc-chipbox');
    if (!titles || !chip) return;
    k.style.fontSize = '';
    var base = parseFloat(getComputedStyle(k).fontSize) || 0;
    if (!base) return;
    var avail = chip.getBoundingClientRect().left - titles.getBoundingClientRect().left - 8;
    if (avail <= 12) return;
    var nat = k.scrollWidth || 0;
    if (!nat) return;
    var w = window.innerWidth || 390;
    var maxFs = w >= 640 ? 32 : (w >= 440 ? 28 : 26);
    var target = Math.min(maxFs, Math.floor((base * avail / nat) * 2) / 2);
    if (target < 12) target = 12;
    k.style.fontSize = target + 'px';
    var guard = 0;
    while (guard < 30 && target > 11.5 && (k.scrollWidth > k.clientWidth + 0.5 || k.getBoundingClientRect().right > chip.getBoundingClientRect().left - 4)) {
      target -= 0.5; k.style.fontSize = target + 'px'; guard++;
    }
  }
  function pgRenderVip() {
    if (!pg) return;
    var st = pgStats();
    var bEl = document.getElementById('pg-balance');
    if (bEl) {
      bEl.textContent = fmtInt(pg.balance);
      var vcCell0 = bEl.closest ? bEl.closest('.vc-cell') : null;
      if (vcCell0) fitShrink(bEl, vcCell0, 21, 13);
    }
    // 1枚VIPカード: 今週収支・累計資産・固有カード番号・MEMBER SINCE
    var wnEl = document.getElementById('pg-week-net');
    if (wnEl) {
      var wn = pgWeeklyNet(); wnEl.textContent = pgSigned(wn); wnEl.className = wn > 0 ? 'is-plus' : (wn < 0 ? 'is-minus' : 'is-zero');
      var c1 = wnEl.closest ? wnEl.closest('.vc-cell') : null; if (c1) fitShrink(wnEl, c1, 14, 9.5);
    }
    var cumEl = document.getElementById('pg-cum');
    if (cumEl) {
      var cv = pgCumulative(); cumEl.textContent = pgSigned(cv); cumEl.className = cv > 0 ? 'is-plus' : (cv < 0 ? 'is-minus' : 'is-zero');
      var c2 = cumEl.closest ? cumEl.closest('.vc-cell') : null; if (c2) fitShrink(cumEl, c2, 14, 9.5);
    }
    var cnoEl = document.getElementById('vc-cno');
    if (cnoEl) cnoEl.textContent = pgCardNo();
    fitVipLeftText();
    var sinceEl = document.getElementById('vc-since');
    if (sinceEl) { var sd = pgSince(); sinceEl.textContent = sd ? String(sd).replace(/-/g, '.') : '—'; }
    var tEl = document.getElementById('pg-today');
    if (tEl) {
      tEl.innerHTML = pgSigned(st.todayPl) + '<small>PGcoin</small>';
      tEl.className = st.todayPl > 0 ? 'is-plus' : (st.todayPl < 0 ? 'is-minus' : 'is-zero');
    }
    var hEl = document.getElementById('pg-hitrate');
    if (hEl) {
      hEl.innerHTML = st.hitRate == null ? '—' : st.hitRate.toFixed(1) + '<small>%</small>';
      hEl.setAttribute('title', '的中 ' + st.hits + ' / 精算済み ' + st.settled + '件');
    }
    var rEl = document.getElementById('pg-roi');
    if (rEl) rEl.innerHTML = st.roi == null ? '—' : st.roi.toFixed(1) + '<small>%</small>';
    var mEl = document.getElementById('pg-manbari');
    if (mEl) mEl.innerHTML = st.manbari + '<small>回</small>';
    var xEl = document.getElementById('pg-share');
    if (xEl) xEl.href = pgShareUrl();
    var rev = document.getElementById('pg-revive');
    if (rev) {
      var can = pg.balance < 1000 && pg.bonusDate !== st.today;
      rev.disabled = !can;
      rev.classList.toggle('is-on', can);
      rev.setAttribute('aria-disabled', can ? 'false' : 'true');
    }
    var bn = document.getElementById('pg-banner');
    if (bn) {
      var lb = null;
      for (var i = pg.tickets.length - 1; i >= 0; i--) {
        var t = pg.tickets[i];
        if (t.status === 'settled' && t.bonus > 0 && !t.bonusSeen) { lb = t; break; }
      }
      if (lb) {
        bn.removeAttribute('hidden');
        var sub = document.getElementById('pg-banner-sub');
        if (sub) sub.textContent = (lb.venue || '') + ' ' + lb.rno + 'R 3連単 ' + ((lb.result && lb.result.o) ? lb.result.o.join('-') : '') + (popTxt(lb.result) ? '（' + popTxt(lb.result) + '）' : '') + (lb.result && lb.result.p != null ? ' ・ 払戻 ' + fmtInt(lb.result.p) + '円 的中！' : ' 的中！');
        bn.setAttribute('data-tid', lb.id);
      } else {
        bn.setAttribute('hidden', '');
      }
    }
    pgRenderHist();
  }
  function vipDetailsOpen() {
    var det = document.getElementById('vip-details');
    return !!(det && !det.hasAttribute('hidden'));
  }
  // VIPカード縮小／展開（金色ICチップのトグルボタン＋localStorage保持）
  function vipCompactOn() {
    var c = document.getElementById('vip-card');
    return !!(c && c.classList.contains('is-compact'));
  }
  function vipSetCompact(on, save) {
    var c = document.getElementById('vip-card');
    if (!c) return;
    var b = document.getElementById('vip-chip-toggle');
    var body = document.getElementById('vip-body');
    c.classList.toggle('is-compact', !!on);
    if (b) {
      b.setAttribute('aria-expanded', on ? 'false' : 'true');
      b.setAttribute('aria-label', on ? 'VIPカードを展開する（タップで元のサイズに戻す）' : 'VIPカードを縮小する（タップで1行バーに折りたたむ）');
      b.setAttribute('title', on ? 'タップで展開' : 'タップで縮小');
    }
    if (body) {
      if (on) { body.setAttribute('aria-hidden', 'true'); body.setAttribute('inert', ''); }
      else { body.removeAttribute('aria-hidden'); body.removeAttribute('inert'); }
    }
    if (save !== false) {
      try { localStorage.setItem(VIP_COMPACT_KEY, on ? '1' : '0'); } catch (e) {}
    }
    if (RANK.inited) rankApplyPlatinum();
    if (!on && pg) pgRenderHist();
  }
  function vipDetailsToggle() {
    var det = document.getElementById('vip-details');
    var btn = document.getElementById('vip-details-toggle');
    if (!det) return;
    var open = det.hasAttribute('hidden');
    if (open) det.removeAttribute('hidden'); else det.setAttribute('hidden', '');
    if (btn) {
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      btn.classList.toggle('is-open', open);
      var tx = btn.querySelector('.vip-toggle-tx');
      if (tx) tx.textContent = open ? '戦績詳細を閉じる' : '戦績詳細を開く';
    }
    if (pg) pgRenderHist();
  }
  function pgRenderHist() {
    var box = document.getElementById('pg-hist');
    var ul = document.getElementById('pg-hist-list');
    if (!box || !ul) return;
    var settled = [];
    for (var i = pg.tickets.length - 1; i >= 0 && settled.length < 5; i--) {
      if (pg.tickets[i].status === 'settled') settled.push(pg.tickets[i]);
    }
    var emp = document.getElementById('pg-hist-empty');
    if (emp) { if (settled.length) emp.setAttribute('hidden', ''); else emp.removeAttribute('hidden'); }
    box.removeAttribute('hidden');
    ul.innerHTML = settled.map(function (t) {
      if (t.refunded) {
        var rl = t.refundReason || '中止';
        return '<li class="vip-hist-item is-refund" data-tid="' + esc(t.id) + '">' +
          '<span class="vip-hist-txt"><b>' + esc(t.venue || '') + ' ' + t.rno + 'R ・ ' + esc(rl) + '・返還</b>' +
          '<small>' + esc(t.date || '') + ' ・ 掛け金 ' + fmtInt(t.stake) + ' PGcoin を全額返還（±0）</small></span></li>';
      }
      var ord = (t.result && t.result.o) ? t.result.o.join('-') : '—';
      var tpop = popNumTxt(resPopFor(t.result, t.date, t.jcd, t.rno));
      var pay = t.hit
        ? '+' + fmtInt((t.payout || 0) + (t.bonus || 0)) + ' PGcoin' + (t.bonus ? '（万舟祝儀 +' + fmtInt(t.bonus) + '）' : '')
        : 'はずれ −' + fmtInt(t.stake) + ' PGcoin';
      return '<li class="vip-hist-item' + (t.hit ? ' is-hit' : '') + '" data-tid="' + esc(t.id) + '">' +
        '<span class="vip-hist-txt"><b>' + (t.hit ? ic('star') + ' ' : '') + esc(t.venue || '') + ' ' + t.rno + 'R ・ 3連単 ' + esc(ord) + (tpop ? '（' + esc(tpop) + '）' : '') + (t.manbari ? ' ・ 万舟' : '') + (t.hit ? ' 的中' : ' はずれ') + '</b>' +
        '<small>' + esc(t.date || '') + ' ・ ' + esc(pay) + '</small></span>' +
        (t.hit ? '<a class="vip-hist-x" href="' + esc(pgHitShareUrl(t)) + '" target="_blank" rel="noopener noreferrer" aria-label="' + esc((t.venue || '') + ' ' + t.rno + 'R の的中をXでシェア') + '">𝕏</a>' : '') +
        '</li>';
    }).join('');
  }
  function pgRenderAll() {
    if (!pg) return;
    pgRenderVip();
    Array.prototype.forEach.call(document.querySelectorAll('[data-pg-bal]'), function (el) { el.textContent = fmtInt(pg.balance); });
    var tbB = document.querySelector('#topbar-bal b');
    var tbIn = document.querySelector('.topbar-in');
    if (tbB && tbIn) fitShrink(tbB, tbIn, 13.5, 9.5);
    var tb = document.getElementById('topbar-bal');
    if (tb) tb.setAttribute('aria-label', '残高 ' + fmtInt(pg.balance) + ' PGcoin ・ VIP PEGASUS CARDへ移動');
    // 無料チャレンジバーの合計・全ツッパ額・残高不足判定も現在残高に追従させる
    Array.prototype.forEach.call(document.querySelectorAll('.chbar'), pgChalSync);
    rkRenderVip();
    rankWalletChanged();
  }
  function pgRefreshCards() {
    ['all', 'free'].forEach(function (k) {
      var v = views[k];
      if (!v || !v.jcd) return;
      var d = cache[v.jcd];
      if (d) renderCard(v, d, v.rno || 12, v.tab);
    });
    refreshTileTimes();   // 再描画直後に .rc-close の「あと◯分」を即復元（30秒空白を防ぐ）
  }
  function pgPanelState(jcd, rno, date, close) {
    if (RESULTS && RESULTS.venues) {
      var dateOk = (!RESULTS.date || !date || String(RESULTS.date) === String(date));
      var v = RESULTS.venues[String(jcd)];
      var r = v && v[String(rno)];
      if (r && dateOk) {
        if (r.status === 'void') return 'void';
        if (r.status === 'canceled') return 'canceled';
        if (r.o && r.o.length >= 3) return 'resolved';
      }
    }
    var now = jstNow();
    if (date && now.date > date) return 'closed';
    var m = raceMinutes(close);
    if (date && now.date === date && m !== null && now.mins >= m) return 'closed';
    return 'open';
  }
  // 中止/不成立（返還）のときのロック表示文言（それ以外は空文字）
  function pgLockCancelMsg(d, rno) {
    var rfd = resRefund(d, rno);
    if (!rfd) return '';
    return rfd.status === 'void' ? 'このレースは不成立（返還）となりました' : ('このレースは' + cxlReasonText(rfd) + '（返還）となりました');
  }
  function pgRaceState(d, rno, race) {
    return pgPanelState(d.jcd, rno, d.date || '', race ? race.t : '');
  }
  function pgFormState(key) {
    if (!pgForm[key]) pgForm[key] = { first: [], second: [], third: [], amt: 100, quick: 100, chal: 1000, mode: 'form', box: [], singles: [], sel: { first: 0, second: 0, third: 0 } };
    if (pgForm[key].chal == null) pgForm[key].chal = 1000;
    if (pgForm[key].mode !== 'box' && pgForm[key].mode !== 'form' && pgForm[key].mode !== 'single') pgForm[key].mode = 'form';
    if (!Array.isArray(pgForm[key].box)) pgForm[key].box = [];
    if (!Array.isArray(pgForm[key].singles)) pgForm[key].singles = [];
    if (!pgForm[key].sel || typeof pgForm[key].sel !== 'object') pgForm[key].sel = { first: 0, second: 0, third: 0 };
    ['first', 'second', 'third'].forEach(function (p) { if (typeof pgForm[key].sel[p] !== 'number') pgForm[key].sel[p] = 0; });
    return pgForm[key];
  }
  // 3連単ボックスの全通り（選んだ艇から3艇を並べる順列: 3艇=6点・4艇=24点・5艇=60点・6艇=120点）
  function pgBoxCombos(arr) {
    var out = [];
    var b = (arr || []).slice();
    b.forEach(function (a) {
      b.forEach(function (b2) {
        if (b2 === a) return;
        b.forEach(function (c) {
          if (c === a || c === b2) return;
          out.push(a + '-' + b2 + '-' + c);
        });
      });
    });
    return out;
  }
  function pgCombos(st) {
    if (st && st.mode === 'box') return pgBoxCombos(st.box);
    if (st && st.mode === 'single') return (st.singles || []).slice();
    var out = [];
    st.first.forEach(function (a) {
      st.second.forEach(function (b) {
        st.third.forEach(function (c) {
          if (a === b || b === c || a === c) return;
          out.push(a + '-' + b + '-' + c);
        });
      });
    });
    return out;
  }
  // ---------------------------------------------------------------- 2026-12-28: 3連単シングル（1点ずつ「＋ 買い目に追加」でカートに溜めてまとめて確定）
  var PG_SINGLE_MAX = 12;   // シングルカートの上限（フリープレイ・VIPルームの12点上限に合わせる）
  function pgSingleReady(st) {
    var sl = st && st.sel;
    if (!sl) return false;
    var a = Number(sl.first) || 0, b = Number(sl.second) || 0, c = Number(sl.third) || 0;
    return !!(a && b && c && a !== b && b !== c && a !== c);
  }
  function pgSingleChipHtml(combo) {
    return String(combo).split('-').map(function (x) { return '<span class="tb b' + esc(x) + '">' + esc(x) + '</span>'; }).join('<span class="t-dash">-</span>');
  }
  function pgSingleCartHtml(st) {
    var list = (st && Array.isArray(st.singles)) ? st.singles : [];
    var h = '<div class="ab-cart-head"><span class="ab-cart-t">追加済み買い目 <b data-ab-cart-n>' + list.length + '</b>点</span>' +
      (list.length ? '<button type="button" class="ab-sclear" aria-label="追加済みの買い目をすべて削除">全削除</button>' : '') + '</div>';
    if (list.length) {
      h += '<div class="ab-cart-list" role="list">' + list.map(function (c) {
        return '<span class="ab-cart-item" role="listitem">' + pgSingleChipHtml(c) +
          '<button type="button" class="ab-sdel" data-combo="' + esc(c) + '" aria-label="' + esc(c) + ' を削除">×</button></span>';
      }).join('') + '</div>';
    } else {
      h += '<p class="ab-cart-empty">まだ追加されていません。1着・2着・3着を選んで「＋ 買い目に追加」で1点ずつ追加できます。</p>';
    }
    return h;
  }
  function pgRenderSingleCart(panel, st) {
    var host = panel.querySelector('.ab-single-cart');
    if (host) host.innerHTML = pgSingleCartHtml(st);
  }
  function pgSyncSingleUI(panel, st) {
    ['first', 'second', 'third'].forEach(function (pos) {
      Array.prototype.forEach.call(panel.querySelectorAll('.ab-form .ab-b[data-pos="' + pos + '"]'), function (b) {
        var n = parseInt(b.getAttribute('data-no'), 10) || 0;
        var on = (Number(st.sel && st.sel[pos]) || 0) === n;
        b.classList.toggle('is-on', on);
        b.setAttribute('aria-pressed', on ? 'true' : 'false');
      });
    });
    var locked = panel.classList.contains('is-locked');
    var add = panel.querySelector('.ab-single-add');
    if (add) add.disabled = locked || !pgSingleReady(st) || (st.singles || []).length >= PG_SINGLE_MAX;
    var lim = panel.querySelector('.ab-single-limit');
    if (lim) { if ((st.singles || []).length >= PG_SINGLE_MAX && !locked) lim.removeAttribute('hidden'); else lim.setAttribute('hidden', ''); }
  }
  function pgToggleSingleBoat(panel, st, pos, no) {
    if (pos !== 'first' && pos !== 'second' && pos !== 'third') return;
    var cur = Number(st.sel[pos]) || 0;
    if (cur === no) {
      st.sel[pos] = 0;
    } else {
      var dup = ['first', 'second', 'third'].some(function (p) { return p !== pos && (Number(st.sel[p]) || 0) === no; });
      if (dup) { showToast('同じ艇は1着・2着・3着に重複して選べません'); return; }
      st.sel[pos] = no;
    }
    pgSyncSingleUI(panel, st);
    pgUpdateForm(panel);
  }
  function pgAddSingle(btn) {
    var panel = btn.closest ? btn.closest('.airbet') : null;
    if (!panel || panel.classList.contains('is-locked')) return;
    var key = panel.getAttribute('data-jcd') + '-' + panel.getAttribute('data-rno');
    var st = pgFormState(key);
    if (st.mode !== 'single') return;
    if (!pgSingleReady(st)) { showToast('1着・2着・3着を1艇ずつ選んでください（同じ艇は選べません）'); return; }
    var combo = st.sel.first + '-' + st.sel.second + '-' + st.sel.third;
    if ((st.singles || []).indexOf(combo) >= 0) { showToast('この買い目（' + combo + '）はすでに追加済みです'); return; }
    if (st.singles.length >= PG_SINGLE_MAX) { showToast('買い目は12点までです（12点上限）'); return; }
    st.singles.push(combo);
    st.sel = { first: 0, second: 0, third: 0 };
    pgRenderSingleCart(panel, st);
    pgSyncSingleUI(panel, st);
    pgUpdateForm(panel);
    showToast(combo + ' を追加しました（' + st.singles.length + '点）');
  }
  function pgDelSingle(btn) {
    var panel = btn.closest ? btn.closest('.airbet') : null;
    if (!panel || panel.classList.contains('is-locked')) return;
    var key = panel.getAttribute('data-jcd') + '-' + panel.getAttribute('data-rno');
    var st = pgFormState(key);
    var combo = btn.getAttribute('data-combo') || '';
    var i = (st.singles || []).indexOf(combo);
    if (i < 0) return;
    st.singles.splice(i, 1);
    pgRenderSingleCart(panel, st);
    pgSyncSingleUI(panel, st);
    pgUpdateForm(panel);
  }
  function pgClearSingle(btn) {
    var panel = btn.closest ? btn.closest('.airbet') : null;
    if (!panel || panel.classList.contains('is-locked')) return;
    var key = panel.getAttribute('data-jcd') + '-' + panel.getAttribute('data-rno');
    var st = pgFormState(key);
    if (!Array.isArray(st.singles)) st.singles = [];
    if (st.singles.length) showToast('追加済みの買い目をすべて削除しました');
    st.singles = [];
    st.sel = { first: 0, second: 0, third: 0 };
    pgRenderSingleCart(panel, st);
    pgSyncSingleUI(panel, st);
    pgUpdateForm(panel);
  }
  function pgClampAmt(v) {
    var n = Math.floor(Number(v) / 100) * 100;
    if (!isFinite(n) || n < PG_MIN_BET) n = PG_MIN_BET;
    var cap = pgMaxBet();
    if (n > cap) n = cap;
    return n;
  }
  // 通常ベット＋フリープレイの両方を新しい順で返す（レースカード下の控え表示用）
  function pgRaceTickets(jcd, rno) {
    var out = [];
    (pg.tickets || []).forEach(function (t) { if (String(t.jcd) === String(jcd) && Number(t.rno) === Number(rno)) out.push(t); });
    pgFreeTicketList().forEach(function (t) { if (String(t.jcd) === String(jcd) && Number(t.rno) === Number(rno)) out.push(t); });
    out.sort(function (a, b) { return (Number(a.at) || 0) - (Number(b.at) || 0); });
    return out;
  }
  function pgReceiptHtml(t) {
    var betChips = '';
    if (t.kind === 'form' && t.form && t.form.mode === 'box') {
      betChips = '<span class="ab-rc-form">ボックス[' + (t.form.box || []).join(',') + ']（有効' + t.bets.length + '点）</span>';
    } else if (t.form && t.form.mode === 'single' && t.bets.length > 8) {
      betChips = '<span class="ab-rc-form">3連単シングル（有効' + t.bets.length + '点）</span>';
    } else if (t.kind === 'form' && t.bets.length > 8) {
      var f = t.form || { first: [], second: [], third: [] };
      betChips = '<span class="ab-rc-form">1着[' + f.first.join(',') + '] → 2着[' + f.second.join(',') + '] → 3着[' + f.third.join(',') + ']（有効' + t.bets.length + '点）</span>';
    } else {
      betChips = t.bets.map(function (b) {
        var p = String(b.t).split('-');
        return '<span class="ab-rc-bet">' + p.map(function (x) { return '<span class="tb b' + x + '">' + x + '</span>'; }).join('<span class="t-dash">-</span>') + '<em>' + fmtInt(b.amt) + '</em></span>';
      }).join('');
    }
    var fr = !!t.free;
    var status;
    if (t.status === 'open') {
      status = (fr ? 'フリープレイ ・ 結果待ち' : '発券済み ・ 結果待ち');
    } else if (t.refunded) {
      status = (t.refundReason || '中止') + '・返還 ／ 掛け金 ' + fmtInt(t.stake) + ' PGcoin を' + (fr ? '参考返還（残高は変わりません）' : '全額返還しました');
    } else if (t.hit) {
      var extra = t.bonus > 0 ? ' ＋ 万舟祝儀 +' + fmtInt(t.bonus) : '';
      var tkPop = popNumTxt(resPopFor(t.result, t.date, t.jcd, t.rno));
      status = '確定 3連単 ' + ((t.result && t.result.o) ? t.result.o.join('-') : '—') + (tkPop ? '（' + tkPop + '）' : '') + ' ／ 払戻 ' + ((t.result && t.result.p != null) ? fmtInt(t.result.p) + '円' : '—') +
        ' → 的中！ +' + fmtInt((t.payout || 0) + (t.bonus || 0)) + ' PGcoin' + (fr ? '（参考）' : '') + extra;
    } else {
      var tkPop2 = popNumTxt(resPopFor(t.result, t.date, t.jcd, t.rno));
      status = '確定 3連単 ' + ((t.result && t.result.o) ? t.result.o.join('-') : '—') + (tkPop2 ? '（' + tkPop2 + '）' : '') + ' ／ はずれ';
    }
    var per = t.bets.length ? t.bets[0].amt : 0;
    var kindLbl = t.kind === 'quick' ? '厳選5点' : (t.kind === 'chal' ? 'チャレンジ5点' : ((t.form && t.form.mode === 'box') ? 'ボックス' : (((t.form && t.form.mode === 'single') || t.kind === 'single') ? 'シングル' : 'フォーメーション')));
    return '<div class="ab-rcpt' + (t.hit ? ' is-hit' : '') + (t.refunded ? ' is-refund' : '') + (fr ? ' is-free' : '') + '" data-tid="' + esc(t.id) + '">' +
      '<div class="ab-rc-head"><span class="ab-rc-tag">' + ic('ticket') + ' ' + (fr ? PG_EMOJI_COIN + ' フリープレイ控え' : 'バーチャルベット控え') + '</span><span class="ab-rc-no">No.' + esc(t.id) + '</span></div>' +
      '<div class="ab-rc-race">' + esc(t.venue || '') + ' ' + t.rno + 'R ・ ' + kindLbl + ' ・ ' + t.bets.length + '点</div>' +
      '<div class="ab-rc-bets">' + betChips + '</div>' +
      '<div class="ab-rc-sum">合計 <b>' + fmtInt(t.stake) + '</b> PGcoin' + (fr ? '（参考・1点 10,000 マンバリ）' : '') + '（1点 ' + fmtInt(per) + ' × ' + t.bets.length + '点）</div>' +
      '<div class="ab-rc-status">' + esc(status) + '</div>' +
      '<p class="ab-rc-note">' + (fr ? '※' + PG_EMOJI_COIN + ' フリープレイ（1点 10,000 PGcoin マンバリ・コイン消費なし・ランキング対象外）・実際のお金・公営投票とは無関係です。' : '※無料シミュレーション（PGcoin）・実際のお金・公営投票とは無関係です。') + '</p>' +
      '</div>';
  }
  function airbetPanelHtml(d, rno, race, feat) {
    var key = d.jcd + '-' + rno;
    var st = pgFormState(key);
    var state = pgRaceState(d, rno, race);
    var locked = state !== 'open';
    var bal = pg ? pg.balance : PG_START;
    var h = '';
    h += '<section class="airbet' + (locked ? ' is-locked' : '') + '" data-jcd="' + esc(d.jcd) + '" data-rno="' + rno + '" data-date="' + esc(d.date || '') + '" data-close="' + esc(race.t || '') + '" aria-label="無料バーチャルベット マークシート">';
    h += '<div class="ab-plate" role="heading" aria-level="3">' +
      '<span class="ab-plate-ic" aria-hidden="true">' + ic('ticket') + '</span>' +
      '<span class="ab-plate-tx"><span class="ab-plate-main">バーチャルベット</span><span class="ab-plate-sub">PGcoinで仮想ベット（無料）</span></span>' +
      '</div>';
    if (locked) {
      var res = resFor(d, rno);
      var cxlMsg = pgLockCancelMsg(d, rno);
      var msg = cxlMsg
        ? cxlMsg
        : (res
          ? ('結果確定済み ・ 3連単 ' + res.o.slice(0, 3).join('-') + (popTxt(res) ? '（' + popTxt(res) + '）' : '') + (res.p != null ? ' ／ ' + fmtInt(res.p) + '円' : ''))
          : '締切済み（投票受付終了）');
      h += '<p class="ab-lock' + (cxlMsg ? ' is-canceled' : '') + '" role="status">' + ic(cxlMsg ? 'warn' : 'lock') + ' ' + esc(msg) + '</p>';
    }
    if (feat) {
      var quickTickets = (feat.tickets || []).concat(feat.ana || []);
      var qTotal = quickTickets.length * st.quick;
      var amts = [100, 1000, 10000, 100000];
      h += '<div class="ab-quick">' +
        '<div class="ab-sub2">' + ic('crown') + ' 厳選5点 ワンタップ</div>' +
        '<div class="ab-qtks">' + quickTickets.map(function (tk) {
          var p = String(tk).split('-');
          return '<span class="ab-qtk">' + p.map(function (x) { return '<span class="tb b' + x + '">' + x + '</span>'; }).join('<span class="t-dash">-</span>') + '</span>';
        }).join('') + '</div>' +
        '<div class="ab-qamts" role="group" aria-label="1点あたりの掛け金プリセット">' + amts.map(function (v) {
          var on = st.quick === v;
          var lbl = fmtInt(v) + (v === 100000 ? '<em>10万</em>' : '');
          return '<button type="button" class="ab-qbtn' + (on ? ' is-active' : '') + '" data-amt="' + v + '" aria-pressed="' + (on ? 'true' : 'false') + '"' + (locked ? ' disabled' : '') + '>' + lbl + '</button>';
        }).join('') + '</div>' +
        '<div class="ab-qsum">5点 × 各 <b data-q-amt>' + fmtInt(st.quick) + '</b> ＝ 合計 <b data-q-total>' + fmtInt(qTotal) + '</b> <small>PGcoin</small></div>' +
        '<div class="rt-odds" data-rt-odds="quick" data-jcd="' + esc(d.jcd) + '" data-rno="' + rno + '"></div>' +
        '<button type="button" class="ab-go ab-go-quick" data-pg-act="quick"' + (locked || qTotal > bal ? ' disabled' : '') + '>' + ic('ticket') + ' PGcoinでバーチャルベット</button>' +
        '<p class="ab-warn"' + (qTotal > bal && !locked ? '' : ' hidden') + '>' + ic('warn') + ' 残高不足（あと ' + fmtInt(Math.max(0, qTotal - bal)) + ' PGcoin）</p>' +
        '<button type="button" class="ab-free ab-free-quick" data-pg-free="quick"' + (locked ? ' disabled' : '') + '>' + PG_EMOJI_COIN + ' フリープレイでバーチャルベット</button>' +
        '<p class="ab-free-note">1点10,000（マンバリ）・コイン消費なし・ランキング対象外</p>' +
        '</div>';
    }
    var fmode = st.mode === 'box' ? 'box' : (st.mode === 'single' ? 'single' : 'form');
    var isSingle = fmode === 'single';
    var posDefs = [['first', '1着'], ['second', '2着'], ['third', '3着']];
    var abEntries = {};
    ((race && race.e) || []).forEach(function (e) { abEntries[String(e.no)] = e; });
    var sReady = pgSingleReady(st);
    var sMaxed = (st.singles || []).length >= PG_SINGLE_MAX;
    h += '<div class="ab-form">' +
      '<div class="ab-sub2">' + ic('grid') + ' 買い方<span class="ab-sub2-s">フォーメーション｜ボックス｜シングル</span></div>' +
      '<div class="rt-p10-slot" data-rt-p10="form" data-p10-key="form|' + esc(d.jcd) + '-' + rno + '" data-jcd="' + esc(d.jcd) + '" data-rno="' + rno + '"></div>' +
      '<div class="ab-mode" role="group" aria-label="買い方の切替（フォーメーション｜ボックス｜シングル）">' +
      '<button type="button" class="ab-mode-b' + (fmode === 'form' ? ' is-active' : '') + '" data-ab-mode="form" aria-pressed="' + (fmode === 'form' ? 'true' : 'false') + '"' + (locked ? ' disabled' : '') + '>フォーメーション</button>' +
      '<button type="button" class="ab-mode-b' + (fmode === 'box' ? ' is-active' : '') + '" data-ab-mode="box" aria-pressed="' + (fmode === 'box' ? 'true' : 'false') + '"' + (locked ? ' disabled' : '') + '>ボックス</button>' +
      '<button type="button" class="ab-mode-b' + (fmode === 'single' ? ' is-active' : '') + '" data-ab-mode="single" aria-pressed="' + (fmode === 'single' ? 'true' : 'false') + '"' + (locked ? ' disabled' : '') + '>シングル</button>' +
      '</div>' +
      '<p class="ab-mode-hint">' + (fmode === 'box'
        ? '1〜6号艇を1列タップで3連単ボックス全通り（3艇=6点・4艇=24点・5艇=60点・6艇=120点）'
        : (isSingle
          ? '1着・2着・3着を1艇ずつタップして「＋ 買い目に追加」。1点ずつ溜めて最後にまとめて確定（12点まで）'
          : '1着・2着・3着の艇番をタップして3連単フォーメーション（お好みの点数で）')) + '</p>' +
      '<div class="ab-tbl' + (fmode === 'box' ? ' is-box' : (isSingle ? ' is-single' : '')) + '" role="group" aria-label="' + (fmode === 'box' ? '3連単ボックス 艇番選択' : (isSingle ? '3連単シングル 艇番選択（1着・2着・3着 各1艇）' : '自由フォーメーション マークシート')) + '">' +
      '<div class="ab-thead" aria-hidden="true">' +
      '<span class="ab-th">枠</span><span class="ab-th ab-th-info">級別 / 選手名</span><span class="ab-th ab-th-fl">F/L</span>' +
      (fmode === 'box'
        ? '<span class="ab-th ab-th-pos ab-th-box">選択</span>'
        : posDefs.map(function (pd) { return '<span class="ab-th ab-th-pos">' + pd[1] + '</span>'; }).join('')) +
      '</div>';
    for (var bn = 1; bn <= 6; bn++) {
      var en = abEntries[String(bn)] || {};
      var gr = en.gr || '—';
      var fv = en.f || '—';
      var lv = en.l || '—';
      // F/L列: F0/L0 は空欄、F1・L1 などがある選手だけ「F1」「L1」を橙色で表示
      var fNum = parseInt(String(fv).replace(/[^0-9]/g, ''), 10) || 0;
      var lNum = parseInt(String(lv).replace(/[^0-9]/g, ''), 10) || 0;
      var flHtml = (fNum > 0 ? '<em>F' + fNum + '</em>' : '') + (lNum > 0 ? '<em>L' + lNum + '</em>' : '');
      h += '<div class="ab-trow" data-no="' + bn + '">' +
        '<span class="ab-no b' + bn + '" aria-hidden="true">' + bn + '</span>' +
        '<span class="ab-info"><em class="ab-gr' + (String(gr).charAt(0) === 'A' ? ' is-a' : '') + '">' + esc(gr) + '</em><b class="ab-nm">' + esc(en.nm || '—') + '</b></span>' +
        '<span class="ab-fl">' + flHtml + '</span>' +
        (fmode === 'box'
          ? (function () {
              var don = st.box.indexOf(bn) >= 0;
              return '<button type="button" class="ab-b ab-bbox b' + bn + (don ? ' is-on' : '') + '" data-pos="box" data-no="' + bn + '" aria-pressed="' + (don ? 'true' : 'false') + '" aria-label="ボックス ' + bn + '号艇"' + (locked ? ' disabled' : '') + '>' + bn + '</button>';
            })()
          : posDefs.map(function (pd) {
              var on = isSingle ? ((Number(st.sel && st.sel[pd[0]]) || 0) === bn) : (st[pd[0]].indexOf(bn) >= 0);
              return '<button type="button" class="ab-b b' + bn + (on ? ' is-on' : '') + '" data-pos="' + pd[0] + '" data-no="' + bn + '" aria-pressed="' + (on ? 'true' : 'false') + '" aria-label="' + pd[1] + ' ' + bn + '号艇"' + (locked ? ' disabled' : '') + '>' + bn + '</button>';
            }).join('')) +
        '</div>';
    }
    if (isSingle) {
      h += '<button type="button" class="ab-single-add" data-ab-add="1"' + (locked || !sReady || sMaxed ? ' disabled' : '') + '>＋ 買い目に追加</button>' +
        '<p class="ab-single-limit"' + (sMaxed && !locked ? '' : ' hidden') + '>' + ic('warn') + ' 追加できる買い目は12点までです（フリープレイ・VIPルームの上限）</p>' +
        '<div class="ab-single-cart">' + pgSingleCartHtml(st) + '</div></div>';
    } else {
      h += '<div class="ab-trow ab-trow-all">' +
        '<span class="ab-all-lbl">全選択</span>' +
        (fmode === 'box'
          ? (function () {
              var allOn = st.box.length >= 6;
              return '<button type="button" class="ab-all' + (allOn ? ' is-on' : '') + '" data-pos="box" aria-pressed="' + (allOn ? 'true' : 'false') + '" aria-label="ボックス 全選択"' + (locked ? ' disabled' : '') + '>全</button>';
            })()
          : posDefs.map(function (pd) {
              var allOn = st[pd[0]].length >= 6;
              return '<button type="button" class="ab-all' + (allOn ? ' is-on' : '') + '" data-pos="' + pd[0] + '" aria-pressed="' + (allOn ? 'true' : 'false') + '" aria-label="' + pd[1] + ' 全選択"' + (locked ? ' disabled' : '') + '>全</button>';
            }).join('')) +
        '</div></div>';
    }
    var combos = pgCombos(st);
    var formTotal = combos.length * st.amt;
    var freeOver = combos.length > PG_FREE_MAX_PTS;
    // 2026-12-28: 残高不足と未選択案内を1つの .ab-warn に統合（2行重複表示バグ修正）。
    // 優先順: 未選択案内 → 残高不足。どちらも無ければ hidden。
    var formWarnMsg = !combos.length
      ? (fmode === 'box' ? '艇番をタップして選んでください（3艇以上で有効）' : (isSingle ? '1着・2着・3着を選んで「＋ 買い目に追加」してください' : '1着・2着・3着の艇番をタップして選んでください'))
      : (formTotal > bal ? '残高不足（あと ' + fmtInt(Math.max(0, formTotal - bal)) + ' PGcoin）' : '');
    h += '<div class="ab-calc">' +
      '<span class="ab-c1">有効 <b data-f-count>' + combos.length + '</b> 点</span>' +
      '<label class="ab-c2"><span>1点あたり</span><input type="number" class="ab-amt-in" inputmode="numeric" min="100" step="100" value="' + st.amt + '" aria-label="1点あたりの掛け金（100 PGcoin〜残高の範囲で上限なし）"' + (locked ? ' disabled' : '') + '></label>' +
      '<span class="ab-c3">合計 <b data-f-total>' + fmtInt(formTotal) + '</b> <small>PGcoin</small></span>' +
      '</div>' +
      '<div class="rt-odds" data-rt-odds="form" data-jcd="' + esc(d.jcd) + '" data-rno="' + rno + '"></div>' +
      '<button type="button" class="ab-go ab-go-form" data-pg-act="form"' + (locked || !combos.length || formTotal > bal ? ' disabled' : '') + '>' + ic('ticket') + ' PGcoinでバーチャルベット</button>' +
      '<p class="ab-warn"' + (formWarnMsg && !locked ? '' : ' hidden') + '>' + ic('warn') + (formWarnMsg ? ' ' + formWarnMsg : '') + '</p>' +
      '<button type="button" class="ab-free ab-free-form" data-pg-free="form"' + (locked || !combos.length || freeOver ? ' disabled' : '') + '>' + PG_EMOJI_COIN + ' フリープレイでバーチャルベット</button>' +
      '<p class="ab-free-note">1点10,000（マンバリ）・コイン消費なし・ランキング対象外</p>' +
      '<p class="ab-free-warn"' + (freeOver && !locked ? '' : ' hidden') + '>' + ic('warn') + ' フリープレイは1レース12点までです（現在 ' + combos.length + '点）</p>' +
      '</div>';
    var rlist = pgRaceTickets(d.jcd, rno).slice(-3).reverse();
    if (rlist.length) h += '<div class="ab-rcpts">' + rlist.map(pgReceiptHtml).join('') + '</div>';
    h += '</section>';
    return h;
  }
  function pgSyncAllBtn(panel, pos) {
    var key = panel.getAttribute('data-jcd') + '-' + panel.getAttribute('data-rno');
    var st = pgFormState(key);
    var allBtn = panel.querySelector('.ab-all[data-pos="' + pos + '"]');
    if (!allBtn) return;
    var arr = st[pos] || [];
    var allOn = arr.length >= 6;
    allBtn.classList.toggle('is-on', allOn);
    allBtn.setAttribute('aria-pressed', allOn ? 'true' : 'false');
  }
  // 買い方切替（フォーメーション｜ボックス）: state を切り替えてレースカードを再描画（選択・オッズは保持）
  function pgSwitchMode(btn) {
    var panel = btn.closest ? btn.closest('.airbet') : null;
    if (!panel || panel.classList.contains('is-locked')) return;
    var key = panel.getAttribute('data-jcd') + '-' + panel.getAttribute('data-rno');
    var st = pgFormState(key);
    var am = btn.getAttribute('data-ab-mode');
    var mode = am === 'box' ? 'box' : (am === 'single' ? 'single' : 'form');
    if (st.mode === mode) return;
    st.mode = mode;
    pgRefreshCards();
  }
  // パネル内の選択ボタン表示を state に合わせて同期（上位人気10位から買い目を追加した時など）
  function pgSyncPanelUI(panel, st) {
    if (st.mode === 'single') {
      pgSyncSingleUI(panel, st);
      pgUpdateForm(panel);
      return;
    }
    ['first', 'second', 'third', 'box'].forEach(function (pos) {
      Array.prototype.forEach.call(panel.querySelectorAll('.ab-b[data-pos="' + pos + '"]'), function (b) {
        var n = parseInt(b.getAttribute('data-no'), 10) || 0;
        var on = (st[pos] || []).indexOf(n) >= 0;
        b.classList.toggle('is-on', on);
        b.setAttribute('aria-pressed', on ? 'true' : 'false');
      });
      pgSyncAllBtn(panel, pos);
    });
    pgUpdateForm(panel);
  }
  function pgToggleBoat(btn) {
    var panel = btn.closest('.airbet');
    if (!panel || panel.classList.contains('is-locked')) return;
    var key = panel.getAttribute('data-jcd') + '-' + panel.getAttribute('data-rno');
    var st = pgFormState(key);
    var pos = btn.getAttribute('data-pos');
    var no = parseInt(btn.getAttribute('data-no'), 10) || 0;
    if (st.mode === 'single') { pgToggleSingleBoat(panel, st, pos, no); return; }
    var arr = st[pos];
    var i = arr.indexOf(no);
    if (i >= 0) arr.splice(i, 1); else arr.push(no);
    arr.sort();
    btn.classList.toggle('is-on', i < 0);
    btn.setAttribute('aria-pressed', i < 0 ? 'true' : 'false');
    pgSyncAllBtn(panel, pos);
    pgUpdateForm(panel);
  }
  function pgToggleAll(btn) {
    var panel = btn.closest('.airbet');
    if (!panel || panel.classList.contains('is-locked')) return;
    var key = panel.getAttribute('data-jcd') + '-' + panel.getAttribute('data-rno');
    var st = pgFormState(key);
    var pos = btn.getAttribute('data-pos');
    var allOn = st[pos].length >= 6;
    st[pos] = allOn ? [] : [1, 2, 3, 4, 5, 6];
    Array.prototype.forEach.call(panel.querySelectorAll('.ab-b[data-pos="' + pos + '"]'), function (b) {
      b.classList.toggle('is-on', !allOn);
      b.setAttribute('aria-pressed', !allOn ? 'true' : 'false');
    });
    btn.classList.toggle('is-on', !allOn);
    btn.setAttribute('aria-pressed', !allOn ? 'true' : 'false');
    pgUpdateForm(panel);
  }
  function pgUpdateForm(panel) {
    var key = panel.getAttribute('data-jcd') + '-' + panel.getAttribute('data-rno');
    var st = pgFormState(key);
    var combos = pgCombos(st);
    var total = combos.length * st.amt;
    var c = panel.querySelector('[data-f-count]');
    if (c) c.textContent = String(combos.length);
    var tt = panel.querySelector('[data-f-total]');
    if (tt) tt.textContent = fmtInt(total);
    var locked = panel.classList.contains('is-locked');
    var go = panel.querySelector('.ab-go-form');
    if (go) go.disabled = locked || !combos.length || total > pg.balance || st.amt < PG_MIN_BET;
    var fg = panel.querySelector('.ab-free-form');
    var freeOver = combos.length > PG_FREE_MAX_PTS;
    if (fg) fg.disabled = locked || !combos.length || freeOver;
    var fw = panel.querySelector('.ab-free-warn');
    if (fw) {
      if (freeOver && !locked) { fw.removeAttribute('hidden'); fw.innerHTML = ic('warn') + ' フリープレイは1レース12点までです（現在 ' + combos.length + '点）'; }
      else fw.setAttribute('hidden', '');
    }
    var w = panel.querySelector('.ab-form .ab-warn');
    if (w) {
      if (!combos.length && !locked) {
        w.removeAttribute('hidden');
        w.innerHTML = ic('warn') + ' ' + (st.mode === 'box' ? '艇番をタップして選んでください（3艇以上で有効）' : (st.mode === 'single' ? '1着・2着・3着を選んで「＋ 買い目に追加」してください' : '1着・2着・3着の艇番をタップして選んでください'));
      } else if (total > pg.balance && !locked) {
        w.removeAttribute('hidden');
        w.innerHTML = ic('warn') + ' 残高不足（あと ' + fmtInt(total - pg.balance) + ' PGcoin）';
      } else {
        w.setAttribute('hidden', '');
      }
    }
    if (st.mode === 'single') {
      var sAdd = panel.querySelector('.ab-single-add');
      if (sAdd) sAdd.disabled = locked || !pgSingleReady(st) || (st.singles || []).length >= PG_SINGLE_MAX;
      var sLim = panel.querySelector('.ab-single-limit');
      if (sLim) { if ((st.singles || []).length >= PG_SINGLE_MAX && !locked) sLim.removeAttribute('hidden'); else sLim.setAttribute('hidden', ''); }
    }
    rtOddsSync();
  }
  function pgPickQuick(btn) {
    var panel = btn.closest('.airbet');
    if (!panel || panel.classList.contains('is-locked')) return;
    var key = panel.getAttribute('data-jcd') + '-' + panel.getAttribute('data-rno');
    var st = pgFormState(key);
    st.quick = parseInt(btn.getAttribute('data-amt'), 10) || 100;
    Array.prototype.forEach.call(panel.querySelectorAll('.ab-qbtn'), function (b) {
      var on = b === btn;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    var n = panel.querySelectorAll('.ab-qtk').length || 5;
    var total = n * st.quick;
    var a = panel.querySelector('[data-q-amt]');
    if (a) a.textContent = fmtInt(st.quick);
    var t = panel.querySelector('[data-q-total]');
    if (t) t.textContent = fmtInt(total);
    var go = panel.querySelector('.ab-go-quick');
    if (go) go.disabled = total > pg.balance;
    var w = panel.querySelector('.ab-quick .ab-warn');
    if (w) {
      if (total > pg.balance) {
        w.removeAttribute('hidden');
        w.innerHTML = ic('warn') + ' 残高不足（あと ' + fmtInt(total - pg.balance) + ' PGcoin）';
      } else {
        w.setAttribute('hidden', '');
      }
    }
    rtOddsSync();
  }
  // 厳選5点（tickets + ana）を1点あたり perAmt PGcoin で即発券（バーチャルベットタブ＝バーチャルベットの厳選5点ワンタップと無料チャレンジバーで共用）
  function pgIssueQuick(d, rno, race, perAmt) {
    var feat = (d.feat && d.feat.r === rno) ? d.feat : null;
    if (!feat) return null;
    var tks = (feat.tickets || []).concat(feat.ana || []);
    if (!tks.length) return null;
    if (!(perAmt >= PG_MIN_BET)) { showToast('1点あたりは 100 PGcoin 以上で指定してください'); return null; }
    var total = tks.length * perAmt;
    if (total > pg.balance) { showToast('残高が足りません'); return null; }
    pg.seq = (pg.seq || 0) + 1;
    var id = 'PGX-' + String(d.date || pgToday()).replace(/-/g, '') + '-' + d.jcd + String(rno).padStart(2, '0') + '-' + String(pg.seq).padStart(4, '0');
    var tk = {
      id: id, date: d.date || pgToday(), betDate: pgToday(), at: Date.now(),
      jcd: String(d.jcd), venue: d.name || '', rno: rno, close: race.t || '',
      kind: 'quick', bets: tks.map(function (x) { return { t: x, amt: perAmt }; }), stake: total, form: null,
      status: 'open', hit: false, payout: 0, bonus: 0, manbari: false
    };
    pg.tickets.push(tk);
    pg.balance -= total;
    pgSave();
    return tk;
  }
  // ニックネーム未登録なら発券前に登録モーダルを開く。登録完了後、この関数をそのまま自動続行する。
  function pgPlace(go) {
    if (!go || go.disabled) return;
    var panel = go.closest ? go.closest('.airbet') : null;
    if (!panel || panel.classList.contains('is-locked')) return;
    var jcd = panel.getAttribute('data-jcd');
    var rno = parseInt(panel.getAttribute('data-rno'), 10) || 0;
    var d = cache[jcd];
    if (!d) return;
    var race = d.races[rno - 1];
    if (!race) return;
    if (pgRaceState(d, rno, race) !== 'open') { showToast('このレースは締切済みです'); pgRefreshCards(); return; }
    var key = jcd + '-' + rno;
    var st = pgFormState(key);
    var kind = go.getAttribute('data-pg-act');
    var combos, amt, total, detail;
    if (kind === 'quick') {
      var feat = (d.feat && d.feat.r === rno) ? d.feat : null;
      if (!feat) return;
      combos = (feat.tickets || []).concat(feat.ana || []).map(String);
      if (!combos.length) return;
      amt = st.quick;
      if (!(amt >= PG_MIN_BET)) { showToast('1点あたりは 100 PGcoin 以上で指定してください'); return; }
      total = combos.length * amt;
      if (total > pg.balance) { showToast('残高が足りません'); return; }
      detail = (d.name || '') + ' ' + rno + 'R ・ 厳選5点 ' + combos.length + '点 × 各 ' + fmtInt(amt) + ' ＝ 合計 ' + fmtInt(total) + ' PGcoin';
    } else {
      combos = pgCombos(st);
      if (!combos.length) { showToast(st.mode === 'box' ? 'ボックスにする艇番を選んでください（3艇以上）' : (st.mode === 'single' ? '1着・2着・3着を選んで「＋ 買い目に追加」してください' : '1着・2着・3着を選んでください')); return; }
      amt = pgClampAmt(st.amt);
      total = combos.length * amt;
      if (total > pg.balance) { showToast('残高が足りません'); return; }
      detail = (d.name || '') + ' ' + rno + 'R ・ ' + (st.mode === 'box' ? '3連単ボックス ' : (st.mode === 'single' ? '3連単シングル ' : 'フォーメーション ')) + combos.length + '点 × 各 ' + fmtInt(amt) + ' ＝ 合計 ' + fmtInt(total) + ' PGcoin';
    }
    // ニックネーム未設定なら先に登録ゲートへ（登録完了後、この pgPlace をもう一度通って確認モーダルへ）
    if (!rankNickIsSet()) {
      pgNickGateOpen({ detail: detail, returnEl: go, proceed: function () { pgPlace(go); } });
      return;
    }
    // 即発券せず、黒×金の確認モーダル（買い目・点数・1点額/合計投資・最新オッズ見込）を挟む
    rtOddsFetch(d, rno, false);
    cfOpen({
      kind: 'bet', okLabel: '確定してベット', busyLabel: 'ベット中…',
      title: 'この内容でバーチャルベットしますか？',
      bodyHtml: cfBetBodyHtml(d, rno, kind === 'quick' ? 'quick' : (st.mode === 'box' ? 'box' : (st.mode === 'single' ? 'single' : 'form')), combos, amt, total),
      oddsSpec: { jcd: jcd, rno: rno, combos: combos, amt: amt, isRef: false },
      returnEl: go,
      onOk: function () { pgPlaceExec(go); }
    });
  }
  function pgPlaceExec(go) {
    var panel = go.closest('.airbet');
    if (!panel || panel.classList.contains('is-locked')) return;
    var jcd = panel.getAttribute('data-jcd');
    var rno = parseInt(panel.getAttribute('data-rno'), 10) || 0;
    var d = cache[jcd];
    if (!d) return;
    var race = d.races[rno - 1];
    if (!race) return;
    if (pgRaceState(d, rno, race) !== 'open') { showToast('このレースは締切済みです'); pgRefreshCards(); return; }
    var key = jcd + '-' + rno;
    var st = pgFormState(key);
    var kind = go.getAttribute('data-pg-act');
    if (kind === 'quick') {
      var qtk = pgIssueQuick(d, rno, race, st.quick);
      if (!qtk) return;
      pgRefreshCards();
      pgRenderAll();
      showBetDoneToast(d.name, rno, qtk.bets.length, qtk.stake);
      return;
    }
    var combos = pgCombos(st);
    if (!combos.length) { showToast(st.mode === 'box' ? 'ボックスにする艇番を選んでください（3艇以上）' : (st.mode === 'single' ? '1着・2着・3着を選んで「＋ 買い目に追加」してください' : '1着・2着・3着を選んでください')); return; }
    if (st.mode === 'single' && combos.length > PG_SINGLE_MAX) { showToast('シングルの買い目は12点までです'); return; }
    var amt = pgClampAmt(st.amt);
    st.amt = amt;
    var total = combos.length * amt;
    if (total > pg.balance) { showToast('残高が足りません'); return; }
    var bets = combos.map(function (c) { return { t: c, amt: amt }; });
    var form = st.mode === 'box'
      ? { mode: 'box', box: st.box.slice(), first: [], second: [], third: [] }
      : (st.mode === 'single'
        ? { mode: 'single', singles: st.singles.slice(), first: [], second: [], third: [] }
        : { mode: 'form', first: st.first.slice(), second: st.second.slice(), third: st.third.slice() });
    pg.seq = (pg.seq || 0) + 1;
    var id = 'PGX-' + String(d.date || pgToday()).replace(/-/g, '') + '-' + jcd + String(rno).padStart(2, '0') + '-' + String(pg.seq).padStart(4, '0');
    pg.tickets.push({
      id: id, date: d.date || pgToday(), betDate: pgToday(), at: Date.now(),
      jcd: String(jcd), venue: d.name || '', rno: rno, close: race.t || '',
      kind: 'form',
      bets: bets, stake: total, form: form,
      status: 'open', hit: false, payout: 0, bonus: 0, manbari: false
    });
    pg.balance -= total;
    if (st.mode === 'single') { st.singles = []; st.sel = { first: 0, second: 0, third: 0 }; }
    pgSave();
    pgRefreshCards();
    pgRenderAll();
    showBetDoneToast(d.name, rno, bets.length, total);
  }

  // ---------------------------------------------------------------- 無料予想でチャレンジ！（無料予想専用の1タップPGcoin発券バー）
  // 買い目5点（厳選5点）の下・オッズシミュレーターの直後に置く。
  // 金額チップ: 1,000 / 10,000 / 100,000 / 全ツッパ（現在残高÷5点を100単位で切り捨てた最大額）。
  function pgChalCalc(d, rno, st) {
    var feat = (d.feat && d.feat.r === rno) ? d.feat : null;
    var n = feat ? ((feat.tickets || []).length + (feat.ana || []).length) : 5;
    if (!(n > 0)) n = 5;
    var bal = pg ? pg.balance : PG_START;
    var sel = (st && st.chal != null) ? st.chal : 1000;
    var per = sel === 'all' ? Math.floor(bal / n / 100) * 100 : (parseInt(sel, 10) || 1000);
    var total = per * n;
    var ok = per >= PG_MIN_BET && total <= bal;
    var short = ok ? 0 : (per < PG_MIN_BET ? PG_MIN_BET * n - bal : total - bal);
    return { n: n, bal: bal, sel: sel, per: per, total: total, ok: ok, short: short };
  }
  function pgChalDoneTicket(key) {
    var id = pgChalDone[key];
    if (!id || !pg) return null;
    for (var i = pg.tickets.length - 1; i >= 0; i--) { if (pg.tickets[i].id === id) return pg.tickets[i]; }
    var ft = pgFreeTicketList();
    for (var j = ft.length - 1; j >= 0; j--) { if (ft[j].id === id) return ft[j]; }
    return null;
  }
  function pgChalHtml(d, rno, race, feat) {
    if (!feat) return '';
    var key = d.jcd + '-' + rno;
    var st = pgFormState(key);
    var state = pgRaceState(d, rno, race);
    var locked = state !== 'open';
    var c = pgChalCalc(d, rno, st);
    var doneTk = pgChalDoneTicket(key);
    var h = '<section class="chbar' + (locked ? ' is-locked' : '') + '" data-jcd="' + esc(d.jcd) + '" data-rno="' + rno + '" aria-label="無料予想でバーチャルベットチャレンジ">';
    h += '<div class="ch-head"><span class="ch-title">' + ic('bolt') + ' 無料予想でバーチャルベットチャレンジ！</span><span class="ch-tag">PGcoin</span></div>';
    if (locked) {
      var res = resFor(d, rno);
      var cxlMsg2 = pgLockCancelMsg(d, rno);
      var msg = cxlMsg2
        ? cxlMsg2
        : (res
          ? ('結果確定済み ・ 3連単 ' + res.o.slice(0, 3).join('-') + (popTxt(res) ? '（' + popTxt(res) + '）' : '') + (res.p != null ? ' ／ ' + fmtInt(res.p) + '円' : ''))
          : '締切済み（投票受付終了）');
      h += '<p class="ch-lock' + (cxlMsg2 ? ' is-canceled' : '') + '" role="status">' + ic(cxlMsg2 ? 'warn' : 'lock') + ' ' + esc(msg) + '</p>';
    }
    var chips = [['1000', '1,000', ''], ['10000', '10,000', ''], ['100000', '100,000', ''], ['all', '全ツッパ', '']];
    h += '<div class="ch-amts" role="group" aria-label="1点あたりのPGcoin">' + chips.map(function (ch) {
      var on = (ch[0] === 'all') ? c.sel === 'all' : String(c.sel) === ch[0];
      return '<button type="button" class="ch-btn' + (on ? ' is-active' : '') + '" data-chal-amt="' + ch[0] + '" aria-pressed="' + (on ? 'true' : 'false') + '"' + (locked ? ' disabled' : '') + '>' + ch[1] + (ch[2] ? '<em>' + ch[2] + '</em>' : '') + '</button>';
    }).join('') + '</div>';
    h += '<div class="ch-sum">5点 × 各 <b data-chal-per>' + fmtInt(Math.max(0, c.per)) + '</b> ＝ 合計 <b data-chal-total>' + fmtInt(Math.max(0, c.total)) + '</b> <small>PGcoin</small><em class="ch-all"' + (c.sel === 'all' ? '' : ' hidden') + '>全ツッパ</em></div>';
    h += '<button type="button" class="ch-go" data-pg-chal="go"' + (locked || !c.ok ? ' disabled' : '') + '>' + ic('ticket') + ' PGcoinでバーチャルベット</button>';
    h += '<p class="ch-warn"' + (!locked && !c.ok ? '' : ' hidden') + '>' + ic('warn') + ' 残高不足（あと ' + fmtInt(Math.max(0, c.short)) + ' PGcoin）</p>';
    h += '<button type="button" class="ch-free" data-pg-chal-free="1"' + (locked ? ' disabled' : '') + '>' + PG_EMOJI_COIN + ' フリープレイでバーチャルベット</button>';
    h += '<p class="ab-free-note">1点10,000（マンバリ）・コイン消費なし・ランキング対象外</p>';
    if (doneTk) {
      h += '<div class="ch-done" role="status">' +
        '<div class="ch-done-msg">' + ic('check') + ' 発券しました！<b>ベット履歴</b>で見れます</div>' +
        pgReceiptHtml(doneTk) +
        '<button type="button" class="ch-done-go" data-goto-tickets="1"' + (doneTk.free ? ' data-goto-free="1"' : '') + '>ベット履歴を見る →</button>' +
        '</div>';
    }
    h += '<button type="button" class="air-cta ch-more" data-goto-tab="air">自分で1〜6号艇を組みたい方は → フォーメーションへ</button>';
    h += '</section>';
    return h;
  }
  function pgChalSync(bar) {
    if (!bar) return;
    var jcd = bar.getAttribute('data-jcd');
    var rno = parseInt(bar.getAttribute('data-rno'), 10) || 0;
    var d = cache[jcd];
    if (!d) return;
    var st = pgFormState(jcd + '-' + rno);
    var c = pgChalCalc(d, rno, st);
    Array.prototype.forEach.call(bar.querySelectorAll('.ch-btn[data-chal-amt]'), function (b) {
      var v = b.getAttribute('data-chal-amt');
      var on = (v === 'all') ? c.sel === 'all' : String(c.sel) === v;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    var pe = bar.querySelector('[data-chal-per]'); if (pe) pe.textContent = fmtInt(Math.max(0, c.per));
    var tt = bar.querySelector('[data-chal-total]'); if (tt) tt.textContent = fmtInt(Math.max(0, c.total));
    var an = bar.querySelector('.ch-all');
    if (an) { if (c.sel === 'all') an.removeAttribute('hidden'); else an.setAttribute('hidden', ''); }
    var locked = bar.classList.contains('is-locked');
    var go = bar.querySelector('.ch-go'); if (go) go.disabled = locked || !c.ok;
    var w = bar.querySelector('.ch-warn');
    if (w) {
      if (!locked && !c.ok) { w.removeAttribute('hidden'); w.innerHTML = ic('warn') + ' 残高不足（あと ' + fmtInt(Math.max(0, c.short)) + ' PGcoin）'; }
      else w.setAttribute('hidden', '');
    }
  }
  function pgChalPick(btn) {
    var bar = btn.closest ? btn.closest('.chbar') : null;
    if (!bar || bar.classList.contains('is-locked')) return;
    var key = bar.getAttribute('data-jcd') + '-' + bar.getAttribute('data-rno');
    var st = pgFormState(key);
    var v = btn.getAttribute('data-chal-amt');
    st.chal = (v === 'all') ? 'all' : (parseInt(v, 10) || 1000);
    pgChalSync(bar);
  }
  // ニックネーム未登録なら発券前に登録モーダルを開く。登録完了後、この関数をそのまま自動続行する。
  function pgChalPlace(go) {
    if (!go || go.disabled) return;
    var bar0 = go.closest ? go.closest('.chbar') : null;
    if (!bar0 || bar0.classList.contains('is-locked')) return;
    var jcd0 = bar0.getAttribute('data-jcd');
    var rno0 = parseInt(bar0.getAttribute('data-rno'), 10) || 0;
    var d0 = cache[jcd0];
    if (!d0) return;
    var race0 = d0.races[rno0 - 1];
    if (!race0) return;
    if (pgRaceState(d0, rno0, race0) !== 'open') { showToast('このレースは締切済みです'); pgRefreshCards(); return; }
    var st0 = pgFormState(jcd0 + '-' + rno0);
    var c0 = pgChalCalc(d0, rno0, st0);
    if (!c0.ok) { showToast('残高が足りません'); return; }
    var feat0 = (d0.feat && d0.feat.r === rno0) ? d0.feat : null;
    var combos0 = feat0 ? (feat0.tickets || []).concat(feat0.ana || []).map(String) : [];
    var detail0 = (d0.name || '') + ' ' + rno0 + 'R ・ 無料予想でバーチャルベットチャレンジ ' + c0.n + '点 × 各 ' + fmtInt(c0.per) + ' ＝ 合計 ' + fmtInt(c0.total) + ' PGcoin';
    if (!rankNickIsSet()) {
      pgNickGateOpen({ detail: detail0, returnEl: go, proceed: function () { pgChalPlace(go); } });
      return;
    }
    rtOddsFetch(d0, rno0, false);
    cfOpen({
      kind: 'bet', okLabel: '確定してベット', busyLabel: 'ベット中…',
      title: 'この内容でバーチャルベットしますか？',
      bodyHtml: cfBetBodyHtml(d0, rno0, 'chal', combos0, c0.per, c0.total),
      oddsSpec: { jcd: jcd0, rno: rno0, combos: combos0, amt: c0.per, isRef: false },
      returnEl: go,
      onOk: function () { pgChalPlaceExec(go); }
    });
  }
  function pgChalPlaceExec(go) {
    var bar = go.closest ? go.closest('.chbar') : null;
    if (!bar || bar.classList.contains('is-locked')) return;
    var jcd = bar.getAttribute('data-jcd');
    var rno = parseInt(bar.getAttribute('data-rno'), 10) || 0;
    var d = cache[jcd];
    if (!d) return;
    var race = d.races[rno - 1];
    if (!race) return;
    if (pgRaceState(d, rno, race) !== 'open') { showToast('このレースは締切済みです'); pgRefreshCards(); return; }
    var key = jcd + '-' + rno;
    var st = pgFormState(key);
    var c = pgChalCalc(d, rno, st);
    if (!c.ok) { showToast('残高が足りません'); return; }
    var tk = pgIssueQuick(d, rno, race, c.per);
    if (!tk) return;
    pgChalDone[key] = tk.id;
    pgRefreshCards();
    pgRenderAll();
    showBetDoneToast(d.name, rno, tk.bets.length, tk.stake);
  }
  // ---------------------------------------------------------------- 🪙 フリープレイ（PGcoin消費なし・成績反映なし）
  //   通常ウォレット（pg）には一切書き込まず、専用キー pgFree にだけ控えを保存する。
  function pgFreeIssue(d, rno, race, kind, bets, form, stake) {
    if (!pgFree) pgFreeLoad();
    pgFree.seq = (pgFree.seq || 0) + 1;
    var id = 'PGF-' + String(d.date || pgToday()).replace(/-/g, '') + '-' + d.jcd + String(rno).padStart(2, '0') + '-' + String(pgFree.seq).padStart(4, '0');
    var tk = {
      id: id, date: d.date || pgToday(), betDate: pgToday(), at: Date.now(),
      jcd: String(d.jcd), venue: d.name || '', rno: rno, close: race.t || '',
      kind: kind, bets: bets, stake: stake, form: form,
      status: 'open', hit: false, payout: 0, bonus: 0, manbari: false, free: true
    };
    pgFree.tickets.push(tk);
    pgFreeSave();
    return tk;
  }
  // フリープレイ発券後の更新（通常残高・ランキング・収支には一切触れない）
  function pgFreeAfterBet() {
    pgRefreshCards();
    rankRenderBets();
  }
  function cfFreeBodyHtml(d, rno, mode, combos, amt, total) {
    var race = d.races[rno - 1] || {};
    var modeLabel = mode === 'quick' ? '厳選5点' : (mode === 'chal' ? 'チャレンジ5点' : (mode === 'box' ? '3連単ボックス' : (mode === 'single' ? '3連単シングル' : 'フォーメーション')));
    var h = '<div class="cf-race"><b>' + esc(d.name || '') + ' ' + rno + 'R</b><span>' + esc(race.t || '') + ' 締切 ・ ' + modeLabel + '</span></div>';
    h += '<div class="cf-free-badge">' + PG_EMOJI_COIN + ' フリープレイ ・ 掛け金は1点 10,000 PGcoin（マンバリ）固定 ・ コイン消費なし・ランキング対象外（フリー履歴に記録）</div>';
    h += '<div class="cf-sec cf-sec-cmb"><div class="cf-k">買い目<span>有効 ' + combos.length + '点</span></div>' + cfCmbsHtml(combos, 24) + '</div>';
    h += '<div class="cf-sec"><div class="cf-k">投資（参考・マンバリ）</div><div class="cf-invest"><span>1点 <b>' + fmtInt(amt) + '</b> PGcoin</span><span class="cf-mul" aria-hidden="true">×</span><span><b>' + combos.length + '</b>点</span><span class="cf-eq" aria-hidden="true">＝</span><span class="cf-total">合計 <b>' + fmtInt(total) + '</b> PGcoin</span></div>' +
      '<div class="cf-bal cf-free-bal">PGcoin消費なし ・ 残高 ' + fmtInt(pg ? pg.balance : 0) + ' PGcoin のまま（成績・ランキング・通常ベット履歴には反映されません）</div></div>';
    h += cfOddsHtml(d, rno, combos, amt, false);
    return h;
  }
  function pgFreeConfirm(d, rno, mode, combos, amt, total, returnEl, onOk) {
    rtOddsFetch(d, rno, false);
    cfOpen({
      kind: 'free', okLabel: 'フリープレイで投票', busyLabel: '受付中…',
      title: PG_EMOJI_COIN + ' フリープレイで投票しますか？',
      bodyHtml: cfFreeBodyHtml(d, rno, mode, combos, amt, total),
      oddsSpec: { jcd: d.jcd, rno: rno, combos: combos, amt: amt, isRef: false },
      returnEl: returnEl || document.activeElement,
      onOk: onOk
    });
  }
  // フリープレイ実行（エアベットパネル：厳選5点 / フォーメーション・ボックス、chbar：無料予想5点）
  function pgFreePlace(go) {
    if (!go || go.disabled) return;
    var chalBtn = !!(go.classList && go.classList.contains('ch-free'));
    var panel = go.closest ? (chalBtn ? go.closest('.chbar') : go.closest('.airbet')) : null;
    if (!panel || panel.classList.contains('is-locked')) return;
    var jcd = panel.getAttribute('data-jcd');
    var rno = parseInt(panel.getAttribute('data-rno'), 10) || 0;
    var d = cache[jcd];
    if (!d) return;
    var race = d.races[rno - 1];
    if (!race) return;
    if (pgRaceState(d, rno, race) !== 'open') { showToast('このレースは締切済みです'); pgRefreshCards(); return; }
    var key = jcd + '-' + rno;
    var st = pgFormState(key);
    var feat = (d.feat && d.feat.r === rno) ? d.feat : null;
    var mode, combos;
    if (chalBtn) {
      if (!feat) return;
      combos = (feat.tickets || []).concat(feat.ana || []).map(String);
      if (!combos.length) return;
      mode = 'chal';
    } else {
      var act = go.getAttribute('data-pg-free');
      if (act === 'quick') {
        if (!feat) return;
        combos = (feat.tickets || []).concat(feat.ana || []).map(String);
        if (!combos.length) return;
        mode = 'quick';
      } else {
        combos = pgCombos(st);
        if (!combos.length) { showToast(st.mode === 'box' ? 'ボックスにする艇番を選んでください（3艇以上）' : (st.mode === 'single' ? '1着・2着・3着を選んで「＋ 買い目に追加」してください' : '1着・2着・3着を選んでください')); return; }
        mode = st.mode === 'box' ? 'box' : (st.mode === 'single' ? 'single' : 'form');
      }
    }
    // 掛け金は常に1点 10,000 PGcoin（マンバリ）固定（入力額は使わない）
    var amt = PG_FREE_AMT;
    var total = combos.length * amt;
    if (combos.length > PG_FREE_MAX_PTS) { showToast('フリープレイは1レース12点までです（現在 ' + combos.length + '点）'); return; }
    var formSnap = null;
    if (mode === 'box') formSnap = { mode: 'box', box: st.box.slice(), first: [], second: [], third: [] };
    else if (mode === 'form') formSnap = { mode: 'form', first: st.first.slice(), second: st.second.slice(), third: st.third.slice() };
    else if (mode === 'single') formSnap = { mode: 'single', singles: st.singles.slice(), first: [], second: [], third: [] };
    var spec = { jcd: jcd, rno: rno, mode: mode, kind: mode, combos: combos, amt: amt, total: total, form: formSnap };
    pgFreeConfirm(d, rno, mode, combos, amt, total, go, function () { pgFreePlaceExec(spec); });
  }
  function pgFreePlaceExec(spec) {
    if (!spec || !spec.combos || spec.combos.length > PG_FREE_MAX_PTS) { showToast('フリープレイは1レース12点までです'); return; }
    var jcd = spec.jcd, rno = spec.rno;
    var d = cache[jcd];
    if (!d) return;
    var race = d.races[rno - 1];
    if (!race) return;
    if (pgRaceState(d, rno, race) !== 'open') { showToast('このレースは締切済みです'); pgRefreshCards(); return; }
    var bets = spec.combos.map(function (c) { return { t: c, amt: spec.amt }; });
    var tk = pgFreeIssue(d, rno, race, spec.kind, bets, spec.form, spec.total);
    if (spec.mode === 'chal') pgChalDone[jcd + '-' + rno] = tk.id;
    if (spec.mode === 'single') { var sfc = pgFormState(jcd + '-' + rno); sfc.singles = []; sfc.sel = { first: 0, second: 0, third: 0 }; }
    pgFreeAfterBet();
    showFreeBetDoneToast(d.name, rno, tk.bets.length, tk.stake);
  }
  function pgRevive() {
    var today = pgToday();
    if (!(pg.balance < 1000) || pg.bonusDate === today) { showToast('復活ボーナスは残高1,000 PGcoin未満で1日1回です'); return; }
    pg.balance += PG_REVIVE;
    pg.bonusDate = today;
    pg.revives.push({ date: today, amt: PG_REVIVE, at: Date.now() });
    pgSave();
    pgRefreshCards();
    pgRenderAll();
    showToast('復活ボーナス +100,000 PGcoin を進呈しました');
  }
  function pgDismissBanner() {
    var bn = document.getElementById('pg-banner');
    if (!bn) return;
    var id = bn.getAttribute('data-tid');
    pg.tickets.forEach(function (t) { if (t.id === id) t.bonusSeen = true; });
    pgSave();
    pgRenderAll();
  }
  function pgReconcile() {
    if (!pg || !RESULTS || !RESULTS.venues) return 0;
    var changed = 0;
    pg.tickets.forEach(function (t) {
      if (t.status !== 'open') return;
      if (RESULTS.date && t.date && String(RESULTS.date) !== String(t.date)) return;
      var v = RESULTS.venues[String(t.jcd)];
      var r = v && v[String(t.rno)];
      // 中止・不成立（返還）: 掛け金を全額残高に戻す（refunded フラグで1回だけ）
      if (r && (r.status === 'canceled' || r.status === 'void')) {
        if (t.refunded) return;
        var rStake = Number(t.stake) || 0;
        var rReason = (r.status === 'void' || r.reason === '不成立') ? '不成立' : '中止';
        t.status = 'settled';
        t.hit = false;
        t.manbari = false;
        t.payout = rStake;      // 返還額＝掛け金全額（収支±0）
        t.bonus = 0;
        t.bonusSeen = true;
        t.refunded = true;
        t.refundReason = rReason;
        t.refundedAt = Date.now();
        t.result = { status: r.status, reason: rReason, o: null, p: null };
        t.settledAt = Date.now();
        pg.balance += rStake;
        changed++;
        return;
      }
      if (!r || !r.o || r.o.length < 3) return;
      var o = r.o.slice(0, 3);
      var ord = o.join('-');
      var p = Number(r.p);
      var hasP = r.p !== null && r.p !== undefined && r.p !== '' && isFinite(p) && p > 0;
      var hitAmt = 0;
      (t.bets || []).forEach(function (b) { if (String(b.t) === ord) hitAmt += Number(b.amt) || 0; });
      var hit = hitAmt > 0;
      var payout = (hit && hasP) ? Math.round((hitAmt / 100) * p) : 0;
      var manbari = !!(hit && hasP && p >= PG_MANBARI_P);
      var bonus = 0;
      var bkey = t.date + ':' + t.jcd + '-' + t.rno;
      if (manbari && !pg.bonusAwarded[bkey]) {
        bonus = PG_MANBARI_BONUS;
        pg.bonusAwarded[bkey] = t.id;
      }
      t.status = 'settled';
      t.hit = hit;
      if (hit) hitUnreadAdd('normal', t.id);
      t.manbari = manbari;
      t.payout = payout;
      t.bonus = bonus;
      t.bonusSeen = !(bonus > 0);
      t.result = { o: o, p: hasP ? p : null, pop: resPop(r) };
      t.settledAt = Date.now();
      pg.balance += payout + bonus;
      changed++;
    });
    if (changed > 0) pgSave();
    return changed;
  }
  // 🪙 フリープレイの精算（結果確定・中止返還）。残高・ランキング・収支には一切反映しない（払戻は参考値）。
  function pgFreeReconcile() {
    if (!pgFree) pgFreeLoad();
    if (!pgFree || !RESULTS || !RESULTS.venues) return 0;
    var changed = 0;
    pgFree.tickets.forEach(function (t) {
      if (t.status !== 'open') return;
      if (RESULTS.date && t.date && String(RESULTS.date) !== String(t.date)) return;
      var v = RESULTS.venues[String(t.jcd)];
      var r = v && v[String(t.rno)];
      if (r && (r.status === 'canceled' || r.status === 'void')) {
        if (t.refunded) return;
        var rStake = Number(t.stake) || 0;
        var rReason = (r.status === 'void' || r.reason === '不成立') ? '不成立' : '中止';
        t.status = 'settled'; t.hit = false; t.manbari = false;
        t.payout = rStake; t.bonus = 0; t.bonusSeen = true;
        t.refunded = true; t.refundReason = rReason; t.refundedAt = Date.now();
        t.result = { status: r.status, reason: rReason, o: null, p: null };
        t.settledAt = Date.now();
        changed++;
        return;
      }
      if (!r || !r.o || r.o.length < 3) return;
      var o = r.o.slice(0, 3);
      var ord = o.join('-');
      var p = Number(r.p);
      var hasP = r.p !== null && r.p !== undefined && r.p !== '' && isFinite(p) && p > 0;
      var hitAmt = 0;
      (t.bets || []).forEach(function (b) { if (String(b.t) === ord) hitAmt += Number(b.amt) || 0; });
      var hit = hitAmt > 0;
      var payout = (hit && hasP) ? Math.round((hitAmt / 100) * p) : 0;
      t.status = 'settled'; t.hit = hit; t.manbari = false; t.payout = payout; t.bonus = 0; t.bonusSeen = true;
      if (hit) hitUnreadAdd('free', t.id);
      t.result = { o: o, p: hasP ? p : null, pop: resPop(r) };
      t.settledAt = Date.now();
      changed++;
    });
    if (changed > 0) pgFreeSave();
    return changed;
  }
  function pgUpdateClosings() {
    var flip = false;
    Array.prototype.forEach.call(document.querySelectorAll('.airbet[data-close]'), function (el) {
      var state = pgPanelState(el.getAttribute('data-jcd'), el.getAttribute('data-rno'), el.getAttribute('data-date') || '', el.getAttribute('data-close') || '');
      if ((state !== 'open') !== el.classList.contains('is-locked')) flip = true;
    });
    if (flip) pgRefreshCards();
  }

  // ---------------------------------------------------------------- リアルタイム公式3連単オッズ（/api/odds・60秒キャッシュ）
  // バーチャルベットの air タブ／VIPルーム投稿モーダルを開いたとき、および「最新オッズに更新」ボタンで
  // Worker の /api/odds を取得する。取得から60秒は再取得を抑止（ボタンは「あと◯秒」で無効化）。
  // 発売前（presale）・未掲載（unavailable）・締切時オッズ（closed）は、正直にそのまま表示する（捏造しない）。
  var RT_ODDS_API = './api/odds';
  var RT_ODDS_TTL = 60000;
  var rtOddsCache = {};   // key: date8|jcd-rno -> { status, updated, odds, at, loading, error, noapi }
  var rtOddsPending = {};
  var rtOddsTimer = null;

  function rtOddsKeyOf(d, rno) { return String((d && d.date) || '').replace(/-/g, '') + '|' + String(d && d.jcd) + '-' + rno; }
  function rtOddsState(d, rno) { return d ? (rtOddsCache[rtOddsKeyOf(d, rno)] || null) : null; }
  function rtOddsWaitSec(st) {
    if (!st || st.loading || !st.at) return 0;
    var ms = RT_ODDS_TTL - (Date.now() - st.at);
    return ms > 0 ? Math.ceil(ms / 1000) : 0;
  }
  function rtOddsFetch(d, rno, force) {
    if (!d || !rno) return Promise.resolve(null);
    var key = rtOddsKeyOf(d, rno);
    var cur = rtOddsCache[key] || null;
    var now = Date.now();
    if (!force && cur && cur.at && !cur.error && !cur.loading && cur.status && (now - cur.at) < RT_ODDS_TTL) return Promise.resolve(cur);
    if (rtOddsPending[key]) return rtOddsPending[key];
    if (!rankApiOn()) {
      rtOddsCache[key] = { status: 'unavailable', odds: {}, updated: '', at: now, loading: false, error: false, noapi: true };
      rtOddsSync();
      return Promise.resolve(rtOddsCache[key]);
    }
    var date8 = String(d.date || '').replace(/-/g, '');
    if (!/^\d{8}$/.test(date8) || !d.jcd) return Promise.resolve(cur);
    var url = RT_ODDS_API + '?date=' + date8 + '&jcd=' + encodeURIComponent(d.jcd) + '&rno=' + encodeURIComponent(rno);
    rtOddsCache[key] = { status: cur ? (cur.status || '') : '', odds: cur ? (cur.odds || {}) : {}, updated: cur ? (cur.updated || '') : '', at: cur ? (cur.at || 0) : 0, loading: true, error: false };
    rtOddsSync();
    rtOddsPending[key] = fetch(url, { cache: 'no-store', headers: { accept: 'application/json' } })
      .then(function (r) {
        return r.json().then(function (j) { return { ok: r.ok, status: r.status, j: j }; }, function () { return { ok: r.ok, status: r.status, j: null }; });
      })
      .then(function (res) {
        delete rtOddsPending[key];
        var j = res.j;
        if (!res.ok || !j || j.ok === false) {
          rtOddsCache[key] = { status: 'error', odds: {}, updated: '', at: Date.now(), loading: false, error: true };
        } else {
          rtOddsCache[key] = {
            status: (j.status === 'open' || j.status === 'closed' || j.status === 'presale') ? j.status : 'unavailable',
            odds: (j.odds && typeof j.odds === 'object') ? j.odds : {},
            updated: j.updated || '', at: Date.now(), loading: false, error: false
          };
        }
        rtOddsSync();
        rtOddsStartTimer();
        return rtOddsCache[key];
      })
      .catch(function () {
        delete rtOddsPending[key];
        rtOddsCache[key] = { status: 'error', odds: {}, updated: '', at: Date.now(), loading: false, error: true };
        rtOddsSync();
        return rtOddsCache[key];
      });
    return rtOddsPending[key];
  }
  function rtOddsStartTimer() {
    if (rtOddsTimer) return;
    var any = false;
    Object.keys(rtOddsCache).forEach(function (k) { if (rtOddsWaitSec(rtOddsCache[k]) > 0) any = true; });
    if (!any) return;
    rtOddsTimer = setTimeout(function () {
      rtOddsTimer = null;
      rtOddsTick();
      rtOddsStartTimer();
    }, 1000);
  }
  // クールダウン残り秒の表示更新（ボックス全体は再描画しない）
  function rtOddsTick() {
    Array.prototype.forEach.call(document.querySelectorAll('.rt-odds'), function (box) {
      var d = cache[box.getAttribute('data-jcd')];
      var rno = parseInt(box.getAttribute('data-rno'), 10) || 0;
      if (!d || !rno) return;
      var st = rtOddsState(d, rno);
      var btn = box.querySelector('.rt-refresh');
      if (!btn || !st) return;
      var w = rtOddsWaitSec(st);
      btn.disabled = !!st.loading || w > 0;
      btn.classList.toggle('is-cool', w > 0 && !st.loading);
      var lab = btn.querySelector('.rt-refresh-tx');
      if (lab) lab.textContent = st.loading ? '取得中…' : (w > 0 ? ('最新オッズに更新（あと' + w + '秒）') : '最新オッズに更新');
    });
  }
  function rtOddsHeadHtml(st) {
    var wait = rtOddsWaitSec(st);
    var loading = !!(st && st.loading);
    var dis = loading || wait > 0;
    var lab = loading ? '取得中…' : (wait > 0 ? ('最新オッズに更新（あと' + wait + '秒）') : '最新オッズに更新');
    var upd = (st && st.updated) ? '<span class="rt-upd">' + ic('refresh') + ' ' + esc(st.updated) + ' 更新</span>' : '';
    return '<div class="rt-head"><span class="rt-title">' + ic('trend') + ' リアルタイム公式オッズ' + upd + '</span>' +
      '<button type="button" class="rt-refresh' + (dis ? ' is-cool' : '') + '" data-rt-refresh="1" aria-label="最新オッズに更新（60秒経過で再取得可）"' + (dis ? ' disabled' : '') + '>' +
      ic('refresh') + '<span class="rt-refresh-tx">' + esc(lab) + '</span></button></div>' +
      '<p class="rt-hint">ボートレース公式 3連単オッズ・60秒キャッシュ（60秒経過で再取得可）</p>';
  }
  // ---------------------------------------------------------------- リアルタイム公式オッズ: 上位人気10位（倍率が低い順＝人気順）
  //  初期は1行で閉じたボタン。タップで開閉し、開いた状態は rtPop10Open で再描画後も保持する。
  var rtPop10Open = {};
  function rtPop10Html(odds, popOpts) {
    var entries = [];
    Object.keys(odds || {}).forEach(function (k) {
      var o = num(odds[k]);
      if (o != null && o > 0) entries.push({ c: k, o: o });
    });
    if (!entries.length) return '';
    entries.sort(function (a, b) { return a.o - b.o; });
    var top = entries.slice(0, 10);
    var key = (popOpts && popOpts.key) || '';
    var open = !!rtPop10Open[key];
    var addable = !!(popOpts && popOpts.addable);
    var bodyId = 'rt-p10-body-' + String(key).replace(/[^a-zA-Z0-9]/g, '_');
    var h = '<div class="rt-p10">';
    h += '<button type="button" class="rt-p10-btn" data-p10-toggle="1" aria-expanded="' + (open ? 'true' : 'false') + '" aria-controls="' + esc(bodyId) + '">' +
      '<span class="rt-p10-ic" aria-hidden="true">' + ic('trophy') + '</span>' +
      '<span class="rt-p10-t">上位人気10位</span>' +
      '<span class="rt-p10-s">1位〜10位・買い目・倍率</span>' +
      '<span class="rt-p10-ar" aria-hidden="true">' + (open ? '▲' : '▼') + '</span></button>';
    h += '<div class="rt-p10-body" id="' + esc(bodyId) + '"' + (open ? '' : ' hidden') + '>';
    if (addable) h += '<p class="rt-p10-hint">行をタップすると買い目に追加できます</p>';
    h += '<ol class="rt-p10-list">';
    top.forEach(function (x, i) {
      var pp = String(x.c).split('-');
      var rank = i + 1;
      var inner = '<span class="rt-p10-rk' + (rank <= 3 ? ' is-top' : '') + '">' + rank + '<small>位</small></span>' +
        '<span class="rt-cmb">' + pp.map(function (q) { return '<span class="tb b' + esc(q) + '">' + esc(q) + '</span>'; }).join('<i>-</i>') + '</span>' +
        '<b class="rt-p10-o">' + fmtOdds(x.o) + '倍</b>';
      h += '<li class="rt-p10-li">' + (addable
        ? '<button type="button" class="rt-p10-row" data-p10-add="' + esc(x.c) + '" aria-label="' + esc(pp.join('-')) + ' ' + fmtOdds(x.o) + '倍を買い目に追加">' + inner + '<span class="rt-p10-plus" aria-hidden="true">＋</span></button>'
        : '<div class="rt-p10-row is-static">' + inner + '</div>') + '</li>';
    });
    h += '</ol></div></div>';
    return h;
  }
  // 2026-12-27: 上位人気10位を「フォーメーション｜ボックス」買い目テーブルの上（.rt-p10-slot）に描画する。
  //   公式オッズ未取得時もボタンを出し、読込中/未接続/エラー/発売前/未掲載を案内（その間は開閉不可）。
  function rtP10StateHtml(label) {
    return '<div class="rt-p10"><div class="rt-p10-btn is-disabled" role="status" aria-disabled="true">' +
      '<span class="rt-p10-ic" aria-hidden="true">' + ic('trophy') + '</span>' +
      '<span class="rt-p10-t">上位人気10位</span>' +
      '<span class="rt-p10-s">' + esc(label) + '</span>' +
      '<span class="rt-p10-ar" aria-hidden="true">▼</span></div></div>';
  }
  function rtP10SlotHtml(which, jcd, rno) {
    var d = cache[jcd];
    if (!d || !rno) return '';
    var st = rtOddsState(d, rno);
    var key = which + '|' + jcd + '-' + rno;
    var hasOdds = !!(st && st.odds && Object.keys(st.odds).length);
    if ((!st || st.loading) && !hasOdds) return rtP10StateHtml('取得中…');
    if (!st) return rtP10StateHtml('取得中…');
    if (st.noapi) return rtP10StateHtml('最新オッズはサーバー接続時に表示されます');
    if (st.status === 'error' || st.error) return rtP10StateHtml('オッズを取得できませんでした');
    if (st.status === 'presale') return rtP10StateHtml('オッズ発売前');
    if (st.status === 'unavailable') return rtP10StateHtml('オッズ未掲載');
    var odds = st.odds || {};
    var has = false;
    Object.keys(odds).forEach(function (k) { var o = num(odds[k]); if (o != null && o > 0) has = true; });
    if (!has) return rtP10StateHtml('オッズ未掲載');
    return rtPop10Html(odds, { key: key, addable: true });
  }
  function rtP10Sync() {
    Array.prototype.forEach.call(document.querySelectorAll('.rt-p10-slot'), function (slot) {
      var which = slot.getAttribute('data-rt-p10') || 'form';
      var jcd = slot.getAttribute('data-jcd') || '';
      var rno = parseInt(slot.getAttribute('data-rno'), 10) || 0;
      if (which === 'vr') {
        if (typeof VR === 'undefined' || !VR.comp) { slot.innerHTML = ''; slot.setAttribute('hidden', ''); return; }
        jcd = VR.comp.jcd; rno = VR.comp.rno;
        slot.setAttribute('data-jcd', jcd); slot.setAttribute('data-rno', String(rno));
      }
      if (!jcd || !rno) { slot.innerHTML = ''; slot.setAttribute('hidden', ''); return; }
      slot.setAttribute('data-p10-key', which + '|' + jcd + '-' + rno);
      slot.innerHTML = rtP10SlotHtml(which, jcd, rno);
      slot.removeAttribute('hidden');
    });
  }
  function rtPop10KeyOf(el) {
    var slot = el.closest ? el.closest('.rt-p10-slot') : null;
    if (slot) return slot.getAttribute('data-p10-key') || '';
    var box = el.closest ? el.closest('.rt-odds') : null;
    if (box) return (box.getAttribute('data-rt-odds') || 'form') + '|' + box.getAttribute('data-jcd') + '-' + box.getAttribute('data-rno');
    var cf = el.closest ? el.closest('.cf-odds') : null;
    if (cf) return cf.getAttribute('data-p10-key') || 'cf';
    return '';
  }
  function rtPop10Toggle(btn) {
    var key = rtPop10KeyOf(btn);
    var open = !rtPop10Open[key];
    if (open) rtPop10Open[key] = true; else delete rtPop10Open[key];
    var host = btn.parentNode;
    var body = host ? host.querySelector('.rt-p10-body') : null;
    if (body) { if (open) body.removeAttribute('hidden'); else body.setAttribute('hidden', ''); }
    btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    var ar = btn.querySelector('.rt-p10-ar');
    if (ar) ar.textContent = open ? '▲' : '▼';
  }
  function rtPop10Add(row) {
    var combo = row.getAttribute('data-p10-add') || '';
    var parts = combo.split('-').map(function (x) { return parseInt(x, 10) || 0; });
    if (parts.length !== 3 || parts.some(function (x) { return x < 1 || x > 6; })) return;
    var vrBox = row.closest ? row.closest('.rt-p10-slot[data-rt-p10="vr"], #vr-pop-odds') : null;
    if (vrBox && typeof VR !== 'undefined' && VR.comp) {
      var c = VR.comp;
      if (c.mode === 'box') {
        // 2026-12-27: BOX①→BOX② の順に3艇セットで追加（各BOX最大3艇・重複は無視）
        var okAdd = vrAddComboToBoxes(c, parts);
        vrRenderComposerRows(cache[c.jcd] || null);
        vrCompMsg(okAdd ? '' : '各BOXは最大3艇（6点）まで', okAdd ? '' : 'err');
        vrUpdateComposer();
        if (okAdd) showToast('買い目を追加しました（有効 ' + vrComboCount(c) + ' 点）');
        return;
      } else if (c.mode === 'single') {
        var scAdd = parts.join('-');
        if (c.singles.indexOf(scAdd) >= 0) { vrCompMsg('この買い目（' + scAdd + '）はすでに追加済みです', 'err'); return; }
        if (c.singles.length >= VR_MAX_COMBOS) { vrCompMsg('買い目は12点までです（12点上限）', 'err'); return; }
        c.singles.push(scAdd);
        c.sel = { first: 0, second: 0, third: 0 };
        vrRenderComposerRows(cache[c.jcd] || null);
        vrCompMsg('', '');
        vrUpdateComposer();
        showToast(scAdd + ' を追加しました（' + c.singles.length + '点）');
        return;
      } else {
        if (c.first.indexOf(parts[0]) < 0) c.first.push(parts[0]);
        if (c.second.indexOf(parts[1]) < 0) c.second.push(parts[1]);
        if (c.third.indexOf(parts[2]) < 0) c.third.push(parts[2]);
        c.first.sort(function (a, b) { return a - b; });
        c.second.sort(function (a, b) { return a - b; });
        c.third.sort(function (a, b) { return a - b; });
      }
      vrRenderComposerRows(cache[c.jcd] || null);
      vrCompMsg('', '');
      vrUpdateComposer();
      showToast('買い目を追加しました（有効 ' + vrComboCount(c) + ' 点）');
      return;
    }
    // 2026-12-27: 上位人気10位はフォームのスロット（.rt-p10-slot[data-rt-p10="form"]）内にもある
    var slotForm = row.closest ? row.closest('.rt-p10-slot[data-rt-p10="form"]') : null;
    var box = row.closest ? row.closest('.rt-odds') : null;
    if (!box && !slotForm) return;
    var panel = (box || slotForm).closest('.airbet');
    if (!panel || panel.classList.contains('is-locked')) return;
    var key = panel.getAttribute('data-jcd') + '-' + panel.getAttribute('data-rno');
    var st = pgFormState(key);
    if (st.mode === 'box') {
      parts.forEach(function (n) { if (st.box.indexOf(n) < 0) st.box.push(n); });
      st.box.sort(function (a, b) { return a - b; });
    } else if (st.mode === 'single') {
      var csAdd = parts.join('-');
      if (st.singles.indexOf(csAdd) >= 0) { showToast('この買い目（' + csAdd + '）はすでに追加済みです'); return; }
      if (st.singles.length >= PG_SINGLE_MAX) { showToast('買い目は12点までです（12点上限）'); return; }
      st.singles.push(csAdd);
      st.sel = { first: 0, second: 0, third: 0 };
      pgRenderSingleCart(panel, st);
      pgSyncSingleUI(panel, st);
      pgUpdateForm(panel);
      showToast('買い目に追加しました（有効 ' + pgCombos(st).length + ' 点）');
      return;
    } else {
      if (st.first.indexOf(parts[0]) < 0) st.first.push(parts[0]);
      if (st.second.indexOf(parts[1]) < 0) st.second.push(parts[1]);
      if (st.third.indexOf(parts[2]) < 0) st.third.push(parts[2]);
      st.first.sort(function (a, b) { return a - b; });
      st.second.sort(function (a, b) { return a - b; });
      st.third.sort(function (a, b) { return a - b; });
    }
    pgSyncPanelUI(panel, st);
    showToast((st.mode === 'box' ? 'ボックスに追加しました' : '買い目に追加しました') + '（有効 ' + pgCombos(st).length + ' 点）');
  }
  function rtOddsBodyHtml(st, combos, amt, isRef, popOpts) {
    if (!st || (st.loading && !st.status)) return '<p class="rt-msg">公式オッズを取得中…<small class="rt-msg-note">（初回のみ10秒ほどかかる場合があります）</small></p>';
    if (st.noapi) return '<p class="rt-msg">最新オッズはサーバー接続時に表示されます</p>';
    if (st.status === 'error' || st.error) return '<p class="rt-msg is-err">' + ic('warn') + ' オッズを取得できませんでした。少し時間をおいて再度お試しください</p>';
    var odds = st.odds || {};
    var n = combos.length;
    if (st.status === 'presale') return '<p class="rt-msg is-pre">' + ic('hourglass') + ' オッズ発売前（発売開始後に最新オッズを表示します）</p>';
    if (st.status === 'unavailable') return '<p class="rt-msg">' + ic('hourglass') + ' オッズ未掲載（発売前・中止など）</p>';
    if (!Object.keys(odds).length) return '<p class="rt-msg">' + (st.status === 'closed' ? '確定済み（締切時オッズは取得できませんでした）' : 'オッズ未掲載') + '</p>';
    var closed = st.status === 'closed';
    var lead = closed ? '締切時オッズ' : '最新オッズ';
    var popHtml = (popOpts && popOpts.placement === 'bottom') ? rtPop10Html(odds, popOpts) : '';
    if (!n) return '<p class="rt-msg">買い目を選ぶと' + lead + 'と的中見込を表示します</p>' + popHtml;
    var hits = [];
    combos.forEach(function (c) { var o = num(odds[c]); if (o != null) hits.push({ c: c, o: o }); });
    if (!hits.length) return '<p class="rt-msg">選択中の買い目のオッズはまだ掲載されていません</p>' + popHtml;
    var missing = n - hits.length;
    var amtTxt = isRef ? '（1,000 PGcoin 時の目安）' : ('（1点 ' + fmtInt(amt) + ' PGcoin）');
    // 2026-12-27: オッズ幅・的中時払戻見込みを見出し＋数値の2ブロック縦並びに統一（1点のみ・全点同オッズは単値表示）
    var uHtml = '<span class="rt-u">倍</span>';
    var tldHtml = '<span class="rt-tilde" aria-hidden="true">〜</span>';
    if (n === 1) {
      var h0 = hits[0];
      var pay = Math.round(amt * h0.o);
      return '<div class="rt-blocks rt-one">' +
        '<div class="rt-blk"><span class="rt-k">' + lead + '</span><div class="rt-v"><b class="rt-oddsv">' + fmtOdds(h0.o) + '</b>' + uHtml + '</div></div>' +
        '<div class="rt-blk"><span class="rt-k">的中時払戻見込み</span><div class="rt-v"><b class="rt-pay">' + fmtInt(pay) + '</b><small>PGcoin</small></div></div>' +
        '<em class="rt-amt">' + amtTxt + '</em></div>' + popHtml;
    }
    var os = hits.map(function (x) { return x.o; });
    var mn = Math.min.apply(null, os), mx = Math.max.apply(null, os);
    var pmn = Math.round(amt * mn), pmx = Math.round(amt * mx);
    var oddsVal = (mn === mx)
      ? '<b class="rt-oddsv">' + fmtOdds(mn) + '</b>' + uHtml
      : '<b class="rt-oddsv">' + fmtOdds(mn) + '</b>' + uHtml + tldHtml + '<b class="rt-oddsv">' + fmtOdds(mx) + '</b>' + uHtml;
    var payVal = (pmn === pmx)
      ? '<b class="rt-pay">' + fmtInt(pmn) + '</b><small>PGcoin</small>'
      : '<b class="rt-pay">' + fmtInt(pmn) + '</b>' + tldHtml + '<b class="rt-pay">' + fmtInt(pmx) + '</b><small>PGcoin</small>';
    var h = '<div class="rt-blocks rt-multi">' +
      '<div class="rt-blk"><span class="rt-k">' + lead + '幅</span><div class="rt-v">' + oddsVal + '</div></div>' +
      '<div class="rt-blk"><span class="rt-k">的中時払戻見込み</span><div class="rt-v">' + payVal + '</div></div>' +
      '<em class="rt-amt">' + amtTxt + '</em></div>';
    // 2026-12-27: 「他◯点」の省略を廃止し、全点を12行分の高さのボックス内スクロールで表示（CSS .rt-list）
    if (hits.length > 12) h += '<p class="rt-scrollhint">' + ic('list') + ' 全 ' + hits.length + '点（12行ずつスクロールで全点表示）</p>';
    h += '<div class="rt-list" data-rt-count="' + hits.length + '">';
    hits.forEach(function (x) {
      var pp = String(x.c).split('-');
      h += '<span class="rt-li"><span class="rt-cmb">' + pp.map(function (q) { return '<span class="tb b' + q + '">' + q + '</span>'; }).join('<i>-</i>') + '</span>' +
        '<b class="rt-o">' + fmtOdds(x.o) + '倍</b><em>→ ' + fmtInt(Math.round(amt * x.o)) + '</em></span>';
    });
    h += '</div>';
    if (missing > 0) h += '<p class="rt-msg is-note">' + missing + '点はオッズ未掲載のため表示から除外</p>';
    h += popHtml;
    return h;
  }
  function rtOddsRenderBox(box) {
    if (!box) return;
    var jcd = box.getAttribute('data-jcd');
    var rno = parseInt(box.getAttribute('data-rno'), 10) || 0;
    var which = box.getAttribute('data-rt-odds') || 'form';
    var d = cache[jcd];
    if (!d || !rno) return;
    var st = rtOddsState(d, rno);
    var sel;
    if (which === 'quick') {
      var feat = (d.feat && d.feat.r === rno) ? d.feat : null;
      var tks = feat ? (feat.tickets || []).concat(feat.ana || []) : [];
      sel = { combos: tks.map(String), amt: pgFormState(jcd + '-' + rno).quick, ref: false };
    } else if (which === 'vr') {
      var cmp = (typeof VR !== 'undefined' && VR.comp) ? VR.comp : null;
      sel = { combos: cmp ? vrComboList(cmp) : [], amt: 1000, ref: true };
    } else {
      var pst = pgFormState(jcd + '-' + rno);
      sel = { combos: pgCombos(pst), amt: pgClampAmt(pst.amt), ref: false };
    }
    var popKey = which + '|' + jcd + '-' + rno;
    // 2026-12-27: フォーム/VIP投稿の上位人気10位は買い目テーブルの上の専用スロット（.rt-p10-slot）へ移動。
    //   オッズ欄内の下部表示は厳選5点（quick）のみ。
    var popOpts = (which === 'quick') ? { key: popKey, addable: false, placement: 'bottom' } : null;
    box.innerHTML = rtOddsHeadHtml(st) + '<div class="rt-body">' + rtOddsBodyHtml(st, sel.combos, sel.amt, sel.ref, popOpts) + '</div>';
  }
  function rtOddsSync() {
    Array.prototype.forEach.call(document.querySelectorAll('.rt-odds'), rtOddsRenderBox);
    try { if (typeof CF !== 'undefined' && CF && CF.open) cfRefreshOdds(); } catch (e) {}
    rtP10Sync();
  }
  // バーチャルベットの air タブを開いたときに呼ぶ（airbet パネルのオッズを取得）
  function rtOddsOpenCard(cardEl) {
    if (!cardEl) return;
    var jcd = cardEl.getAttribute('data-jcd');
    var rno = parseInt(cardEl.getAttribute('data-r'), 10) || 0;
    var d = cache[jcd];
    if (d && rno) rtOddsFetch(d, rno, false);
    rtOddsSync();
  }

  // ---------------------------------------------------------------- 確認モーダル（黒×金）＋連打防止ロック
  // 「バーチャルベットする」「厳選5点をバーチャルベットする」「無料チャレンジ」「VIPルーム予想投稿」は
  // 即実行せず、買い目・点数・1点額/合計投資・最新オッズ見込を確認してから確定する。
  var CF = { open: false, onOk: null, returnEl: null, busy: false, kind: '', okLabel: '確定してベット', busyLabel: 'ベット中…', oddsSpec: null };

  function cfEl(id) { return document.getElementById(id); }
  function cfSetBusy(on) {
    CF.busy = !!on;
    var ok = cfEl('cf-ok');
    if (ok) {
      ok.disabled = !!on;
      ok.classList.toggle('is-busy', !!on);
      ok.textContent = on ? (CF.busyLabel || '処理中…') : (CF.okLabel || '確定してベット');
      ok.setAttribute('aria-busy', on ? 'true' : 'false');
    }
    var cancel = cfEl('cf-cancel');
    if (cancel) cancel.disabled = !!on;
    var x = cfEl('cf-close');
    if (x) x.disabled = !!on;
    var pop = cfEl('confirm-modal');
    if (pop) pop.classList.toggle('is-busy', !!on);
  }
  function cfOpen(opts) {
    opts = opts || {};
    var pop = cfEl('confirm-modal');
    if (!pop) { if (opts.onOk) { try { opts.onOk(function () {}); } catch (e) {} } return; }
    CF.open = true;
    CF.onOk = opts.onOk || null;
    CF.returnEl = opts.returnEl || document.activeElement;
    CF.okLabel = opts.okLabel || '確定してベット';
    CF.busyLabel = opts.busyLabel || 'ベット中…';
    CF.kind = opts.kind || 'bet';
    CF.oddsSpec = opts.oddsSpec || null;
    var t = cfEl('cf-title'); if (t) t.textContent = opts.title || 'この内容でベットしますか？';
    var b = cfEl('cf-body'); if (b) b.innerHTML = opts.bodyHtml || '';
    cfSyncChips();
    var kick = cfEl('cf-kicker'); if (kick) kick.textContent = (CF.kind === 'vr') ? 'VIP ROOM FINAL CONFIRM' : (CF.kind === 'free' ? 'FREE PLAY CONFIRM' : 'BET FINAL CONFIRM');
    cfSetBusy(false);
    var mask = cfEl('cf-mask');
    pop.removeAttribute('hidden');
    if (mask) mask.removeAttribute('hidden');
    try { document.documentElement.classList.add('cf-lock'); } catch (e) {}
    var ok = cfEl('cf-ok');
    if (ok) { try { ok.focus({ preventScroll: true }); } catch (e) { try { ok.focus(); } catch (e2) {} } }
  }
  function cfHide() {
    var pop = cfEl('confirm-modal');
    var mask = cfEl('cf-mask');
    if (pop) pop.setAttribute('hidden', '');
    if (mask) mask.setAttribute('hidden', '');
    try { document.documentElement.classList.remove('cf-lock'); } catch (e) {}
    CF.open = false; CF.onOk = null; CF.oddsSpec = null;
    cfSetBusy(false);
    var ret = CF.returnEl; CF.returnEl = null;
    if (ret && ret.focus) { try { ret.focus({ preventScroll: true }); } catch (e) {} }
  }
  function cfClose() {
    var pop = cfEl('confirm-modal');
    if (!pop || pop.hasAttribute('hidden')) return;
    if (CF.busy) return;   // 処理中は閉じない（連打防止）
    cfHide();
  }
  function cfConfirm() {
    if (!CF.open || CF.busy) return;
    var fn = CF.onOk;
    CF.onOk = null;
    cfSetBusy(true);
    if (CF.kind === 'vr') {
      // VIPルーム投稿は非同期。投稿中の表示固定＋disabled で連打を防ぐ。
      if (fn) fn(cfHide); else cfHide();
      return;
    }
    // 発券は同期処理。処理中表示（ベット中…）を一瞬見せてから実行し、完了後に閉じる。
    setTimeout(function () {
      try { if (fn) fn(); } catch (e) {}
      cfHide();
    }, 60);
  }
  function cfCmbsHtml(combos, maxN) {
    var lim = maxN || 16;
    var h = '<div class="cf-cmbs">' + combos.slice(0, lim).map(function (c) {
      var pp = String(c).split('-');
      return '<span class="cf-cmb">' + pp.map(function (x) { return '<span class="tb b' + x + '">' + x + '</span>'; }).join('<i>-</i>') + '</span>';
    }).join('') + (combos.length > lim ? '<span class="cf-more">他 ' + (combos.length - lim) + '点</span>' : '') + '</div>';
    return h;
  }
  function cfOddsHtml(d, rno, combos, amt, isRef) {
    var st = rtOddsState(d, rno);
    var popKey = 'cf|' + (d && d.jcd) + '-' + rno;
    var inner = rtOddsBodyHtml(st, combos, amt, isRef, { key: popKey, addable: false, placement: 'bottom' });
    var upd = (st && st.updated) ? '<span class="cf-odds-upd">' + ic('refresh') + ' ' + esc(st.updated) + ' 更新</span>' : '';
    return '<div class="cf-odds" data-cf-odds="1" data-p10-key="' + esc(popKey) + '"><div class="cf-odds-h"><span>' + ic('trend') + ' 最新オッズ見込</span>' + upd + '</div><div class="cf-odds-b">' + inner + '</div></div>';
  }
  function cfBetBodyHtml(d, rno, mode, combos, amt, total) {
    var race = d.races[rno - 1] || {};
    var modeLabel = mode === 'quick' ? '厳選5点' : (mode === 'chal' ? '無料予想でバーチャルベットチャレンジ' : (mode === 'box' ? '3連単ボックス' : (mode === 'single' ? '3連単シングル' : 'フォーメーション')));
    var h = '<div class="cf-race"><b>' + esc(d.name || '') + ' ' + rno + 'R</b><span>' + esc(race.t || '') + ' 締切 ・ ' + modeLabel + '</span></div>';
    h += '<div class="cf-sec cf-sec-cmb"><div class="cf-k">買い目<span>有効 ' + combos.length + '点</span></div>' + cfCmbsHtml(combos, 24) + '</div>';
    h += '<div class="cf-sec"><div class="cf-k">投資</div><div class="cf-invest"><span>1点 <b>' + fmtInt(amt) + '</b> PGcoin</span><span class="cf-mul" aria-hidden="true">×</span><span><b>' + combos.length + '</b>点</span><span class="cf-eq" aria-hidden="true">＝</span><span class="cf-total">合計 <b>' + fmtInt(total) + '</b> PGcoin</span></div>' +
      '<div class="cf-bal">残高 ' + fmtInt(pg ? pg.balance : 0) + ' → <b>' + fmtInt((pg ? pg.balance : 0) - total) + '</b> PGcoin</div></div>';
    h += cfOddsHtml(d, rno, combos, amt, false);
    return h;
  }
  // 確認モーダル内の最新オッズ見込だけを更新（オッズ取得完了時に rtOddsSync から呼ぶ）
  function cfRefreshOdds() {
    if (!CF.open || !CF.oddsSpec) return;
    var box = document.querySelector('#confirm-modal .cf-odds');
    if (!box) return;
    var sp = CF.oddsSpec;
    var d = cache[sp.jcd];
    if (!d) return;
    box.outerHTML = cfOddsHtml(d, sp.rno, sp.combos || [], sp.amt || 0, !!sp.isRef);
    cfSyncChips();
  }
  // 確認モーダル: 上部の「買い目」チップは下のオッズ一覧（買い目ごとの倍率・的中配当）と同じ内容の重複になるため、
  //   オッズ一覧が出ているときは隠す（オッズ未取得・発売前・エラー時だけ買い目チップを表示する）
  function cfSyncChips() {
    var pop = cfEl('confirm-modal');
    if (!pop) return;
    var hasList = !!pop.querySelector('.cf-odds .rt-list, .cf-odds .rt-one, .cf-odds .rt-multi');
    Array.prototype.forEach.call(pop.querySelectorAll('.cf-sec-cmb'), function (el) { el.hidden = hasList; });
  }

  // ---------------------------------------------------------------- 週間PGcoinランキング + プラチナVIPカード
  // 毎週月曜 0:00 (JST) リセット。今週の獲得PGcoin（今週の純増）で競う TOP100 ランキング。
  // 個人情報ゼロ：ブラウザ生成のランダムUUID・ニックネーム・スコアのみを送信する。
  var RK_CID_KEY = 'pegasus_rank_cid_v1';
  var RK_NICK_KEY = 'pegasus_rank_nick_v1';
  var RK_API = './api/ranking';
  var RK_DEFAULT_NICK = '名無しのVIP';
  var RK_UNSET_LABEL = '未設定（要登録）';
  var RK_SITE = 'https://boat-pegasus.pages.dev/';
  // API 未接続（ローカルプレビュー）時だけ使うサンプル。実ユーザーのデータではありません。
  var RK_SAMPLE = [
    ['ペガサス先輩', 1250000], ['万舟ハンター', 980000], ['シャンパンゴールド', 760000],
    ['イン逃げ職人', 610000], ['差し切り名人', 480000], ['PGcoin長者', 350000],
    ['スタート巧者', 280000], ['ターン職人', 190000], ['荒波ライダー', 120000],
    ['6号艇の逆襲', 85000], ['まくり一閃', 42000], ['ボート見習い', 18000],
    ['風まかせ', 5000], ['ガチ勢', 0], ['ド素人', -12000]
  ];
  // API 未接続（ローカルプレビュー）時だけ使う累計資産ランキングのサンプル
  var RK_SAMPLE_CUM = [
    ['シャンパンゴールド', 3250000], ['ペガサス先輩', 2480000], ['万舟ハンター', 2130000],
    ['イン逃げ職人', 1480000], ['差し切り名人', 1170000], ['PGcoin長者', 860000],
    ['スタート巧者', 630000], ['ターン職人', 410000], ['荒波ライダー', 290000],
    ['6号艇の逆襲', 180000], ['まくり一閃', 95000], ['ボート見習い', 42000],
    ['風まかせ', 12000], ['ガチ勢', 0], ['ド素人', -80000]
  ];
  var RANK = {
    inited: false, available: false, ready: false, source: 'preview',
    weekKey: '', prevWeekKey: '', weekEnd: '',
    current: [], prev: [], me: null, prevMe: null, total: 0,
    cum: [], cumMe: null, cumTotal: 0, board: 'week',
    prevTop10: null, prevMeFinal: null, prevFinal: null, platMode: '',
    view: 'cur', sub: 'rank', loading: false, lastFetch: 0, lastSig: '', savedNick: '',
    notice: 'ランキング準備中', updatedAt: '', noticeMsg: '', err: false, meOpt: false, betSrc: 'normal', q: ''
  };
  var rankSyncTimer = null;

  function rankCid() {
    var c = '';
    try { c = localStorage.getItem(RK_CID_KEY) || ''; } catch (e) {}
    if (!/^[A-Za-z0-9_-]{8,64}$/.test(c)) {
      if (window.crypto && typeof window.crypto.randomUUID === 'function') c = window.crypto.randomUUID();
      else c = 'cid-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 12);
      try { localStorage.setItem(RK_CID_KEY, c); } catch (e) {}
    }
    return c;
  }
  function rankNick() { var n = ''; try { n = localStorage.getItem(RK_NICK_KEY) || ''; } catch (e) {} return n; }
  // 本人が自分でニックネームを登録した状態か（未設定・旧デフォルト「名無しのVIP」のままは未登録扱い）
  function rankNickIsSet(n) {
    var v = (n === undefined) ? rankNick() : n;
    v = v != null ? String(v).trim() : '';
    return !!v && v.toLowerCase() !== RK_DEFAULT_NICK.toLowerCase();
  }
  function rankNickLabel(n) {
    var v = (n === undefined) ? rankNick() : n;
    v = v != null ? String(v).trim() : '';
    return rankNickIsSet(v) ? v : RK_UNSET_LABEL;
  }
  function rankSaveNick(n) {
    try { if (n) localStorage.setItem(RK_NICK_KEY, n); else localStorage.removeItem(RK_NICK_KEY); } catch (e) {}
    topbarNickUpdate();
  }
  // 週間ランキングの順位からVIPランク（1位 DIAMOND／2〜5位 PLATINUM／6〜10位 GOLD／11位〜 VIP）を返す
  function rankTierOfRank(rank) {
    var r = parseInt(rank, 10) || 0;
    // 4段階: 1位=DIAMOND／2〜5位=PLATINUM／6〜10位=GOLD／11位〜=VIP
    if (r === 1) return 'diamond';
    if (r >= 2 && r <= 5) return 'platinum';
    if (r >= 6 && r <= 10) return 'gold';
    return 'vip';
  }
  function rankTierNow() {
    if (RANK && RANK.me && RANK.me.rank) return rankTierOfRank(RANK.me.rank);
    return 'vip';
  }
  // トップヘッダー右上: 会員バッジ（メタリックプレート風ピル＋ランク固有マーク＋会員名。1位=ダイヤ／2〜5位=宝石／6〜10位=王冠／通常=VIP・名前）
  function topbarNickUpdate() {
    var el = document.getElementById('topbar-nick');
    if (!el) return;
    var set = rankNickIsSet();
    var nm = set ? rankNick() : '';
    var tier = rankTierNow();
    var p = el.querySelector('.tbn-p');
    if (p) {
      // 長いランク文言は省き、ランク固有のマーク＋会員名（1位=ダイヤ／2〜5位=宝石／6〜10位=王冠／通常=VIP・）
      if (tier === 'diamond') p.innerHTML = ic('diamond');
      else if (tier === 'platinum') p.innerHTML = ic('gemdot');
      else if (tier === 'gold') p.innerHTML = ic('crown');
      else p.textContent = 'VIP・';
    }
    el.classList.toggle('is-diamond', tier === 'diamond');
    el.classList.toggle('is-platinum', tier === 'platinum');
    el.classList.toggle('is-gold', tier === 'gold');
    el.classList.toggle('is-vip', tier === 'vip');
    var b = document.getElementById('topbar-nick-name');
    if (b) b.textContent = set ? nm : '名前を登録';
    el.classList.toggle('is-unset', !set);
    var lbl = tier === 'diamond' ? 'DIAMOND VIP' : (tier === 'platinum' ? 'PLATINUM VIP' : (tier === 'gold' ? 'GOLD VIP' : 'VIP会員'));
    el.setAttribute('aria-label', set ? ('カード名義 ' + nm + '（' + lbl + '・タップで収支・順位・名前変更へ）') : ('名前を登録する（' + lbl + '・タップでVIPカード・名前登録へ）'));
  }
  function rankDisplayNick(n) { return (n != null && String(n).trim()) ? String(n) : RK_DEFAULT_NICK; }
  function rankWeekKey(dateStr) {
    var p = String(dateStr || '').split('-');
    if (p.length !== 3) return '';
    var d = new Date(Date.UTC(+p[0], +p[1] - 1, +p[2]));
    if (isNaN(d.getTime())) return '';
    var diff = (d.getUTCDay() + 6) % 7;
    d.setUTCDate(d.getUTCDate() - diff);
    return d.toISOString().slice(0, 10);
  }
  function rankAddDays(key, n) {
    var p = String(key).split('-');
    return new Date(Date.UTC(+p[0], +p[1] - 1, +p[2]) + n * 86400000).toISOString().slice(0, 10);
  }
  function rankResetAtMs(weekKey) {
    var p = String(weekKey || rankCurWeekKey()).split('-');
    return Date.UTC(+p[0], +p[1] - 1, +p[2]) - 9 * 3600000 + 7 * 86400000;
  }
  function rankCurWeekKey() { return rankWeekKey(jstNow().date); }

  // 今週の獲得PGcoin（純増）= 今週の払戻＋万舟祝儀＋復活ボーナス − 今週の購入
  function pgWeeklyNet(weekKey) {
    weekKey = weekKey || rankCurWeekKey();
    if (!pg) return 0;
    var net = 0;
    (pg.tickets || []).forEach(function (t) {
      if (rankWeekKey(t.date) !== weekKey) return;
      net -= Number(t.stake) || 0;
      if (t.status === 'settled') net += (Number(t.payout) || 0) + (Number(t.bonus) || 0);
    });
    (pg.revives || []).forEach(function (r) {
      if (rankWeekKey(r.date) !== weekKey) return;
      net += Number(r.amt) || 0;
    });
    Object.keys(pg.vrBonus || {}).forEach(function (k) {
      var b = pg.vrBonus[k];
      if (!b || rankWeekKey(b.date) !== weekKey) return;
      net += Number(b.amt) || 0;
    });
    return Math.round(net);
  }
  function pgWeekActive(weekKey) {
    weekKey = weekKey || rankCurWeekKey();
    if (!pg) return false;
    var hit = false;
    (pg.tickets || []).forEach(function (t) { if (rankWeekKey(t.date) === weekKey) hit = true; });
    (pg.revives || []).forEach(function (r) { if (rankWeekKey(r.date) === weekKey) hit = true; });
    Object.keys(pg.vrBonus || {}).forEach(function (k) { var b = pg.vrBonus[k]; if (b && rankWeekKey(b.date) === weekKey) hit = true; });
    return hit;
  }

  // API を使えるか：Worker が HTML に注入する <meta name="pegasus-rank-api"> がある時だけ。
  // （Worker 未デプロイの静的配信で /api/ranking を叩くと 404 のコンソールエラーになるため、存在確認は行わない）
  function rankApiOn() {
    if (window.__PEGASUS_RANK_API__ === true) return true;
    return !!document.querySelector('meta[name="pegasus-rank-api"]');
  }

  function rankBuildPreview() {
    var cid = rankCid();
    var net = pgWeeklyNet();
    // 未参加（名前未登録＆ベット履歴なし）の初見ユーザーは、プレビューでも自分行を足さず架空の順位を出さない
    var joined = rankNickIsSet() || pgWeekActive() || !!(pg && (pg.tickets || []).length);
    RANK.meOpt = false;
    var rows = RK_SAMPLE.map(function (s, i) {
      return { clientId: 'sample-' + i, nickname: s[0], displayNickname: s[0], weeklyNet: s[1], sample: true, isMe: false, updatedAt: '' };
    });
    if (joined) rows.push({ clientId: cid, nickname: rankNick(), displayNickname: rankDisplayNick(rankNick()), weeklyNet: net, me: true, isMe: true, updatedAt: '' });
    rows.sort(function (a, b) {
      if (b.weeklyNet !== a.weeklyNet) return b.weeklyNet - a.weeklyNet;
      if (a.sample === b.sample) return 0;
      return a.sample ? 1 : -1;
    });
    rows.forEach(function (r, i) { r.rank = i + 1; });
    RANK.current = rows;
    RANK.total = rows.length;
    RANK.me = joined ? (rows.filter(function (r) { return r.clientId === cid; })[0] || null) : null;
    // 累計資産ランキングのプレビュー
    var cum = RK_SAMPLE_CUM.map(function (s, i) {
      return { clientId: 'sample-' + i, nickname: s[0], displayNickname: s[0], cumulativeAssets: s[1], sample: true, isMe: false, updatedAt: '' };
    });
    if (joined) cum.push({ clientId: cid, nickname: rankNick(), displayNickname: rankDisplayNick(rankNick()), cumulativeAssets: pgCumulative(), me: true, isMe: true, updatedAt: '' });
    cum.sort(function (a, b) {
      if (b.cumulativeAssets !== a.cumulativeAssets) return b.cumulativeAssets - a.cumulativeAssets;
      if (a.sample === b.sample) return 0;
      return a.sample ? 1 : -1;
    });
    cum.forEach(function (r, i) { r.rank = i + 1; });
    RANK.cum = cum;
    RANK.cumTotal = cum.length;
    RANK.cumMe = joined ? (cum.filter(function (r) { return r.clientId === cid; })[0] || null) : null;
    if (RANK.source !== 'api') { RANK.prev = []; RANK.prevMe = null; RANK.prevTop10 = null; RANK.prevMeFinal = null; RANK.prevFinal = null; }
    if (RANK.cumMe) RANK.cumMe.inTop100 = true;
  }

  function rankMyTop() {
    var st = rankPlatState();
    if (!st) return null;
    return { rank: st.rank, which: st.mode === 'live' ? 'cur' : 'prev', mode: st.mode, state: st };
  }
  // ---- プラチナ称号の状態（途中経過 LIVE / 週間確定 FINAL）
  var RK_PLAT_TAGS = '#競艇 #ボートレース #競艇予想 #競艇ペガサス #DBペガサス';
  var RK_PLAT_LEAD = '無料のバーチャルベットバトル参戦中👇';
  // 王冠絵文字（U+1F451）はテンプレートの絵文字→SVG置換に巻き込まれないようコードポイントから生成する
  var RK_PLAT_CROWN = String.fromCodePoint(0x1F451);
  function rankLiveTop() {
    var me = RANK.me;
    var mr = me ? Number(me.rank) : NaN;
    if (me && isFinite(mr) && mr >= 1) {
      return { rank: mr, weeklyNet: (me.weeklyNet != null ? Number(me.weeklyNet) : pgWeeklyNet()), tier: rankTierOfRank(mr) };
    }
    return null;
  }
  function rankFinalTop() {
    var cid = rankCid();
    var pfr = RANK.prevMeFinal ? Number(RANK.prevMeFinal.rank) : NaN;
    if (RANK.prevMeFinal && isFinite(pfr) && pfr >= 1 && pfr <= 10) {
      return { rank: pfr, weeklyNet: Number(RANK.prevMeFinal.weeklyNet) || 0, tier: rankTierOfRank(pfr) };
    }
    if (RANK.prevTop10 && RANK.prevTop10.length) {
      var hit = null;
      RANK.prevTop10.forEach(function (e) {
        var er = e ? Number(e.rank) : NaN;
        if (!hit && e && e.isMe && isFinite(er) && er >= 1 && er <= 10) hit = e;
      });
      var hr = hit ? Number(hit.rank) : NaN;
      return hit ? { rank: hr, weeklyNet: Number(hit.weeklyNet) || 0, tier: rankTierOfRank(hr) } : null;
    }
    var pm = RANK.prevMe;
    var pmr = pm ? Number(pm.rank) : NaN;
    if (pm && isFinite(pmr) && pmr >= 1 && pmr <= 10) return { rank: pmr, weeklyNet: Number(pm.weeklyNet) || 0, tier: rankTierOfRank(pmr) };
    return null;
  }
  // VIPカードのランク状態（4段階: diamond=週間1位 / platinum=2〜5位 / gold=6〜10位 / vip=11位〜・未参加）
  //   mode: 'live'（今週の途中経過）／'final'（先週の週間確定）／'vip'
  function rankTierState() {
    var live = rankLiveTop();
    var fin = rankFinalTop();
    var mode = RANK.platMode;
    if (mode === 'final' && !fin) mode = 'live';
    if (mode === 'live' && !live) mode = 'final';
    if (mode !== 'live' && mode !== 'final') mode = live ? 'live' : (fin ? 'final' : 'vip');
    RANK.platMode = mode;
    if (mode === 'live' && live) return { tier: live.tier, rank: live.rank, mode: 'live', weeklyNet: live.weeklyNet, live: live, final: fin, both: !!(live && fin) };
    if (mode === 'final' && fin) return { tier: fin.tier, rank: fin.rank, mode: 'final', weeklyNet: fin.weeklyNet, live: live, final: fin, both: !!(live && fin) };
    return { tier: 'vip', rank: null, mode: 'vip', weeklyNet: pgWeeklyNet(), live: live, final: fin, both: !!(live && fin) };
  }
  // 旧名の互換（プラチナ状態 = tier状態）
  function rankPlatState() { return rankTierState(); }
  var RK_MEDAL_GOLD = String.fromCodePoint(0x1F947);
  function rankPlatShareText(stOrTop) {
    var st = (stOrTop && stOrTop.state) ? stOrTop.state : stOrTop;
    if (!st || !st.tier) st = rankTierState();
    var live = st.mode === 'live';
    var nick = rankNickIsSet() ? rankNick() : RK_DEFAULT_NICK;
    var signed = pgSigned(Number(st.weeklyNet) || 0);
    var tierName = st.tier === 'diamond' ? ('DIAMOND VIP ' + String.fromCodePoint(0x1F48E)) : (st.tier === 'platinum' ? ('PLATINUM VIP ' + RK_PLAT_CROWN) : (st.tier === 'gold' ? ('GOLD VIP ' + RK_MEDAL_GOLD) : 'VIP'));
    var head = st.mode === 'vip' ? '【競艇データバンク ペガサス VIP PEGASUS CARD】' : ('【競艇データバンク ペガサス ' + tierName + '】');
    var line = st.rank
      ? (live ? '今週の週間ランキング 第' + st.rank + '位（LIVE）獲得！' : '先週の週間ランキング 第' + st.rank + '位（FINAL）確定！')
      : '週間1位 DIAMOND VIP・2〜5位 PLATINUM VIP・6〜10位 GOLD VIP を目指して参戦中！';
    var gainLbl = live ? '今週 ' : '先週 ';
    return head + '\n' + line + '\n' +
      'カード名義：' + nick + '｜' + gainLbl + signed + ' ' + PG_EMOJI_COIN + 'PGcoin\n' +
      '累計資産：' + pgSigned(pgCumulative()) + ' ' + PG_EMOJI_COIN + 'PGcoin\n\n' +
      RK_PLAT_LEAD + '\n' + RK_SITE + '\n' + RK_PLAT_TAGS;
  }
  function rankPlatShareUrl(st) {
    return 'https://twitter.com/intent/tweet?text=' + encodeURIComponent(rankPlatShareText(st));
  }
  function rankApplyPlatinum() {
    var card = document.getElementById('vip-card');
    var st = rankTierState();
    var dia = st.tier === 'diamond', plat = st.tier === 'platinum', gold = st.tier === 'gold';
    if (card) {
      card.classList.toggle('is-diamond', dia);
      card.classList.toggle('is-platinum', plat);
      card.classList.toggle('is-gold', gold);
      card.classList.toggle('is-vip', !dia && !plat && !gold);
      // JEWEL 本番有効化: 1位(DIAMOND)・2〜5位(PLATINUM) は宝飾キラキラ枠＋金属ネームプレート(.vipfx-jewel)を自動付与
      var jewel = dia || plat;
      card.classList.toggle('vipfx-jewel', jewel);
      if (jewel) { card.classList.remove('vipfx-a', 'vipfx-b', 'vipfx-c'); }
      else if (!card.classList.contains('vipfx-a') && !card.classList.contains('vipfx-b') && !card.classList.contains('vipfx-c')) { card.classList.add('vipfx-a'); }
      if (card.setAttribute) card.setAttribute('data-vip-tier', st.tier);
      if (st.rank) card.setAttribute('data-plat-mode', st.mode); else card.removeAttribute('data-plat-mode');
    }
    var kick = document.getElementById('vip-kicker');
    if (kick) kick.textContent = dia ? 'DIAMOND VIP PEGASUS CARD' : (plat ? 'PLATINUM VIP PEGASUS CARD' : (gold ? 'GOLD VIP PEGASUS CARD' : 'VIP PEGASUS CARD'));
    var tierLbl = document.getElementById('vc-tier-label');
    if (tierLbl) tierLbl.textContent = dia ? 'DIAMOND' : (plat ? 'PLATINUM' : (gold ? 'GOLD' : 'VIP'));
    var lr = document.getElementById('vip-live-rank');
    if (lr) {
      lr.textContent = st.rank ? ((st.mode === 'live' ? 'LIVE RANK #' : 'FINAL RANK #') + st.rank) : 'LIVE RANK —';
      lr.className = 'vc-rank' + (dia ? ' is-diam' : (plat ? ' is-plat' : (gold ? ' is-gold' : '')));
    }
    var nickSet = rankNickIsSet();
    var nickNow = rankNick();
    var hn = document.getElementById('vip-holder-name');
    if (hn) {
      hn.textContent = nickSet ? nickNow : RK_UNSET_LABEL;
      hn.classList.toggle('is-unset', !nickSet);
      var hb = hn.closest ? hn.closest('.vc-holder') : null;
      if (hb) hb.classList.toggle('is-unset', !nickSet);
    }
    fitVipLeftText();
    var eb = document.getElementById('vip-nick-edit');
    if (eb) {
      eb.textContent = nickSet ? '名前を変更' : '名前を登録';
      eb.classList.toggle('is-unset', !nickSet);
      eb.setAttribute('aria-label', nickSet ? 'カード名義（ニックネーム）を変更' : 'カード名義（ニックネーム）を登録（未登録）');
    }
    var shb = document.getElementById('vip-card-share');
    if (shb) shb.setAttribute('aria-label', (dia ? 'ダイヤモンドVIPカード' : (plat ? 'プラチナVIPカード' : (gold ? 'ゴールドVIPカード' : 'VIPカード'))) + 'を画像付きで𝕏にシェア');
    var mn = document.getElementById('my-nick');
    if (mn) { mn.textContent = nickSet ? nickNow : RK_UNSET_LABEL; mn.classList.toggle('is-unset', !nickSet); }
    var mps = document.getElementById('my-plat-share');
    if (mps) {
      if (dia || plat || gold) mps.removeAttribute('hidden'); else mps.setAttribute('hidden', '');
      var mpsTx = mps.querySelector ? mps.lastChild : null;
      if (mpsTx && mpsTx.nodeType === 3) mpsTx.textContent = dia ? 'ダイヤモンドカードを画像でシェア' : (plat ? 'プラチナカードを画像でシェア' : 'ゴールドカードを画像でシェア');
    }
    topbarNickUpdate();
  }

  // ---------------------------------------------------------------- プラチナVIPカード画像（Canvas PNG）＋𝕏シェア
  var PLAT_IMG_SRC = './assets/pegasus_icon_128.png';
  var platImgCache = { img: null, failed: false };
  var platCard = { open: false, state: null, canvas: null, blob: null, file: null, dataUrl: '', text: '', token: 0, returnEl: null };
  var PLAT_FONT_SANS = '"Hiragino Sans","Hiragino Kaku Gothic ProN","Yu Gothic","Noto Sans JP","Noto Sans CJK JP","Noto Sans CJK KR","IPAGothic",sans-serif';
  var PLAT_FONT_SERIF = '"Hiragino Mincho ProN","Yu Mincho","Noto Serif JP","Noto Serif CJK JP","Noto Serif CJK KR",serif';
  var PLAT_FONT_NUM = 'Georgia,"Times New Roman",serif';

  function platLoadEmblem() {
    if (platImgCache.img) return Promise.resolve(platImgCache.img);
    if (platImgCache.failed) return Promise.resolve(null);
    return new Promise(function (resolve) {
      var im = new Image();
      im.onload = function () { platImgCache.img = im; resolve(im); };
      im.onerror = function () { platImgCache.failed = true; resolve(null); };
      im.src = PLAT_IMG_SRC;
    });
  }
  function platRoundRect(ctx, x, y, w, h, r) {
    var rr = Math.min(r, w / 2, h / 2);
    ctx.beginPath();
    ctx.moveTo(x + rr, y);
    ctx.lineTo(x + w - rr, y);
    ctx.arcTo(x + w, y, x + w, y + rr, rr);
    ctx.lineTo(x + w, y + h - rr);
    ctx.arcTo(x + w, y + h, x + w - rr, y + h, rr);
    ctx.lineTo(x + rr, y + h);
    ctx.arcTo(x, y + h, x, y + h - rr, rr);
    ctx.lineTo(x, y + rr);
    ctx.arcTo(x, y, x + rr, y, rr);
    ctx.closePath();
  }
  function platFitFont(ctx, text, maxW, fontFn, start, min) {
    var size = start;
    while (size > min) {
      ctx.font = fontFn(size);
      if (ctx.measureText(text).width <= maxW) break;
      size -= 2;
    }
    ctx.font = fontFn(size);
    return size;
  }
  var PLAT_THEME = 'a'; // VIPカード画像テーマ（'a' ライン彫り透かし／'b' 大エンブレム＋シャンパン光沢＋ベゼル／'c' ギョーシェ＋王冠）
  var PLAT_WM_SRC = './assets/pegasus_wm_crisp.png';
  var platWmCache = { img: null, failed: false };
  function platLoadWm() {
    if (platWmCache.img) return Promise.resolve(platWmCache.img);
    if (platWmCache.failed) return Promise.resolve(null);
    return new Promise(function (resolve) {
      var im = new Image();
      im.onload = function () { platWmCache.img = im; resolve(im); };
      im.onerror = function () { platWmCache.failed = true; resolve(null); };
      im.src = PLAT_WM_SRC;
    });
  }
  var platTintCache = {};
  function platTintWm(wm, color) {
    var key = color + '|' + wm.width + 'x' + wm.height;
    if (platTintCache[key]) return platTintCache[key];
    var oc = document.createElement('canvas');
    oc.width = wm.width; oc.height = wm.height;
    var o = oc.getContext('2d');
    o.drawImage(wm, 0, 0);
    o.globalCompositeOperation = 'source-in';
    o.fillStyle = color;
    o.fillRect(0, 0, oc.width, oc.height);
    platTintCache[key] = oc;
    return oc;
  }
  function platGoldGradient(ctx, yTop, yBot, tier) {
    var g = ctx.createLinearGradient(0, yTop, 0, yBot);
    if (tier === 'platinum') {
      g.addColorStop(0, '#8C5E08'); g.addColorStop(.16, '#6E4700'); g.addColorStop(.38, '#A67514'); g.addColorStop(.56, '#4A2D00'); g.addColorStop(.74, '#8C5E08'); g.addColorStop(1, '#5E3C00');
    } else if (tier === 'gold') {
      g.addColorStop(0, '#fffbe0'); g.addColorStop(.15, '#c98a0c'); g.addColorStop(.38, '#5a3200'); g.addColorStop(.54, '#a06600'); g.addColorStop(.72, '#432600'); g.addColorStop(1, '#d99a16');
    } else if (tier === 'diamond') {
      g.addColorStop(0, '#fffbe0'); g.addColorStop(.2, '#ffe9a0'); g.addColorStop(.44, '#f5d77f'); g.addColorStop(.62, '#d4a93c'); g.addColorStop(.82, '#fff0b8'); g.addColorStop(1, '#c99b2c');
    } else {
      g.addColorStop(0, '#fff9dc'); g.addColorStop(.2, '#ffe9a0'); g.addColorStop(.42, '#f5d77f'); g.addColorStop(.6, '#d4a93c'); g.addColorStop(.8, '#f9e7ad'); g.addColorStop(1, '#c99b2c');
    }
    return g;
  }
  function platGoldTextShadow(ctx, tier) {
    if (tier === 'platinum') { ctx.shadowColor = 'rgba(58,36,0,.9)'; ctx.shadowBlur = 2; ctx.shadowOffsetX = 0; ctx.shadowOffsetY = 2; }
    else if (tier === 'gold') { ctx.shadowColor = 'rgba(255,255,255,.9)'; ctx.shadowBlur = 2; ctx.shadowOffsetX = 0; ctx.shadowOffsetY = 2; }
    else if (tier === 'diamond') { ctx.shadowColor = 'rgba(6,12,36,.85)'; ctx.shadowBlur = 6; ctx.shadowOffsetX = 0; ctx.shadowOffsetY = 3; }
    else { ctx.shadowColor = 'rgba(0,0,0,.55)'; ctx.shadowBlur = 5; ctx.shadowOffsetX = 0; ctx.shadowOffsetY = 2; }
  }
  function platDrawChip(ctx, x, y, w, h) {
    ctx.save();
    // 立体ベゼル（落ち影＋光沢ハイライト）
    ctx.shadowColor = 'rgba(0,0,0,.55)'; ctx.shadowBlur = 12; ctx.shadowOffsetY = 5;
    platRoundRect(ctx, x, y, w, h, 14);
    var g = ctx.createLinearGradient(x, y, x + w, y + h);
    g.addColorStop(0, '#fff8d8'); g.addColorStop(.2, '#f2d275'); g.addColorStop(.46, '#b9882a'); g.addColorStop(.7, '#ebc45e'); g.addColorStop(1, '#8c6415');
    ctx.fillStyle = g; ctx.fill();
    ctx.shadowColor = 'transparent'; ctx.shadowBlur = 0; ctx.shadowOffsetY = 0;
    // 面取り
    platRoundRect(ctx, x + 1.5, y + 1.5, w - 3, h - 3, 12.5); ctx.strokeStyle = 'rgba(255,252,235,.85)'; ctx.lineWidth = 2; ctx.stroke();
    platRoundRect(ctx, x + 2.5, y + 2.5, w - 5, h - 5, 12); ctx.strokeStyle = 'rgba(92,62,10,.75)'; ctx.lineWidth = 1.6; ctx.stroke();
    // 接触パターン
    ctx.strokeStyle = 'rgba(92,62,10,.62)'; ctx.lineWidth = 2.2;
    ctx.beginPath();
    ctx.moveTo(x + w * .34, y + h * .1); ctx.lineTo(x + w * .34, y + h * .9);
    ctx.moveTo(x + w * .64, y + h * .1); ctx.lineTo(x + w * .64, y + h * .9);
    ctx.moveTo(x + w * .09, y + h * .36); ctx.lineTo(x + w * .91, y + h * .36);
    ctx.moveTo(x + w * .09, y + h * .64); ctx.lineTo(x + w * .91, y + h * .64);
    ctx.stroke();
    platRoundRect(ctx, x + w * .38, y + h * .27, w * .24, h * .46, 6);
    ctx.fillStyle = 'rgba(255,248,220,.62)'; ctx.fill(); ctx.stroke();
    // 斜めの照り
    ctx.save();
    platRoundRect(ctx, x, y, w, h, 14); ctx.clip();
    var hi = ctx.createLinearGradient(x, y, x + w * .7, y + h);
    hi.addColorStop(0, 'rgba(255,255,255,.55)'); hi.addColorStop(.42, 'rgba(255,255,255,.08)'); hi.addColorStop(.6, 'rgba(255,255,255,0)');
    ctx.fillStyle = hi; ctx.fillRect(x, y, w, h);
    ctx.restore();
    ctx.restore();
  }
  function platDrawEmblem(ctx, cx, cy, r, img, tier) {
    ctx.save();
    ctx.shadowColor = 'rgba(0,0,0,.55)'; ctx.shadowBlur = 14; ctx.shadowOffsetY = 4;
    ctx.beginPath(); ctx.arc(cx, cy, r + 5, 0, Math.PI * 2);
    var ring = ctx.createLinearGradient(cx - r, cy - r, cx + r, cy + r);
    ring.addColorStop(0, '#fff6cf'); ring.addColorStop(.35, '#e2bd55'); ring.addColorStop(.65, '#8a6a18'); ring.addColorStop(1, '#f7e7b0');
    ctx.fillStyle = ring; ctx.fill();
    ctx.shadowColor = 'transparent'; ctx.shadowBlur = 0; ctx.shadowOffsetY = 0;
    ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2);
    ctx.save();
    ctx.clip();
    if (img) {
      ctx.fillStyle = '#0b0b0c';
      ctx.fillRect(cx - r, cy - r, r * 2, r * 2);
      try { ctx.drawImage(img, cx - r, cy - r, r * 2, r * 2); } catch (e) {}
    } else {
      var bg = ctx.createRadialGradient(cx - r * .3, cy - r * .4, r * .1, cx, cy, r);
      bg.addColorStop(0, '#3a3f4a'); bg.addColorStop(.55, '#15171c'); bg.addColorStop(1, '#07080a');
      ctx.fillStyle = bg; ctx.fillRect(cx - r, cy - r, r * 2, r * 2);
      ctx.fillStyle = '#f5d77f';
      ctx.beginPath();
      ctx.moveTo(cx - r * .52, cy + r * .12);
      ctx.quadraticCurveTo(cx - r * .18, cy - r * .5, cx + r * .5, cy - r * .42);
      ctx.quadraticCurveTo(cx + r * .16, cy - r * .18, cx + r * .24, cy + r * .06);
      ctx.quadraticCurveTo(cx - r * .06, cy, cx - r * .12, cy + r * .34);
      ctx.quadraticCurveTo(cx - r * .3, cy + r * .16, cx - r * .52, cy + r * .12);
      ctx.closePath(); ctx.fill();
      ctx.strokeStyle = '#ffeeb4'; ctx.lineWidth = Math.max(2, r * .06);
      ctx.beginPath(); ctx.arc(cx + r * .2, cy + r * .28, r * .26, 0, Math.PI * 2); ctx.stroke();
      ctx.fillStyle = '#f5d77f'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.font = '800 ' + Math.round(r * .34) + 'px ' + PLAT_FONT_NUM;
      ctx.fillText('P', cx + r * .2, cy + r * .3);
    }
    ctx.restore();
    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, Math.PI * 2);
    var gloss = ctx.createLinearGradient(cx - r, cy - r, cx + r * .3, cy + r * .3);
    gloss.addColorStop(0, 'rgba(255,255,255,.42)'); gloss.addColorStop(.45, 'rgba(255,255,255,0)');
    ctx.fillStyle = gloss; ctx.fill();
    // 内側リング
    ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2);
    ctx.strokeStyle = tier === 'platinum' || tier === 'gold' ? 'rgba(132,96,22,.75)' : 'rgba(255,246,207,.72)';
    ctx.lineWidth = 2; ctx.stroke();
    ctx.restore();
  }
  function platDrawCrown(ctx, x, y, s, tier) {
    // x,y = 王冠の左下（ベースライン）。幅 s の王冠＋台座を描く
    ctx.save();
    var g = platGoldGradient(ctx, y - s * .9, y + s * .1, tier);
    ctx.fillStyle = g;
    var w = s, h = s * 0.72;
    ctx.beginPath();
    ctx.moveTo(x, y - s * 0.08);
    ctx.lineTo(x - 1, y - s * 0.08 - h * 0.78);
    ctx.lineTo(x + w * 0.26, y - s * 0.08 - h * 0.36);
    ctx.lineTo(x + w * 0.5, y - s * 0.08 - h);
    ctx.lineTo(x + w * 0.74, y - s * 0.08 - h * 0.36);
    ctx.lineTo(x + w + 1, y - s * 0.08 - h * 0.78);
    ctx.lineTo(x + w, y - s * 0.08);
    ctx.closePath(); ctx.fill();
    platRoundRect(ctx, x, y, w, Math.max(3, s * 0.11), 2); ctx.fill();
    // 宝石
    ctx.beginPath(); ctx.arc(x + w * 0.5, y - s * 0.08 - h * 0.12, s * 0.07, 0, Math.PI * 2); ctx.fill();
    ctx.restore();
  }
  function platDrawGuilloche(ctx, W, H, col) {
    ctx.save();
    platRoundRect(ctx, 18, 18, W - 36, H - 36, 28); ctx.clip();
    ctx.lineWidth = 1.3;
    ctx.strokeStyle = col;
    var cs = [[0, H], [W, 0], [W, H], [0, 0]];
    for (var k = 0; k < 4; k++) {
      for (var r = 16; r < 250; r += 13) {
        ctx.globalAlpha = 0.5 * (1 - r / 265);
        ctx.beginPath(); ctx.arc(cs[k][0], cs[k][1], r, 0, Math.PI * 2); ctx.stroke();
      }
    }
    ctx.restore();
  }
  function platDrawFrame(ctx, W, H, tier, theme) {
    var thick = theme === 'b' ? 10 : 7;
    // 外側：重厚メタリックゴールド
    var g = ctx.createLinearGradient(0, 0, W, H);
    g.addColorStop(0, '#fffbe6'); g.addColorStop(.1, '#e9c968'); g.addColorStop(.24, '#a1721a'); g.addColorStop(.38, '#f8e4a2');
    g.addColorStop(.52, '#c79e34'); g.addColorStop(.66, '#fff3c4'); g.addColorStop(.8, '#a67c1c'); g.addColorStop(.92, '#f0d070'); g.addColorStop(1, '#8a6414');
    ctx.save();
    ctx.shadowColor = 'rgba(0,0,0,.6)'; ctx.shadowBlur = 18; ctx.shadowOffsetY = 6;
    platRoundRect(ctx, 14, 14, W - 28, H - 28, 32); ctx.strokeStyle = g; ctx.lineWidth = thick; ctx.stroke();
    ctx.restore();
    // 外側の上辺ハイライト／下辺の陰
    platRoundRect(ctx, 14, 14, W - 28, H - 28, 32);
    var hi = ctx.createLinearGradient(0, 0, 0, H);
    hi.addColorStop(0, 'rgba(255,253,235,.55)'); hi.addColorStop(.45, 'rgba(255,255,255,0)'); hi.addColorStop(1, 'rgba(60,38,0,.35)');
    ctx.strokeStyle = hi; ctx.lineWidth = thick * 0.42; ctx.stroke();
    // 内側：極細ゴールドヘアライン（2重目）
    var hc = tier === 'diamond' ? 'rgba(226,240,255,.68)' : (tier === 'platinum' ? 'rgba(132,96,22,.66)' : (tier === 'gold' ? 'rgba(112,76,8,.66)' : 'rgba(250,228,160,.64)'));
    var h0 = theme === 'b' ? 28 : 25;
    platRoundRect(ctx, h0, h0, W - h0 * 2, H - h0 * 2, theme === 'b' ? 20 : 22);
    ctx.strokeStyle = hc; ctx.lineWidth = theme === 'b' ? 2.4 : 1.5; ctx.stroke();
    platRoundRect(ctx, h0 + 3, h0 + 3, W - (h0 + 3) * 2, H - (h0 + 3) * 2, 19);
    ctx.strokeStyle = 'rgba(40,26,0,.34)'; ctx.lineWidth = 1; ctx.stroke();
  }
  function platDrawCorners(ctx, W, H, tier, theme) {
    var c1 = tier === 'diamond' ? '#EAF5FF' : ((tier === 'platinum' || tier === 'gold') ? '#9a6c10' : '#FFF6D2');
    var c2 = tier === 'diamond' ? '#F2D27A' : ((tier === 'platinum' || tier === 'gold') ? '#7a5404' : '#E2BD55');
    var m = 30, L = 34;
    function corner(ox, oy, sx, sy) {
      ctx.save();
      ctx.translate(ox, oy); ctx.scale(sx, sy);
      ctx.strokeStyle = c2; ctx.lineWidth = 2.4; ctx.lineCap = 'round';
      ctx.beginPath(); ctx.moveTo(0, L); ctx.lineTo(0, 0); ctx.lineTo(L, 0); ctx.stroke();
      ctx.strokeStyle = c1; ctx.lineWidth = 1.1;
      ctx.beginPath(); ctx.moveTo(5, L - 6); ctx.lineTo(5, 5); ctx.lineTo(L - 6, 5); ctx.stroke();
      ctx.fillStyle = c1;
      ctx.beginPath(); ctx.moveTo(4.5, -0.5); ctx.lineTo(8.5, 3.5); ctx.lineTo(4.5, 7.5); ctx.lineTo(0.5, 3.5); ctx.closePath(); ctx.fill();
      ctx.restore();
    }
    corner(m, m, 1, 1);
    corner(W - m, m, -1, 1);
    corner(m, H - m, 1, -1);
    corner(W - m, H - m, -1, -1);
  }
  // ---------------------------------------------------------------- JEWEL仕様 Canvasヘルパー
  // 本番カード（.vipfx-jewel）と同じモチーフ: 四隅ダイヤカット宝石＆唐草、枠キラ✦＆宝石スタッズ、
  // 立体ヘアライン金属ネームプレート（四隅リベット）、くっきりペガサス透かし。
  function platJstar(ctx, cx, cy, r) {
    var k1 = 0.16, k2 = 0.42;
    ctx.beginPath();
    ctx.moveTo(cx, cy - r);
    ctx.bezierCurveTo(cx + r * k1, cy - r * k2, cx + r * k2, cy - r * k1, cx + r, cy);
    ctx.bezierCurveTo(cx + r * k2, cy + r * k1, cx + r * k1, cy + r * k2, cx, cy + r);
    ctx.bezierCurveTo(cx - r * k1, cy + r * k2, cx - r * k2, cy + r * k1, cx - r, cy);
    ctx.bezierCurveTo(cx - r * k2, cy - r * k1, cx - r * k1, cy - r * k2, cx, cy - r);
    ctx.closePath();
  }
  function platJewelTone(tier) {
    if (tier === 'diamond') return { gd: ['#fffbe8', '#f9e4a0', '#c9972e', '#ffeaa8', '#a1721a'], gem: ['#ffffff', '#e6f4ff', '#a9cbf2', '#ffeeb0', '#c9972e'], star: '#ffffff', stud: ['#ffffff', '#e6f4ff', '#9cc6ee', '#3c5f8c'], glow: 'rgba(190,225,255,.85)' };
    if (tier === 'platinum') return { gd: ['#ffffff', '#eef2f8', '#b7a05e', '#fff6da', '#8c7a46'], gem: ['#ffffff', '#f5f9ff', '#c3cfe0', '#ffeeb0', '#9a7a2a'], star: '#fffdf2', stud: ['#ffffff', '#e8edf4', '#b9c2d0', '#5d6878'], glow: 'rgba(255,240,190,.8)' };
    if (tier === 'gold') return { gd: ['#fffbe0', '#f5dc84', '#c48f1e', '#fff3c4', '#9a6a10'], gem: ['#ffffff', '#fff8d8', '#f0cf6c', '#fffbe6', '#c9972e'], star: '#fffef0', stud: ['#fffbe0', '#f5dc84', '#c48f1e', '#6a4a08'], glow: 'rgba(255,236,160,.85)' };
    return { gd: ['#fffbe8', '#f9e4a0', '#c9972e', '#ffeaa8', '#a1721a'], gem: ['#ffffff', '#fdf2c4', '#e2bd55', '#fff8dc', '#8a6414'], star: '#fff8dc', stud: ['#fffbe8', '#f0cf72', '#c9972e', '#6b4a0e'], glow: 'rgba(255,236,160,.8)' };
  }
  function platPlateStyle(tier) {
    if (tier === 'diamond') return {
      stops: [[0, '#3b4a78'], [.26, '#141d3e'], [.48, '#25325c'], [.72, '#0b1128'], [1, '#1c2748']],
      hl1: 'rgba(220,235,255,.10)', hl2: 'rgba(0,0,0,.22)', topHi: 'rgba(255,255,255,.22)',
      border: 'rgba(245,215,127,.88)', borderIn: 'rgba(255,246,214,.22)',
      riv: ['#fffbe8', '#f0cf72', '#8a6414', '#3a2a08'],
      lbl: '#a9c4e8', name: '#f4f9ff', cno: '#e8f2ff', since: '#9fb9df', line: 'rgba(170,200,255,.35)'
    };
    if (tier === 'platinum') return {
      stops: [[0, '#ffffff'], [.22, '#dfe5ee'], [.44, '#b9c2d0'], [.60, '#f7f9fc'], [.82, '#aeb8c8'], [1, '#e9edf4']],
      hl1: 'rgba(255,255,255,.55)', hl2: 'rgba(90,104,126,.14)', topHi: 'rgba(255,255,255,.6)',
      border: 'rgba(255,246,214,.96)', borderIn: 'rgba(255,255,255,.7)',
      riv: ['#ffffff', '#cfd6e2', '#5d6878', '#232a36'],
      lbl: '#3f4a5c', name: '#14161a', cno: '#1b2230', since: '#4a5566', line: 'rgba(90,104,126,.35)'
    };
    if (tier === 'gold') return {
      stops: [[0, '#fff8d4'], [.20, '#f0cf6c'], [.44, '#c48f1e'], [.60, '#fbe9a6'], [.82, '#d4a62f'], [1, '#f5dc84']],
      hl1: 'rgba(255,255,255,.5)', hl2: 'rgba(120,80,10,.16)', topHi: 'rgba(255,255,255,.55)',
      border: 'rgba(255,246,214,.95)', borderIn: 'rgba(255,255,255,.55)',
      riv: ['#fffbe0', '#f0cf6c', '#8a5c10', '#3a2604'],
      lbl: '#5a3c00', name: '#2a1f02', cno: '#2a1f02', since: '#5a3c00', line: 'rgba(120,80,10,.35)'
    };
    return {
      stops: [[0, '#2f2714'], [.24, '#17130b'], [.5, '#241d0e'], [.76, '#0c0a06'], [1, '#1f1a0d']],
      hl1: 'rgba(245,215,127,.09)', hl2: 'rgba(0,0,0,.3)', topHi: 'rgba(255,240,190,.2)',
      border: 'rgba(245,215,127,.8)', borderIn: 'rgba(255,246,214,.18)',
      riv: ['#fff3c4', '#e2bd55', '#7a5404', '#33240a'],
      lbl: '#C9B98A', name: '#F7E6AE', cno: '#FFF0B8', since: '#C9B98A', line: 'rgba(245,215,127,.3)'
    };
  }
  function platCornerJewel(ctx, ox, oy, sx, sy, scale, tone) {
    ctx.save();
    ctx.translate(ox, oy);
    ctx.scale(sx * scale, sy * scale);
    var gd = ctx.createLinearGradient(0, 0, 46, 46);
    gd.addColorStop(0, tone.gd[0]); gd.addColorStop(.28, tone.gd[1]); gd.addColorStop(.52, tone.gd[2]); gd.addColorStop(.74, tone.gd[3]); gd.addColorStop(1, tone.gd[4]);
    ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    // 外側の角丸アーク＋内側の白ハイライン
    ctx.strokeStyle = gd; ctx.lineWidth = 2.4;
    ctx.beginPath(); ctx.moveTo(2, 45); ctx.lineTo(2, 17.5); ctx.arc(17.5, 17.5, 15.5, Math.PI, Math.PI * 1.5, false); ctx.lineTo(45, 2); ctx.stroke();
    ctx.strokeStyle = 'rgba(255,248,220,.8)'; ctx.lineWidth = .85;
    ctx.beginPath(); ctx.moveTo(5.6, 41.4); ctx.lineTo(5.6, 18.5); ctx.arc(18.5, 18.5, 12.9, Math.PI, Math.PI * 1.5, false); ctx.lineTo(41.4, 5.6); ctx.stroke();
    // 唐草フィグリー: 渦2本＋葉2枚
    ctx.strokeStyle = gd; ctx.lineWidth = 1.3;
    ctx.beginPath(); ctx.moveTo(16.5, 3.4); ctx.bezierCurveTo(20.5, 1.6, 24.6, 2.2, 26.8, 4.8); ctx.bezierCurveTo(28.2, 6.5, 27, 9.2, 24.6, 9); ctx.bezierCurveTo(22.9, 8.8, 22.4, 7, 23.8, 6.2); ctx.bezierCurveTo(24.8, 5.6, 25.9, 6.3, 25.7, 7.4); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(3.4, 16.5); ctx.bezierCurveTo(1.6, 20.5, 2.2, 24.6, 4.8, 26.8); ctx.bezierCurveTo(6.5, 28.2, 9.2, 27, 9, 24.6); ctx.bezierCurveTo(8.8, 22.9, 7, 22.4, 6.2, 23.8); ctx.bezierCurveTo(5.6, 24.8, 6.3, 25.9, 7.4, 25.7); ctx.stroke();
    ctx.fillStyle = gd;
    ctx.beginPath(); ctx.moveTo(28.6, 4); ctx.bezierCurveTo(30.5, 3.5, 32.4, 4.1, 33.6, 5.5); ctx.bezierCurveTo(31.8, 5.9, 30.3, 6.8, 29.2, 8.2); ctx.bezierCurveTo(28.5, 6.9, 28.3, 5.4, 28.6, 4); ctx.closePath(); ctx.fill();
    ctx.beginPath(); ctx.moveTo(4, 28.6); ctx.bezierCurveTo(3.5, 30.5, 4.1, 32.4, 5.5, 33.6); ctx.bezierCurveTo(5.9, 31.8, 6.8, 30.3, 8.2, 29.2); ctx.bezierCurveTo(6.9, 28.5, 5.4, 28.3, 4, 28.6); ctx.closePath(); ctx.fill();
    // 8角カットのダイヤ宝石
    ctx.save();
    ctx.translate(12.2, 12.2);
    var rg = ctx.createRadialGradient(-2.2, -2.2, .5, 0, 0, 7.4);
    rg.addColorStop(0, tone.gem[0]); rg.addColorStop(.32, tone.gem[1]); rg.addColorStop(.6, tone.gem[2]); rg.addColorStop(.82, tone.gem[3]); rg.addColorStop(1, tone.gem[4]);
    var pts = [[0, -6.4], [4.5, -4.5], [6.4, 0], [4.5, 4.5], [0, 6.4], [-4.5, 4.5], [-6.4, 0], [-4.5, -4.5]];
    ctx.beginPath();
    for (var i = 0; i < pts.length; i++) { if (i === 0) ctx.moveTo(pts[i][0], pts[i][1]); else ctx.lineTo(pts[i][0], pts[i][1]); }
    ctx.closePath(); ctx.fillStyle = rg; ctx.fill();
    ctx.strokeStyle = '#fffbe6'; ctx.lineWidth = .9; ctx.stroke();
    ctx.fillStyle = 'rgba(255,255,255,.85)';
    ctx.beginPath(); ctx.moveTo(0, -2.9); ctx.lineTo(2.05, -2.05); ctx.lineTo(2.9, 0); ctx.lineTo(2.05, 2.05); ctx.lineTo(0, 2.9); ctx.lineTo(-2.05, 2.05); ctx.lineTo(-2.9, 0); ctx.lineTo(-2.05, -2.05); ctx.closePath(); ctx.fill();
    ctx.strokeStyle = 'rgba(255,255,255,.82)'; ctx.lineWidth = .5;
    ctx.beginPath(); ctx.moveTo(0, -6.4); ctx.lineTo(0, -2.9); ctx.moveTo(4.5, -4.5); ctx.lineTo(2.05, -2.05); ctx.moveTo(6.4, 0); ctx.lineTo(2.9, 0); ctx.moveTo(4.5, 4.5); ctx.lineTo(2.05, 2.05); ctx.moveTo(0, 6.4); ctx.lineTo(0, 2.9); ctx.moveTo(-4.5, 4.5); ctx.lineTo(-2.05, 2.05); ctx.moveTo(-6.4, 0); ctx.lineTo(-2.9, 0); ctx.moveTo(-4.5, -4.5); ctx.lineTo(-2.05, -2.05); ctx.stroke();
    ctx.fillStyle = 'rgba(255,255,255,.4)'; ctx.beginPath(); ctx.moveTo(0, -6.4); ctx.lineTo(2.9, 0); ctx.lineTo(0, 0); ctx.closePath(); ctx.fill();
    ctx.restore();
    // 宝石の脇の小さな✦
    ctx.fillStyle = tone.star;
    platJstar(ctx, 20.5, 4.8, 2.0); ctx.fill();
    platJstar(ctx, 4.8, 20.5, 2.0); ctx.fill();
    ctx.restore();
  }
  function platJewelFrame(ctx, W, H, tier) {
    var tone = platJewelTone(tier);
    var dia = tier === 'diamond';
    var m0 = dia ? 20 : 23;
    // 外枠（ダイヤは虹色プリズム調／他はゴールド）
    var fg = ctx.createLinearGradient(0, 0, W, H);
    if (dia) {
      [['#ffffff', 0], ['#cfe9ff', .12], ['#ffe9a8', .26], ['#d4b24a', .40], ['#e8f4ff', .54], ['#f5d77f', .68], ['#bcd9f8', .82], ['#fff6d0', 1]].forEach(function (c) { fg.addColorStop(c[1], c[0]); });
    } else {
      [['#fffbe6', 0], ['#e9c968', .14], ['#a1721a', .30], ['#f8e4a2', .46], ['#c79e34', .62], ['#fff3c4', .78], ['#a67c1c', .9], ['#f0d070', 1]].forEach(function (c) { fg.addColorStop(c[1], c[0]); });
    }
    ctx.save();
    ctx.shadowColor = dia ? 'rgba(160,205,255,.55)' : 'rgba(255,220,140,.5)';
    ctx.shadowBlur = 16;
    ctx.strokeStyle = fg; ctx.lineWidth = 4.2;
    platRoundRect(ctx, m0, m0, W - m0 * 2, H - m0 * 2, 24); ctx.stroke();
    ctx.restore();
    // 内側の二重ライン
    ctx.strokeStyle = 'rgba(255,246,214,.55)'; ctx.lineWidth = 1.1;
    platRoundRect(ctx, m0 + 6, m0 + 6, W - (m0 + 6) * 2, H - (m0 + 6) * 2, 19); ctx.stroke();
    ctx.strokeStyle = 'rgba(40,26,0,.42)'; ctx.lineWidth = 1;
    platRoundRect(ctx, m0 + 8.6, m0 + 8.6, W - (m0 + 8.6) * 2, H - (m0 + 8.6) * 2, 17); ctx.stroke();
    // 四隅のダイヤカット宝石＆唐草（46単位 → 約150px）
    var sc = 3.3;
    platCornerJewel(ctx, m0 - 5, m0 - 5, 1, 1, sc, tone);
    platCornerJewel(ctx, W - m0 + 5, m0 - 5, -1, 1, sc, tone);
    platCornerJewel(ctx, m0 - 5, H - m0 + 5, 1, -1, sc, tone);
    platCornerJewel(ctx, W - m0 + 5, H - m0 + 5, -1, -1, sc, tone);
    // 枠線上のダイヤ煌めき✦（jq-s）と宝石スタッズ（jq-g）
    ctx.save();
    ctx.fillStyle = tone.star;
    ctx.shadowColor = tone.glow; ctx.shadowBlur = 10;
    var S = function (fx, fy, r) { platJstar(ctx, fx * W, fy * H, r); ctx.fill(); };
    S(.30, .026, 13); S(.49, .026, 17); S(.69, .026, 13);
    S(.29, .974, 13); S(.58, .974, 17);
    S(.026, .54, 13); S(.974, .36, 13); S(.974, .68, 13);
    ctx.restore();
    var G = function (fx, fy) {
      var x = fx * W, y = fy * H, r = 8;
      var g = ctx.createRadialGradient(x - r * .35, y - r * .35, 1, x, y, r);
      g.addColorStop(0, tone.stud[0]); g.addColorStop(.32, tone.stud[1]); g.addColorStop(.7, tone.stud[2]); g.addColorStop(1, tone.stud[3]);
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = 'rgba(50,34,0,.7)'; ctx.lineWidth = 1.1; ctx.stroke();
    };
    [[.20, .026], [.40, .026], [.60, .026], [.80, .026], [.20, .974], [.44, .974], [.78, .974],
     [.026, .30], [.026, .72], [.974, .18], [.974, .52], [.974, .84]].forEach(function (p) { G(p[0], p[1]); });
  }
  function platDrawPlate(ctx, x, y, w, h, tier) {
    var st = platPlateStyle(tier);
    ctx.save();
    platRoundRect(ctx, x, y, w, h, 12);
    var g = ctx.createLinearGradient(x, y, x + w * .42, y + h);
    st.stops.forEach(function (c) { g.addColorStop(c[0], c[1]); });
    ctx.fillStyle = g; ctx.fill();
    ctx.save();
    platRoundRect(ctx, x, y, w, h, 12); ctx.clip();
    // ヘアライン（金属の細かい鏡面筋）
    for (var yy = y + 2; yy < y + h; yy += 5) {
      ctx.strokeStyle = st.hl1; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(x, yy); ctx.lineTo(x + w, yy); ctx.stroke();
      ctx.strokeStyle = st.hl2; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(x, yy + 2.2); ctx.lineTo(x + w, yy + 2.2); ctx.stroke();
    }
    // 上端のハイライト
    var hg = ctx.createLinearGradient(0, y, 0, y + 16);
    hg.addColorStop(0, st.topHi); hg.addColorStop(1, 'rgba(255,255,255,0)');
    ctx.fillStyle = hg; ctx.fillRect(x, y, w, 16);
    // 下端の落ち影
    var sg = ctx.createLinearGradient(0, y + h - 18, 0, y + h);
    sg.addColorStop(0, 'rgba(0,0,0,0)'); sg.addColorStop(1, 'rgba(0,0,0,.28)');
    ctx.fillStyle = sg; ctx.fillRect(x, y + h - 18, w, 18);
    ctx.restore();
    // 縁（外・内）
    platRoundRect(ctx, x, y, w, h, 12);
    ctx.strokeStyle = st.border; ctx.lineWidth = 2; ctx.stroke();
    platRoundRect(ctx, x + 2.5, y + 2.5, w - 5, h - 5, 10);
    ctx.strokeStyle = st.borderIn; ctx.lineWidth = 1; ctx.stroke();
    // 四隅のリベット
    [[x + 18, y + 18], [x + w - 18, y + 18], [x + 18, y + h - 18], [x + w - 18, y + h - 18]].forEach(function (p) {
      var rg = ctx.createRadialGradient(p[0] - 2.6, p[1] - 2.6, .5, p[0], p[1], 7.5);
      rg.addColorStop(0, st.riv[0]); rg.addColorStop(.42, st.riv[1]); rg.addColorStop(.8, st.riv[2]); rg.addColorStop(1, st.riv[3]);
      ctx.fillStyle = rg; ctx.beginPath(); ctx.arc(p[0], p[1], 6.6, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = 'rgba(20,12,0,.55)'; ctx.lineWidth = 1.2; ctx.stroke();
    });
    ctx.restore();
  }
  function platDrawCrown(ctx, cx, cy, size, tone) {
    var body = new Path2D('M3.4 8.2 L7.9 12 L12 5.6 L16.1 12 L20.6 8.2 L19 18 L5 18 Z');
    var base = new Path2D('M5.6 20.4 H18.4');
    ctx.save();
    ctx.translate(cx - size / 2, cy - size / 2);
    ctx.scale(size / 24, size / 24);
    var g = ctx.createLinearGradient(0, 0, 24, 24);
    g.addColorStop(0, tone.gd[0]); g.addColorStop(.5, tone.gd[2]); g.addColorStop(1, tone.gd[3]);
    ctx.strokeStyle = g; ctx.lineWidth = 1.9; ctx.lineJoin = 'round'; ctx.lineCap = 'round';
    ctx.stroke(body); ctx.stroke(base);
    ctx.restore();
  }

  // ---------------------------------------------------------------- 2026-12-27: 本番VIPカード一致モチーフ
  // ランク別 多面体宝石（丸ブリリアントカットの上面図）: DIAMOND=アイスブルー / PLATINUM=白銀 / GOLD=金 / VIP=クリスタル
  function platGemTone(tier) {
    if (tier === 'diamond') return { tones: ['#ffffff', '#eaf6ff', '#c6e4ff', '#93c6f5', '#5f9be0', '#3c6fbf', '#24458a'], rim: ['#ffffff', '#cfeeff', '#6f9fe0', '#2f4f92'], glow: 'rgba(150,205,255,.8)', star: '#ffffff' };
    if (tier === 'platinum') return { tones: ['#ffffff', '#f4f7fc', '#dfe5ee', '#c3ccda', '#9aa6b9', '#75839b', '#566378'], rim: ['#ffffff', '#e6ecf5', '#8b97aa', '#3f4a5c'], glow: 'rgba(255,255,255,.9)', star: '#ffffff' };
    if (tier === 'gold') return { tones: ['#fffef4', '#fff3c4', '#f9dd82', '#e9b93f', '#c68a1c', '#96630e', '#6b4406'], rim: ['#fffbe6', '#f5dc84', '#b98518', '#5a3a04'], glow: 'rgba(255,226,130,.9)', star: '#fffdf0' };
    return { tones: ['#ffffff', '#f4f8fd', '#dfe7f2', '#c2ccdb', '#9ba8bd', '#78869d', '#5a6780'], rim: ['#ffffff', '#e9eff8', '#93a2b8', '#46536a'], glow: 'rgba(220,235,255,.85)', star: '#ffffff' };
  }
  function platDrawGem(ctx, cx, cy, r, tier) {
    var gt = platGemTone(tier);
    ctx.save();
    ctx.save();
    ctx.shadowColor = 'rgba(0,0,0,.5)'; ctx.shadowBlur = r * .42; ctx.shadowOffsetY = r * .14;
    ctx.beginPath(); ctx.arc(cx, cy, r * .97, 0, Math.PI * 2);
    ctx.fillStyle = gt.tones[3]; ctx.fill();
    ctx.restore();
    ctx.save();
    ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.clip();
    var bg = ctx.createRadialGradient(cx - r * .35, cy - r * .4, r * .08, cx, cy, r * 1.05);
    bg.addColorStop(0, gt.tones[0]); bg.addColorStop(.45, gt.tones[2]); bg.addColorStop(1, gt.tones[5]);
    ctx.fillStyle = bg; ctx.fillRect(cx - r, cy - r, r * 2, r * 2);
    var N = 16, outer = [], inner = [];
    for (var i = 0; i < N; i++) {
      var a = -Math.PI / 2 + i * (Math.PI * 2 / N);
      outer.push([cx + Math.cos(a) * r * 1.02, cy + Math.sin(a) * r * 1.02]);
    }
    for (var j = 0; j < 8; j++) {
      var b = -Math.PI / 2 + Math.PI / 8 + j * (Math.PI / 4);
      inner.push([cx + Math.cos(b) * r * .52, cy + Math.sin(b) * r * .52]);
    }
    var lx = -Math.PI * .75; // 光は左上から
    var shade = function (fx, fy) {
      var ang = Math.atan2(fy - cy, fx - cx);
      var t = (Math.cos(ang - lx) + 1) / 2;
      var idx = Math.round((1 - t) * (gt.tones.length - 3));
      return gt.tones[Math.max(1, Math.min(gt.tones.length - 2, idx + 1))];
    };
    for (var k = 0; k < 8; k++) {
      var o0 = outer[(k * 2) % N], o1 = outer[(k * 2 + 1) % N], o2 = outer[(k * 2 + 2) % N];
      var m0 = inner[k], m1 = inner[(k + 1) % 8];
      ctx.beginPath(); ctx.moveTo(m0[0], m0[1]); ctx.lineTo(o0[0], o0[1]); ctx.lineTo(o1[0], o1[1]); ctx.closePath();
      ctx.fillStyle = shade((m0[0] + o0[0] + o1[0]) / 3, (m0[1] + o0[1] + o1[1]) / 3); ctx.fill();
      ctx.beginPath(); ctx.moveTo(m0[0], m0[1]); ctx.lineTo(o1[0], o1[1]); ctx.lineTo(o2[0], o2[1]); ctx.lineTo(m1[0], m1[1]); ctx.closePath();
      ctx.fillStyle = shade((m0[0] + o1[0] + o2[0] + m1[0]) / 4, (m0[1] + o1[1] + o2[1] + m1[1]) / 4); ctx.fill();
    }
    ctx.strokeStyle = 'rgba(255,255,255,.55)'; ctx.lineWidth = Math.max(1, r * .024);
    for (var q = 0; q < 8; q++) {
      var mq = inner[q];
      ctx.beginPath(); ctx.moveTo(mq[0], mq[1]); ctx.lineTo(outer[(q * 2) % N][0], outer[(q * 2) % N][1]); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(mq[0], mq[1]); ctx.lineTo(outer[(q * 2 + 1) % N][0], outer[(q * 2 + 1) % N][1]); ctx.stroke();
    }
    var tb = [];
    for (var t2 = 0; t2 < 8; t2++) {
      var ta = -Math.PI / 2 + Math.PI / 8 + t2 * (Math.PI / 4);
      tb.push([cx + Math.cos(ta) * r * .5, cy + Math.sin(ta) * r * .5]);
    }
    ctx.beginPath();
    for (var u = 0; u < 8; u++) { if (u === 0) ctx.moveTo(tb[u][0], tb[u][1]); else ctx.lineTo(tb[u][0], tb[u][1]); }
    ctx.closePath();
    var tg = ctx.createLinearGradient(cx - r * .5, cy - r * .5, cx + r * .4, cy + r * .4);
    tg.addColorStop(0, gt.tones[0]); tg.addColorStop(.5, gt.tones[1]); tg.addColorStop(1, gt.tones[2]);
    ctx.fillStyle = tg; ctx.fill();
    ctx.strokeStyle = 'rgba(255,255,255,.7)'; ctx.lineWidth = Math.max(1.2, r * .03); ctx.stroke();
    var hl = ctx.createLinearGradient(cx - r, cy - r, cx + r * .4, cy + r * .5);
    hl.addColorStop(0, 'rgba(255,255,255,.55)'); hl.addColorStop(.42, 'rgba(255,255,255,.06)'); hl.addColorStop(.6, 'rgba(255,255,255,0)');
    ctx.fillStyle = hl; ctx.fillRect(cx - r, cy - r, r * 2, r * 2);
    ctx.restore();
    ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2);
    var rg = ctx.createLinearGradient(cx - r, cy - r, cx + r, cy + r);
    rg.addColorStop(0, gt.rim[0]); rg.addColorStop(.35, gt.rim[1]); rg.addColorStop(.7, gt.rim[2]); rg.addColorStop(1, gt.rim[3]);
    ctx.strokeStyle = rg; ctx.lineWidth = Math.max(2, r * .06); ctx.stroke();
    ctx.beginPath(); ctx.arc(cx, cy, r - r * .04, 0, Math.PI * 2);
    ctx.strokeStyle = 'rgba(255,255,255,.35)'; ctx.lineWidth = Math.max(1, r * .02); ctx.stroke();
    ctx.save(); ctx.shadowColor = gt.glow; ctx.shadowBlur = r * .28; ctx.fillStyle = gt.star;
    platJstar(ctx, cx + r * .62, cy - r * .66, r * .2); ctx.fill();
    platJstar(ctx, cx - r * .72, cy + r * .5, r * .12); ctx.fill();
    ctx.restore();
    ctx.restore();
  }
  // 本番カードの「LIVE RANK #N」横長ダークプレート
  function platRankPlateStyle(tier) {
    if (tier === 'diamond') return { stops: ['#38497e', '#182750', '#0d1634', '#20325e'], border: '#d7e7ff', inner: 'rgba(160,200,255,.35)', text: '#EAF3FF', glow: 'rgba(80,130,220,.55)', crown: ['#ffffff', '#e8f4ff', '#bcd9ff', '#8fb8ea', '#4f7fc4'] };
    if (tier === 'platinum') return { stops: ['#3f4650', '#1a1d23', '#0f1115', '#2a2f38'], border: '#eef2f8', inner: 'rgba(210,220,235,.3)', text: '#F5F8FC', glow: 'rgba(120,140,170,.5)', crown: ['#ffffff', '#eef3fa', '#d2dae6', '#9aa6b8', '#5d6878'] };
    if (tier === 'gold') return { stops: ['#4b3414', '#281a06', '#150d02', '#35240a'], border: '#f5d77f', inner: 'rgba(245,215,127,.28)', text: '#F8E3A2', glow: 'rgba(200,150,40,.55)', crown: ['#fffbe6', '#f9e4a0', '#f5d77f', '#c4922a', '#8a5c10'] };
    return { stops: ['#2c2414', '#141007', '#080602', '#1c160a'], border: '#f5d77f', inner: 'rgba(245,215,127,.26)', text: '#F5D77F', glow: 'rgba(200,160,50,.5)', crown: ['#fffbe6', '#f9e4a0', '#f5d77f', '#c4922a', '#8a5c10'] };
  }
  function platDrawRankPlate(ctx, x, y, w, h, text, tier) {
    var ps = platRankPlateStyle(tier);
    ctx.save();
    ctx.shadowColor = 'rgba(0,0,0,.5)'; ctx.shadowBlur = 14; ctx.shadowOffsetY = 5;
    platRoundRect(ctx, x, y, w, h, 16);
    var g = ctx.createLinearGradient(0, y, 0, y + h);
    g.addColorStop(0, ps.stops[0]); g.addColorStop(.26, ps.stops[1]); g.addColorStop(.62, ps.stops[2]); g.addColorStop(1, ps.stops[3]);
    ctx.fillStyle = g; ctx.fill();
    ctx.restore();
    ctx.save();
    platRoundRect(ctx, x, y, w, h, 16); ctx.clip();
    for (var yy = y + 2; yy < y + h; yy += 4) {
      ctx.fillStyle = 'rgba(255,255,255,.055)'; ctx.fillRect(x, yy, w, 1);
      ctx.fillStyle = 'rgba(0,0,0,.16)'; ctx.fillRect(x, yy + 2, w, 1);
    }
    var hg = ctx.createLinearGradient(0, y, 0, y + 18);
    hg.addColorStop(0, 'rgba(255,255,255,.20)'); hg.addColorStop(1, 'rgba(255,255,255,0)');
    ctx.fillStyle = hg; ctx.fillRect(x, y, w, 18);
    ctx.restore();
    platRoundRect(ctx, x, y, w, h, 16);
    ctx.strokeStyle = ps.border; ctx.lineWidth = 2.2; ctx.stroke();
    platRoundRect(ctx, x + 3, y + 3, w - 6, h - 6, 13);
    ctx.strokeStyle = ps.inner; ctx.lineWidth = 1; ctx.stroke();
    platDrawCrown(ctx, x + 27, y + (h - 36) / 2, 36, { gd: ps.crown });
    ctx.save();
    ctx.textAlign = 'left'; ctx.textBaseline = 'alphabetic';
    var sz = platFitFont(ctx, text, w - 100, function (s2) { return '700 ' + s2 + 'px ' + PLAT_FONT_SERIF; }, 42, 24);
    ctx.shadowColor = ps.glow; ctx.shadowBlur = 10; ctx.shadowOffsetY = 2;
    if (tier === 'gold' || tier === 'vip') ctx.fillStyle = platGoldGradient(ctx, y + h * .2, y + h * .92, 'vip');
    else ctx.fillStyle = ps.text;
    ctx.fillText(text, x + 64, y + h * .5 + sz * .36);
    ctx.restore();
    ctx.restore();
  }
  // 右上の「順位確認」ダーク×金パネル（トロフィー＋ICチップ＋ランク名）
  function platDrawTrophy(ctx, cx, cy, s, col) {
    ctx.save();
    ctx.fillStyle = col; ctx.strokeStyle = col; ctx.lineWidth = Math.max(1, s * .1); ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(cx - s * .3, cy - s * .42); ctx.lineTo(cx + s * .3, cy - s * .42); ctx.lineTo(cx + s * .24, cy - s * .04); ctx.quadraticCurveTo(cx, cy + s * .18, cx - s * .24, cy - s * .04); ctx.closePath(); ctx.fill();
    ctx.beginPath(); ctx.arc(cx - s * .34, cy - s * .2, s * .16, Math.PI * .5, Math.PI * 1.5); ctx.stroke();
    ctx.beginPath(); ctx.arc(cx + s * .34, cy - s * .2, s * .16, -Math.PI * .5, Math.PI * .5); ctx.stroke();
    ctx.fillRect(cx - s * .06, cy + s * .12, s * .12, s * .2);
    ctx.fillRect(cx - s * .24, cy + s * .34, s * .48, s * .1);
    ctx.restore();
  }
  function platDrawChipPanel(ctx, x, y, w, h, tier, tierLbl) {
    ctx.save();
    ctx.shadowColor = 'rgba(0,0,0,.55)'; ctx.shadowBlur = 14; ctx.shadowOffsetY = 5;
    platRoundRect(ctx, x, y, w, h, 16);
    var g = ctx.createLinearGradient(x, y, x + w, y + h);
    g.addColorStop(0, '#4a4026'); g.addColorStop(.28, '#2b2413'); g.addColorStop(.55, '#1c170b'); g.addColorStop(.8, '#2e2714'); g.addColorStop(1, '#1a150a');
    ctx.fillStyle = g; ctx.fill();
    ctx.restore();
    platRoundRect(ctx, x, y, w, h, 16);
    var bg = ctx.createLinearGradient(x, y, x + w, y + h);
    bg.addColorStop(0, '#fff3c4'); bg.addColorStop(.35, '#d4ae4c'); bg.addColorStop(.65, '#8a6414'); bg.addColorStop(1, '#f0d070');
    ctx.strokeStyle = bg; ctx.lineWidth = 2.4; ctx.stroke();
    platRoundRect(ctx, x + 3, y + 3, w - 6, h - 6, 13);
    ctx.strokeStyle = 'rgba(255,240,190,.22)'; ctx.lineWidth = 1; ctx.stroke();
    var lbl = '順位確認';
    ctx.font = '800 14px ' + PLAT_FONT_SANS;
    var lw = ctx.measureText(lbl).width;
    var tx = x + w / 2 - (lw + 15) / 2;
    platDrawTrophy(ctx, tx + 5, y + 20, 14, '#F0D78A');
    ctx.fillStyle = '#F0D78A'; ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
    ctx.fillText(lbl, tx + 15, y + 21);
    var cw = Math.min(78, w - 36), ch = Math.round(cw * 0.72);
    var cx0 = x + (w - cw) / 2, cy0 = y + 34;
    platDrawChip(ctx, cx0, cy0, cw, ch);
    ctx.font = '700 15px ' + PLAT_FONT_NUM; ctx.textAlign = 'center'; ctx.textBaseline = 'alphabetic';
    ctx.fillStyle = '#E8C670';
    ctx.fillText(tierLbl, x + w / 2, y + h - 12);
    ctx.textAlign = 'left'; ctx.textBaseline = 'alphabetic';
    ctx.restore();
  }

  function platDrawCard(st, img, wm) {
    var W = 1200, H = 675;
    var c = document.createElement('canvas');
    c.width = W; c.height = H;
    var ctx = c.getContext('2d');
    var tier = st.tier || 'vip';
    var live = st.mode === 'live';
    var dia = tier === 'diamond', plat = tier === 'platinum', gold = tier === 'gold';
    var theme = (window.__platTheme) || PLAT_THEME || 'a';
    var nick = rankNickIsSet() ? rankNick() : RK_DEFAULT_NICK;
    var gain = pgSigned(pgWeeklyNet());
    var cum = pgSigned(pgCumulative());
    var avail = fmtInt(pg ? pg.balance : 0);
    var rankStr = st.rank ? ((live ? 'LIVE RANK #' : 'FINAL RANK #') + st.rank) : 'LIVE RANK —';
    var subStr = st.rank ? (live ? '（今週の途中経過）' : '（先週・週間確定）') : '（週間1位 DIAMOND・2〜5位 PLATINUM・6〜10位 GOLD VIP）';
    var titleStr = dia ? 'DIAMOND VIP PEGASUS CARD' : (plat ? 'PLATINUM VIP PEGASUS CARD' : (gold ? 'GOLD VIP PEGASUS CARD' : 'VIP PEGASUS CARD'));
    var tierLbl = dia ? 'DIAMOND' : (plat ? 'PLATINUM' : (gold ? 'GOLD' : 'VIP'));
    var cno = pgCardNo();
    var since = String(pgSince() || '').replace(/-/g, '.');
    var tone = platJewelTone(tier);
    var pst = platPlateStyle(tier);

    // 配色（4段階）
    var colInk, colSub, colGold, colLine, colPanel, colPanelStroke, wmCol, wmAlpha, guilCol;
    if (dia) { colInk = '#F2F8FF'; colSub = '#A9C4E8'; colGold = '#F0D070'; colLine = 'rgba(160,200,255,.35)'; colPanel = 'rgba(12,24,62,.62)'; colPanelStroke = 'rgba(170,205,255,.62)'; wmCol = '#a8d6ff'; wmAlpha = .28; guilCol = 'rgba(190,222,255,.9)'; }
    else if (plat) { colInk = '#14161a'; colSub = '#55606f'; colGold = '#6a5210'; colLine = 'rgba(120,100,40,.35)'; colPanel = 'rgba(255,255,255,.66)'; colPanelStroke = 'rgba(150,120,40,.7)'; wmCol = '#8a6414'; wmAlpha = .22; guilCol = 'rgba(140,102,20,.75)'; }
    else if (gold) { colInk = '#2a1f02'; colSub = '#6a5210'; colGold = '#5a4306'; colLine = 'rgba(90,67,6,.35)'; colPanel = 'rgba(255,250,225,.68)'; colPanelStroke = 'rgba(120,90,10,.7)'; wmCol = '#7a5204'; wmAlpha = .24; guilCol = 'rgba(112,76,8,.7)'; }
    else { colInk = '#F7E6AE'; colSub = '#C9B98A'; colGold = '#F5D77F'; colLine = 'rgba(245,215,127,.35)'; colPanel = 'rgba(20,18,12,.72)'; colPanelStroke = 'rgba(245,215,127,.65)'; wmCol = '#f5d77f'; wmAlpha = .20; guilCol = 'rgba(245,215,127,.8)'; }

    // 1) ベース
    var bg = ctx.createLinearGradient(0, 0, W, H);
    if (dia) {
      bg.addColorStop(0, '#060b20'); bg.addColorStop(.18, '#0c1740'); bg.addColorStop(.34, '#152a68'); bg.addColorStop(.52, '#070d26');
      bg.addColorStop(.7, '#0f1c4e'); bg.addColorStop(1, '#050916');
    } else if (plat) {
      bg.addColorStop(0, '#fdfefe'); bg.addColorStop(.14, '#d6dce6'); bg.addColorStop(.3, '#f7f9fc'); bg.addColorStop(.46, '#b9c2d0');
      bg.addColorStop(.6, '#eef1f6'); bg.addColorStop(.74, '#ffffff'); bg.addColorStop(.88, '#c3cbd8'); bg.addColorStop(1, '#9ea8b8');
    } else if (gold) {
      bg.addColorStop(0, '#fff6cf'); bg.addColorStop(.14, '#e6c25a'); bg.addColorStop(.3, '#fbeaa4'); bg.addColorStop(.46, '#c99a25');
      bg.addColorStop(.6, '#f3d672'); bg.addColorStop(.74, '#fff3c4'); bg.addColorStop(.88, '#d4a62f'); bg.addColorStop(1, '#9c7414');
    } else {
      bg.addColorStop(0, '#17181d'); bg.addColorStop(.3, '#0b0c10'); bg.addColorStop(.52, '#1b1a15'); bg.addColorStop(.74, '#0a0b10'); bg.addColorStop(1, '#141310');
    }
    ctx.fillStyle = bg; ctx.fillRect(0, 0, W, H);
    // 1.5) DIAMOND: 氷のダイヤカット多面体
    if (dia) {
      ctx.save();
      ctx.globalCompositeOperation = 'screen';
      var facets = [
        [[0, 0], [430, 0], [255, 255], [0, 190], 'rgba(110,175,255,.22)'],
        [[430, 0], [860, 0], [650, 120], [255, 255], 'rgba(200,230,255,.16)'],
        [[860, 0], [1200, 0], [1200, 240], [650, 120], 'rgba(110,175,255,.20)'],
        [[0, 190], [255, 255], [180, 470], [0, 675], 'rgba(80,146,250,.16)'],
        [[255, 255], [650, 120], [710, 400], [180, 470], 'rgba(160,210,255,.12)'],
        [[650, 120], [1200, 240], [1200, 470], [710, 400], 'rgba(100,165,255,.14)'],
        [[180, 470], [710, 400], [650, 675], [0, 675], 'rgba(200,232,255,.10)'],
        [[710, 400], [1200, 470], [1200, 675], [650, 675], 'rgba(110,175,255,.18)']
      ];
      for (var fi = 0; fi < facets.length; fi++) {
        var f = facets[fi];
        var fg2 = ctx.createLinearGradient(f[0][0], f[0][1], f[3][0], f[3][1]);
        fg2.addColorStop(0, f[4]); fg2.addColorStop(1, 'rgba(0,0,0,0)');
        ctx.fillStyle = fg2;
        ctx.beginPath(); ctx.moveTo(f[0][0], f[0][1]); ctx.lineTo(f[1][0], f[1][1]); ctx.lineTo(f[2][0], f[2][1]); ctx.lineTo(f[3][0], f[3][1]); ctx.closePath(); ctx.fill();
      }
      var glints = [[930, 96, 90, 'rgba(220,242,255,.34)'], [252, 520, 120, 'rgba(170,215,255,.22)']];
      for (var gi = 0; gi < glints.length; gi++) {
        var gg = ctx.createRadialGradient(glints[gi][0], glints[gi][1], 0, glints[gi][0], glints[gi][1], glints[gi][2]);
        gg.addColorStop(0, glints[gi][3]); gg.addColorStop(1, 'rgba(0,0,0,0)');
        ctx.fillStyle = gg; ctx.fillRect(glints[gi][0] - glints[gi][2], glints[gi][1] - glints[gi][2], glints[gi][2] * 2, glints[gi][2] * 2);
      }
      ctx.restore();
    }
    // 2) 斜めのヘアライン
    ctx.save();
    ctx.globalCompositeOperation = 'screen';
    for (var i = 0; i < 6; i++) {
      var x = -240 + i * 230;
      var g = ctx.createLinearGradient(x, 0, x + 160, H);
      g.addColorStop(0, 'rgba(255,255,255,0)');
      var a_h = dia ? (0.08 + (i % 3) * 0.04) : (plat ? (0.16 + (i % 3) * 0.09) : (gold ? (0.10 + (i % 3) * 0.05) : (0.05 + (i % 3) * 0.035)));
      g.addColorStop(.45, 'rgba(255,255,255,' + a_h + ')');
      g.addColorStop(1, 'rgba(255,255,255,0)');
      ctx.fillStyle = g;
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x + 130, 0); ctx.lineTo(x + 330, H); ctx.lineTo(x + 200, H); ctx.closePath(); ctx.fill();
    }
    ctx.restore();
    // 3) 光沢（斜めメタリックシーン）
    var a1 = ctx.createRadialGradient(170, 120, 0, 170, 120, 460);
    a1.addColorStop(0, dia ? 'rgba(150,205,255,.34)' : (plat ? 'rgba(150,190,255,.42)' : (gold ? 'rgba(255,240,180,.42)' : 'rgba(212,175,55,.20)')));
    a1.addColorStop(.55, 'rgba(150,190,255,.08)'); a1.addColorStop(1, 'rgba(150,190,255,0)');
    ctx.fillStyle = a1; ctx.fillRect(0, 0, W, H);
    var a2 = ctx.createRadialGradient(1060, 610, 0, 1060, 610, 520);
    a2.addColorStop(0, dia ? 'rgba(160,215,255,.30)' : (plat ? 'rgba(255,205,150,.38)' : (gold ? 'rgba(255,245,200,.35)' : 'rgba(212,175,55,.18)')));
    a2.addColorStop(.5, 'rgba(255,215,170,.08)'); a2.addColorStop(1, 'rgba(255,215,170,0)');
    ctx.fillStyle = a2; ctx.fillRect(0, 0, W, H);
    if (theme === 'b') {
      ctx.save();
      ctx.globalCompositeOperation = 'screen';
      var sh = ctx.createLinearGradient(0, 0, W, H);
      sh.addColorStop(0, 'rgba(255,236,170,0)'); sh.addColorStop(.16, 'rgba(255,238,180,.24)'); sh.addColorStop(.3, 'rgba(255,222,130,.05)');
      sh.addColorStop(.44, 'rgba(255,246,210,.22)'); sh.addColorStop(.6, 'rgba(255,255,255,0)'); sh.addColorStop(.76, 'rgba(255,236,170,.14)'); sh.addColorStop(.9, 'rgba(255,255,255,0)');
      ctx.fillStyle = sh; ctx.fillRect(0, 0, W, H);
      ctx.restore();
    }
    if (theme === 'c') platDrawGuilloche(ctx, W, H, guilCol);
    // 3.6) 2026-12-27: ペガサス透かしは本番カードと同じく削除（文字やボックスに隠れて見えないため）
    // 4) JEWEL枠: 二重ゴールド額縁＋四隅ダイヤカット宝石＆唐草＋枠キラ✦＋宝石スタッズ
    platJewelFrame(ctx, W, H, tier);

    // 5) ヘッダー
    platDrawGem(ctx, 116, 104, 46, tier);
    ctx.textBaseline = 'alphabetic'; ctx.textAlign = 'left';
    ctx.fillStyle = colGold; ctx.font = '800 19px ' + PLAT_FONT_SANS;
    ctx.fillText('PEGASUS MEMBER', 188, 86);
    ctx.fillStyle = dia ? '#F4F9FF' : colInk; ctx.font = '800 38px ' + PLAT_FONT_SERIF;
    ctx.fillText(titleStr, 188, 134);
    // 2026-12-27: タイトル下罫線は本番カードと同じくタイトル文字幅まで（右のICチップ・宝石装飾とかぶらない長さに短く）
    var ulW = Math.min(620, Math.round(ctx.measureText(titleStr).width));
    var lg = ctx.createLinearGradient(188, 0, 188 + ulW, 0);
    lg.addColorStop(0, (plat || gold || dia) ? 'rgba(184,140,36,.9)' : 'rgba(245,215,127,.85)'); lg.addColorStop(1, 'rgba(184,140,36,0)');
    ctx.fillStyle = lg; ctx.fillRect(188, 148, ulW, 3);
    // ICチップ: 本番カードと同じダーク×金の「順位確認」パネル（チップ＋ランク名つき）
    platDrawChipPanel(ctx, 916, 40, 120, 128, tier, tierLbl);
    ctx.textAlign = 'left';
    var dv = ctx.createLinearGradient(60, 0, 1140, 0);
    dv.addColorStop(0, 'rgba(168,130,40,0)'); dv.addColorStop(.5, (plat || gold || dia) ? 'rgba(168,130,40,.75)' : 'rgba(245,215,127,.55)'); dv.addColorStop(1, 'rgba(168,130,40,0)');
    ctx.fillStyle = dv; ctx.fillRect(60, 178, 1080, 2);

    // 6) 本番カードと同じ横長ダークプレート枠に LIVE RANK #N（「（今週の途中経過）」のサブテキストは出さない）
    platDrawRankPlate(ctx, 64, 192, 1072, 64, rankStr, tier);

    // 6.5) 左: 立体ヘアライン金属ネームプレート（四隅リベット）
    var plx = 64, ply = 268, plw = 572, plh = 332;
    platDrawPlate(ctx, plx, ply, plw, plh, tier);
    var tx0 = plx + 34;
    ctx.textAlign = 'left';
    ctx.fillStyle = pst.lbl; ctx.font = '700 18px ' + PLAT_FONT_SANS;
    ctx.fillText('カード名義', tx0, ply + 52);
    ctx.fillStyle = pst.name;
    platFitFont(ctx, nick, plw - 52, function (sz) { return '800 ' + sz + 'px ' + PLAT_FONT_SERIF; }, 48, 22);
    ctx.fillText(nick, tx0, ply + 114);
    ctx.strokeStyle = pst.line; ctx.lineWidth = 1.2;
    ctx.beginPath(); ctx.moveTo(tx0, ply + 138); ctx.lineTo(plx + plw - 32, ply + 138); ctx.stroke();
    ctx.fillStyle = pst.lbl; ctx.font = '700 18px ' + PLAT_FONT_SANS;
    ctx.fillText('カード番号', tx0, ply + 186);
    ctx.fillStyle = pst.cno; ctx.font = '700 26px ' + PLAT_FONT_NUM;
    ctx.fillText(cno, tx0, ply + 234);
    ctx.fillStyle = pst.since; ctx.font = '700 17px ' + PLAT_FONT_NUM;
    ctx.fillText('MEMBER SINCE ' + since, tx0, ply + 282);

    // 7) 右パネル: 利用可能額（主役・ゴールド文字） / 今週収支 / 累計資産（PGcoin 右寄せ）
    // 2026-12-27: 本番カードと同じ色味に統一（PLATINUM=暗メタリック/ガンメタのパネル＋明るい純金の利用可能額、収支は±緑/赤/白）
    var panLabel = colSub, panInk = colInk, panLine = colLine, panUnit = colGold, panMainUnit = colGold;
    if (plat) { panLabel = '#F2F6FC'; panInk = '#F4F7FC'; panLine = 'rgba(214,226,242,.42)'; panUnit = '#DCE4F0'; panMainUnit = '#FFE9A8'; }
    var plusCol = gold ? '#0b5a2e' : '#4ADE80', minusCol = gold ? '#b3261e' : '#FF6B7A', zeroCol = gold ? '#2a1f02' : (dia ? '#EAF3FF' : '#EDEAE2');
    var px = 654, py = 268, pw2 = 480, ph = 332;
    platRoundRect(ctx, px, py, pw2, ph, 18);
    if (plat) {
      var pg2 = ctx.createLinearGradient(px, py, px + pw2, py + ph);
      pg2.addColorStop(0, 'rgba(66,76,94,.97)'); pg2.addColorStop(.28, 'rgba(36,44,58,.98)'); pg2.addColorStop(.52, 'rgba(22,28,38,.98)'); pg2.addColorStop(.74, 'rgba(48,58,74,.97)'); pg2.addColorStop(1, 'rgba(24,30,40,.98)');
      ctx.fillStyle = pg2; ctx.fill();
      ctx.save(); platRoundRect(ctx, px, py, pw2, ph, 18); ctx.clip();
      for (var hy = py; hy < py + ph; hy += 6) { ctx.fillStyle = 'rgba(255,255,255,.055)'; ctx.fillRect(px, hy, pw2, 1); }
      ctx.restore();
      platRoundRect(ctx, px, py, pw2, ph, 18);
    } else { ctx.fillStyle = colPanel; ctx.fill(); }
    ctx.strokeStyle = colPanelStroke; ctx.lineWidth = 2; ctx.stroke();
    platRoundRect(ctx, px + 4, py + 4, pw2 - 8, ph - 8, 14);
    ctx.strokeStyle = gold ? 'rgba(255,255,255,.55)' : (plat ? 'rgba(255,255,255,.28)' : 'rgba(255,248,220,.18)'); ctx.lineWidth = 1; ctx.stroke();
    var ix = px + 24, ir = px + pw2 - 24;
    var unitGap = 7;
    var unitFontBig = '700 22px ' + PLAT_FONT_SANS, unitFontSm = '700 17px ' + PLAT_FONT_SANS;
    // 利用可能額: 本番カード同様にラベルは左上・金額は右寄せの大見出し・PGcoinは数字のすぐ右
    ctx.textAlign = 'left';
    ctx.fillStyle = panLabel; ctx.font = '700 20px ' + PLAT_FONT_SANS;
    ctx.fillText('利用可能額', ix, py + 44);
    ctx.font = unitFontBig;
    var uwBig = ctx.measureText('PGcoin').width;
    ctx.textAlign = 'right';
    ctx.fillStyle = panMainUnit;
    ctx.fillText('PGcoin', ir, py + 100);
    (function () {
      var val = String(avail);
      var gt = plat ? 'diamond' : tier;
      ctx.save();
      platGoldTextShadow(ctx, gt);
      ctx.fillStyle = platGoldGradient(ctx, py + 100 - 48 * .78, py + 104, gt);
      platFitFont(ctx, val, (ir - ix) - uwBig - unitGap - 8, function (sz) { return '800 ' + sz + 'px ' + PLAT_FONT_NUM; }, 48, 24);
      ctx.fillText(val, ir - uwBig - unitGap, py + 100);
      ctx.restore();
    })();
    ctx.save();
    ctx.strokeStyle = panLine; ctx.lineWidth = 1.4; ctx.setLineDash([5, 5]);
    ctx.beginPath(); ctx.moveTo(ix, py + 128); ctx.lineTo(ir, py + 128); ctx.stroke();
    ctx.restore();
    var row = function (y, label, value) {
      ctx.save();
      ctx.textAlign = 'left';
      ctx.fillStyle = panLabel; ctx.font = '700 18px ' + PLAT_FONT_SANS;
      ctx.fillText(label, ix, y);
      var val = String(value);
      ctx.font = unitFontSm;
      var uw = ctx.measureText('PGcoin').width;
      ctx.textAlign = 'right';
      ctx.fillStyle = panUnit;
      ctx.fillText('PGcoin', ir, y);
      ctx.fillStyle = val.charAt(0) === '+' ? plusCol : (val.charAt(0) === '-' ? minusCol : zeroCol);
      platFitFont(ctx, val, (ir - ix) - uw - unitGap - 8, function (sz) { return '800 ' + sz + 'px ' + PLAT_FONT_NUM; }, 34, 18);
      ctx.fillText(val, ir - uw - unitGap, y);
      ctx.restore();
      ctx.textAlign = 'left';
    };
    row(py + 188, '今週収支', gain);
    row(py + 272, '累計資産', cum);

    // 8) フッター: URLは左寄せ・カード番号/メンバー表記は右寄せ。
    //    URLの実測幅から右側テキストの許容幅を計算してfitするので、フォント差があっても絶対に重ならない
    var fL = 196, fR = W - 196, fY = 642;
    ctx.textAlign = 'left'; ctx.fillStyle = colInk; ctx.font = '700 19px ' + PLAT_FONT_SANS;
    var siteW = ctx.measureText(RK_SITE).width;
    ctx.fillText(RK_SITE, fL, fY);
    var ftxt = cno + ' ・ OFFICIAL ' + tierLbl + ' MEMBER';
    var fMax = Math.max(150, (fR - fL) - siteW - 30);
    platFitFont(ctx, ftxt, fMax, function (sz) { return '700 ' + sz + 'px ' + PLAT_FONT_NUM; }, 16, 10);
    ctx.fillStyle = colSub; ctx.textAlign = 'right';
    ctx.fillText(ftxt, fR, fY);
    ctx.textAlign = 'left';
    return c;
  }
  function platCanvasToBlob(canvas) {
    return new Promise(function (resolve) {
      if (canvas.toBlob) {
        try { canvas.toBlob(function (b) { resolve(b); }, 'image/png'); } catch (e) { resolve(null); }
      } else {
        try {
          var d = canvas.toDataURL('image/png');
          var bin = atob(d.split(',')[1]);
          var arr = new Uint8Array(bin.length);
          for (var i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
          resolve(new Blob([arr], { type: 'image/png' }));
        } catch (e) { resolve(null); }
      }
    });
  }
  function platSafeName(nick) {
    return String(nick || 'vip').replace(/[\\/:*?"<>|\s]+/g, '_').slice(0, 24) || 'vip';
  }
  function platBuildShare() {
    var st = rankPlatState();
    if (!st) return Promise.resolve(null);
    var token = ++platCard.token;
    var text = rankPlatShareText(st);
    return Promise.all([platLoadEmblem(), platLoadWm(), (document.fonts && document.fonts.ready) ? document.fonts.ready : Promise.resolve()]).then(function (arr) {
      var img = arr[0], wmImg = arr[1];
      if (token !== platCard.token) return null;
      var canvas = platDrawCard(st, img, wmImg);
      var dataUrl = '';
      try { dataUrl = canvas.toDataURL('image/png'); } catch (e) { dataUrl = ''; }
      return platCanvasToBlob(canvas).then(function (blob) {
        if (token !== platCard.token) return null;
        var nick = rankNickIsSet() ? rankNick() : RK_DEFAULT_NICK;
        var fname = 'pegasus_platinum_' + platSafeName(nick) + '_' + st.mode + '.png';
        var file = null;
        try { file = new File([blob], fname, { type: 'image/png' }); } catch (e) { file = blob; }
        platCard.state = st; platCard.canvas = canvas; platCard.blob = blob; platCard.file = file;
        platCard.dataUrl = dataUrl; platCard.text = text;
        return platCard;
      });
    });
  }
  function platShareStatus(msg, kind) {
    var el = document.getElementById('plat-status');
    if (!el) return;
    el.textContent = msg || '';
    el.className = 'pl-status' + (kind ? ' is-' + kind : '');
  }
  function platShareRender() {
    var st = rankPlatState();
    if (!st) return;
    var ttl = document.getElementById('plat-share-title');
    if (ttl) ttl.textContent = st.tier === 'diamond' ? 'ダイヤモンドカードを𝕏でシェア' : (st.tier === 'platinum' ? 'プラチナカードを𝕏でシェア' : (st.tier === 'gold' ? 'ゴールドカードを𝕏でシェア' : 'VIPカードを𝕏でシェア'));
    var kk = document.querySelector('#plat-share .pl-kicker');
    if (kk) kk.textContent = st.tier === 'diamond' ? 'DIAMOND VIP PEGASUS CARD' : (st.tier === 'platinum' ? 'PLATINUM VIP PEGASUS CARD' : (st.tier === 'gold' ? 'GOLD VIP PEGASUS CARD' : 'VIP PEGASUS CARD'));
    var img = document.getElementById('plat-prev-img');
    var load = document.getElementById('plat-prev-load');
    var tx = document.getElementById('plat-prev-text');
    var nb = document.getElementById('plat-share-native-tx');
    var nativeOk = !!(navigator.share && navigator.canShare);
    if (nb) nb.textContent = nativeOk ? '画像付きで𝕏にシェア' : '画像を保存して𝕏を開く';
    platCard.blob = null; platCard.file = null; platCard.dataUrl = ''; platCard.text = rankPlatShareText(st);
    if (tx) tx.textContent = platCard.text;
    if (img) { img.removeAttribute('src'); img.style.visibility = 'hidden'; }
    if (load) { load.textContent = 'カード画像を生成中…'; load.removeAttribute('hidden'); }
    platShareStatus('', '');
    platBuildShare().then(function (res) {
      if (!res) return;
      if (tx) tx.textContent = res.text;
      if (img && res.dataUrl) { img.src = res.dataUrl; img.style.visibility = 'visible'; }
      if (load) load.setAttribute('hidden', '');
    }).catch(function () {
      if (load) load.textContent = 'カード画像を生成できませんでした。テキストのみ𝕏でシェアできます。';
      platShareStatus('画像の生成に失敗しました。「テキストだけで𝕏を開く」をご利用ください。', 'err');
    });
  }
  function platShareOpen() {
    if (!rankPlatState()) return;
    var pop = document.getElementById('plat-share');
    var mask = document.getElementById('plat-share-mask');
    if (!pop) return;
    platCard.open = true;
    platCard.returnEl = document.activeElement;
    pop.removeAttribute('hidden');
    if (mask) mask.removeAttribute('hidden');
    try { document.documentElement.classList.add('nk-lock'); } catch (e) {}
    platShareRender();
    var cl = document.getElementById('plat-share-close');
    if (cl) { try { cl.focus({ preventScroll: true }); } catch (e) {} }
  }
  function platShareClose() {
    var pop = document.getElementById('plat-share');
    if (!pop || pop.hasAttribute('hidden')) return;
    pop.setAttribute('hidden', '');
    var mask = document.getElementById('plat-share-mask');
    if (mask) mask.setAttribute('hidden', '');
    try { document.documentElement.classList.remove('nk-lock'); } catch (e) {}
    platCard.open = false;
    var ret = platCard.returnEl; platCard.returnEl = null;
    if (ret && ret.focus) { try { ret.focus({ preventScroll: true }); } catch (e) {} }
  }
  function platDownload() {
    if (!platCard.dataUrl) return false;
    try {
      var st = platCard.state || rankPlatState();
      var nick = rankNickIsSet() ? rankNick() : RK_DEFAULT_NICK;
      var a = document.createElement('a');
      a.href = platCard.dataUrl;
      a.download = 'pegasus_platinum_' + platSafeName(nick) + '_' + (st ? st.mode : 'live') + '.png';
      a.rel = 'noopener';
      document.body.appendChild(a);
      a.click();
      setTimeout(function () { if (a.parentNode) a.parentNode.removeChild(a); }, 400);
      return true;
    } catch (e) { return false; }
  }
  function platFallbackX(text) {
    // 非対応ブラウザ: PNG自動ダウンロード＋𝕏投稿画面を開く
    var saved = platDownload();
    var url = 'https://twitter.com/intent/tweet?text=' + encodeURIComponent(text);
    try { window.open(url, '_blank', 'noopener,noreferrer'); } catch (e) {}
    platShareStatus((saved ? 'カード画像（PNG）を保存しました。' : '') + '𝕏の投稿画面を開きました。' + (saved ? '「画像を追加」から保存したPNGを添付してください。' : ''), 'info');
  }
  function platNativeShare() {
    var st = platCard.state || rankPlatState();
    if (!st) return;
    var text = platCard.text || rankPlatShareText(st);
    var file = platCard.file;
    var canFiles = !!(file && navigator.share && navigator.canShare);
    if (canFiles) { try { canFiles = !!navigator.canShare({ files: [file] }); } catch (e) { canFiles = false; } }
    if (canFiles) {
      platShareStatus('共有シートを開いています…', 'info');
      navigator.share({ files: [file], text: text }).then(function () {
        platShareStatus('共有シートへ渡しました。𝕏を選ぶと画像＋文面でそのまま投稿できます。', '');
      }).catch(function (err) {
        if (err && (err.name === 'AbortError' || err.name === 'NotAllowedError')) { platShareStatus('', ''); return; }
        platFallbackX(text);
      });
      return;
    }
    platFallbackX(text);
  }
  function platOpenXText() {
    var st = platCard.state || rankPlatState();
    if (!st) return;
    var text = platCard.text || rankPlatShareText(st);
    var url = 'https://twitter.com/intent/tweet?text=' + encodeURIComponent(text);
    var w = null;
    try { w = window.open(url, '_blank', 'noopener,noreferrer'); } catch (e) {}
    if (!w) platShareStatus('ポップアップがブロックされました。文面をコピーして𝕏に貼り付けてください。', 'err');
    else platShareStatus('𝕏の投稿画面を開きました（テキストのみ）。', 'info');
  }

  function rankRenderReset() {
    var rs = document.getElementById('rank-reset');
    var rsum = document.getElementById('rank-reset-sum');
    if (!rs && !rsum) return;
    var left = rankResetAtMs(RANK.weekKey || rankCurWeekKey()) - Date.now();
    if (left <= 0) {
      if (rs) rs.textContent = 'まもなくリセットされます';
      if (rsum) rsum.innerHTML = '<span class="rr-rs-pre">リセットまで </span>あと まもなく';
      return;
    }
    var dys = Math.floor(left / 86400000);
    var hrs = Math.floor((left % 86400000) / 3600000);
    var mns = Math.floor((left % 3600000) / 60000);
    if (rs) rs.textContent = '次回リセットまで あと ' + dys + '日 ' + hrs + '時間 ' + mns + '分';
    if (rsum) rsum.innerHTML = '<span class="rr-rs-pre">リセットまで </span>あと' + (dys > 0 ? (dys + '日' + hrs + '時間') : (hrs + '時間' + mns + '分'));
  }

  function rankMeState() {
    if (RANK.source === 'preview') return 'プレビュー表示中：サーバー接続後に全ユーザーのランキングが反映されます';
    if (RANK.board === 'cum') {
      var cm = RANK.cumMe;
      if (!cm) return 'バーチャルベットをすると累計資産ランキングに参加できます';
      var cmr = Number(cm.rank);
      if (!isFinite(cmr) || cmr < 1) return '累計順位を集計中です。少し待ってから再読み込みしてください';
      if (cmr <= 10) return '累計資産 第' + cmr + '位（全' + (RANK.cumTotal || 0) + '人中）！ この調子で積み上げよう';
      return '累計資産 ' + cmr + '位（全' + (RANK.cumTotal || 0) + '人中）';
    }
    if (RANK.view === 'prev') {
      var pm = RANK.prevMe;
      if (!pm) return '先週はランキング参加なし';
      var pmr = Number(pm.rank);
      if (!isFinite(pmr) || pmr < 1) return '先週の順位を集計中です。少し待ってから再読み込みしてください';
      if (pmr === 1) return '先週DIAMOND VIP（週間確定 FINAL #1）！ ダイヤモンドカード保持中';
      if (pmr <= 5) return '先週PLATINUM VIP入賞（週間確定 FINAL #' + pmr + '）！ プラチナカード保持中';
      return pmr <= 10 ? '先週GOLD VIP入賞（週間確定 FINAL #' + pmr + '）！ ゴールドカード保持中' : '先週は ' + pmr + ' 位でした';
    }
    var me = RANK.me;
    if (!me) return '名前の登録・バーチャルベットでランキング参加できます';
    var mr = Number(me.rank);
    if (!isFinite(mr) || mr < 1) return '順位を集計中です。少し待ってから再読み込みしてください';
    if (mr === 1) return 'DIAMOND VIP（LIVE #1）！ ダイヤモンドカード解放中';
    if (mr <= 5) return 'PLATINUM VIP（LIVE #' + mr + '）！ プラチナカード解放中';
    if (mr <= 10) return 'GOLD VIP（LIVE #' + mr + '）！ ゴールドカード解放中';
    if (mr <= 100) return 'GOLD VIPまであと ' + (mr - 10) + ' 位';
    return 'TOP100圏外（あと ' + (mr - 100) + ' 位上）';
  }

  // 2026-12-29: ランキングのプレイヤー名検索 — 全角/半角・大文字小文字・ひらがな/カタカナを吸収して比較する。
  function rankSearchNorm(s) {
    var v = String(s == null ? '' : s);
    try { if (v.normalize) v = v.normalize('NFKC'); } catch (e) {}
    v = v.toLowerCase();
    // カタカナ → ひらがな（同じ読みのカタカナ/ひらがな表記を吸収）
    v = v.replace(/[\u30a1-\u30f6]/g, function (c) { return String.fromCharCode(c.charCodeAt(0) - 0x60); });
    return v.replace(/[\s\u3000]+/g, ' ').replace(/^ +| +$/g, '');
  }
  function rankSearchTokens(q) {
    var n = rankSearchNorm(q);
    return n ? n.split(' ').filter(function (t) { return t.length > 0; }) : [];
  }
  function rankSearchHit(e, tokens) {
    if (!tokens || !tokens.length) return true;
    var raw = (e && e.nickname != null && e.nickname !== '') ? e.nickname : (e && e.displayNickname);
    var nm = rankSearchNorm(rankNickLabel(raw));
    for (var i = 0; i < tokens.length; i++) { if (nm.indexOf(tokens[i]) < 0) return false; }
    return true;
  }
  function rankListHtml() {
    var cid = rankCid();
    var isCum = RANK.board === 'cum';
    var arr = isCum ? RANK.cum : (RANK.view === 'prev' ? RANK.prev : RANK.current);
    if (!arr || !arr.length) return '';
    function rowHtml(e, idx) {
      var r = Number(e && e.rank);
      if (!isFinite(r) || r < 1) r = idx + 1;
      var cls = 'rk-row' + (r <= 3 ? ' rk-p' + r : (r <= 10 ? ' rk-vip10' : '')) + (r === 1 ? ' rk-diam' : (r <= 5 ? ' rk-plat' : (r <= 10 ? ' rk-gold' : ''))) + (e.isMe ? ' is-me' : '');
      var badge = r <= 3
        ? '<span class="rk-medal rk-medal-' + r + '" aria-label="' + r + '位">' + ic('medal') + '</span>'
        : '<span class="rk-no" aria-label="' + r + '位">' + r + '</span>';
      var nm = esc(rankNickLabel(e.nickname != null && e.nickname !== '' ? e.nickname : e.displayNickname));
      var net = Number(isCum ? e.cumulativeAssets : e.weeklyNet) || 0;
      var netCls = net > 0 ? ' is-plus' : (net < 0 ? ' is-minus' : ' is-zero');
      // 並び: 順位メダル → [VIPバッジ] → ニックネーム →（自分の行だけ右側に）あなた → 獲得/累計PGcoin
      // 4段階ランク（1位=ダイヤ「DIAMOND」／2〜5位=宝石「PLATINUM」／6〜10位=王冠「GOLD」）
      var tag = r === 1 ? '<span class="rk-vip-tag rk-vip-diam">' + ic('diamond') + 'DIAMOND</span>'
        : (r <= 5 ? '<span class="rk-vip-tag rk-vip-plat">' + ic('gemdot') + 'PLATINUM</span>'
        : (r <= 10 ? '<span class="rk-vip-tag rk-vip-gold">' + ic('crown') + 'GOLD</span>' : ''));
      return '<li class="' + cls + '" data-rank="' + r + '">' + badge + tag +
        '<span class="rk-name"><b>' + nm + '</b></span>' +
        (e.isMe ? '<em class="rk-you">あなた</em>' : '') +
        '<span class="rk-net' + netCls + '">' + pgSigned(net) + '<small>PGcoin</small></span></li>';
    }
    var tokens = rankSearchTokens(RANK.q || '');
    if (!tokens.length) return arr.slice(0, 100).map(rowHtml).join('');
    var hits = [];
    arr.slice(0, 100).forEach(function (e, idx) { if (rankSearchHit(e, tokens)) hits.push(rowHtml(e, idx)); });
    // TOP100圏外の自分自身が名前で一致したときは、一番下に「あなた」の行を出して順位を追えるようにする
    var meIn = hits.join('').indexOf('rk-you') >= 0;
    if (!meIn) {
      var meE = isCum ? RANK.cumMe : (RANK.view === 'prev' ? RANK.prevMe : RANK.me);
      if (meE && Number(meE.rank) > 100 && rankSearchHit(meE, tokens)) {
        hits.push(rowHtml({ nickname: meE.nickname, displayNickname: meE.displayNickname, rank: meE.rank, isMe: true, weeklyNet: meE.weeklyNet, cumulativeAssets: meE.cumulativeAssets }, Number(meE.rank) - 1));
      }
    }
    return hits.join('');
  }

  function rankRenderAll() {
    if (!RANK.inited) return;
    // ニックネーム入力欄（入力中は上書きしない）
    var nick = rankNick();
    var inp = document.getElementById('rank-nick-input');
    if (inp && document.activeElement !== inp) inp.value = nick;
    var vinp = document.getElementById('vip-nick-input');
    if (vinp && document.activeElement !== vinp) vinp.value = nick;
    // 自分の現在順位カード
    var isPrev = RANK.view === 'prev';
    var isCum = RANK.board === 'cum';
    var mv = isCum ? RANK.cumMe : (isPrev ? RANK.prevMe : RANK.me);
    // 2026-12-28: 先週ビューは先週の母数（prevMe.total / prev.length）を分母に使う（今週の人数と混在させない）
    var totN = isCum ? (RANK.cumTotal || 0) : (isPrev ? ((RANK.prevMe && Number(RANK.prevMe.total)) || (RANK.prev ? RANK.prev.length : 0)) : (RANK.total || 0));
    var posK = document.getElementById('rk-me-pos-k');
    if (posK) posK.textContent = isCum ? '累計順位' : '現在の順位';
    var posEl = document.getElementById('rank-me-pos');
    if (posEl) {
      // 2026-12-28: rank が未定義・非数値のときは #undefined / NaN を出さず「—」表示にする
      var mvRank = mv ? Number(mv.rank) : NaN;
      if (mv && isFinite(mvRank) && mvRank >= 1) posEl.innerHTML = '#' + mvRank + '<small>/' + totN + '人中</small>';
      else posEl.innerHTML = '<span class="rk-me-none">—</span>';
    }
    var netK = document.getElementById('rk-me-net-k');
    if (netK) netK.textContent = isCum ? '累計資産' : '今週の獲得';
    var netEl = document.getElementById('rank-me-net');
    if (netEl) {
      var nv = isCum ? pgCumulative() : (isPrev ? (RANK.prevMe ? RANK.prevMe.weeklyNet : 0) : pgWeeklyNet());
      netEl.innerHTML = pgSigned(nv) + '<small>PGcoin</small>';
      netEl.className = 'rk-me-net' + (nv > 0 ? ' is-plus' : (nv < 0 ? ' is-minus' : ' is-zero'));
    }
    var mkEl = document.getElementById('rank-me-nick');
    if (mkEl) { mkEl.textContent = rankNickLabel(nick); mkEl.classList.toggle('is-unset', !rankNickIsSet(nick)); }
    var stEl = document.getElementById('rank-me-state');
    if (stEl) stEl.textContent = rankMeState();
    var notice = document.getElementById('rank-notice');
    if (notice) {
      if (RANK.source === 'preview') {
        notice.removeAttribute('hidden');
        notice.textContent = RANK.noticeMsg || 'ランキング準備中 — 現在はプレビュー表示（サンプル＋あなたの成績）です。';
      } else {
        notice.setAttribute('hidden', '');
        notice.textContent = '';
      }
    }
    Array.prototype.forEach.call(document.querySelectorAll('.rk-seg-btn[data-rk-week]'), function (b) {
      var on = b.getAttribute('data-rk-week') === RANK.view;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    Array.prototype.forEach.call(document.querySelectorAll('.rk-board-btn[data-rk-board]'), function (b) {
      var on = b.getAttribute('data-rk-board') === RANK.board;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    rkWeekSegSync();
    var ol = document.getElementById('rank-list');
    if (ol) {
      ol.innerHTML = rankListHtml();
      ol.setAttribute('aria-label', isCum ? '累計資産ランキング TOP100' : '週間PGcoinランキング TOP100');
    }
    var em = document.getElementById('rank-empty');
    if (em) {
      var arr = isCum ? RANK.cum : (RANK.view === 'prev' ? RANK.prev : RANK.current);
      if (arr && arr.length) { em.setAttribute('hidden', ''); }
      else {
        em.removeAttribute('hidden');
        em.textContent = isCum ? '累計資産ランキングはまだありません。バーチャルベットで資産を積み上げよう！' : (RANK.view === 'prev' ? '先週のランキングはまだありません' : 'まだ参加者がいません。バーチャルベットで1位を狙おう！');
      }
    }
    // 2026-12-29: プレイヤー名検索（入力欄・クリアボタン・ヒット件数/該当なしの同期）
    var sInp = document.getElementById('rank-search-input');
    if (sInp && document.activeElement !== sInp) sInp.value = RANK.q || '';
    var sClr = document.getElementById('rank-search-clear');
    if (sClr) { if (String(RANK.q || '').length) sClr.removeAttribute('hidden'); else sClr.setAttribute('hidden', ''); }
    var sMsg = document.getElementById('rank-search-msg');
    if (sMsg) {
      var sToks = rankSearchTokens(RANK.q || '');
      var sArr = isCum ? RANK.cum : (isPrev ? RANK.prev : RANK.current);
      if (!sToks.length || !sArr || !sArr.length) { sMsg.setAttribute('hidden', ''); sMsg.textContent = ''; sMsg.classList.remove('is-none'); }
      else {
        var sHits = document.querySelectorAll('#rank-list .rk-row').length;
        sMsg.removeAttribute('hidden');
        if (sHits > 0) { sMsg.classList.remove('is-none'); sMsg.textContent = '「' + RANK.q + '」の検索結果：' + sHits + '件'; }
        else { sMsg.classList.add('is-none'); sMsg.textContent = '該当なし：「' + RANK.q + '」に一致するプレイヤーが見つかりませんでした'; }
      }
    }
    var up = document.getElementById('rank-updated');
    if (up) {
      if (RANK.source !== 'api') up.textContent = 'プレビュー';
      else {
        var nUp = isCum ? (RANK.cumTotal || 0) : (isPrev ? (RANK.prev || []).length : (RANK.total || 0));
        up.textContent = nUp ? nUp + '人参加' : '';
      }
    }
    rankApplyPlatinum();
    rankRenderReset();
    rankRenderBets();
  }

  // 収支・順位: 「週間ランキング｜累計資産ランキング」切替バー(#rk-board-seg)はランキング表示時だけ出す（収支成績・ベット履歴では非表示）
  //   #rk-week-seg（今週｜先週）はランキング表示 かつ 週間ボードのときだけ（累計資産では非表示）
  function rkWeekSegSync() {
    var boardSeg = document.getElementById('rk-board-seg');
    if (boardSeg) {
      var hideB = !!(RANK.sub && RANK.sub !== 'rank');
      if (hideB) boardSeg.setAttribute('hidden', ''); else boardSeg.removeAttribute('hidden');
    }
    var wkSeg = document.getElementById('rk-week-seg');
    if (wkSeg) {
      var hide = (RANK.board === 'cum') || (RANK.sub && RANK.sub !== 'rank');
      if (hide) wkSeg.setAttribute('hidden', ''); else wkSeg.removeAttribute('hidden');
    }
  }

  // サブピル切替（週間ランキング＝初期表示／収支成績／ベット履歴）
  function rankSetSub(sub) {
    RANK.sub = (sub === 'my' || sub === 'tickets' || sub === 'vip') ? sub : 'rank';
    Array.prototype.forEach.call(document.querySelectorAll('.rk-subtab[data-rk-view]'), function (b) {
      var on = b.getAttribute('data-rk-view') === RANK.sub;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    var my = document.getElementById('rank-view-my');
    var tk = document.getElementById('rank-view-tickets');
    var vp = document.getElementById('rank-view-vip');
    var bd = document.getElementById('rank-view-board');
    if (my) { if (RANK.sub === 'my') my.removeAttribute('hidden'); else my.setAttribute('hidden', ''); }
    if (tk) { if (RANK.sub === 'tickets') tk.removeAttribute('hidden'); else tk.setAttribute('hidden', ''); }
    if (vp) { if (RANK.sub === 'vip') vp.removeAttribute('hidden'); else vp.setAttribute('hidden', ''); }
    if (bd) { if (RANK.sub === 'rank') bd.removeAttribute('hidden'); else bd.setAttribute('hidden', ''); }
    rkWeekSegSync();
    if (RANK.sub === 'tickets') rankRenderBets();
    if (RANK.sub === 'vip') {
      rkRenderVip();
      // VIPルームの今日（またはアーカイブ日）の投稿データを取得して、自分の投稿を履歴へ同期
      vrInit();
      if (VR.available) vrFetch(false);
    }
    if (RANK.sub === 'rank' && RANK.available && !RANK.loading && Date.now() - RANK.lastFetch > 4000) rankFetch(false);
    hitUnreadAutoClear();
  }

  // ベット履歴（自分のバーチャルベット一覧：結果待ち＋精算済みを新しい順に）
  function rbBetChipsHtml(t) {
    if (t.form && t.form.mode === 'single' && t.bets.length > 8) {
      return '<span class="rb-bet-form">3連単シングル（有効' + t.bets.length + '点）</span>';
    }
    if (t.kind === 'form' && t.bets.length > 8) {
      var f = t.form || { first: [], second: [], third: [] };
      return '<span class="rb-bet-form">1着[' + esc(f.first.join(',')) + '] → 2着[' + esc(f.second.join(',')) + '] → 3着[' + esc(f.third.join(',')) + ']（有効' + t.bets.length + '点）</span>';
    }
    return (t.bets || []).map(function (b) {
      var p = String(b.t).split('-');
      return '<span class="rb-bet">' + p.map(function (x) { return '<span class="tb b' + esc(x) + '">' + esc(x) + '</span>'; }).join('<span class="t-dash">-</span>') + '<em>' + fmtInt(b.amt) + '</em></span>';
    }).join('');
  }
  function rbJumpBtn(t) {
    return '<button type="button" class="rb-jump" data-goto-venue="' + esc(t.jcd) + '" data-goto-rno="' + (parseInt(t.rno, 10) || 0) + '" data-goto-tab="air" aria-label="' + esc((t.venue || '') + ' ' + t.rno + 'R へ飛ぶ') + '">そのレースへ飛ぶ →</button>';
  }
  function rbKindLabel(t, isFree) {
    if (!isFree) return t.kind === 'quick' ? '厳選5点' : ((t.form && t.form.mode === 'single') ? 'シングル' : 'フォーメーション');
    return t.kind === 'quick' ? '厳選5点' : (t.kind === 'chal' ? 'チャレンジ5点' : ((t.form && t.form.mode === 'box') ? 'ボックス' : (((t.form && t.form.mode === 'single') || t.kind === 'single') ? 'シングル' : 'フォーメーション')));
  }
  function rbFreeTagHtml(isFree) {
    return isFree ? '<em class="rb-freetag">' + PG_EMOJI_COIN + ' フリープレイ</em>' : '';
  }
  function rankRenderBets() {
    if (!pg) return;
    var openList = document.getElementById('rb-open-list');
    var setList = document.getElementById('rb-settled-list');
    if (!openList || !setList) return;
    var isFree = RANK.betSrc === 'free';
    var normAll = (pg.tickets || []);
    var freeAll = pgFreeTicketList();
    // 通常ベット｜🪙 フリープレイ の切替ピル＋件数バッジ
    Array.prototype.forEach.call(document.querySelectorAll('.rb-src-btn[data-rb-src]'), function (b) {
      var on = (b.getAttribute('data-rb-src') === 'free') === isFree;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    var nn = document.getElementById('rb-src-n-normal'); if (nn) nn.textContent = String(normAll.length);
    var fn = document.getElementById('rb-src-n-free'); if (fn) fn.textContent = String(freeAll.length);
    var fnote = document.getElementById('rb-free-note'); if (fnote) { if (isFree) fnote.removeAttribute('hidden'); else fnote.setAttribute('hidden', ''); }
    var kO = document.getElementById('rb-open-k'); if (kO) kO.textContent = isFree ? '結果待ち' : '結果待ち（発券中）';
    var kS = document.getElementById('rb-settled-k'); if (kS) kS.textContent = isFree ? '精算済み' : '精算済み（確定）';
    var kT = document.getElementById('rb-stake-k'); if (kT) kT.textContent = isFree ? '購入合計（参考）' : '投票合計';
    openList.setAttribute('aria-label', isFree ? '結果待ちのフリープレイ' : '結果待ちの投票');
    setList.setAttribute('aria-label', isFree ? '精算済みのフリープレイ' : '精算済みの投票');
    var tickets = (isFree ? freeAll : normAll).slice().reverse();
    var open = tickets.filter(function (t) { return t.status === 'open'; });
    var settled = tickets.filter(function (t) { return t.status === 'settled'; });
    var totalStake = 0;
    tickets.forEach(function (t) { totalStake += Number(t.stake) || 0; });
    var oc = document.getElementById('rb-open-count'); if (oc) oc.innerHTML = open.length + '<small>件</small>';
    var sc = document.getElementById('rb-settled-count'); if (sc) sc.innerHTML = settled.length + '<small>件</small>';
    var ts = document.getElementById('rb-total-stake'); if (ts) { ts.innerHTML = fmtInt(totalStake) + '<small>PGcoin</small>'; fitShrink(ts, ts.parentNode, 19, 11); }
    var oe = document.getElementById('rb-open-empty'); if (oe) { if (open.length) oe.setAttribute('hidden', ''); else oe.removeAttribute('hidden'); }
    var se = document.getElementById('rb-settled-empty'); if (se) { if (settled.length) se.setAttribute('hidden', ''); else se.removeAttribute('hidden'); }
    openList.innerHTML = open.map(function (t) {
      var kind = rbKindLabel(t, isFree);
      return '<li class="rb-item rb-open' + (isFree ? ' rb-free' : '') + '" data-tid="' + esc(t.id) + '">' +
        '<div class="rb-head"><span class="rb-race"><b>' + esc(t.venue || '') + ' ' + t.rno + 'R</b><em>' + kind + ' ・ ' + (t.bets ? t.bets.length : 0) + '点</em>' + rbFreeTagHtml(isFree) + '</span>' +
        '<span class="rb-stake">合計 ' + fmtInt(t.stake) + '<small>PGcoin' + (isFree ? '（マンバリ・参考）' : '') + '</small></span></div>' +
        '<div class="rb-bets">' + rbBetChipsHtml(t) + '</div>' +
        '<div class="rb-foot"><span class="rb-date">' + esc(t.date || '') + (t.close ? ' ・ 締切 ' + esc(t.close) : '') + ' ・ 結果待ち</span>' + rbJumpBtn(t) + '</div></li>';
    }).join('');
    setList.innerHTML = settled.map(function (t) {
      var kind = rbKindLabel(t, isFree);
      if (t.refunded) {
        // 中止・不成立（返還）: 通常は掛け金を全額残高に戻す。フリープレイは参考表示のみで残高は動かさない。
        var rStake = Number(t.stake) || 0;
        var rLab = t.refundReason || '中止';
        return '<li class="rb-item rb-refund' + (isFree ? ' rb-free' : '') + '" data-tid="' + esc(t.id) + '" data-refund="1" data-net="0">' +
          '<div class="rb-head"><span class="rb-race"><b>' + esc(t.venue || '') + ' ' + t.rno + 'R</b><em>' + kind + ' ・ ' + (t.bets ? t.bets.length : 0) + '点</em>' + rbFreeTagHtml(isFree) + '</span>' +
          '<span class="rb-pl is-zero">±0 PGcoin</span></div>' +
          '<div class="rb-bets">' + rbBetChipsHtml(t) + '</div>' +
          '<div class="rb-fin"><span class="rb-fin-tx">投資 ' + fmtInt(rStake) + ' → 返還 ' + fmtInt(rStake) + ' PGcoin' + (isFree ? '（参考）' : '') + '</span><span class="rb-tag is-refund">' + esc(rLab) + '・返還</span></div>' +
          '<div class="rb-foot"><span class="rb-date">' + esc(t.date || '') + ' ・ ' + esc(rLab) + (isFree ? '（参考・残高は変わりません）' : '（掛け金全額を残高に自動返還）') + '</span>' + rbJumpBtn(t) + '</div></li>';
      }
      var ordArr = (t.result && t.result.o) ? t.result.o.slice(0, 3) : null;
      var ord = ordArr ? ordArr.join('-') : '—';
      var stake = Number(t.stake) || 0;
      var payout = Number(t.payout) || 0;
      var bonus = Number(t.bonus) || 0;
      // 純収支＝払戻＋万舟祝儀−掛け金。的中でも払戻＜投資のトリガミはマイナス（赤）で表示する。
      var net = payout + bonus - stake;
      var trigami = !!(t.hit && net < 0);
      var fin = '投資 ' + fmtInt(stake) + (isFree ? '（マンバリ）' : '') + ' → 払戻 ' + fmtInt(payout) + ' PGcoin' + (isFree ? '（参考）' : '') + (bonus ? ' ＋ 万舟祝儀 +' + fmtInt(bonus) : '');
      var tag = t.hit ? (trigami ? '的中・トリガミ' : '的中！') : 'はずれ';
      var tagCls = t.hit ? (trigami ? 'is-trigami' : 'is-hit') : 'is-miss';
      // 確定結果（公式ボートカラー艇番チップ）＋確定オッズ（払戻金÷100＝倍率 / 公式払戻金）を強調ボックスで表示
      var pNum = (t.result && t.result.p != null && t.result.p !== '') ? Number(t.result.p) : null;
      var hasP = pNum !== null && isFinite(pNum) && pNum > 0;
      var pTxt = hasP ? (fmtOdds(pNum / 100) + '倍 / ' + fmtInt(pNum) + '円') : '';
      var oChips = ordArr ? ordArr.map(function (x) { return '<span class="tb b' + esc(x) + '">' + esc(x) + '</span>'; }).join('<i class="t-dash">-</i>') : '<span class="rb-res-none">—</span>';
      var tpop = popNumTxt(resPopFor(t.result, t.date, t.jcd, t.rno));
      var resBox = '<div class="rb-resbox' + (t.hit ? (trigami ? ' is-trigami' : ' is-hitres') : ' is-missres') + '" aria-label="確定結果 3連単 ' + esc(ord) + (tpop ? ' ' + esc(tpop) : '') + (hasP ? ' 確定オッズ ' + esc(pTxt) : '') + '">' +
        '<div class="rb-res-l"><span class="rb-res-k">確定結果<span class="rb-res-sub">3連単</span></span><span class="rb-res-ord">' + oChips + '</span>' + (tpop ? '<span class="pop-pill rb-res-pop">' + esc(tpop) + '</span>' : '') + '</div>' +
        (hasP
          ? '<div class="rb-res-r"><span class="rb-res-k">確定オッズ</span><span class="rb-res-ov"><b>' + esc(fmtOdds(pNum / 100)) + '</b><small>倍</small></span><span class="rb-res-sl" aria-hidden="true">/</span><span class="rb-res-ov rb-res-yen"><b>' + fmtInt(pNum) + '</b><small>円</small></span></div>'
          : '') +
        '</div>';
      if (t.hit) {
        // 的中カード: VIPルームの的中カード（is-hit）と同じ漆黒×金のリッチデザイン。
        // 上部に 的中！ バッジ＋純収支の金箔リボン、下部は確定結果ボックス（日付は出さない）。
        return '<li class="rb-item rb-hit rb-hitlux' + (trigami ? ' rb-trigami' : '') + (isFree ? ' rb-free' : '') + '" data-tid="' + esc(t.id) + '" data-hit="1" data-net="' + net + '">' +
          '<div class="rb-hitbar">' +
          '<span class="rb-tag ' + tagCls + '">' + ic(trigami ? 'warn' : 'crown') + ' ' + tag + '</span>' +
          '<span class="rb-pl ' + (net > 0 ? 'is-plus' : (net < 0 ? 'is-minus' : 'is-zero')) + '">' + pgSigned(net) + ' PGcoin' + (isFree ? '<small>（参考）</small>' : '') + '</span>' +
          '</div>' +
          '<div class="rb-head"><span class="rb-race"><b>' + esc(t.venue || '') + ' ' + t.rno + 'R</b><em>' + kind + ' ・ ' + (t.bets ? t.bets.length : 0) + '点</em>' + rbFreeTagHtml(isFree) + '</span></div>' +
          '<div class="rb-bets">' + rbBetChipsHtml(t) + '</div>' +
          resBox +
          '<div class="rb-fin"><span class="rb-fin-tx">' + fin + '</span></div>' +
          '<div class="rb-foot rb-foot-hit">' + rbJumpBtn(t) + '</div></li>';
      }
      return '<li class="rb-item rb-miss' + (isFree ? ' rb-free' : '') + '" data-tid="' + esc(t.id) + '" data-hit="0" data-net="' + net + '">' +
        '<div class="rb-head"><span class="rb-race"><b>' + esc(t.venue || '') + ' ' + t.rno + 'R</b><em>' + kind + ' ・ ' + (t.bets ? t.bets.length : 0) + '点</em>' + rbFreeTagHtml(isFree) + '</span>' +
        '<span class="rb-pl ' + (net > 0 ? 'is-plus' : (net < 0 ? 'is-minus' : 'is-zero')) + '">' + pgSigned(net) + ' PGcoin' + (isFree ? '<small>（参考）</small>' : '') + '</span></div>' +
        '<div class="rb-bets">' + rbBetChipsHtml(t) + '</div>' +
        resBox +
        '<div class="rb-fin"><span class="rb-fin-tx">' + fin + '</span><span class="rb-tag ' + tagCls + '">' + tag + '</span></div>' +
        '<div class="rb-foot"><span class="rb-date">' + esc(t.date || '') + (isFree ? ' ・ フリープレイ（残高・成績に反映されません）' : '') + '</span>' + rbJumpBtn(t) + '</div></li>';
    }).join('');
  }

  function rankNickErrorMsg(err) {
    if (err === 'duplicate_nickname') return 'このニックネームはすでに使われています。別の名前にしてください';
    if (err === 'reserved_nickname') return 'その名前は使えません。別の名前にしてください';
    if (err === 'ng_word') return 'そのニックネームは使用できません。別の名前にしてください';
    if (err === 'kv_write_limit') return 'ただいまアクセス集中のため登録・投稿が一時混み合っています。しばらくしてからお試しください';
    return '';
  }
  function rankSetMsg(id, text, kind) {
    var el = document.getElementById(id);
    if (!el) return;
    el.textContent = text || '';
    el.className = 'rk-nick-msg' + (kind ? ' is-' + kind : '');
  }
  // ニックネームの簡易NG（サーバー worker.js 側と同じ基準）: 記号・絵文字だけの名前／明らかなNG語
  var RK_NG_WORDS = ['死ね', 'しね', 'シネ', '殺す', 'ころす', 'コロス', 'くたばれ', '消えろ', '爆破予告', 'うんこ', 'うんち', 'ちんこ', 'ちんぽ', 'まんこ', 'せっくす', 'セックス', 'ポルノ', 'エロ画像', 'バカ', 'ばか', 'アホ', 'あほ', 'クソ', 'くそ', 'カス', 'ブス', 'デブ', 'ハゲ', 'きもい', 'キモい', 'うざい', 'ウザい', 'ガイジ', 'キチガイ', 'きちがい', '基地外', 'fuck', 'fck', 'shit', 'bitch', 'asshole', 'cunt', 'dick', 'pussy', 'nigger', 'nigga', 'porn', 'sex'];
  var RK_NICK_WORD_RE = /[0-9A-Za-z\u3041-\u3096\u30A1-\u30FA\u30FC\u4E00-\u9FFF\uFF10-\uFF19\uFF21-\uFF3A\uFF41-\uFF5A\uFF66-\uFF9F]/;
  function rankNickHasNg(raw) {
    var low = String(raw || '').toLowerCase();
    for (var i = 0; i < RK_NG_WORDS.length; i++) {
      if (low.indexOf(RK_NG_WORDS[i].toLowerCase()) >= 0) return true;
    }
    return false;
  }
  function rankValidateNick(raw) {
    var v = String(raw == null ? '' : raw);
    try { v = v.normalize('NFKC'); } catch (e) {}
    v = v.replace(/[\u0000-\u001F\u007F\u200B-\u200F\u2028-\u202E\u2060\uFEFF]/g, '').replace(/\s+/g, ' ').trim();
    if (!v) return { ok: false, msg: 'ニックネームを入力してください（1〜10文字）' };
    if (/[<>"'`\\&]/.test(v)) return { ok: false, msg: '使用できない文字が含まれています（< > " \' など）' };
    if (Array.from(v).length > 10) return { ok: false, msg: 'ニックネームは10文字以内で入力してください' };
    if (!RK_NICK_WORD_RE.test(v)) return { ok: false, msg: 'ニックネームは文字・数字を含めて入力してください（記号や絵文字だけは使えません）' };
    if (rankNickHasNg(v)) return { ok: false, msg: 'そのニックネームは使用できません。別の名前にしてください' };
    if (v.toLowerCase() === RK_DEFAULT_NICK.toLowerCase()) return { ok: false, msg: 'その名前は使えません。別の名前にしてください' };
    return { ok: true, value: v };
  }
  // ニックネーム登録（Promise<{ok:true,value}|{ok:false,msg,error}>）。
  // 既存の /api/ranking（重複チェック）と同じ検証を通し、VIPカード・ランキング双方へ即反映する。
  function rankRegisterNickname(raw) {
    return new Promise(function (resolve) {
      var chk = rankValidateNick(raw);
      if (!chk.ok) { resolve({ ok: false, msg: chk.msg, error: 'invalid_nickname' }); return; }
      var oldNick = RANK.savedNick || '';
      rankSaveNick(chk.value);
      if (RANK.source === 'preview' || !RANK.available || !RANK.ready) {
        if (RANK.source === 'preview') { if (RANK.err) rankSelfOnly(); else rankBuildPreview(); }
        RANK.savedNick = chk.value;
        rankRenderAll();
        resolve({ ok: true, value: chk.value });
        return;
      }
      rankRenderAll();
      rankPost(true).then(function (res) {
        if (res && res.ok) {
          RANK.savedNick = chk.value;
          rankRenderAll();
          resolve({ ok: true, value: chk.value });
          return;
        }
        // 重複（409）・拒否・通信失敗はローカル保存を元に戻す（未登録の人は未登録のまま）
        rankSaveNick(oldNick);
        RANK.lastSig = '';
        var i1 = document.getElementById('rank-nick-input'); if (i1) i1.value = oldNick;
        var i2 = document.getElementById('vip-nick-input'); if (i2) i2.value = oldNick;
        rankRenderAll();
        var err = res && res.error;
        var msg = rankNickErrorMsg(err) || (res && res.message) || '保存に失敗しました。時間をおいてお試しください';
        resolve({ ok: false, msg: msg, error: err || '' });
      });
    });
  }
  function rankSaveNickname(raw, msgId) {
    var chk = rankValidateNick(raw);
    if (!chk.ok) { rankSetMsg(msgId, chk.msg, 'err'); return; }
    rankSetMsg(msgId, '保存中…', '');
    rankRegisterNickname(chk.value).then(function (res) {
      if (res.ok) {
        rankSetMsg(msgId, 'ニックネームを保存しました（' + res.value + '）', 'ok');
        var f = document.getElementById('vip-nick-form');
        if (f && msgId === 'vip-nick-msg') f.setAttribute('hidden', '');
        var eb = document.getElementById('vip-nick-edit');
        if (eb) eb.setAttribute('aria-expanded', 'false');
      } else {
        rankSetMsg(msgId, res.msg || '保存に失敗しました。時間をおいてお試しください', 'err');
      }
    });
  }

  // ---------------------------------------------------------------- バーチャルベット時のニックネーム登録ゲート
  // 未登録のまま「バーチャルベットする」「厳選5点をバーチャルベットする」「無料予想でチャレンジ！」を押した時、
  // 発券前に黒×ゴールドの登録モーダルを開き、登録完了後に押したベット操作をそのまま自動続行する。
  var pgNickGate = { proceed: null, returnEl: null, busy: false, label: '登録してバーチャルベットする' };
  function pgNickGateMsg(text, kind) {
    var el = document.getElementById('nick-gate-msg');
    if (!el) return;
    el.textContent = text || '';
    el.className = 'nk-msg' + (kind ? ' is-' + kind : '');
  }
  function pgNickGateBusy(on) {
    pgNickGate.busy = !!on;
    var btn = document.getElementById('nick-gate-submit');
    if (!btn) return;
    btn.disabled = !!on;
    var tx = btn.querySelector('.nk-go-tx');
    if (tx) tx.textContent = on ? '登録中…' : (pgNickGate.label || '登録してバーチャルベットする');
  }
  function pgNickGateOpen(opts) {
    var pop = document.getElementById('nick-gate');
    if (!pop) { if (opts && opts.proceed) opts.proceed(); return; }
    pgNickGate.proceed = (opts && opts.proceed) || null;
    pgNickGate.returnEl = (opts && opts.returnEl) || document.activeElement;
    pgNickGate.label = (opts && opts.submitLabel) || '登録してバーチャルベットする';
    var isPost = !!(opts && opts.kind === 'post');
    var gTitle = document.getElementById('nick-gate-title');
    var gLead = document.getElementById('nick-gate-lead');
    var gCancel = document.getElementById('nick-gate-cancel');
    if (gTitle) gTitle.textContent = isPost ? 'カード名義を登録して投稿' : 'カード名義を登録して発券';
    if (gLead) gLead.innerHTML = isPost
      ? 'VIPルームへの予想投稿には<b>カード名義（ニックネーム）</b>の登録が必要です。登録すると、そのまま投稿の入力に進みます。'
      : 'バーチャルベットの発券には<b>カード名義（ニックネーム）</b>の登録が必要です。登録すると、そのまま発券が完了します。';
    if (gCancel) gCancel.textContent = isPost ? 'キャンセル（投稿しない）' : 'キャンセル（ベットしない）';
    var pend = document.getElementById('nick-gate-pend');
    if (pend) {
      if (opts && opts.detail) { pend.textContent = opts.detail; pend.removeAttribute('hidden'); }
      else { pend.textContent = ''; pend.setAttribute('hidden', ''); }
    }
    var inp = document.getElementById('nick-gate-input');
    if (inp) inp.value = '';
    pgNickGateMsg('', '');
    pgNickGateBusy(false);
    var mask = document.getElementById('nick-gate-mask');
    pop.removeAttribute('hidden');
    if (mask) mask.removeAttribute('hidden');
    try { document.documentElement.classList.add('nk-lock'); } catch (e) {}
    if (inp) { try { inp.focus({ preventScroll: true }); } catch (e) { try { inp.focus(); } catch (e2) {} } }
  }
  function pgNickGateHide() {
    var pop = document.getElementById('nick-gate');
    var mask = document.getElementById('nick-gate-mask');
    if (pop) pop.setAttribute('hidden', '');
    if (mask) mask.setAttribute('hidden', '');
    try { document.documentElement.classList.remove('nk-lock'); } catch (e) {}
  }
  function pgNickGateClose() {
    var pop = document.getElementById('nick-gate');
    if (!pop || pop.hasAttribute('hidden')) return;
    pgNickGateHide();
    var ret = pgNickGate.returnEl;
    pgNickGate.proceed = null; pgNickGate.returnEl = null;
    pgNickGateBusy(false);
    if (ret && ret.focus) { try { ret.focus({ preventScroll: true }); } catch (e) {} }
  }
  function pgNickGateSubmit(e) {
    if (e) e.preventDefault();
    if (pgNickGate.busy) return;
    var inp = document.getElementById('nick-gate-input');
    var chk = rankValidateNick(inp ? inp.value : '');
    if (!chk.ok) { pgNickGateMsg(chk.msg, 'err'); if (inp) { try { inp.focus(); } catch (er) {} } return; }
    pgNickGateBusy(true);
    pgNickGateMsg('登録中…', '');
    rankRegisterNickname(chk.value).then(function (res) {
      pgNickGateBusy(false);
      if (!res.ok) { pgNickGateMsg(res.msg || '保存に失敗しました。時間をおいてお試しください', 'err'); return; }
      var proceed = pgNickGate.proceed;
      pgNickGate.proceed = null; pgNickGate.returnEl = null;
      pgNickGateHide();
      pgNickGateMsg('', '');
      showToast('カード名義「' + res.value + '」で登録しました');
      if (proceed) proceed();
    });
  }

  // API 取得（GET /api/ranking）
  function rankFetch(silent) {
    if (!RANK.available || RANK.loading) return Promise.resolve();
    RANK.loading = true;
    var cid = rankCid();
    return fetch(RK_API + '?clientId=' + encodeURIComponent(cid) + '&t=' + Date.now(), { cache: 'no-store', headers: { accept: 'application/json' } })
      .then(function (r) {
        return r.json().then(function (j) { return { ok: r.ok, status: r.status, j: j }; }, function () { return { ok: r.ok, status: r.status, j: null }; });
      })
      .then(function (res) {
        RANK.loading = false;
        var j = res.j;
        if (!res.ok || !j || j.ok === false) { rankFallback(); return; }
        RANK.ready = j.ready !== false;
        if (j.weekKey) RANK.weekKey = j.weekKey;
        if (j.prevWeekKey) RANK.prevWeekKey = j.prevWeekKey;
        if (j.weekEnd) RANK.weekEnd = j.weekEnd;
        if (!RANK.ready) {
          RANK.source = 'preview';
          RANK.noticeMsg = 'ランキング準備中 — RANKING_KV が接続されると、みんなの週間ランキングが自動で反映されます。';
          rankBuildPreview();
          rankRenderAll();
          return;
        }
        var prevSource = RANK.source;
        RANK.source = 'api';
        RANK.err = false;
        RANK.noticeMsg = '';
        RANK.current = Array.isArray(j.ranking) ? j.ranking : [];
        RANK.prev = Array.isArray(j.prevRanking) ? j.prevRanking : [];
        RANK.prevTop10 = Array.isArray(j.prevTop10) ? j.prevTop10 : null;
        RANK.prevMeFinal = j.prevMeFinal || null;
        RANK.prevFinal = j.prevFinal || null;
        RANK.total = Number(j.total) || RANK.current.length;
        RANK.cum = Array.isArray(j.cumRanking) ? j.cumRanking : [];
        RANK.cumMe = j.cumMe || null;
        RANK.cumTotal = Number(j.cumTotal) || RANK.cum.length;
        var localNet = pgWeeklyNet();
        if (j.me) { RANK.me = j.me; RANK.meOpt = false; }
        else if (RANK.meOpt && RANK.me && RANK.me.weeklyNet === localNet) { /* 書き込み直後の結果整合は楽観表示を維持（POST直後だけ） */ }
        else { RANK.me = null; RANK.meOpt = false; }
        RANK.prevMe = j.prevMe || null;
        RANK.updatedAt = j.updatedAt || '';
        RANK.lastFetch = Date.now();
        rankRenderAll();
        if (prevSource !== 'api') rankWalletChanged();
        else if (!silent) rankScheduleSync();
      })
      .catch(function () { RANK.loading = false; rankFallback(); });
  }
  // API 取得失敗時の表示: 架空のサンプル参加者は出さず、自分の成績だけ（または直前に取れた実データ）を出す
  function rankSelfOnly() {
    var cid = rankCid();
    var net = pgWeeklyNet();
    var nick = rankNick();
    RANK.meOpt = false;
    if (!(rankNickIsSet() || pgWeekActive() || !!(pg && (pg.tickets || []).length))) {
      // 未参加の初見ユーザーは順位なし（API取得失敗時に架空の1位を出さない）
      RANK.current = []; RANK.total = 0; RANK.me = null;
      RANK.cum = []; RANK.cumTotal = 0; RANK.cumMe = null;
      RANK.prev = []; RANK.prevMe = null; RANK.prevTop10 = null; RANK.prevMeFinal = null; RANK.prevFinal = null;
      return;
    }
    var row = { clientId: cid, nickname: nick, displayNickname: rankDisplayNick(nick), weeklyNet: net, me: true, isMe: true, updatedAt: '', rank: 1 };
    RANK.current = [row];
    RANK.total = 1;
    RANK.me = row;
    var cumRow = { clientId: cid, nickname: nick, displayNickname: rankDisplayNick(nick), cumulativeAssets: pgCumulative(), me: true, isMe: true, updatedAt: '', rank: 1, inTop100: true };
    RANK.cum = [cumRow];
    RANK.cumTotal = 1;
    RANK.cumMe = cumRow;
    RANK.prev = []; RANK.prevMe = null; RANK.prevTop10 = null; RANK.prevMeFinal = null; RANK.prevFinal = null;
  }
  function rankFallback() {
    var hadReal = !!(RANK.source === 'api' && RANK.current && RANK.current.length);
    RANK.source = 'preview';
    RANK.err = true;
    RANK.noticeMsg = 'ランキングを一時的に取得できませんでした。少し時間をおいて再読み込みしてください。';
    if (!hadReal) rankSelfOnly();
    rankRenderAll();
  }

  // API 保存（POST /api/ranking）
  // 2026-12-28: 偽装対策として wallet 証明（今週のベット控え・復活ボーナス・VIP的中ボーナス）を同梱する。
  //  worker.js 側で再計算し、公式 results と照合できた値だけを保存する。
  function rankWalletProof(wk) {
    if (!pg) return null;
    wk = wk || rankCurWeekKey();
    var out = {
      v: 1,
      balance: Math.round(Number(pg.balance) || 0),
      cumulative: Math.round(Number(pg.cumulative) || 0),
      tickets: [], revives: [], vrBonus: []
    };
    (pg.tickets || []).forEach(function (t) {
      if (!t || rankWeekKey(t.date) !== wk) return;
      if (out.tickets.length >= 300) return;
      var bets = (t.bets || []).slice(0, 120).map(function (b) {
        return [String(b && b.t != null ? b.t : ''), Math.round(Number(b && b.amt) || 0)];
      });
      out.tickets.push({
        d: String(t.date || ''), j: String(t.jcd || ''), r: parseInt(t.rno, 10) || 0,
        st: Math.round(Number(t.stake) || 0),
        stt: t.status === 'settled' ? 'settled' : 'open',
        pay: Math.round(Number(t.payout) || 0), bn: Math.round(Number(t.bonus) || 0),
        hit: !!t.hit, rf: !!t.refunded, bets: bets
      });
    });
    (pg.revives || []).forEach(function (r) {
      if (r && rankWeekKey(r.date) === wk) out.revives.push({ d: String(r.date), amt: Math.round(Number(r.amt) || 0) });
    });
    Object.keys(pg.vrBonus || {}).forEach(function (k) {
      var b = pg.vrBonus[k];
      if (b && rankWeekKey(b.date) === wk) out.vrBonus.push({ d: String(b.date), amt: Math.round(Number(b.amt) || 0) });
    });
    return out;
  }

  function rankPost(force) {
    if (!RANK.available || !RANK.ready) return Promise.resolve(null);
    var cid = rankCid();
    var nick = rankNick();
    var net = pgWeeklyNet();
    var wk = rankCurWeekKey();
    var cum = pgCumulative();
    var sig = [wk, cid, nick, net, Math.round(pg.balance), cum].join('|');
    if (!force && sig === RANK.lastSig) return Promise.resolve(null);
    RANK.lastSig = sig;
    var body = { clientId: cid, nickname: nick, weekKey: wk, weeklyNet: net, balance: Math.max(0, Math.round(pg.balance)), cumulativeAssets: cum, wallet: rankWalletProof(wk) };
    return fetch(RK_API, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) })
      .then(function (r) {
        return r.json().then(function (j) { return { ok: r.ok, status: r.status, j: j }; }, function () { return { ok: r.ok, status: r.status, j: {} }; });
      })
      .then(function (res) {
        var j = res.j || {};
        if (!res.ok || j.ok === false) {
          RANK.lastSig = '';
          if (j.error === 'kv_not_bound') { RANK.ready = false; rankFallback(); }
          // 旧ルールで登録された名前（絵文字だけ・NG語など）がサーバーに拒否された場合は一度だけ案内する
          if ((j.error === 'invalid_nickname' || j.error === 'ng_word') && !RANK.nickNgWarned) {
            RANK.nickNgWarned = true;
            showToast('現在のカード名義は使用できない名前のため保存できません。収支・順位タブで名義を変更してください');
          }
          if ((j.error === 'invalid_score' || j.error === 'invalid_proof' || j.error === 'proof_required' || j.error === 'invalid_cumulative' || j.error === 'invalid_field') && !RANK.proofWarned) {
            RANK.proofWarned = true;
            showToast(j.message || 'スコアの検証に失敗したため保存できませんでした。画面を再読み込みしてお試しください');
          }
          return { ok: false, error: j.error || ('http_' + res.status), message: j.message || '' };
        }
        RANK.ready = true;
        RANK.source = 'api';
        RANK.savedNick = nick;
        if (j.weekKey) RANK.weekKey = j.weekKey;
        // 2026-12-28: rank が数値でない応答（欠損・null 等）は楽観代入せず GET で取り直す（#undefined / NaN を出さない）
        var jRank = Number(j.rank);
        if (j.rank === null || j.rank === undefined || !isFinite(jRank) || jRank < 1) {
          RANK.meOpt = false;
          RANK.lastSig = '';
          rankFetch(true);
          return { ok: true, j: j, pending: true };
        }
        RANK.me = {
          rank: jRank, weeklyNet: j.weeklyNet != null ? j.weeklyNet : net,
          nickname: j.nickname != null ? j.nickname : nick,
          displayNickname: j.displayNickname || rankDisplayNick(nick),
          total: j.total, inTop100: j.inTop100, top10: j.top10,
          tier: j.tier || rankTierOfRank(jRank)
        };
        RANK.meOpt = true;
        var jTot = Number(j.total);
        if (isFinite(jTot) && jTot >= 0) RANK.total = jTot;
        rankRenderAll();
        rankFetch(true);
        return { ok: true, j: j };
      })
      .catch(function () { RANK.lastSig = ''; return { ok: false, error: 'network', message: '' }; });
  }

  // ---------------------------------------------------------------- データ引き継ぎ（別ブラウザ・機種変更用）
  //  POST /api/transfer/create  : この端末の clientId・nickname・PGcoin残高・戦績・ウォレットを引き継ぎコード (PGS-XXXX-XXXX) に保存
  //  POST /api/transfer/restore : 引き継ぎコードからデータを復元し、この端末の localStorage に書き戻してランキングKVとも同期
  var TRF_API = './api/transfer';
  var TRF_BUSY = false;
  function trfSetMsg(id, text, cls) {
    var el = document.getElementById(id);
    if (!el) return;
    el.textContent = text || '';
    el.className = 'trf-msg' + (cls ? ' ' + cls : '');
  }
  function trfCodeFormat(raw) {
    var s = String(raw == null ? '' : raw).toUpperCase().replace(/[^A-Z0-9]/g, '');
    if (s.indexOf('PGS') === 0) s = s.slice(3);
    if (s.length !== 8) return '';
    return 'PGS-' + s.slice(0, 4) + '-' + s.slice(4, 8);
  }
  function trfWalletSnapshot() {
    var w = {};
    try { w = JSON.parse(JSON.stringify(pg || {})); } catch (e) { w = {}; }
    if (Array.isArray(w.tickets) && w.tickets.length > 300) w.tickets = w.tickets.slice(-300);
    return w;
  }
  function trfPost(path, body) {
    return fetch(TRF_API + '/' + path, {
      method: 'POST',
      headers: { 'content-type': 'application/json', accept: 'application/json' },
      body: JSON.stringify(body)
    }).then(function (r) {
      return r.json().then(function (j) { return { ok: r.ok, status: r.status, j: j || {} }; }, function () { return { ok: r.ok, status: r.status, j: {} }; });
    });
  }
  function trfIssue() {
    if (TRF_BUSY) return;
    if (!rankApiOn()) {
      trfSetMsg('trf-issue-msg', '引き継ぎコードはサーバー接続時のみ発行できます（現在はプレビュー表示です）', 'is-err');
      return;
    }
    TRF_BUSY = true;
    var btn = document.getElementById('trf-issue');
    if (btn) btn.disabled = true;
    trfSetMsg('trf-issue-msg', '引き継ぎコードを発行しています…', '');
    var body = {
      clientId: rankCid(),
      nickname: rankNick(),
      balance: Math.max(0, Math.round(Number(pg && pg.balance) || 0)),
      weeklyNet: Math.round(Number(pgWeeklyNet()) || 0),
      wallet: trfWalletSnapshot()
    };
    trfPost('create', body).then(function (res) {
      TRF_BUSY = false;
      if (btn) btn.disabled = false;
      var j = res.j || {};
      if (!res.ok || j.ok === false || !j.code) {
        trfSetMsg('trf-issue-msg', j.message || '引き継ぎコードの発行に失敗しました。時間をおいてお試しください', 'is-err');
        return;
      }
      var box = document.getElementById('trf-code-box');
      var txt = document.getElementById('trf-code-txt');
      if (txt) txt.textContent = j.code;
      if (box) { box.removeAttribute('hidden'); box.classList.add('is-on'); }
      trfSetMsg('trf-issue-msg', '引き継ぎコードを発行しました（180日間有効・最新のコードのみ有効）。別の端末で「復元する」に入力してください。', 'is-ok');
      showToast('引き継ぎコードを発行しました: ' + j.code);
    }).catch(function () {
      TRF_BUSY = false;
      if (btn) btn.disabled = false;
      trfSetMsg('trf-issue-msg', '通信に失敗しました。時間をおいてお試しください', 'is-err');
    });
  }
  function trfCopy() {
    var txt = document.getElementById('trf-code-txt');
    var code = txt ? txt.textContent.trim() : '';
    if (!code || code.indexOf('PGS-') !== 0) return;
    function done(ok) {
      var b = document.getElementById('trf-copy');
      if (b) { b.textContent = ok ? 'コピーしました' : '長押しでコピー'; setTimeout(function () { b.textContent = 'コードをコピー'; }, 1800); }
      if (ok) showToast('引き継ぎコードをコピーしました');
    }
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(code).then(function () { done(true); }, function () { done(false); });
        return;
      }
    } catch (e) { /* fallback below */ }
    try {
      var ta = document.createElement('textarea');
      ta.value = code; ta.setAttribute('readonly', ''); ta.style.position = 'fixed'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.select();
      var ok = document.execCommand && document.execCommand('copy');
      document.body.removeChild(ta);
      done(!!ok);
    } catch (e) { done(false); }
  }
  function trfRestore() {
    if (TRF_BUSY) return;
    if (!rankApiOn()) {
      trfSetMsg('trf-restore-msg', '復元はサーバー接続時のみ利用できます（現在はプレビュー表示です）', 'is-err');
      return;
    }
    var inp = document.getElementById('trf-in');
    var code = trfCodeFormat(inp ? inp.value : '');
    if (!code) {
      trfSetMsg('trf-restore-msg', '引き継ぎコードの形式が正しくありません（例：PGS-ABCD-EFGH）', 'is-err');
      if (inp) { try { inp.focus(); } catch (e) {} }
      return;
    }
    TRF_BUSY = true;
    var btn = document.getElementById('trf-restore');
    if (btn) btn.disabled = true;
    trfSetMsg('trf-restore-msg', '引き継ぎコードを確認しています…', '');
    trfPost('restore', { code: code }).then(function (res) {
      var j = res.j || {};
      if (!res.ok || j.ok === false || !j.clientId) {
        TRF_BUSY = false;
        if (btn) btn.disabled = false;
        trfSetMsg('trf-restore-msg', j.message || '引き継ぎコードが見つかりません。入力違いか有効期限切れの可能性があります', 'is-err');
        return;
      }
      // 1) ウォレット（残高・投票履歴・復活ボーナス等）を復元
      var wallet = (j.wallet && typeof j.wallet === 'object') ? j.wallet : null;
      if (wallet) {
        var okW = false;
        try { localStorage.setItem(PG_KEY, JSON.stringify(wallet)); okW = true; } catch (e) {}
        if (okW) pgLoad();
      }
      // 2) ランキングの clientId・ニックネームを復元（ランキングKVの既存データとそのまま紐づく）
      try { localStorage.setItem(RK_CID_KEY, String(j.clientId)); } catch (e) {}
      var nick = typeof j.nickname === 'string' ? j.nickname : '';
      try { if (nick) localStorage.setItem(RK_NICK_KEY, nick); else localStorage.removeItem(RK_NICK_KEY); } catch (e) {}
      RANK.lastSig = '';
      RANK.savedNick = nick;
      RANK.me = null;
      var ri = document.getElementById('rank-nick-input');
      if (ri) ri.value = nick;
      pgRenderAll();
      topbarNickUpdate();
      rankRenderAll();
      // 3) 復元した clientId で今週のランキングへ再同期（復元後の残高・今週の純増で更新）
      if (RANK.available) {
        rankPost(true).then(function () { rankFetch(true); });
      }
      TRF_BUSY = false;
      if (btn) btn.disabled = false;
      if (inp) inp.value = code;
      trfSetMsg('trf-restore-msg', '引き継ぎコード「' + code + '」で復元しました' + (nick ? '（' + nick + '）' : '') + '。残高 ' + fmtInt(pg ? pg.balance : 0) + ' PGcoin', 'is-ok');
      showToast('データを復元しました（' + code + '）');
    }).catch(function () {
      TRF_BUSY = false;
      if (btn) btn.disabled = false;
      trfSetMsg('trf-restore-msg', '通信に失敗しました。時間をおいてお試しください', 'is-err');
    });
  }

  function rankScheduleSync() {
    if (!RANK.inited || !RANK.available || !RANK.ready) return;
    if (!rankNick() && !pgWeekActive()) return; // 未参加（名前なし＆今週の投票なし）は自動投稿しない
    clearTimeout(rankSyncTimer);
    rankSyncTimer = setTimeout(function () { rankPost(false); }, 600);
  }
  function rankWalletChanged() {
    if (!RANK.inited) return;
    if (!RANK.available || RANK.source === 'preview') {
      if (RANK.err) rankSelfOnly(); else rankBuildPreview();
      rankRenderAll();
      return;
    }
    rankRenderAll();
    rankScheduleSync();
  }
  function rankOnShow() {
    if (!RANK.inited) return;
    rankSetSub(RANK.sub);
    if (RANK.available) {
      if (!RANK.loading && Date.now() - RANK.lastFetch > 4000) rankFetch(false);
      else rankRenderAll();
    } else {
      rankBuildPreview();
      rankRenderAll();
    }
  }
  function rankTick() {
    rankRenderReset();
    var wk = rankCurWeekKey();
    if (RANK.inited && wk && wk !== RANK.weekKey) {
      // 週替わり（月曜 0:00 JST）: 利用可能額を100万へリセットし、前週の確定純収支を累計資産へ繰り越す
      RANK.weekKey = wk;
      RANK.prevWeekKey = rankAddDays(wk, -7);
      RANK.weekEnd = rankAddDays(wk, 7);
      RANK.lastSig = '';
      RANK.platMode = '';
      if (pg && pgRolloverWeek(pg)) pgRenderAll();
      if (RANK.available) rankFetch(true); else { rankBuildPreview(); rankRenderAll(); }
    }
  }
  function rankInit() {
    RANK.inited = true;
    RANK.available = rankApiOn();
    RANK.weekKey = rankCurWeekKey();
    RANK.prevWeekKey = rankAddDays(RANK.weekKey, -7);
    RANK.weekEnd = rankAddDays(RANK.weekKey, 7);
    RANK.savedNick = rankNick();
    if (!RANK.available) { rankBuildPreview(); rankRenderAll(); return; }
    rankFetch(true);
  }

  // ---------------------------------------------------------------- JST clock & nearest race
  function jstNow() {
    try {
      var f = new Intl.DateTimeFormat('ja-JP', {
        timeZone: 'Asia/Tokyo', year: 'numeric', month: '2-digit', day: '2-digit',
        hour: '2-digit', minute: '2-digit', hour12: false
      });
      var p = {};
      f.formatToParts(new Date()).forEach(function (x) { p[x.type] = x.value; });
      var h = parseInt(p.hour, 10);
      if (h === 24) h = 0;
      return { date: p.year + '-' + p.month + '-' + p.day, mins: h * 60 + parseInt(p.minute, 10) };
    } catch (e) {
      var d = new Date();
      function z(n) { return (n < 10 ? '0' : '') + n; }
      return { date: d.getFullYear() + '-' + z(d.getMonth() + 1) + '-' + z(d.getDate()), mins: d.getHours() * 60 + d.getMinutes() };
    }
  }
  function raceMinutes(t) {
    var m = /^(\d{1,2})[:：](\d{2})/.exec(String(t == null ? '' : t).trim());
    if (!m) return null;
    return parseInt(m[1], 10) * 60 + parseInt(m[2], 10);
  }
  // 現在のJST時刻より後に締切がある最初のレース番号（= 一番締切が近い未締切レース）。
  // 1R締切前→1 / 12R締切後→12 / データ日付が未来日→1 / 過去日→12。
  function nearestRace(date, times, now) {
    now = now || jstNow();
    if (date && now.date) {
      if (now.date < date) return 1;
      if (now.date > date) return 12;
    }
    var list = times || [];
    for (var i = 0; i < list.length; i++) {
      var m = raceMinutes(list[i]);
      if (m === null) continue;
      if (m > now.mins) return i + 1;
    }
    return 12;
  }
  function tileTimes(t) {
    var s = t.getAttribute('data-times') || '';
    return s ? s.split(',') : null;
  }
  function tileNearest(t, now) {
    return nearestRace(t.getAttribute('data-date') || '', tileTimes(t) || [], now);
  }
  // 本日開催中の全会場から「現在のJST時刻より後に締切がある最も近いレース」を持つ会場・Rを返す。
  // 無ければ null（=全場・全R終了）。初期表示の自動選択に使う（2026-12-27: 徳山固定の解消）。
  function nearestUpcomingVenue(now) {
    now = now || jstNow();
    var best = null;
    tiles.forEach(function (t) {
      if (t.classList.contains('is-off') || t.classList.contains('is-canceled')) return;
      var jcd = t.getAttribute('data-jcd');
      if (!jcd) return;
      var times = tileTimes(t) || [];
      if (!times.length) return;
      var date = t.getAttribute('data-date') || '';
      if (date && now.date && date < now.date) return;           // 過去日: 終了
      for (var i = 0; i < times.length; i++) {
        var m = raceMinutes(times[i]);
        if (m === null) continue;
        var abs = m;
        if (date && now.date && date > now.date) abs = m + 1440;   // 未来日
        if (abs > now.mins) {
          if (!best || abs < best.mins || (abs === best.mins && jcd < best.jcd)) {
            best = { jcd: jcd, rno: i + 1, mins: abs };
          }
          break;
        }
      }
    });
    return best;
  }
  function setEndedNote(id, on) {
    var el = document.getElementById(id);
    if (!el) return;
    if (on) el.removeAttribute('hidden'); else el.setAttribute('hidden', '');
  }
  // 24場グリッドの時刻表示を「タップで開くレース（直近締切）」に合わせて更新
  //＋締切までの残り分数に応じた2段階強調（2026-12-28: 10〜15分前=赤枠 dl-warn / 0〜9分前=赤発光点滅 dl-urgent）
  function remainMinutes(date, hhmm, now) {
    now = now || jstNow();
    if (date && now.date) {
      if (now.date < date) return null;   // 未来日：カウント対象外
      if (now.date > date) return -1;     // 過去日：終了
    }
    var m = raceMinutes(hhmm);
    if (m === null) return null;
    return m - now.mins;
  }
  function dlClass(rem) {
    if (rem === null || rem === undefined) return '';
    if (rem >= 0 && rem <= 9) return 'dl-urgent';
    if (rem >= 10 && rem <= 15) return 'dl-warn';
    return '';
  }
  function dlText(rem) {
    if (rem === null || rem === undefined || rem < 0 || rem > 15) return '';
    return rem <= 0 ? 'まもなく締切' : 'あと' + rem + '分';
  }
  function setDlClass(el, cls) {
    if (!el) return;
    el.classList.remove('dl-warn', 'dl-urgent');
    if (cls) el.classList.add(cls);
  }
  function heroDateUpdate() {
    if (DAY.isCurrent === false) return;   // 前日アーカイブはその開催日の日付のまま
    var el = document.getElementById('hero-date');
    if (!el) return;
    var n = jstNow();
    // 2026-12-27 夜: 夜の回で翌日分をビルドした直後（0:00前）は開催日(DAY.date=翌日)を優先する。
    // これが無いと 22:30〜0:00 の間、ヒーローだけ前日の日付（例 2026.12.27 SUN）のままになる。
    var dstr = String(n.date || '');
    if (DAY && DAY.date && String(DAY.date) > dstr) dstr = String(DAY.date);
    var p = dstr.split('-');
    if (p.length !== 3) return;
    var y = +p[0], m = +p[1], d = +p[2];
    var wd = ['SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT'][new Date(Date.UTC(y, m - 1, d)).getUTCDay()];
    var txt = y + '.' + (m < 10 ? '0' : '') + m + '.' + (d < 10 ? '0' : '') + d + ' ' + wd;
    if (el.textContent !== txt) el.textContent = txt;
  }
  // ---------------------------------------------------------------- 日付ラベルの動的判定（2026-12-28 0:20: 0:00 JST跨ぎ対策）
  //   ビルド時に静的に焼き込まれた「本日開催／明日／確定結果」を、表示時点の JST 今日の日付と
  //   対象日付（data-date / data-day / DAY.date）の比較で上書きする。
  //   　・対象日 = 今日  → 「本日開催」
  //   　・対象日 > 今日  → 「明日」（ヒーロー見出しは「明日開催」）
  //   　・対象日 < 今日  → 「確定結果」
  //   過去の結果パネル（.ds-opt）と過去日アーカイブページ（DAY.isCurrent === false）は常に「確定結果」。
  //   ※「昨日」表記のラベルは現在のサイトに存在しない（0箇所）。
  function _pgDayLabel(target, today) {
    if (!target || !today) return null;
    if (target === today) return { text: '本日開催', kind: 'today' };
    if (target > today) return { text: '明日', kind: 'tomorrow' };
    return { text: '確定結果', kind: 'result' };
  }
  function _pgSetDayTag(el, r, prefix) {
    if (!el || !r) return;
    if (el.textContent !== r.text) el.textContent = r.text;
    var pre = prefix + '-';
    ['today', 'tomorrow', 'result', 'day'].forEach(function (k) {
      if (k !== r.kind) el.classList.remove(pre + k);
    });
    var want = pre + r.kind;
    if (!el.classList.contains(want)) el.classList.add(want);
  }
  function updateDateLabels() {
    var now = jstNow();
    var today = String(now.date || '');
    if (!today) return;

    // 1) 開催日切替ピル .ds-pill[data-date]（左: 最新開催日）
    Array.prototype.forEach.call(document.querySelectorAll('.ds-pill[data-date]'), function (pill) {
      var tag = pill.querySelector('.ds-tag');
      if (!tag) return;
      var dt = String(pill.getAttribute('data-date') || '');
      var r = _pgDayLabel(dt, today);
      if (!r) return;
      _pgSetDayTag(tag, r, 'ds');
      if (pill.getAttribute('data-kind') !== r.kind) pill.setAttribute('data-kind', r.kind);
    });

    // 2) 過去の結果パネル .ds-opt[data-date]（過去日一覧）
    Array.prototype.forEach.call(document.querySelectorAll('.ds-opt[data-date]'), function (opt) {
      var tag = opt.querySelector('.ds-opt-tag');
      if (!tag) return;
      var dt = String(opt.getAttribute('data-date') || '');
      if (!dt) return;
      var r = (dt <= today) ? { text: '確定結果', kind: 'result' } : _pgDayLabel(dt, today);
      _pgSetDayTag(tag, r, 'ds');
    });

    // 3) 各タブ先頭の開催日バッジ .daybadge[data-day]（旧ビルドHTML互換。新テンプレートでは日付バーに1本化済み）
    Array.prototype.forEach.call(document.querySelectorAll('.daybadge[data-day]'), function (bd) {
      var tag = bd.querySelector('.db-tag');
      if (!tag) return;
      var dt = String(bd.getAttribute('data-day') || '');
      if (!dt) return;
      var r = (DAY && DAY.isCurrent === false) ? { text: '確定結果', kind: 'result' } : _pgDayLabel(dt, today);
      if (!r) return;
      _pgSetDayTag(tag, r, 'db');
      var lab = bd.querySelector('.db-date');
      if (lab) bd.setAttribute('aria-label', '開催日 ' + lab.textContent + ' ' + r.text);
    });

    // 4) ヒーロー見出しラベル .hc-label（当日=本日開催 ／ 前日夜〜0:00前=明日開催 ／ 過去日アーカイブ=確定結果）
    var hc = document.querySelector('.hc-label');
    if (hc) {
      var htxt = '';
      if (DAY && DAY.isCurrent === false) htxt = '確定結果';
      else if (DAY && DAY.date) {
        var d0 = String(DAY.date);
        if (d0 === today) htxt = '本日開催';
        else if (d0 > today) htxt = '明日開催';
        else htxt = '確定結果';
      }
      if (htxt && hc.textContent !== htxt) hc.textContent = htxt;
    }
  }
  function refreshTileTimes() {
    heroDateUpdate();
    updateDateLabels();
    var now = jstNow();
    tiles.forEach(function (t) {
      if (t.classList.contains('is-off') || t.classList.contains('is-done') || t.classList.contains('is-canceled')) return;
      var times = tileTimes(t);
      if (!times || !times.length) return;
      var date = t.getAttribute('data-date') || '';
      var rno = tileNearest(t, now);
      var rEl = t.querySelector('.vt-r');
      var bEl = t.querySelector('.vt-time b');
      if (rEl) rEl.textContent = rno + 'R';
      if (bEl && times[rno - 1]) bEl.textContent = times[rno - 1];
      var rem = remainMinutes(date, times[rno - 1], now);
      setDlClass(t, dlClass(rem));
      var dEl = t.querySelector('.vt-dl');
      if (dEl) dEl.textContent = dlText(rem);
    });
    // 選択中レースの締切時刻ヘッダー（.rc-close）も同じ基準で強調
    Array.prototype.forEach.call(document.querySelectorAll('.rc-close[data-close]'), function (el) {
      var rem = remainMinutes(el.getAttribute('data-date') || '', el.getAttribute('data-close'), now);
      setDlClass(el, dlClass(rem));
      var d = el.querySelector('.rc-dl');
      // 2026-12-26 18: ヘッダーの締切ボックスは幅が限られるので、締切ちょうどの瞬間はスリムバーと同じ「まもなく」表記（場名拡大後も1行に収める）
      if (d) { var dtxt = dlText(rem); d.textContent = (dtxt === 'まもなく締切' ? 'まもなく' : dtxt); }
    });
    // レースカードのスリム固定バー（.rc-stickybar）の「あと◯分」も更新
    Array.prototype.forEach.call(document.querySelectorAll('.rc-stickybar[data-close]'), function (el) {
      var rem = remainMinutes(el.getAttribute('data-date') || '', el.getAttribute('data-close'), now);
      setDlClass(el, dlClass(rem));
      var d = el.querySelector('.rcsb-dl');
      if (d) { var t = dlText(rem); d.textContent = (t === 'まもなく締切' ? 'まもなく' : t); }
    });
    pgUpdateClosings();
    updateEvrAlert();
    updateEvrCountdowns();
    syncPickVipButtons();
  }
  // ピックアップ6Rの「VIPルームへ行く（予想を投稿） →」／ランキング上位行の「VIP (予想を投稿) →」は受付中のレースだけに出す。
  // 締切済みは「みんなの予想を見る →」、結果確定済みは「結果を見る →」へ文言を切り替える（2026-12-27）。
  function syncPickVipButtons() {
    var now = jstNow();
    Array.prototype.forEach.call(document.querySelectorAll('.pk-vipgo[data-goto-vip-room], .rr-vip[data-goto-vip-room]'), function (btn) {
      var key = String(btn.getAttribute('data-goto-vip-room') || '');
      var parts = key.split('-');
      var jcd = parts[0] || '', rno = parseInt(parts[1], 10) || 0;
      if (!jcd || !rno) return;
      var item = btn.closest ? btn.closest('[data-pick-jcd]') : null;
      var timeStr = '';
      if (item) {
        var tEl = item.querySelector('.pk-t, .rr-t');
        timeStr = tEl ? tEl.textContent : '';
        if (!timeStr) timeStr = item.getAttribute('data-time') || '';
      }
      var closed = false;
      if (DAY.isCurrent === false) closed = true;
      var m = raceMinutes(timeStr);
      if (m !== null && now.date === String(DAY.date || '') && now.mins >= m) closed = true;
      if (DAY.date && now.date > String(DAY.date)) closed = true;
      var res = null;
      try { res = evrResultFor(jcd, rno); } catch (e) { res = null; }
      var settled = !!(res && (res.o && res.o.length >= 3));
      // 2026-12-28: ピックアップ各Rのボタンは「VIPルームへ行く（予想を投稿）→」へ（ランキング上位行は従来どおり）
      var label = (btn.classList && btn.classList.contains('pk-vipgo')) ? 'VIPルームへ行く（予想を投稿）' : 'VIP (予想を投稿)';
      var ariaTail = 'のVIPルームで予想を投稿する';
      var mode = 'open';
      if (closed || settled) {
        if (settled) { label = '結果を見る'; ariaTail = 'の結果を見る'; mode = 'res'; }
        else { label = 'みんなの予想を見る'; ariaTail = 'のVIPルームでみんなの予想を見る'; mode = 'watch'; }
      }
      if (btn.getAttribute('data-vip-mode') === mode) return;
      btn.setAttribute('data-vip-mode', mode);
      btn.classList.toggle('is-watch', mode !== 'open');
      var venEl = item ? item.querySelector('.pk-ven, .rr-ven') : null;
      var ven = venEl ? venEl.textContent : '';
      btn.setAttribute('aria-label', esc(ven + ' ' + rno + 'R ' + ariaTail));
      btn.innerHTML = label + ' <span aria-hidden="true">→</span>';
    });
  }

  function barH() { return (bar ? bar.offsetHeight : 0) + archH(); }
  function scrollToEl(el) {
    if (!el) return;
    var y = el.getBoundingClientRect().top + window.pageYOffset - barH() - 6;
    window.scrollTo({ top: Math.max(0, y), behavior: 'smooth' });
  }
  function writeHash(h) {
    try { history.replaceState(null, '', h); } catch (e) {}
  }

  function setMain(name) {
    mainTabs.forEach(function (b) {
      var on = b.getAttribute('data-maintab') === name;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    panels.forEach(function (p) {
      if (p.getAttribute('data-panel') === name) { p.removeAttribute('hidden'); } else { p.setAttribute('hidden', ''); }
    });
    // 横スクロールタブバー: 選択中のタブが中央に見えるように横だけスクロール
    var act = mainTabs.filter(function (b) { return b.getAttribute('data-maintab') === name; })[0];
    var cont = act && act.closest ? act.closest('.mtab-in') : null;
    if (cont && cont.scrollWidth > cont.clientWidth) {
      var left = act.offsetLeft - (cont.clientWidth - act.offsetWidth) / 2;
      try { cont.scrollTo({ left: Math.max(0, left), behavior: 'smooth' }); } catch (e) { cont.scrollLeft = Math.max(0, left); }
    }
    scheduleRcSticky();
  }

  function syncActive(view) {
    if (!view) return;
    if (view.name === 'free') {
      pills.forEach(function (p) {
        var on = p.getAttribute('data-jcd') === view.jcd;
        p.classList.toggle('is-active', on);
        p.setAttribute('aria-pressed', on ? 'true' : 'false');
      });
    } else {
      tiles.forEach(function (t) {
        t.classList.toggle('is-current', t.getAttribute('data-jcd') === view.jcd);
      });
    }
  }

  // ---------------------------------------------------------------- data
  function noDataError(msg) {
    var e = new Error(msg || 'no_data');
    e.code = 'no_data';
    return e;
  }
  function loadVenue(jcd) {
    if (cache[jcd]) return Promise.resolve(cache[jcd]);
    return fetch(DATA_BASE + jcd + '.json?t=' + Date.now(), { cache: 'no-store' }).then(function (res) {
      if (res.status === 404) throw noDataError('not_found');
      if (!res.ok) throw new Error('HTTP ' + res.status);
      var ct = (res.headers.get('content-type') || '').toLowerCase();
      if (ct && ct.indexOf('json') < 0) throw noDataError('not_json');
      return res.json().catch(function () { throw noDataError('bad_json'); });
    }).then(function (d) {
      if (!d || !d.races || d.races.length !== 12) throw noDataError('bad data');
      if (DAY.date && d.date && String(d.date) !== String(DAY.date)) throw noDataError('date_mismatch');
      cache[jcd] = d;
      return d;
    });
  }

  function showLoading(view, on) {
    if (view.loading) { if (on) view.loading.removeAttribute('hidden'); else view.loading.setAttribute('hidden', ''); }
    if (on && view.error) view.error.setAttribute('hidden', '');
  }
  function showError(view, on, code) {
    if (!view.error) return;
    if (on) {
      var isNoData = (code === 'no_data');
      var b = view.error.querySelector('b');
      var p = view.error.querySelector('p');
      var btn = view.error.querySelector('.rretry');
      if (b) b.textContent = isNoData ? '本日のデータはありません' : 'データを読み込めませんでした';
      if (p) p.textContent = isNoData
        ? 'この会場は本日開催がないか、レースデータがまだ配信されていません。'
        : '通信環境をご確認のうえ、もう一度お試しください。';
      if (btn) { if (isNoData) btn.setAttribute('hidden', ''); else btn.removeAttribute('hidden'); }
      view.error.removeAttribute('hidden');
    } else {
      view.error.setAttribute('hidden', '');
    }
  }

  // ---------------------------------------------------------------- helpers for entries
  function srList(e) {
    if (!e.sr) return [];
    return e.sr.split('|').filter(Boolean).map(function (tok) {
      var p = tok.split(':');
      return { r: p[0] || '', c: p[1] || '', st: p[2] || '', f: p[3] || '' };
    });
  }
  // 今節成績の1走ごとのトークン: "R:進入コース:ST:着順"（例 "2:6:.22:6"、未出走は "3:::"）
  function seriesSummary(e) {
    var fins = srList(e).map(function (s) { return s.f; }).filter(function (f) { return f; });
    if (!fins.length) return null;
    var ptsByFin = { '1': 10, '2': 8, '3': 6, '4': 4, '5': 2, '6': 1 };
    var wins = 0, top2 = 0, top3 = 0, pts = 0, finSum = 0, finN = 0;
    fins.forEach(function (f) {
      if (f === '1') wins++;
      if (f === '1' || f === '2') top2++;
      if (f === '1' || f === '2' || f === '3') top3++;
      if (ptsByFin[f] != null) { pts += ptsByFin[f]; finSum += Number(f); finN++; }
      /* 事故（転・沈・エ・不・落など）は0点で出走数にだけ数える */
    });
    return { n: fins.length, w: wins, t2: top2, t3: top3,
      score: pts / fins.length, /* 得点率（着順点の平均: 1着10・2着8・3着6・4着4・5着2・6着1・事故0） */
      avgFin: finN ? finSum / finN : null };
  }
  // 平均進入（今節の進入コースの平均・小さいほどイン寄り）
  function seriesEntry(e) {
    var vals = srList(e).map(function (s) { return parseInt(s.c, 10); }).filter(function (v) { return v >= 1 && v <= 6; });
    if (!vals.length) return null;
    return vals.reduce(function (a, b) { return a + b; }, 0) / vals.length;
  }
  // 順位P（進入コース − 着順 の今節平均・プラスが大きいほどコースより着順を上げている）
  function seriesPRank(e) {
    var diffs = [];
    srList(e).forEach(function (s) {
      var c = parseInt(s.c, 10), f = parseInt(s.f, 10);
      if (c >= 1 && c <= 6 && f >= 1 && f <= 6) diffs.push(c - f);
    });
    if (!diffs.length) return null;
    return diffs.reduce(function (a, b) { return a + b; }, 0) / diffs.length;
  }
  // 今節順位（開催場全体）: その開催場（V・12R出走の全選手＝登録番号ごと）の中で、
  //   今節の得点率（1着10・2着8・3着6・4着4・5着2・6着1・事故0の平均）が何番目かを返す。
  //   同率は 勝数 → 3連対 → 今節ST（小さい順）→ 登録番号 で判定（1〜N位の一意順位）。
  //   sr（今節成績）は各レースの出走表に載っている選手ごとの文字列（全レース同じ）。
  function venueSeriesBoard(d) {
    if (!d) return null;
    if (d._srBoard) return d._srBoard;
    var byReg = {};
    (d.races || []).forEach(function (race) {
      (race.e || []).forEach(function (e) {
        var reg = String(e.to || '');
        if (!reg) return;
        var b = byReg[reg];
        if (!b) b = byReg[reg] = { reg: reg, nm: e.nm || '', sr: e.sr || '' };
        else if (!b.sr && e.sr) b.sr = e.sr;
      });
    });
    var rows = [];
    Object.keys(byReg).forEach(function (reg) {
      var b = byReg[reg];
      var pseudo = { sr: b.sr };
      var sum = seriesSummary(pseudo);
      if (!sum) return;
      rows.push({ reg: reg, nm: b.nm, score: sum.score, w: sum.w, t3: sum.t3, st: seriesSt(pseudo) });
    });
    rows.sort(function (a, b) {
      var sa = Math.round(a.score * 100) / 100, sb = Math.round(b.score * 100) / 100;
      if (sa !== sb) return sb - sa;
      if (a.w !== b.w) return b.w - a.w;
      if (a.t3 !== b.t3) return b.t3 - a.t3;
      var ta = a.st === null ? 99 : a.st, tb = b.st === null ? 99 : b.st;
      if (ta !== tb) return ta - tb;
      return a.reg < b.reg ? -1 : (a.reg > b.reg ? 1 : 0);
    });
    var rank = {};
    rows.forEach(function (r, i) { rank[r.reg] = i + 1; });
    d._srBoard = { rank: rank, total: rows.length, rows: rows };
    return d._srBoard;
  }
  function seriesSt(e) {
    var vals = srList(e).map(function (s) { return parseFloat(s.st); }).filter(function (v) { return !isNaN(v); });
    if (!vals.length) return null;
    return vals.reduce(function (a, b) { return a + b; }, 0) / vals.length;
  }

  function heatNorm(vals, invert) {
    var valid = vals.filter(function (v) { return v !== null && !isNaN(v); });
    if (!valid.length) return vals.map(function () { return null; });
    var mn = Math.min.apply(null, valid), mx = Math.max.apply(null, valid);
    return vals.map(function (v) {
      if (v === null || isNaN(v)) return null;
      if (mx === mn) return 0.5;
      var t = (v - mn) / (mx - mn);
      return invert ? 1 - t : t;
    });
  }
  // ---------------------------------------------------------------- 6艇順位（1〜3位ハイライト）
  // 値の配列から順位を返す（dir=-1 は小さい方が上位）。欠損(null/''/NaN)は null。
  // 同率は同順位（競技順位: 例 0.16,0.16,0.15 → 3位,3位,1位）。画面の表示値と同じ丸め（toFixed）で比較し、見えている数字と順位が食い違わないようにする。
  // 平均ST は 0 以下を「データなし」として順位から除外する（allowZero=true の率系列は 0 も有効値）。
  function rankList(vals, dir, dec, allowZero, positiveOnly) {
    var dg = dec == null ? 3 : dec;
    var r = vals.map(function (v) {
      var n = num(v);
      if (n === null) return null;
      if (dir < 0 && n <= 0 && !allowZero) return null;
      // positiveOnly: 0 以下は順位・色の対象から完全に除外（0.0% が1位の金枠になるのを防ぐ）
      if (positiveOnly && n <= 0) return null;
      return Number(n.toFixed(dg));
    });
    return r.map(function (v) {
      if (v === null) return null;
      var better = 0;
      for (var i = 0; i < r.length; i++) {
        if (r[i] === null) continue;
        if (dir < 0 ? r[i] < v : r[i] > v) better++;
      }
      return 1 + better;
    });
  }
  function rankCls(rk) { return rk && rk <= 3 ? ' r' + rk : ''; }

  function heatCell(label, valueStr, t, rk) {
    var rc = rk && rk <= 3 ? ' rk' + rk : '';
    var lb = glText(label);
    if (t === null) return '<div class="hm-cell is-na' + rc + '"><span class="hm-k">' + lb + '</span><span class="hm-v">—</span></div>';
    var h = Math.max(0, Math.min(5, Math.round(t * 5)));
    var w = Math.max(10, Math.min(100, 12 + t * 88));
    return '<div class="hm-cell h' + h + rc + '"><span class="hm-k">' + lb + '</span><span class="hm-v">' + esc(valueStr) + '</span><span class="hm-bar"><i style="width:' + w.toFixed(0) + '%"></i></span></div>';
  }

  // ---------------------------------------------------------------- 出走表 (6-col grid)
  function buildBg6(E) {
    var by = {};
    E.forEach(function (e) { by[e.no] = e; });
    var nos = [1, 2, 3, 4, 5, 6];
    var out = [];
    out.push('<div class="g6-row g6-b">' + nos.map(function (n) { return '<div class="g6c b' + n + '">' + n + '</div>'; }).join('') + '</div>');
    out.push('<div class="g6-row">' + nos.map(function (n) {
      var e = by[n];
      var gcls = String(e.gr || '').charAt(0) === 'A' ? ' b-class' : '';
      return '<div class="g6-is"><em class="g6-g' + gcls + '">' + esc(e.gr) + '</em>' + esc(e.to) + '</div>';
    }).join('') + '</div>');
    out.push('<div class="g6-row">' + nos.map(function (n) { return '<div class="g6-name"><span>' + esc(by[n].nm) + '</span></div>'; }).join('') + '</div>');
    // rank: { get: 数値取り出し, dir: 1=大きい方が上位 / -1=小さい方が上位, dec: 表示桁 } を渡すと6艇の順位（1〜3位）を色分け
    function row(label, fn, cls, rank) {
      var rks = rank ? rankList(nos.map(function (n) { return rank.get(by[n]); }), rank.dir, rank.dec) : null;
      return '<div class="g6-row">' + nos.map(function (n, i) {
        var s = fn(by[n]);
        var rc = rks ? rankCls(rks[i]) : '';
        return '<div class="g6-kv' + rc + '"><small>' + glText(label) + '</small><b' + (cls ? ' class="' + cls + '"' : '') + '>' + (s === null || s === undefined || s === '' ? '—' : esc(s)) + '</b></div>';
      }).join('') + '</div>';
    }
    out.push(row('全国勝率', function (e) { return fmt(e.nr, 2); }, 'hi', { get: function (e) { return e.nr; }, dir: 1, dec: 2 }));
    out.push(row('2連対率', function (e) { return fmt(e.n2, 1, '%'); }, null, { get: function (e) { return e.n2; }, dir: 1, dec: 1 }));
    out.push(row('3連対率', function (e) { return fmt(e.n3, 1, '%'); }, null, { get: function (e) { return e.n3; }, dir: 1, dec: 1 }));
    out.push(row('当地勝率', function (e) { return fmt(e.lr, 2); }, 'hi', { get: function (e) { return e.lr; }, dir: 1, dec: 2 }));
    out.push(row('平均ST', function (e) { return fmt(e.st, 2); }, null, { get: function (e) { return e.st; }, dir: -1, dec: 2 }));
    out.push(row('期別勝率', function (e) { return e.se ? fmt(e.se[0], 2) : '—'; }, 'hi', { get: function (e) { return e.se ? e.se[0] : null; }, dir: 1, dec: 2 }));
    out.push(row('モーター', function (e) { return e.m || '—'; }));
    out.push(row('モーター2連', function (e) { return fmt(e.m2, 1, '%'); }, 'hi', { get: function (e) { return e.m2; }, dir: 1, dec: 1 }));
    out.push(row('ボート', function (e) { return e.b || '—'; }));
    out.push(row('ボート2連', function (e) { return fmt(e.b2, 1, '%'); }, null, { get: function (e) { return e.b2; }, dir: 1, dec: 1 }));
    out.push(row('支部', function (e) { return String(e.br || '').split('/')[0] || '—'; }));
    out.push(row('F・L', function (e) { return ((e.f || '') + ' ' + (e.l || '')).trim() || '—'; }));
    out.push(row('進入', function (e) { return e.c + 'C'; }, 'lo'));
    // 号艇カラーの右罫線オーバーレイ（1〜6号艇の列境界。ピル行の下＝データ領域だけに収め、ピルの角丸からはみ出さない）
    var cols = '<div class="g6-cols" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i></div>';
    var pills = out.shift();
    return '<div class="bg6" role="table" aria-label="1〜6号艇 出走表">' + pills + '<div class="bg6-body">' + cols + out.join('') + '</div></div>';
  }

  function paneGrid(d, race, E) {
    return '<div class="spane-head"><h4>1〜6号艇 出走表（全データ）</h4><span class="mx-tag">OFFICIAL RACELIST</span></div>' +
      '<div class="g6-leg" role="note" aria-label="1〜3位の色"><span class="g6-lg r1"><i class="rk-medal" aria-hidden="true">1</i>1位</span><span class="g6-lg r2"><i class="rk-medal" aria-hidden="true">2</i>2位</span><span class="g6-lg r3"><i class="rk-medal" aria-hidden="true">3</i>3位</span><em>各項目の6艇順位（平均STは小さい方が上位・同率は同順位／4〜6位は無色）</em></div>' +
      buildBg6(E) +
      mxAcc('<p class="mx-note" style="margin-top:6px">ボートレース公式 出走表（' + esc(d.fetched) + '取得）。艇番の背景は公式ボートカラーです。' + gl('期別勝率', '期別勝率', true) + 'は2025/11/01〜2026/04/30の期別成績、' + gl('進入', '進入', true) + 'はこの場の枠番別コース取得率（最近3ヶ月）の最頻コースです。※「—」は公式データなし。今節成績は「' + ic('cal') + ' 今節成績」タブで確認できます。</p>');
  }

  // ---------------------------------------------------------------- 6艇比較テーブル（1〜6号艇が縦6行で揃う比較表）
  // 出走表（.bg6）と同じ公式ボートカラーの艇番を左端に置き、各項目を6艇で横比較する。
  // cols: [{ label, get(e), fmt(v), heat: false|true|'invert', rank: {dir, dec} }]
  function cmp6Table(E, cols, opts) {
    opts = opts || {};
    var nos = opts.nos || E.map(function (e) { return e.no; });
    var by = {};
    E.forEach(function (e) { by[e.no] = e; });
    var ranks = cols.map(function (c) {
      if (!c.rank) return null;
      var rnos = c.rank.nos || nos;
      var rvals = rnos.map(function (n) { var e = by[n]; return e ? num(c.get(e)) : null; });
      var rks = rankList(rvals, c.rank.dir, c.rank.dec, !!c.rank.allowZero, !!c.rank.positiveOnly);
      var map = {};
      rnos.forEach(function (n, idx) { map[n] = rks[idx]; });
      return nos.map(function (n) { return map[n] == null ? null : map[n]; });
    });
    var heats = cols.map(function (c) {
      if (!c.heat) return null;
      return heatNorm(nos.map(function (n) { var e = by[n]; return e ? num(c.get(e)) : null; }), c.heat === 'invert');
    });
    var h = '<div class="cmp6-wrap"><table class="cmp6' + (cols.length > 4 && !opts.noWide ? ' is-wide' : '') + (opts.cls ? ' ' + opts.cls : '') + '" aria-label="' + esc(opts.label || '1〜6号艇 比較表') + '">';
    h += '<colgroup><col class="cmp6-cb">' + cols.map(function () { return '<col>'; }).join('') + '</colgroup>';
    h += '<thead><tr><th scope="col" class="cmp6-hb">' + esc(opts.corner || '艇・選手') + '</th>' + cols.map(function (c) {
      return '<th scope="col">' + esc(c.label) + '</th>';
    }).join('') + '</tr></thead><tbody>';
    nos.forEach(function (n, i) {
      var e = by[n] || {};
      var sub = opts.sub ? opts.sub(e) : '';
      h += '<tr><th scope="row"><span class="cmp6-bwrap"><span class="cmp6-b b' + n + '" aria-hidden="true">' + n + '</span><span class="cmp6-btx"><span class="cmp6-nm">' + esc(e.nm || '—') + '</span>' + (sub ? '<span class="cmp6-sub">' + esc(sub) + '</span>' : '') + '</span></span></th>';
      cols.forEach(function (c, ci) {
        var v = e ? c.get(e) : null;
        var nv = num(v);
        var cls = 'cmp6-v';
        if (nv === null) {
          cls += ' is-na';
          h += '<td class="' + cls + '"><b>—</b></td>';
          return;
        }
        if (heats[ci] && heats[ci][i] !== null && heats[ci][i] !== undefined) cls += ' h' + Math.max(0, Math.min(5, Math.round(heats[ci][i] * 5)));
        if (ranks[ci]) cls += rankCls(ranks[ci][i]);
        var csub = (c.sub && e) ? c.sub(e) : '';
        h += '<td class="' + cls + '">' + (csub ? '<small class="kim-cl">' + esc(csub) + '</small>' : '') + '<b>' + esc(c.fmt ? c.fmt(nv) : String(v)) + '</b></td>';
      });
      h += '</tr>';
    });
    h += '</tbody></table></div>';
    return h;
  }
  function cmp6Leg(txt) {
    return '<div class="g6-leg" role="note" aria-label="1〜3位の色"><span class="g6-lg r1"><i class="rk-medal" aria-hidden="true">1</i>1位</span><span class="g6-lg r2"><i class="rk-medal" aria-hidden="true">2</i>2位</span><span class="g6-lg r3"><i class="rk-medal" aria-hidden="true">3</i>3位</span><em>' + (txt ? esc(txt) : '各項目の6艇順位（平均ST・STは小さい方が上位・同率は同順位／4〜6位は無色）') + '</em></div>';
  }

  // ---------------------------------------------------------------- モーター比較
  function paneMotor(d, race, E) {
    var c1 = [
      { label: 'モーター2連', get: function (e) { return e.m2; }, fmt: function (v) { return fmt(v, 1, '%'); }, heat: true, rank: { dir: 1, dec: 1 } },
      { label: 'モーター3連', get: function (e) { return e.m3; }, fmt: function (v) { return fmt(v, 1, '%'); }, heat: true, rank: { dir: 1, dec: 1 } },
      { label: 'ボート2連', get: function (e) { return e.b2; }, fmt: function (v) { return fmt(v, 1, '%'); }, heat: true, rank: { dir: 1, dec: 1 } },
      { label: 'ボート3連', get: function (e) { return e.b3; }, fmt: function (v) { return fmt(v, 1, '%'); }, heat: true, rank: { dir: 1, dec: 1 } }
    ];
    return '<div class="spane-head"><h4>モーター・ボート比較</h4><span class="mx-tag">MOTOR POWER</span></div>' +
      cmp6Leg() +
      cmp6Table(E, c1, { label: '1〜6号艇 モーター・ボート比較', sub: function (e) { return 'M' + (e.m != null ? e.m : '—') + '・B' + (e.b != null ? e.b : '—'); } }) +
      mxAcc('<p class="mx-note" style="margin-top:6px">1〜6号艇の並びのまま、' + gl('モーター2連', 'モーター2連', true) + '・3連対率と' + gl('ボート2連', 'ボート2連', true) + '・3連対率を6行で横比較。上位3艇は <b class="rk-t r1">1位＝金枠＋薄赤グラデ</b>／<b class="rk-t r2">2位＝銀枠＋薄青グラデ</b>／<b class="rk-t r3">3位＝白枠＋薄グレー</b>（各項目内の6艇比較・4〜6位は無色）。モーターNo・ボートNoは艇番の下に表示しています。</p>');
  }

  // ---------------------------------------------------------------- 枠別データ（全国／当地 × 4期間・共通連動スイッチ）
  //  ./data/kimarite_venue.json の racers[reg] / venues[jcd].racers[reg] = [期間 0=1m,1=3m,2=6m,3=1y][コース 1C..6C][16値]
  //    0 n / 1 w / 2 t2 / 3 t3 / 4 nage / 5 sashi / 6 makuri / 7 makurisashi /
  //    8 sasare / 9 makurare / 10 makurisashare / 11 st_sum / 12 st_cnt / 13 strk_sum / 14 strk_cnt / 15 nigashi
  //    st_sum=ST合計(1/100秒)・st_cnt・strk_sum=レース内ST順位合計・strk_cnt / nigashi=逃し（2C進入時に1C艇が逃げで1着）
  var KIM_I = { n: 0, w: 1, t2: 2, t3: 3, nage: 4, sashi: 5, makuri: 6, makurisashi: 7,
    sasare: 8, makurare: 9, makurisashare: 10, st: 11, stn: 12, strk: 13, strkn: 14, nigashi: 15 };
  // 進入コース切替（前付シミュレート）: 各艇の出走選手オブジェクト e に e._kc（手動で選んだ進入コース1〜6）を
  //  持たせて上書きする。e はレースごとに独立しているので他レースには影響せず、通信も不要で即座に再描画できる。
  function kimBaseCourse(e) {
    var c = parseInt(e && e.c, 10);
    if (!(c >= 1 && c <= 6)) c = parseInt(e && e.no, 10);
    return (c >= 1 && c <= 6) ? c : 1;
  }
  function kimCourse(e) {
    var o = parseInt(e && e._kc, 10);
    if (o >= 1 && o <= 6) return o;
    return kimBaseCourse(e);
  }
  function kimCourseMod(E) {
    return !!(E && E.some(function (e) { return kimCourse(e) !== kimBaseCourse(e); }));
  }
  // 「🔄 進入コース切替（前付シミュレート）」コントロール（枠別データ タブ上部・スリム）
  //   初期は1行のスリムバー（🔄 進入コース：枠なり（123456） [コース変更 ▾]）だけに畳み、タップで 1C〜6C のピル群を開閉。
  //   変更中は「🔄 前付中：1-5-2-4-3-6」＋「枠なりに戻す」を表示。
  var CSW_OPEN = {};
  function cswOpenOf(jcd, rno) { return !!CSW_OPEN[String(jcd) + '-' + String(rno)]; }
  function cswOrderText(E) {
    return E.slice().sort(function (a, b) {
      var ca = kimCourse(a), cb = kimCourse(b);
      if (ca !== cb) return ca - cb;
      return (a.no || 0) - (b.no || 0);
    }).map(function (e) { return e.no; }).join('-');
  }
  function cswControlHtml(E, jcd, rno) {
    var rows = E.slice().sort(function (a, b) { return (a.no || 0) - (b.no || 0); });
    var mod = kimCourseMod(rows);
    var open = cswOpenOf(jcd, rno);
    var byC = {};
    rows.forEach(function (e) { byC[kimCourse(e)] = e.no; });
    var barTx = mod ? ('前付中：' + cswOrderText(rows)) : '進入コース：枠なり（123456）';
    var h = '<div class="csw' + (mod ? ' is-mod' : '') + (open ? ' is-open' : '') + '" role="group" aria-label="進入コース切替（前付シミュレート）">' +
      '<div class="csw-bar">' +
        '<button type="button" class="csw-toggle" data-csw-toggle="1" aria-expanded="' + (open ? 'true' : 'false') + '" aria-label="進入コース切替（前付シミュレート）を' + (open ? '閉じる' : '開く') + '">' +
          '<span class="csw-bar-l"><span class="csw-ic" aria-hidden="true">🔄</span><b class="csw-bar-t">' + esc(barTx) + '</b></span>' +
          '<span class="csw-tg">コース変更 <i class="csw-chev" aria-hidden="true">▾</i></span>' +
        '</button>' +
        (mod ? '<button type="button" class="csw-reset csw-reset-bar" aria-label="進入コースを枠なり（123456）に戻す">枠なりに戻す</button>' : '') +
      '</div>';
    if (open) {
      h += '<div class="csw-list">';
      rows.forEach(function (e) {
        var cur = kimCourse(e), base = kimBaseCourse(e);
        h += '<div class="csw-row' + (cur !== base ? ' is-mod' : '') + '" data-csw-row="' + esc(e.no) + '">' +
          '<span class="csw-boat"><span class="cmp6-b b' + esc(e.no) + '" aria-hidden="true">' + esc(e.no) + '</span><b class="csw-nm">' + esc(e.nm || ('艇' + e.no)) + '</b></span>' +
          '<span class="csw-pills" role="radiogroup" aria-label="' + esc(e.no + '号艇 ' + (e.nm || '') + ' の進入コース') + '">';
        for (var c = 1; c <= 6; c++) {
          var on = c === cur;
          var other = byC[c];
          var aria = e.no + '号艇を' + c + 'Cへ' + (on ? '（現在の進入コース）' : (other && other !== e.no ? '（' + other + '号艇と入れ替え）' : 'に変更'));
          h += '<button type="button" class="csw-pill c' + c + (on ? ' is-on' : '') + (c === base ? ' is-orig' : '') + '"' +
            ' data-csw-boat="' + esc(e.no) + '" data-csw-c="' + c + '" role="radio" aria-checked="' + (on ? 'true' : 'false') + '" aria-label="' + esc(aria) + '">' + c + 'C</button>';
        }
        h += '</span></div>';
      });
      h += '</div>' +
        '<div class="csw-foot">' +
          '<span class="csw-hint">「◯C」タップで入れ替え（例：6号艇→2C）↓の4表が進入順に並び替わります</span>' +
          '<button type="button" class="csw-reset" aria-label="進入コースを枠なり（123456）に戻す"' + (mod ? '' : ' disabled') + '>枠なり（123456）に戻す</button>' +
        '</div>';
    }
    h += '</div>';
    return h;
  }
  function cswToggle(btn) {
    var ctx = cswCtx(btn);
    if (!ctx) return;
    var k = ctx.jcd + '-' + ctx.rno;
    CSW_OPEN[k] = !CSW_OPEN[k];
    cswRerender(ctx.jcd, ctx.rno);
  }
  function cswCtx(el) {
    var card = el && el.closest ? el.closest('.rcard') : null;
    if (!card) return null;
    var jcd = card.getAttribute('data-jcd') || '';
    var rno = parseInt(card.getAttribute('data-r') || '0', 10) || 0;
    var d = cache[jcd];
    if (!d || !d.races || !d.races[rno - 1]) return null;
    return { card: card, jcd: jcd, rno: rno, d: d, race: d.races[rno - 1] };
  }
  function cswRerender(jcd, rno) {
    var d = cache[jcd];
    if (!d || !d.races || !d.races[rno - 1]) return;
    var race = d.races[rno - 1];
    var E = race.e.slice().sort(function (a, b) { return (a.no || 0) - (b.no || 0); });
    var panes = document.querySelectorAll('.rcard[data-jcd="' + jcd + '"][data-r="' + rno + '"] .spane[data-pane="kimarite"]');
    Array.prototype.forEach.call(panes, function (pane) { pane.innerHTML = paneKimarite(d, race, E); });
  }
  function cswTap(btn) {
    var ctx = cswCtx(btn);
    if (!ctx) return;
    var boat = parseInt(btn.getAttribute('data-csw-boat'), 10);
    var c = parseInt(btn.getAttribute('data-csw-c'), 10);
    if (!(boat >= 1 && boat <= 6) || !(c >= 1 && c <= 6)) return;
    var E = ctx.race.e, me = null, other = null;
    E.forEach(function (e) {
      if (e.no === boat) me = e;
      if (kimCourse(e) === c) other = e;
    });
    if (!me) return;
    var cur = kimCourse(me);
    if (cur === c) return;
    if (other && other !== me) { me._kc = c; other._kc = cur; }
    else { me._kc = c; }
    E.forEach(function (e) { if (e._kc != null && parseInt(e._kc, 10) === kimBaseCourse(e)) { try { delete e._kc; } catch (er) { e._kc = 0; } } });
    cswRerender(ctx.jcd, ctx.rno);
  }
  function cswReset(btn) {
    var ctx = cswCtx(btn);
    if (!ctx) return;
    ctx.race.e.forEach(function (e) { try { delete e._kc; } catch (er) { e._kc = 0; } });
    cswRerender(ctx.jcd, ctx.rno);
  }
  // ---- 共通連動スイッチ（全国｜当地のみ × 1ヶ月｜3ヶ月｜6ヶ月｜1年）----
  function kimvPeriods() {
    if (KIMV && KIMV.periods && KIMV.periods.length === 4) return KIMV.periods;
    return [{ key: '1m', label: '1ヶ月' }, { key: '3m', label: '3ヶ月' }, { key: '6m', label: '6ヶ月' }, { key: '1y', label: '1年' }];
  }
  function kimvSelPeriod() { var p = parseInt(KIMV_SEL.period, 10); return (p >= 0 && p <= 3) ? p : 3; }
  function kimvPeriodLabel() { return (kimvPeriods()[kimvSelPeriod()] || {}).label || '1年'; }
  function kimvVenueLabel(jcd, d) {
    var v = KIMV && KIMV.venues && KIMV.venues[String(jcd)];
    return (v && v.name) || (d && d.name) || String(jcd || '');
  }
  function kimvScopeName(scope, jcd, d) {
    return scope === 'local' ? ('当地（' + kimvVenueLabel(jcd, d) + '）') : '全国';
  }
  // scope: 'all'=全国 / 'local'=当地（開催場 jcd のみ）→ [期間][コース][16値] 配列（無ければ null）
  function kimvArr(scope, jcd, e) {
    if (!KIMV) return null;
    var reg = String(e && e.to != null ? e.to : '');
    var rc;
    if (scope === 'local') {
      var v = KIMV.venues && KIMV.venues[String(jcd)];
      rc = (v && v.racers) ? v.racers[reg] : null;
    } else {
      rc = KIMV.racers ? KIMV.racers[reg] : null;
    }
    return (rc && rc.length >= 4) ? rc : null;
  }
  function kimvCellFor(scope, pi, jcd, e, course) {
    var rc = kimvArr(scope, jcd, e);
    if (!rc) return null;
    var prow = rc[pi];
    if (!prow || prow.length < 6) return null;
    var c = course || kimCourse(e);
    var cell = prow[c - 1];
    return (cell && cell.length >= 16 && typeof cell[0] === 'number') ? cell : null;
  }
  // 現在の選択（全国／当地 × 期間）での、この艇のセル
  function kimvCell(jcd, e) { return kimvCellFor(KIMV_SEL.scope, kimvSelPeriod(), jcd, e); }
  function kimvRate(jcd, e, idx) {
    var a = kimvCell(jcd, e);
    if (!a || !a[KIM_I.n]) return null;
    return a[idx] / a[KIM_I.n] * 100;
  }
  // コース別 平均ST（秒）・平均ST順位（1〜6位の平均）。そのコース進入時、STが数値の走だけを集計（F・欠場などは除外）。
  function kimStAvg(jcd, e) {
    var a = kimvCell(jcd, e);
    if (!a || !a[KIM_I.stn]) return null;
    return a[KIM_I.st] / a[KIM_I.stn] / 100;
  }
  function kimStRankAvg(jcd, e) {
    var a = kimvCell(jcd, e);
    if (!a || !a[KIM_I.strkn]) return null;
    return a[KIM_I.strk] / a[KIM_I.strkn];
  }
  // STは「.14」表記（1/100秒へ四捨五入して先頭の0を省略）
  function kimStTxt(v) {
    if (v == null) return '—';
    var r = Math.round(Number(v) * 100);
    if (!isFinite(r)) return '—';
    return '.' + (r < 10 ? '0' + r : String(r));
  }
  // ---- 直近10走（進入コース別フォーム）----
  function rec10Runs(e) {
    if (!REC10 || !REC10.recent) return null;
    var rc = REC10.recent[String(e && e.to != null ? e.to : '')];
    if (!rc || rc.length !== 6) return null;
    var a = rc[kimCourse(e) - 1];
    return Array.isArray(a) ? a : [];
  }
  function rec10StTxt(st) {
    if (st == null) return '—';
    var n = Number(st);
    if (!isFinite(n)) return '—';
    var r = Math.round(n);
    return '.' + (r < 10 ? '0' + r : String(r));
  }
  function rec10CardHtml(e) {
    var c = kimCourse(e);
    var runs = rec10Runs(e);
    var stSum = 0, stN = 0;
    (runs || []).forEach(function (r) {
      if (r && r[2] != null && isFinite(Number(r[2]))) { stSum += Number(r[2]); stN++; }
    });
    var avg = stN ? rec10StTxt(Math.round(stSum / stN)) : '—';
    var cells = '';
    for (var i = 0; i < 10; i++) {
      var r = runs && runs[i];
      if (!r) {
        cells += '<div class="rc10-run is-empty" aria-hidden="true"><i class="rc10-bar"></i><b class="rc10-st">—</b><span class="rc10-rk">—</span></div>';
        continue;
      }
      var boat = parseInt(r[1], 10);
      if (!(boat >= 1 && boat <= 6)) boat = e.no || 1;
      var rk = String(r[3] == null ? '' : r[3]);
      var rkCls = rk === '1' ? ' is-1' : ((rk === '2' || rk === '3') ? ' is-top' : ((rk === 'F' || /^[SLK]/.test(rk)) ? ' is-pen' : ''));
      var rkTxt = /^[1-6]$/.test(rk) ? rk + '着' : (rk || '—');
      var stTxt = rec10StTxt(r[2]);
      var ymd = String(r[0] || '');
      var ymdTxt = ymd.length === 6 ? ('20' + ymd.slice(0, 2) + '/' + ymd.slice(2, 4) + '/' + ymd.slice(4, 6)) : ymd;
      cells += '<div class="rc10-run" title="' + esc(ymdTxt + ' 枠' + boat + ' ST' + stTxt + ' ' + rkTxt) + '">' +
        '<i class="rc10-bar b' + boat + '" aria-hidden="true"></i>' +
        '<b class="rc10-st">' + esc(stTxt) + '</b>' +
        '<span class="rc10-rk' + rkCls + '">' + esc(rkTxt) + '</span></div>';
    }
    return '<section class="rc10-card" aria-label="' + esc(e.no + '号艇 ' + (e.nm || '') + ' ' + c + 'コース進入 直近10走') + '">' +
      '<div class="rc10-head">' +
        '<span class="cmp6-b b' + esc(e.no) + '" aria-hidden="true">' + esc(e.no) + '</span>' +
        '<div class="rc10-hi"><b class="rc10-nm">' + esc(e.nm || '—') + '</b>' +
          '<span class="rc10-sub">' + (e.gr ? esc(e.gr) + ' ・ ' : '') + c + 'C進入' + (runs && runs.length ? ' ・ ' + runs.length + '走' : ' ・ データなし') + '</span></div>' +
        '<span class="rc10-avg"><em>平均ST</em><b>' + esc(avg) + '</b></span>' +
      '</div>' +
      '<div class="rc10-grid" aria-label="' + esc(e.no + '号艇 直近10走（新しい順）') + '">' + cells + '</div>' +
      '</section>';
  }
  // 直近10走フォーム: 左に1〜6号艇（行）・右に直近10走を横並び（5列×2段・上段＝直近1〜5走、下段＝6〜10走）＝今節成績と同じ見方
  function rec10SectionHtml(E) {
    var head = '<div class="cmp6-sec"><span>進入コース別 直近10走フォーム（1〜6号艇 × 直近1〜10走）</span><span class="rc10-tag">LAST 10 RUNS</span></div>';
    if (!REC10) {
      if (!REC10_PROMISE) loadRec10();
      return head + '<p class="mx-note">直近10走データを読み込み中です…（数秒で表示されます）</p>';
    }
    var per = REC10.period || {};
    var stt = REC10.stats || {};
    var rows = E.slice().sort(function (a, b) { var ca = kimCourse(a), cb = kimCourse(b); if (ca !== cb) return ca - cb; return (a.no || 0) - (b.no || 0); });
    var h = '<div class="r10m-guide" role="note" aria-label="直近10走は左上が最新（新しい順）。左から右へ進み、上段が1〜5走目、下段が6〜10走目"><span class="r10m-g-arr" aria-hidden="true">←</span><b class="r10m-g-new">新しい順</b><span class="r10m-g-txt">（上段 1〜5走目 ／ 下段 6〜10走目）</span></div>' +
      '<div class="r10m" role="table" aria-label="進入コース別 直近10走フォーム 1〜6号艇 行・直近1〜10走 横並び（上段1〜5走・下段6〜10走）">';
    rows.forEach(function (e) {
      var c = kimCourse(e);
      var runs = rec10Runs(e), stSum = 0, stN = 0;
      (runs || []).forEach(function (r) { if (r && r[2] != null && isFinite(Number(r[2]))) { stSum += Number(r[2]); stN++; } });
      var avg = stN ? kimStTxt(stSum / stN / 100) : '—';
      var srank = kimStRankAvg(e);
      var srankTxt = srank == null ? '—' : (Math.round(srank * 10) / 10).toFixed(1) + '位';
      h += '<div class="r10m-row" role="row">';
      h += '<div class="r10m-boat" role="rowheader" aria-label="' + esc(e.no + '号艇 ' + (e.nm || '') + ' ' + c + 'コース進入 平均ST ' + avg + ' ST順位 ' + srankTxt) + '">' +
        '<div class="r10m-btop"><span class="cmp6-b b' + esc(e.no) + '" aria-hidden="true">' + esc(e.no) + '</span><b class="r10m-nm">' + esc(e.nm || '—') + '</b></div>' +
        '<span class="r10m-meta"><em>' + esc(c) + 'C進入</em>平均ST <b>' + esc(avg) + '</b></span>' +
        '<span class="r10m-meta">ST順位 <b>' + esc(srankTxt) + '</b></span></div>';
      h += '<div class="r10m-runs" role="presentation">';
      for (var i = 0; i < 10; i++) {
        var r = runs && runs[i];
        if (!r) {
          h += '<div class="r10m-cell is-empty" role="cell" aria-label="直近' + (i + 1) + '走 データなし"><i class="r10m-bar is-none" aria-hidden="true"></i><span class="r10m-bot"><b class="r10m-st">—</b><span class="r10m-rk">—</span></span></div>';
          continue;
        }
        var boat = parseInt(r[1], 10);
        if (!(boat >= 1 && boat <= 6)) boat = e.no || 1;
        var fin = String(r[3] == null ? '' : r[3]);
        var finCls = fin === '1' ? ' is-1' : ((fin === '2' || fin === '3') ? ' is-top' : ((fin === 'F' || /^[SLK]/.test(fin)) ? ' is-pen' : ''));
        var finTxt = /^[1-6]$/.test(fin) ? fin + '着' : (fin || '—');
        var stTxt = rec10StTxt(r[2]);
        var ymd = String(r[0] || '');
        var ymdTxt = ymd.length === 6 ? ('20' + ymd.slice(0, 2) + '/' + ymd.slice(2, 4) + '/' + ymd.slice(4, 6)) : ymd;
        var aria = '直近' + (i + 1) + '走 ' + ymdTxt + ' ' + boat + '号艇 ST' + stTxt + ' ' + finTxt;
        h += '<div class="r10m-cell' + finCls + '" role="cell" title="' + esc(aria) + '" aria-label="' + esc(aria) + '">' +
          '<i class="r10m-bar b' + boat + '" aria-hidden="true"></i>' +
          '<span class="r10m-bot"><b class="r10m-st">' + esc(stTxt) + '</b><span class="r10m-rk">' + esc(finTxt) + '</span></span></div>';
      }
      h += '</div></div>';
    });
    h += '</div>';
    var fromTxt = esc(String(per.from || '').replace(/-/g, '/'));
    var toTxt = esc(String(per.to || '').replace(/-/g, '/'));
    return head + h +
      mxAcc('<p class="mx-note" style="margin-top:6px">左列に1〜6号艇、右は直近10走を横並び（上段＝直近1〜5走、下段＝6〜10走、左上が最新）で表示しています。各艇が現在の進入コース（通常は枠番どおり。上の「🔄 進入コース切替」で前付等をシミュレートできます）に入ったときの走りです。各マスの上部カラーバー＝その走の枠番（1号艇＝白／2号艇＝黒（銀縁）／3号艇＝赤／4号艇＝青／5号艇＝黄／6号艇＝緑）、<b>ST</b>はスタートタイム（1/100秒・小さいほど好スタート）、<b>着順</b>は1着が金・2〜3着が淡金・F／S（フライング・出遅れ）が赤。左列の<b>平均ST</b>はそのコースでの直近10走平均、<b>ST順位</b>は過去1年の全6艇ST順位の平均です。「—」はそのコースのデータがない走です。</p>' +
      '<p class="mx-note" style="margin-top:4px">ボートレース公式の過去1年分の競走成績（' + fromTxt + '〜' + toTxt + (stt.races ? '・' + fmtInt(stt.races) + 'レース' : '') + '・' + (stt.racers ? fmtInt(stt.racers) + '選手' : '') + '）から、選手×進入コース別に直近10走を集計しています。</p>');
  }

  // ---- 進入コース別 1着率・2連対率・3連対率（全国／当地 × 1ヶ月｜3ヶ月｜6ヶ月｜1年）----
  // 1艇1行（6行）。期間・範囲は上の共通連動スイッチ（KIMV_SEL）に連動。
  // 1タップ切替（通信ゼロ・表示の入替のみ）。表示中の全「枠別データ」ペインを描き直す。
  function kvswTap(btn) {
    if (!btn) return;
    var sc = btn.getAttribute('data-kv-scope');
    var pe = btn.getAttribute('data-kv-period');
    if (sc === 'all' || sc === 'local') KIMV_SEL.scope = sc;
    if (pe !== null && pe !== undefined && pe !== '') {
      var pi = parseInt(pe, 10);
      if (pi >= 0 && pi <= 3) KIMV_SEL.period = pi;
    }
    var panes = document.querySelectorAll('.rcard .spane[data-pane="kimarite"]');
    Array.prototype.forEach.call(panes, function (pane) {
      var card = pane.closest ? pane.closest('.rcard') : null;
      if (!card) return;
      var jcd = card.getAttribute('data-jcd') || '';
      var rno = parseInt(card.getAttribute('data-r') || '0', 10) || 0;
      var d = cache[jcd];
      if (!d || !d.races || !d.races[rno - 1]) return;
      var race = d.races[rno - 1];
      var E = race.e.slice().sort(function (a, b) { return (a.no || 0) - (b.no || 0); });
      pane.innerHTML = paneKimarite(d, race, E);
    });
  }
  // 共通連動スイッチ本体（枠別データ タブ最上部に1つ）。
  //   [全国 ｜ 当地のみ] × [1ヶ月 ｜ 3ヶ月 ｜ 6ヶ月 ｜ 1年] をワンタップ → 下の3表すべてが連動。
  function kimvSwitchHtml(jcd, d) {
    var scope = KIMV_SEL.scope, pi = kimvSelPeriod();
    var ps = kimvPeriods();
    var h = '<div class="kvsw" role="group" aria-label="枠別データの共通切替（全国・当地のみ × 1ヶ月・3ヶ月・6ヶ月・1年）">';
    h += '<div class="kvsw-row kvsw-row-scope" role="tablist" aria-label="集計範囲（全国・当地のみ）">' +
      '<button type="button" class="kvsw-b kvsw-scope' + (scope === 'all' ? ' is-active' : '') + '" role="tab" aria-selected="' + (scope === 'all' ? 'true' : 'false') + '" data-kv-scope="all">' + ic('globe') + '<span>全国</span></button>' +
      '<button type="button" class="kvsw-b kvsw-scope' + (scope === 'local' ? ' is-active' : '') + '" role="tab" aria-selected="' + (scope === 'local' ? 'true' : 'false') + '" data-kv-scope="local" aria-label="当地のみ（' + esc(kimvVenueLabel(jcd, d)) + '）">' + ic('flag') + '<span>当地のみ</span></button>' +
      '</div>';
    h += '<div class="kvsw-row kvsw-row-per" role="tablist" aria-label="集計期間（1ヶ月・3ヶ月・6ヶ月・1年）">';
    for (var i = 0; i < 4; i++) {
      var lab = (ps[i] && ps[i].label) || ['1ヶ月', '3ヶ月', '6ヶ月', '1年'][i];
      h += '<button type="button" class="kvsw-b kvsw-per' + (i === pi ? ' is-active' : '') + '" role="tab" aria-selected="' + (i === pi ? 'true' : 'false') + '" data-kv-period="' + i + '">' + esc(lab) + '</button>';
    }
    h += '</div></div>';
    return h;
  }
  // 進入コース別 1着率・2連対率・3連対率（選択中の範囲・期間）
  function kimvRateTableHtml(E, jcd, d) {
    var scope = KIMV_SEL.scope;
    var plabel = kimvPeriodLabel();
    var sname = kimvScopeName(scope, jcd, d);
    var rkP = [1, 2, 3].map(function (mi) {
      var vals = E.map(function (e) { return kimvRate(jcd, e, mi); });
      return rankList(vals, 1, 1, false, true);
    });
    // 2026-12-27 朝: 下の「決まり手」「平均ST」表（table.cmp6）と同じ角丸ダーク立体ボックス型に統一（.cmp6 共通クラス＋.cmp6-wrap）
    var h = '<div class="cmp6-wrap k3-wrap"><table class="cmp6 k3" aria-label="進入コース別 1着率・2連対率・3連対率（' + esc(sname + '・' + plabel) + '）">' +
      '<colgroup><col class="cmp6-cb"><col><col><col><col></colgroup>' +
      '<thead><tr><th scope="col" class="cmp6-hb">艇・選手</th><th scope="col">走数</th><th scope="col">1着率</th><th scope="col">2連対率</th><th scope="col">3連対率</th></tr></thead><tbody>';
    E.forEach(function (e, ei) {
      var cell = kimvCell(jcd, e);
      var c = kimCourse(e);
      var n = cell ? cell[KIM_I.n] : 0;
      h += '<tr class="k3-row">' +
        '<th scope="row"><span class="cmp6-bwrap"><span class="cmp6-b b' + esc(e.no) + '" aria-hidden="true">' + esc(e.no) + '</span><span class="cmp6-btx"><span class="cmp6-nm">' + esc(e.nm || '—') + '</span><span class="cmp6-sub">' + esc(c) + 'C進入</span></span></span></th>';
      if (!cell || !n) {
        h += '<td class="cmp6-v is-na"><b>—</b></td><td class="cmp6-v is-na"><b>—</b></td><td class="cmp6-v is-na"><b>—</b></td><td class="cmp6-v is-na"><b>—</b></td></tr>';
        return;
      }
      h += '<td class="cmp6-v k3-n"><b>' + n + '走</b></td>';
      for (var mi = 1; mi <= 3; mi++) {
        var rv = kimvRate(jcd, e, mi);
        var rk = rkP[mi - 1][ei];
        h += '<td class="cmp6-v k3-v' + rankCls(rk) + '"><b>' + (rv == null ? '—' : rv.toFixed(1) + '%') + '</b></td>';
      }
      h += '</tr>';
    });
    h += '</tbody></table></div>';
    return h;
  }

  function paneKimarite(d, race, E) {
    var head = '<div class="spane-head"><h4>枠別データ</h4><span class="mx-tag">COURSE DATA</span></div>';
    if (!KIMV) {
      if (!KIMV_PROMISE) loadKimv();
      return head + '<p class="mx-note">過去1年の決まり手データを読み込み中です…（数秒で表示されます）</p>';
    }
    var jcd = String(d.jcd || '');
    var scope = KIMV_SEL.scope, pi = kimvSelPeriod();
    var ps = kimvPeriods();
    var per = ps[pi] || {};
    var plabel = per.label || '1年';
    var sname = kimvScopeName(scope, jcd, d);
    var stt = KIMV.stats || {};
    var Eo = E.slice().sort(function (a, b) { var ca = kimCourse(a), cb = kimCourse(b); if (ca !== cb) return ca - cb; return (a.no || 0) - (b.no || 0); });
    var isIn = function (e) { return kimCourse(e) === 1; };
    function pctOf(e, idx) { return kimvRate(jcd, e, idx); }
    // 2〜6コースを行に入る艇（通常は2〜6号艇）。この艇たちだけが順位ハイライトの比較対象（1C行はイン指標＝対象外）
    var nos26 = Eo.filter(function (e) { return !isIn(e); }).map(function (e) { return e.no; });
    // 2〜6コースを行に入る艇（通常は2〜6号艇）。1C行は「逃げ／差され／まくられ／被まく差」、2〜6C行は「差し／まくり／まく差」
    function makeCol(label, idx26, idxIn, lblIn, lbl26) {
      return {
        label: label,
        get: function (e) { return pctOf(e, isIn(e) ? idxIn : idx26); },
        fmt: function (v) { return v.toFixed(1) + '%'; },
        sub: function (e) { return isIn(e) ? lblIn : lbl26; },
        rank: { dir: 1, dec: 1, positiveOnly: true, nos: nos26 }
      };
    }
    var cols = [
      {
        label: '逃げ/逃し',
        get: function (e) {
          var c = kimCourse(e);
          if (c === 1) return pctOf(e, KIM_I.nage);
          if (c === 2) return pctOf(e, KIM_I.nigashi);
          return null;
        },
        fmt: function (v) { return v.toFixed(1) + '%'; },
        sub: function (e) { var c = kimCourse(e); return c === 1 ? '逃げ' : (c === 2 ? '逃し' : ''); }
      },
      makeCol('差し/被', KIM_I.sashi, KIM_I.sasare, '差され', '差し'),
      makeCol('まくり/被', KIM_I.makuri, KIM_I.makurare, 'まくられ', 'まくり'),
      makeCol('まく差/被', KIM_I.makurisashi, KIM_I.makurisashare, '被まく差', 'まく差')
    ];
    var sub6 = function (e) {
      var a = kimvCell(jcd, e);
      return kimCourse(e) + 'C・' + (a && a[KIM_I.n] ? a[KIM_I.n] + '走' : 'データなし');
    };
    var fromTxt = esc(String(per.from || '').replace(/-/g, '/'));
    var toTxt = esc(String(per.to || '').replace(/-/g, '/'));
    var condTxt = esc(sname + '・' + plabel);
    var anyData = Eo.some(function (e) { return !!kimvCell(jcd, e); });
    var emptyNote = anyData ? '' :
      ('<p class="kvsw-empty" role="note">' + ic('flag') + ' <b>' + esc(sname) + '・' + esc(plabel) + '</b> では、このレースの艇に出走実績がまだありません（「—」表示）。' +
       '「全国」や別の期間に切り替えると実績を確認できます。</p>');
    // 2026-12-26 深夜: 注釈文は表の外に出さず「データの算出方法」アコーディオンの中へ（3期間勝率表とスッキリ統一）
    var kimLegTxt = '1列目は1C＝逃げ・2C＝逃し（壁の硬さ）・3〜6C＝—（順位・色なし）／差し・まくり・まく差は2〜6C進入の5艇順位（同率同順位・0.0%は順位・色なし・4〜5位は無色）／1C進入の艇は比較対象外';
    var rateLegTxt = '各項目の6艇順位（同率は同順位／4〜6位・0.0%は無色）';
    var kimRankLegTxt = '各項目の5艇順位（2〜6C進入の5艇が対象・同率は同順位／0.0%は無色／1C艇は比較対象外）';
    var tbl = cmp6Table(Eo, cols, { label: '1〜6号艇 進入コース別 決まり手比較（' + sname + '・' + plabel + '）', cls: 'kim-cmp', noWide: true, corner: '艇・選手', sub: sub6 });
    // ② コース別 平均ST時間＆平均ST順位（小さいほど上位・A改1ハイライト）
    var stCols = [
      { label: '平均ST', get: function (e) { return kimStAvg(jcd, e); }, fmt: function (v) { return kimStTxt(v); }, rank: { dir: -1, dec: 2 } },
      { label: '平均ST順位', get: function (e) { return kimStRankAvg(jcd, e); }, fmt: function (v) { return v.toFixed(1) + '位'; }, rank: { dir: -1, dec: 1 } }
    ];
    var stLegTxt = '各項目の6艇順位（平均ST・平均ST順位とも小さい方が上位・同率は同順位／4〜6位は無色）';
    var stTbl = cmp6Table(Eo, stCols, { label: '1〜6号艇 進入コース別 平均ST・平均ST順位（' + sname + '・' + plabel + '）', cls: 'kim-st-cmp', noWide: true, corner: '艇・選手', sub: sub6 });
    var secSub = function (extra) {
      return '<p class="cmp6-sec-sub">' + esc(sname) + ' ・ 過去' + esc(plabel) + (extra ? ' ・ ' + esc(extra) : '') + (fromTxt ? '（' + fromTxt + '〜' + toTxt + '）' : '') + '</p>';
    };
    return head +
      kimvSwitchHtml(jcd, d) +
      cswControlHtml(E, jcd, race.r) +
      emptyNote +
      '<div class="cmp6-sec cmp6-sec-h"><span>進入コース別 1着率・2連対率・3連対率</span></div>' +
      secSub('') +
      cmp6Leg(rateLegTxt) +
      kimvRateTableHtml(Eo, jcd, d) +
      mxAcc('<p class="mx-note" style="margin-top:6px">各選手が現在の進入コース（上の「' + ic('refresh') + ' 進入コース切替」で前付等をシミュレートできます）に入ったときの <b>' + esc(sname) + '・' + esc(plabel) + '</b> の <b>1着率・2連対率（1〜2着）・3連対率（1〜3着）</b> です。表の上部の <b>共通スイッチ［全国｜当地のみ］×［1ヶ月｜3ヶ月｜6ヶ月｜1年］</b> をワンタップするだけで、この表・決まり手・平均STの3表すべてが連動して切り替わります（通信なしで即切替）。<b>走数</b> はそのコースでの出走数、<b>1〜3位</b>は 1位＝金枠＋薄赤グラデ（金文字）／2位＝銀枠＋薄青グラデ／3位＝白枠＋薄グレー で色付き（各率ごとに6艇で順位付け・同率は同順位・0.0%は順位・色なし）。行は現在の進入コース順（1C→6C）に並んでいます。</p>') +
      '<div class="cmp6-sec cmp6-sec-h"><span>進入コース別 決まり手</span></div>' +
      secSub('全6艇') +
      cmp6Leg(kimRankLegTxt) +
      tbl +
      mxAcc('<p class="mx-note" style="margin-top:6px"><b>順位の色</b>：1位＝金枠＋薄赤グラデ（金文字）／2位＝銀枠＋薄青グラデ／3位＝白枠＋薄グレー（モーター比較・ヒートマップと同じ配色）。' + esc(kimLegTxt) + '</p>' +
        '<p class="mx-note" style="margin-top:4px">各選手が現在の進入コース（基本は枠番どおり。上の「' + ic('refresh') + ' 進入コース切替」で前付等をシミュレートできます）に入ったときの <b>' + esc(sname) + '・' + esc(plabel) + '</b> 実績です。' +
        '1C進入の艇（通常は1号艇）の行は「逃げ率・差され率・まくられ率・被まく差率」のイン指標。2C進入の艇の行は1列目が「逃し率（その艇が2Cに入ったレースで1C艇が逃げで1着になった割合＝壁の硬さ）」＋「差し率・まくり率・まく差率」、3〜6C進入の艇の行は1列目が「—」で「差し率・まくり率・まく差率」。' +
        '差し・まくり・まく差は2〜6C進入の5艇で順位付け（1〜3位色付き、0.0%は順位・色なし、1C進入の艇は比較対象外）。</p>' +
      '<p class="mx-note" style="margin-top:4px">ボートレース公式の競走成績（' + fromTxt + '〜' + toTxt + (stt.races ? '・' + fmtInt(stt.races) + 'レース' : '') + '）から集計。' +
        (scope === 'local' ? '<b>当地のみ</b>は開催場「' + esc(kimvVenueLabel(jcd, d)) + '」で行われたレースだけの集計です。' : '<b>全国</b>は全開催場の合計です。') +
        '率は「そのコースでその決まり手の1着 ÷ そのコース進入数」。逃しは「その艇が2Cに入ったレースで1C艇が逃げで1着になった数 ÷ 2C進入数」。差し・まくり・まく差はそのコースから1着を取った決まり手の割合、1Cの差され・まくられ・被まく差は1着を取られた割合です。</p>') +
      '<div class="cmp6-sec cmp6-sec-h"><span>進入コース別 平均ST時間・平均ST順位</span></div>' +
      secSub('全6艇') +
      cmp6Leg(stLegTxt) +
      stTbl +
      mxAcc('<p class="mx-note" style="margin-top:6px"><b>順位の色</b>：1位＝金枠＋薄赤グラデ（金文字）／2位＝銀枠＋薄青グラデ／3位＝白枠＋薄グレー（モーター比較・ヒートマップと同じ配色）。' + esc(stLegTxt) + '</p>' +
        '<p class="mx-note" style="margin-top:4px">各選手が現在の進入コース（1〜6コース・基本は枠番どおり）に入ったときの <b>' + esc(sname) + '・' + esc(plabel) + '</b> の<b>平均ST時間</b>（例 .14＝0.14秒・小さいほど好スタート）と<b>平均ST順位</b>（そのレースの6艇のSTの中で何番目に速いか＝1位が最速、その平均）です。STは各レース全6艇のSTから順位（1〜6位・同タイム同順位）を付けて集計しています。フライング（F）・欠場などSTの記録が無い走は集計から除外しています。</p>') +
      rec10SectionHtml(Eo);
  }

  // ---------------------------------------------------------------- 今節成績
  // 今節の1走を公式出走表と同じ4段セル（R → 進入コース → ST → 着順）で表す
  //   1着＝金文字＋金枠／2・3着＝淡金／転・沈・エ・F・L 等の事故・欠損＝赤
  function srzRunHtml(s) {
    var f = String(s.f || '');
    var cls = f === '1' ? ' is-1' : ((f === '2' || f === '3') ? ' is-top' : (/^[1-6]$/.test(f) ? '' : ' is-pen'));
    var fTxt = /^[1-6]$/.test(f) ? f + '着' : (f || '—');
    var stTxt = s.st ? String(s.st) : '—';
    // 進入コース（号艇）は「2C」等の文字ではなく、上部カラーバー（1白・2黒・3赤・4青・5黄・6緑）で表現（直近10走フォームと同色）
    var cn = parseInt(s.c, 10);
    var bar = (cn >= 1 && cn <= 6) ? ('<i class="srz-bar b' + cn + '" aria-hidden="true"></i>') : '<i class="srz-bar is-none" aria-hidden="true"></i>';
    var aria = 'R' + s.r + ' ' + (s.c ? s.c + 'コース' : 'コース—') + ' ST' + stTxt + ' ' + fTxt;
    return '<div class="srz-run' + cls + '" title="' + esc(aria) + '" aria-label="' + esc(aria) + '">' +
      bar +
      '<i class="srz-r">R' + esc(s.r) + '</i>' +
      '<span class="srz-bot"><b class="srz-st">' + esc(stTxt) + '</b><span class="srz-f">' + esc(fTxt) + '</span></span></div>';
  }
  function srzCardHtml(n, e, board) {
    var items = srList(e);
    var sum = seriesSummary(e);
    var rk = board ? board.rank[String(e.to || '')] : null;
    return '<section class="srz-card" aria-label="' + esc(n + '号艇 ' + (e.nm || '') + ' 今節レース成績') + '">' +
      '<div class="srz-head">' +
        '<span class="cmp6-b b' + n + '" aria-hidden="true">' + n + '</span>' +
        '<b class="srz-nm">' + esc(e.nm || '—') + '</b>' +
        (sum ? '<span class="srz-sc"><em>得点率</em><b>' + sum.score.toFixed(2) + '</b></span>' +
               '<span class="srz-rk"><em>順位</em><b>' + (rk ? rk + '位' : '—') + '</b></span>' : '') +
      '</div>' +
      (items.length
        ? '<div class="srz-grid">' + items.map(srzRunHtml).join('') + '</div>'
        : '<p class="srz-none">今節成績なし</p>') +
      '</section>';
  }
  function paneSeries(d, race, E) {
    // 今節成績タブは「今節のデータだけ」（期別成績・コース別成績は ヒートマップ／枠別データへ集約）。
    var board = venueSeriesBoard(d);
    var total = board ? board.total : 0;
    var totTxt = total > 0 ? ('今節順位＝開催場全体 ' + total + '名中') : '今節成績なし（初日など）';
    var totWord = total > 0 ? ('全' + total + '名') : '全選手';
    var cB1 = [
      { label: '今節順位', get: function (e) { var r = board ? board.rank[String(e.to || '')] : null; return r == null ? null : r; }, fmt: function (v) { return Math.round(v) + '位'; }, rank: { dir: -1, dec: 0 } },
      { label: '平均進入', get: function (e) { return seriesEntry(e); }, fmt: function (v) { return v.toFixed(2); }, heat: 'invert', rank: { dir: -1, dec: 2 } },
      { label: '順位P', get: function (e) { return seriesPRank(e); }, fmt: function (v) { return (v > 0 ? '+' : '') + v.toFixed(2); }, heat: true, rank: { dir: 1, dec: 2 } },
      { label: '今節ST', get: function (e) { return seriesSt(e); }, fmt: function (v) { return v.toFixed(2); }, heat: 'invert', rank: { dir: -1, dec: 2 } }
    ];
    var cB2 = [
      { label: '走数', get: function (e) { var s = seriesSummary(e); return s ? s.n : null; }, fmt: function (v) { return String(v) + '走'; }, heat: true, rank: { dir: 1, dec: 0 } },
      { label: '勝数', get: function (e) { var s = seriesSummary(e); return s ? s.w : null; }, fmt: function (v) { return String(v) + '勝'; }, heat: true, rank: { dir: 1, dec: 0 } },
      { label: '3連対', get: function (e) { var s = seriesSummary(e); return s ? s.t3 : null; }, fmt: function (v) { return String(v) + '回'; }, heat: true, rank: { dir: 1, dec: 0 } }
    ];
    var by = {};
    E.forEach(function (e) { by[e.no] = e; });
    var cards = [1, 2, 3, 4, 5, 6].map(function (n) { return srzCardHtml(n, by[n] || {}, board); }).join('');
    return '<div class="spane-head"><h4>今節成績</h4><span class="mx-tag">THIS MEET</span></div>' +
      cmp6Leg() +
      '<div class="cmp6-sec"><span>今節成績（順位・進入・ST）<em class="srz-tot">' + totTxt + '</em></span></div>' +
      cmp6Table(E, cB1, { label: '1〜6号艇 今節成績比較（今節順位・平均進入・順位P・今節ST）' }) +
      '<div class="cmp6-sec"><span>今節成績（走数・勝数・3連対）</span></div>' +
      cmp6Table(E, cB2, { label: '1〜6号艇 今節成績比較（走数・勝数・3連対）' }) +
      mxAcc('<p class="mx-note" style="margin-top:6px">この開催でのこれまでの成績（今節のデータのみ）。' + gl('今節順位', '今節順位', true) + 'は、この開催場に出場する' + totWord + 'の中での得点率（1着10・2着8・3着6・4着4・5着2・6着1・事故0の平均）が高い順の順位です（同率は勝数→3連対→今節ST・6艇内の順位ではありません）。' + gl('平均進入', '平均進入', true) + 'は進入コースの平均、' + gl('順位P', '順位P', true) + 'は「進入コース − 着順」の平均で、プラスが大きいほどコースより良い着順を取っています。今節の出走が無い艇は「—」。期別成績は「ヒートマップ」、コース別の決まり手・STは「枠別データ」タブで確認できます。</p>') +
      '<div class="cmp6-sec"><span>今節レース成績（R・進入コース・ST・着順）</span></div>' +
      '<div class="srz-list" aria-label="1〜6号艇 今節レース成績">' + cards + '</div>' +
      mxAcc('<p class="mx-note" style="margin-top:6px">各艇の今節の各走を、公式出走表と同じ並びの4段（上から <b>レースNo（R）</b> → <b>進入コース</b> → <b>ST</b> → <b>着順</b>）で1マスにまとめています。1着は金文字＋金枠、2・3着は淡金、転・沈・エ・F・L などの事故は赤で表示します。右上は今節の<b>得点率</b>と開催場全体での<b>順位</b>です。</p>');
  }

  // ---------------------------------------------------------------- 無料予想（厳選10R）
  function ticketChips(list, oddsMap) {
    return '<ol class="tickets">' + (list || []).map(function (t, i) {
      var p = String(t).split('-');
      var oTxt = oddsMap && oddsMap[t] != null ? fmtOdds(oddsMap[t]) : null;
      return '<li class="tkt" aria-label="買い目' + (i + 1) + ' ' + esc(p.join('-')) + (oTxt ? ' オッズ ' + oTxt + '倍' : '') + '">' +
        '<span class="tkt-no" aria-hidden="true">' + (i + 1) + '</span>' +
        '<span class="tkt-nums" aria-hidden="true">' + p.map(function (x) { return '<span class="tb b' + x + '">' + x + '</span>'; }).join('<span class="t-dash">–</span>') + '</span>' +
        (oTxt ? '<span class="tkt-odds" aria-hidden="true">' + oTxt + '<small>倍</small></span>' : '') +
        '</li>';
    }).join('') + '</ol>';
  }

  // 買い目5点の下に置く「オッズ＆配分シミュレーション（参考）」
  function simHtml(d, feat) {
    var tickets = simTickets(feat);
    var oddsMap = oddsFor(d, feat.r);
    var ready = simOddsReady(feat, oddsMap);
    var oddsUrl = 'https://www.boatrace.jp/owpc/pc/race/odds3t?rno=' + feat.r + '&jcd=' + d.jcd + '&hd=' + HD;
    var upd = oddsUpdated();
    var head = '<div class="sim-head"><span class="sim-title">' + ic('coin') + ' オッズ＆配分シミュレーション（参考）</span>' +
      (ready ? '<span class="sim-upd">3連単' + (upd ? ' オッズ' + esc(upd) + '更新' : '') + '</span>' : '') + '</div>';
    var headNoUpd = '<div class="sim-head"><span class="sim-title">' + ic('coin') + ' オッズ＆配分シミュレーション（参考）</span></div>';
    var foot = '<div class="sim-foot"><button type="button" class="sim-copy" aria-label="買い目をコピー">' + ic('list') + ' 買い目をコピー</button></div>';
    var terms = '<p class="sim-terms"><span class="sim-terms-k">用語</span>' + gl('合成オッズ', '合成オッズ', true) + gl('トリガミ', 'トリガミ', true) + '</p>' + '<p class="sim-note">※資金配分の参考計算用シミュレーターです。舟券の購入・販売・換金は行いません。</p>';
    if (!ready) {
      return '<div class="odds-sim is-wait" data-jcd="' + esc(d.jcd) + '" data-rno="' + feat.r + '">' + headNoUpd + terms +
        '<div class="sim-wait">オッズ取得待ち（<a href="' + oddsUrl + '" target="_blank" rel="noopener noreferrer">公式オッズ↗</a>で確認）</div>' +
        foot + '</div>';
    }
    var alloc = simAlloc(tickets, oddsMap, simState.budget, simState.mode);
    var btn = function (v, label) { return '<button type="button" class="sim-bbtn' + (simState.budget === v ? ' is-active' : '') + '" data-budget="' + v + '" aria-pressed="' + (simState.budget === v ? 'true' : 'false') + '">' + label + '<small>PGcoin</small></button>'; };
    return '<div class="odds-sim" data-jcd="' + esc(d.jcd) + '" data-rno="' + feat.r + '">' + head + terms +
      '<div class="sim-kpi">' + simKpiHtml(alloc) + '</div>' +
      '<div class="sim-ctl">' +
        '<div class="sim-budget" role="group" aria-label="配分額プリセット"><span class="sim-lab">配分額</span>' +
          btn(1000, '1,000') + btn(3000, '3,000') + btn(5000, '5,000') +
          '<label class="sim-bin-wrap"><span class="sim-sr">配分額を自由入力（PGcoin）</span><input type="number" class="sim-bin" inputmode="numeric" min="0" step="100" value="' + simState.budget + '" aria-label="配分額を自由入力（PGcoin）"><small>PGcoin</small></label>' +
        '</div>' +
        '<div class="sim-mode" role="group" aria-label="配分モード"><button type="button" class="sim-mbtn' + (simState.mode === 'even' ? ' is-active' : '') + '" data-mode="even" aria-pressed="' + (simState.mode === 'even' ? 'true' : 'false') + '">均等払戻<small>トリガミ防止</small></button>' +
          '<button type="button" class="sim-mbtn' + (simState.mode === 'flat' ? ' is-active' : '') + '" data-mode="flat" aria-pressed="' + (simState.mode === 'flat' ? 'true' : 'false') + '">均等買い<small>各同額</small></button></div>' +
      '</div>' +
      '<div class="sim-body">' + simBodyHtml(alloc, simState.mode, simState.budget) + '</div>' +
      foot + '</div>';
  }

  function paneBuy(d, race, E, feat) {
    var oddsMap = oddsFor(d, feat.r);
    var by = {};
    E.forEach(function (e) { by[e.no] = e; });
    var defs = [['honmei', '◎ 本命', 'pick-honmei'], ['taikou', '○ 対抗', 'pick-taikou'], ['tanka', '▲ 単穴', 'pick-tanka'], ['osae', '注 押さえ', 'pick-osae']];
    var marks = defs.map(function (def) {
      var no = feat.picks[def[0]];
      var e = by[no];
      if (!e) return '';
      var stats = [];
      stats.push('全国 ' + fmt(e.nr, 2));
      stats.push('当地 ' + fmt(e.lr, 2));
      stats.push('M' + esc(e.m) + (e.m2 != null ? ' 2連 ' + fmt(e.m2, 1, '%') : ' —'));
      stats.push('ST ' + fmt(e.st, 2));
      if (e.se) stats.push('期別2連 ' + fmt(e.se[1], 1, '%'));
      var ss = seriesSummary(e);
      if (ss) stats.push('今節 ' + ss.n + '走' + ss.w + '勝');
      return '<div class="pick ' + def[2] + '"><span class="pick-label">' + def[1] + '</span>' + boat(no) +
        '<div class="pick-body"><div class="pick-name">' + esc(e.nm) + '<span class="pick-grade">' + esc(e.gr) + '</span><span class="pick-branch">' + esc(e.br) + '</span></div>' +
        '<div class="pick-stats">' + stats.map(function (s) { return '<span class="pstat">' + esc(s) + '</span>'; }).join('<i>／</i>') + '</div></div></div>';
    }).join('');

    return '<div class="rc-marks">' + marks + '</div>' +
      '<p class="rc-comment"><span class="rc-comment-label">展開予想</span>' + esc(fixFeatComment(feat.comment, feat)) + '</p>' +
      why5Html(d, race, E, feat) +
      '<div class="routes">' +
      '<div class="route route-hon"><div class="route-head"><span class="route-title">' + ic('crown') + ' 王道本線</span><span class="route-pts">' + feat.tickets.length + '点</span></div>' +
      '<p class="route-desc">◎本命・○対抗を軸に▲単穴・注押さえへ折り返す、的中率重視の厳選3点。</p>' + ticketChips(feat.tickets, oddsMap) + '</div>' +
      '<div class="route route-ana"><div class="route-head"><span class="route-title">' + ic('bolt') + ' 穴・波乱</span><span class="route-pts">' + feat.ana.length + '点</span></div>' +
      '<p class="route-desc">展開が崩れたときの中穴・波乱を狙う厳選2点。</p>' + ticketChips(feat.ana, oddsMap) + '</div>' +
      '</div>' +
      simHtml(d, feat) +
      pgChalHtml(d, feat.r, race, feat) +
      mxAcc('<p class="mx-note" style="margin-top:6px">※買い目は厳選5点（' + ic('crown') + '王道本線3点＋' + ic('bolt') + '穴・波乱2点／1点100円＝1レース500円）に絞って掲載しています。オッズは10分おきに公式から自動更新（変動します）。</p>');
  }

  // ---------------------------------------------------------------- ヒートマップ（厳選10R）
  //  ※ 旧「勝率・ST」タブを統合（2026-12-26 ユーザー：タブの役割整理）。
  //     全国/当地/期別勝率・平均ST ＋ 期別2連・3連・全国2連・当地2連 を視覚比較。
  //     モーター・ボートは「モーター比較」、コース別の決まり手・STは「枠別データ」、今節は「今節成績」へ集約。
  function paneHeat(d, race, E, feat) {
    var c1 = [
      { label: '全国勝率', get: function (e) { return e.nr; }, fmt: function (v) { return fmt(v, 2); }, heat: true, rank: { dir: 1, dec: 2 } },
      { label: '当地勝率', get: function (e) { return e.lr; }, fmt: function (v) { return fmt(v, 2); }, heat: true, rank: { dir: 1, dec: 2 } },
      { label: '期別勝率', get: function (e) { return e.se ? e.se[0] : null; }, fmt: function (v) { return fmt(v, 2); }, heat: true, rank: { dir: 1, dec: 2 } },
      { label: '平均ST', get: function (e) { return e.st; }, fmt: function (v) { return fmt(v, 2); }, heat: 'invert', rank: { dir: -1, dec: 2 } }
    ];
    var c2 = [
      { label: '期別2連', get: function (e) { return e.se ? e.se[1] : null; }, fmt: function (v) { return fmt(v, 1, '%'); }, heat: true, rank: { dir: 1, dec: 1 } },
      { label: '期別3連', get: function (e) { return e.se ? e.se[2] : null; }, fmt: function (v) { return fmt(v, 1, '%'); }, heat: true, rank: { dir: 1, dec: 1 } },
      { label: '全国2連', get: function (e) { return e.n2; }, fmt: function (v) { return fmt(v, 1, '%'); }, heat: true, rank: { dir: 1, dec: 1 } },
      { label: '当地2連', get: function (e) { return e.l2; }, fmt: function (v) { return fmt(v, 1, '%'); }, heat: true, rank: { dir: 1, dec: 1 } }
    ];
    return '<div class="spane-head"><h4>1〜6号艇 勝率・STヒートマップ</h4><span class="mx-tag">RATES &amp; ST HEATMAP</span></div>' +
      cmp6Leg() +
      cmp6Table(E, c1, { label: '1〜6号艇 勝率・STヒートマップ比較', sub: function (e) { return (e.gr || '') + (e.c ? ' ・' + e.c + 'C' : ''); } }) +
      '<div class="cmp6-sec"><span>連対率（2連・3連）</span></div>' +
      cmp6Table(E, c2, { label: '1〜6号艇 連対率ヒートマップ比較' }) +
      mxAcc('<p class="mx-note" style="margin-top:6px">全国勝率・当地勝率・期別勝率・平均ST（小さいほど鋭い＝上位）と、期別2連・期別3連・全国2連・当地2連を1〜6号艇の6行で相対比較。1位は金枠＋薄赤グラデ、2位は銀枠＋薄青グラデ、3位は白枠＋薄グレー、4〜6位は無色（同率は同順位）。期別成績は2025/11/01〜2026/04/30。モーター・ボートは「モーター比較」、コース別の決まり手・STは「枠別データ」、今節成績は「今節成績」タブで確認できます。</p>');
  }

  // ---------------------------------------------------------------- スリット隊形（厳選10R）
  function paneSlit(d, race, E) {
    var data = E.map(function (e) {
      var st = num(e.st), src = '出走表';
      if (st === null && e.k && e.k[3] != null) { st = num(e.k[3]); src = 'コース別'; }
      return { e: e, st: st, src: src };
    });
    var valid = data.filter(function (x) { return x.st !== null; });
    var head = '<div class="spane-head"><h4>進入想定・スタート隊形（スリット）</h4><span class="mx-tag">START SLIT</span></div>';
    if (!valid.length) return head + '<p class="mx-note">STデータが取得できないため、スリット隊形は表示できません（—）。</p>';
    var sts = valid.map(function (x) { return x.st; });
    var avg = sts.reduce(function (a, b) { return a + b; }, 0) / sts.length;
    var mn = Math.min.apply(null, sts), mx = Math.max.apply(null, sts);
    var pad = (mx - mn) * 0.05 || 0.01;
    var lo = mn - pad, hi = mx + pad;
    var fastest = data.filter(function (x) { return x.st !== null && Math.abs(x.st - mn) < 1e-9; }).map(function (x) { return x.e.no; });
    var slowest = data.filter(function (x) { return x.st !== null && Math.abs(x.st - mx) < 1e-9; }).map(function (x) { return x.e.no; });
    function boatNoText(arr) {
      return arr.map(function (n) { return '<span class="boat b' + n + ' xs">' + n + '</span>'; }).join('');
    }
    var summary = [];
    if (Math.abs(mx - mn) < 1e-9) {
      summary.push('<span class="ss-chip">全艇同率 <b>ST ' + mn.toFixed(2) + '</b></span>');
    } else {
      summary.push('<span class="ss-chip ahead">最先行 <b>' + boatNoText(fastest) + '号艇</b> ST ' + mn.toFixed(2) + '</span>');
      summary.push('<span class="ss-chip behind">凹み <b>' + boatNoText(slowest) + '号艇</b> ST ' + mx.toFixed(2) + '</span>');
    }
    summary.push('<span class="ss-chip">6艇平均 <b>ST ' + avg.toFixed(3) + '</b></span>');
    summary.push('<span class="ss-chip">進入想定：公式・枠番別コース取得率</span>');

    var lanes = data.map(function (x) {
      var e = x.e;
      if (x.st === null) {
        return '<div class="slit-row"><span class="slit-c">' + e.c + 'C</span><span class="slit-badge sb' + e.no + '">' + e.no + '</span>' +
          '<div class="slit-track"><span class="slit-line"></span><span class="slit-boat sb' + e.no + '" style="left:40%">' + e.no + '</span></div>' +
          '<div class="slit-info"><b>ST —</b><em class="even">欠損</em></div></div>';
      }
      var pos = 17 + (hi - x.st) / (hi - lo) * 64;
      var diff = x.st - avg;
      var cls, label;
      if (Math.abs(diff) < 0.0045) { cls = 'even'; label = '平均並 0.00'; }
      else if (diff < 0) { cls = 'ahead'; label = '先行 ' + (diff < 0 ? '-' : '+') + Math.abs(diff).toFixed(2); }
      else { cls = 'behind'; label = '凹み +' + diff.toFixed(2); }
      var mk = cls === 'ahead' ? ' ahead' : (cls === 'behind' ? ' behind' : '');
      return '<div class="slit-row"><span class="slit-c">' + e.c + 'C</span><span class="slit-badge sb' + e.no + '">' + e.no + '</span>' +
        '<div class="slit-track"><span class="slit-line"></span><span class="slit-boat sb' + e.no + mk + '" style="left:' + pos.toFixed(1) + '%" title="' + esc(e.nm) + ' ST ' + x.st.toFixed(2) + '">' + e.no + '</span></div>' +
        '<div class="slit-info" title="使用ST：' + x.src + '"><b>ST ' + x.st.toFixed(2) + '</b><em class="' + cls + '">' + label + '</em></div></div>';
    });

    return head + '<div class="slit-wrap"><div class="slit-summary">' + summary.join('') + '</div><div class="slit-lanes">' + lanes.join('') + '</div>' +
      '<p class="slit-foot">右端の金線＝<b>スタートライン</b>。' + gl('平均ST', '平均ST', true) + 'が小さい艇ほど金線寄り（先行）、大きい艇ほど凹みます。STは公式出走表の平均ST（欠損時はコース別平均ST）、' + gl('進入', '進入', true) + 'は公式「枠番別コース取得率」の最頻コースです。</p></div>';
  }

  // ---------------------------------------------------------------- race nav (12 races: 1R〜6R / 7R〜12R)
  function renderNav(view, d, rno) {
    if (view.rnavJcd) view.rnavJcd.textContent = d.jcd;
    if (view.rnavName) view.rnavName.textContent = d.name;
    if (view.rnavGrd) {
      view.rnavGrd.className = 'grd grd-' + gradeKey(d.grade) + ' rnav-grd';
      view.rnavGrd.textContent = gradeLabel(d.grade);
      view.rnavGrd.setAttribute('aria-label', '開催グレード ' + gradeLabel(d.grade));
    }
    if (view.rnavMeet) view.rnavMeet.textContent = (d.title || '') + ' ・ ' + (d.day || '') + ' ・ ' + (d.kind || '');
    if (view.r12) {
      var featR = d.feat ? d.feat.r : -1;
      function btn(i) {
        var r = d.races[i - 1];
        var isF = (featR === i);
        var res = resFor(d, i);
        var rfd = res ? null : resRefund(d, i);
        var hit = resHit(d, i, res);
        var pst = pgPanelState(d.jcd, i, d.date || '', r.t);
        // 1R〜12Rピルの小ラベル（2026-12-26 修正）:
        //   - 予想があるレース（厳選10R＝isF）のみ 的中／不的中 を表示
        //   - 予想の無い通常レースは結果確定・締切後でも 不的中 とは絶対に出さず、ニュートラルな「締切済」
        //   - 中止・不成立はそのまま「中止」「不成立」
        //   - それ以外（発売中）は締切時刻
        var badge;
        if (res) {
          badge = isF
            ? '<span class="r12-res ' + (hit ? 'is-hit' : 'is-miss') + '" aria-hidden="true">' + (hit ? '的中' : '不的中') + '</span>'
            : '<span class="r12-res is-closednote" aria-hidden="true">締切済</span>';
        } else if (rfd) {
          var rfdWhy = cxlReasonText(rfd);
          badge = '<span class="r12-res is-cxl' + (rfd.status === 'void' ? ' is-void' : '') + (rfdWhy === '中止順延' ? ' is-postponed' : '') + '" aria-hidden="true">' + esc(rfdWhy === '中止順延' ? '順延' : rfdWhy) + '</span>';
        } else if (pst === 'closed') {
          badge = '<span class="r12-res is-closednote" aria-hidden="true">締切済</span>';
        } else {
          badge = '<span class="r12-t">' + esc(r.t) + '</span>';
        }
        var resAria = res ? (isF ? (hit ? ' 結果確定 的中' : ' 結果確定 不的中') : (' 結果確定 ' + res.o.slice(0, 3).join('-') + (popTxt(res) ? ' ' + popTxt(res) : ''))) : (rfd ? (' ' + cxlReasonText(rfd) + '（返還）') : (pst === 'closed' ? ' 締切済' : ''));
        return '<button type="button" class="r12b' + (isF ? ' is-feat' : '') + (res ? ' has-res' : '') + (rfd ? ' is-canceled' : '') + (i === rno ? ' is-active' : '') + '" data-r="' + i + '" aria-pressed="' + (i === rno ? 'true' : 'false') + '" aria-label="' + esc(d.name + ' ' + i + 'R ' + r.t + (isF ? ' 無料予想対象' : '') + resAria) + '">' +
          (isF ? '<span class="r12-crown" aria-hidden="true">' + ic('crown') + '</span>' : '') +
          '<span class="r12-no">' + i + 'R</span>' + badge + '</button>';
      }
      var h = '';
      h += '<div class="r12-grp" role="group" aria-label="1R〜6R"><span class="r12-tag">1R〜6R</span><div class="r12-row">';
      for (var i = 1; i <= 6; i++) h += btn(i);
      h += '</div></div>';
      h += '<div class="r12-grp" role="group" aria-label="7R〜12R"><span class="r12-tag">7R〜12R</span><div class="r12-row">';
      for (var j = 7; j <= 12; j++) h += btn(j);
      h += '</div></div>';
      view.r12.innerHTML = h;
    }
    if (view.rnav) view.rnav.removeAttribute('hidden');
  }

  // ---------------------------------------------------------------- race card
  // 確定結果バー: どの払戻金額でも1行に収まるよう、あふれる時だけ .is-tight で文字を一段詰める（高さは min-height で同じ）
  function rcFitBars(root) {
    if (!root || !root.querySelectorAll) return;
    var bars = root.querySelectorAll('.rc-result');
    Array.prototype.forEach.call(bars, function (b) {
      b.classList.remove('is-tight');
      if (b.clientWidth > 0 && b.scrollWidth > b.clientWidth + 1) b.classList.add('is-tight');
    });
  }
  function renderCard(view, d, rno, tab) {
    var race = d.races[rno - 1];
    var E = race.e.slice().sort(function (a, b) { return a.no - b.no; });
    var feat = (d.feat && d.feat.r === rno) ? d.feat : null;
    var jcd = d.jcd;
    var oddsUrl = 'https://www.boatrace.jp/owpc/pc/race/odds3t?rno=' + rno + '&jcd=' + jcd + '&hd=' + HD;
    var infoUrl = 'https://www.boatrace.jp/owpc/pc/race/beforeinfo?rno=' + rno + '&jcd=' + jcd + '&hd=' + HD;

    // サブタブ並び順（2026-12-26 ユーザー指定・役割整理）: 出走表 → ヒートマップ → 枠別データ → モーター比較 → 今節成績 → スリット隊形 → 公式オッズ（外部リンク・末尾）
    // 旧「勝率・ST」タブは中身を「ヒートマップ」へ統合して廃止（重複解消）。
    // バーチャルベットはレースヘッダー（.rc-airbtn）と固定バー（.rcsb-go）のボタンから air ペインを開く（サブタブ列からは外す）。
    var baseTabs = [
      ['grid', ic('list') + ' 出走表'],
      ['heat', ic('bars') + ' ヒートマップ'],
      ['kimarite', ic('bars') + ' 枠別データ'],
      ['motor', ic('gear') + ' モーター比較'],
      ['series', ic('cal') + ' 今節成績'],
      ['slit', ic('rocket') + ' スリット隊形']
    ];
    var tabDefs = [];
    // 無料予想タブは「無料予想」ペイン（buy）を先頭に置く。全場データの厳選10Rはカード右上の .rc-feat ボタン（data-tab="buy"）から開く。
    if (view.name === 'free') tabDefs = [['buy', ic('crown') + ' 無料予想']].concat(baseTabs);
    else tabDefs = baseTabs.slice();
    var hasFeatBuy = !!(feat && view.name !== 'free');
    if (!tabDefs.some(function (t) { return t[0] === tab; }) && !(hasFeatBuy && tab === 'buy') && tab !== 'air') tab = tabDefs[0][0];

    var tabBtns = tabDefs.map(function (t) {
      var on = t[0] === tab;
      return '<button type="button" class="sbtn' + (on ? ' is-active' : '') + '" data-tab="' + t[0] + '" role="tab" aria-selected="' + (on ? 'true' : 'false') + '">' + t[1] + '</button>';
    }).join('') +
      '<a class="sbtn sbtn-ext" href="' + oddsUrl + '" target="_blank" rel="noopener noreferrer" aria-label="' + esc(d.name + ' ' + rno + 'R の公式オッズを開く') + '">↗ 公式オッズ</a>';

    var gotoAll = view.name === 'free'
      ? '<button type="button" class="goto-all" data-goto-venue="' + jcd + '" data-goto-rno="' + rno + '" data-goto-tab="grid">' + ic('flag') + ' この場の全12Rデータを見る →</button>'
      : '';

    var paneFns = {
      buy: function () { return paneBuy(d, race, E, feat); },
      heat: function () { return paneHeat(d, race, E, feat); },
      slit: function () { return paneSlit(d, race, E); },
      air: function () { return airbetPanelHtml(d, rno, race, feat); },
      grid: function () { return paneGrid(d, race, E); },
      motor: function () { return paneMotor(d, race, E); },
      series: function () { return paneSeries(d, race, E); },
      kimarite: function () { return paneKimarite(d, race, E); }
    };
    var panes = (hasFeatBuy ? '<div class="spane" data-pane="buy" role="tabpanel"' + (tab === 'buy' ? '' : ' hidden') + '>' + paneFns.buy() + '</div>' : '') +
      tabDefs.map(function (t) {
        return '<div class="spane" data-pane="' + t[0] + '" role="tabpanel"' + (t[0] === tab ? '' : ' hidden') + '>' + paneFns[t[0]]() + '</div>';
      }).join('') +
      '<div class="spane" data-pane="air" role="tabpanel"' + (tab === 'air' ? '' : ' hidden') + '>' + paneFns.air() + '</div>';

    var starsHtml = '';
    if (feat) {
      var s = '';
      for (var i = 1; i <= 5; i++) s += '<span class="' + (i <= feat.stars ? 'star-on' : 'star-off') + '">' + ic('star') + '</span>';
      starsHtml = '<span class="stars" aria-label="期待度 5段階中' + feat.stars + '"><span class="stars-label">期待度</span>' + s + '</span>';
    }

    var meetFirst = ((race.c || '') + (race.d ? ' ' + race.d : '')).trim();
    var meetTitle = d.title || '';
    // 中止・不成立（返還）のレースはカウントダウンを止め（data-close を付けない）、ヘッダーも中止表示に
    var cxlHead = resRefund(d, rno);
    // 2027-01-01: 中止・順延（返還）のレースカードは期待度・鉄板タグ・根拠注記・リプレイ導線を出さない
    var cxlHeadWhy = cxlHead ? cxlReasonText(cxlHead) : '';
    if (cxlHead) starsHtml = '';
    var closedHead = !cxlHead && pgPanelState(jcd, rno, d.date || '', race.t) !== 'open';
    var closeHtml = cxlHead
      ? '<span class="rc-close is-canceled' + (cxlHeadWhy === '中止順延' ? ' is-postponed' : '') + '"><small>' + esc(cxlHeadWhy) + '（返還）</small><b>' + esc(race.t) + '</b></span>'
      : (closedHead
        ? '<span class="rc-close is-closed"><small>締切済</small><b>' + esc(race.t) + '</b></span>'
        : '<span class="rc-close" data-close="' + esc(race.t) + '" data-date="' + esc(d.date || '') + '"><small>締切予定</small><b>' + esc(race.t) + '</b><span class="rc-dl"></span></span>');
    // 本日のピックアップ6R（鉄板TOP3＋波乱TOP3＝VIPルーム対象）のレースカードには VIPルーム → ボタンを付ける
    var vipGoCard = (DAY.vipRooms && DAY.vipRooms.indexOf(jcd + '-' + rno) >= 0)
      ? '<button type="button" class="rc-vipgo" data-goto-vip-room="' + jcd + '-' + rno + '" aria-label="' + esc(d.name + ' ' + rno + 'R のVIPルームで予想を投稿する') + '">' + ic('gem') + ' VIP (予想を投稿) <span aria-hidden="true">→</span></button>'
      : '';
    // ヘッダー直下の公式外部リンク: 「ライブを見る（BOATCAST 場別直リンク）」／「リプレイを見る」＋「展示・直前情報（ボートレース公式 beforeinfo）」
    // BOATCAST は場別の直リンク https://race.boatcast.jp/?jo={jcd}（2桁ゼロ埋め）が公式。中止・非開催の場はBOATCAST側が自動でリプレイ（/replay?jo=XX）へ転送する。
    // 当日中止（results.json の中止・不成立）の場はボタン表記を「リプレイを見る」にして、いま見られるのがリプレイであることを伝える。
    var jcd2 = ('0' + String(jcd)).slice(-2);
    var liveUrl = 'https://race.boatcast.jp/?jo=' + encodeURIComponent(jcd2);
    var liveCxl = venueCanceled(jcd, d.date);
    var liveReplay = !!resRefund(d, rno) || !!(liveCxl && (!liveCxl.from || rno >= liveCxl.from));
    var liveLabel = liveReplay ? 'リプレイを見る' : 'ライブを見る';
    var liveAria = liveReplay
      ? d.name + ' ' + rno + 'R のリプレイ映像をBOATCASTで見る（新しいタブで開く）'
      : d.name + ' ' + rno + 'R のライブ配信をBOATCASTで見る（新しいタブで開く）';
    // 2027-01-01: 中止・順延のレースはリプレイ導線（BOATCAST）を出さない
    var liveLinkHtml = cxlHead ? '' : ('<a class="rc-xlink rc-xlive' + (liveReplay ? ' is-replay' : '') + '" href="' + liveUrl + '" target="_blank" rel="noopener noreferrer" aria-label="' + esc(liveAria) + '" data-boatcast-jo="' + esc(jcd2) + '">' + ic('tv') + '<span>' + liveLabel + '</span><b class="rc-extar" aria-hidden="true">↗</b></a>');
    var extBarHtml = '<div class="rc-extbar' + (cxlHead ? ' is-cxl' : '') + '" aria-label="' + (cxlHead ? '公式の展示直前情報リンク' : '公式のライブ・展示直前情報リンク') + '">' +
      liveLinkHtml +
      '<a class="rc-xlink rc-xinfo" href="' + infoUrl + '" target="_blank" rel="noopener noreferrer" aria-label="' + esc(d.name + ' ' + rno + 'R の展示・直前情報をボートレース公式で開く（新しいタブで開く）') + '">' + ic('list') + '<span>展示・直前情報</span><b class="rc-extar" aria-hidden="true">↗</b></a>' +
      '</div>';
    // スリム固定バー（全場データ: レース名＋締切＋バーチャルベット）。.rcard 先頭に置き、スクロール中も mtab-bar の直下に sticky 固定
    var rcRem = remainMinutes(d.date || '', race.t, jstNow());
    var rcDlCls = dlClass(rcRem);
    var rcDlTxt = dlText(rcRem);
    if (rcDlTxt === 'まもなく締切') rcDlTxt = 'まもなく';   // スリムバーは幅が狭いので短縮（本文ヘッダーは「まもなく締切」のまま）
    var stickyBarHtml = '<div class="rc-stickybar' + (rcDlCls ? ' ' + rcDlCls : '') + '" data-close="' + esc(race.t || '') + '" data-date="' + esc(d.date || '') + '" role="region" aria-label="' + esc(d.name + ' ' + rno + 'R レース名・締切とバーチャルベット') + '">' +
      '<span class="rcsb-l"><span class="rcsb-jcd">' + esc(jcd) + '</span><b class="rcsb-ven">' + esc(d.name || '') + '</b><span class="rcsb-r">' + rno + 'R</span><span class="rcsb-time">' + esc(race.t || '') + '</span><span class="rcsb-dl">' + esc(rcDlTxt) + '</span></span>' +
      '<button type="button" class="rcsb-go' + (tab === 'air' ? ' is-on' : '') + '" data-rc-air="1" aria-label="' + esc(d.name + ' ' + rno + 'R のバーチャルベットを開く') + '">' + ic('ticket') + ' バーチャルベット</button>' +
      '</div>';
    // 元の大きいヘッダー（.rc-head）: 1行目に レース名 → 締切予定 → バーチャルベット（右端）の順で並べる（2026-12-26 ユーザー指定で左右入替）
    //   無料予想（.rc-feat）・VIPルーム（.rc-vipgo）は折り返し用の .rc-head-extra へ。入りきらないときだけ2行目に右寄せで並ぶ。
    var airBtnHeadHtml = '<div class="rc-head-acts"><button type="button" class="rc-airbtn' + (tab === 'air' ? ' is-on' : '') + '" data-rc-air="1" aria-pressed="' + (tab === 'air' ? 'true' : 'false') + '" aria-label="' + esc(d.name + ' ' + rno + 'R のバーチャルベットを開く') + '"><span class="rc-air-k" aria-hidden="true">PGcoinで</span><span class="rc-air-b">' + ic('ticket') + '<span>バーチャルベット</span></span></button></div>';
    var featBtnHtml = feat ? ('<button type="button" class="rc-cat rc-feat' + (tab === 'buy' ? ' is-active' : '') + '" data-tab="buy" aria-pressed="' + (tab === 'buy' ? 'true' : 'false') + '" aria-label="無料予想を表示">' + ic('crown') + ' 無料予想</button>') : '';
    var extraHeadHtml = (featBtnHtml || vipGoCard) ? ('<div class="rc-head-extra">' + featBtnHtml + vipGoCard + '</div>') : '';
    var html = '<article class="rcard" id="race-' + jcd + '-' + rno + '-' + view.name + '" data-jcd="' + jcd + '" data-r="' + rno + '" data-view="' + view.name + '">' +
      stickyBarHtml +
      '<div class="rc-head"><div class="rc-head-l"><span class="rc-jcd">' + jcd + '</span><div>' +
      '<h3 class="rc-ven"><b>' + esc(d.name) + '</b><span>' + rno + 'R</span>' + gradeBadge(d.grade, 'rc-grd') + '</h3>' +
      '</div></div>' +
      '<div class="rc-head-r">' + closeHtml + '</div>' +
      airBtnHeadHtml +
      '<div class="rc-meetrow">' +
        '<p class="rc-meet2 rc-meet-l1">' + esc(meetFirst) + '</p>' +
        extraHeadHtml +
      '</div>' +
      (meetTitle ? '<p class="rc-meet2 rc-meet-l2"><span class="rc-ml2-dot" aria-hidden="true">・</span>' + esc(meetTitle) + '</p>' : '') +
      '</div>' +
      extBarHtml +
      resultBarHtml(d, rno) +
      (cxlHead ? '' : raceBadgeHtml(d, rno)) +
      '<div class="rc-meta2"><span>' + esc(d.day || '') + ' ・ ' + esc(d.kind || '') + ' ／ ' + (feat ? '厳選10R' : '全12レース対応') + '</span>' + starsHtml + '</div>' +
      (cxlHead ? '' : ('<p class="rc-basis" role="note">' + ic('help') + ' <b>期待度の根拠</b>：イン逃げ期待度・「期待度」（星5段階）は、<b>1号艇の1着率（1C1着率）</b>・<b>平均ST</b>・<b>モーター2連対率</b>・<b>当地成績（当地勝率）</b>などを独自モデルで数値化した目安です（的中を保証するものではありません）。</p>')) +
      '<div class="sgrid" role="tablist" aria-label="レース情報の切替">' + tabBtns + '</div>' +
      gotoAll +
      panes +
      '<div class="rc-foot"><span class="rc-foot-note">' + (cxlHead ? ('※このレースは' + esc(cxlHeadWhy) + '（返還）のため、結果・オッズはありません。') : ('※オッズ・展示／直前情報は上の「公式オッズ」「展示・直前情報」からボートレース公式（' + rno + 'R）、ライブ・リプレイ映像は「ライブを見る／リプレイを見る（BOATCAST）」から確認できます。')) + '</span></div>' +
      '</article>';
    view.card.innerHTML = html;
    rcFitBars(view.card);
    scheduleRcSticky();
    rtOddsSync();
    if (tab === 'air') rtOddsFetch(d, rno, false);
  }

  function selectRace(view, jcd, rno, opts) {
    if (!view) return;
    opts = opts || {};
    var cached = cache[jcd];
    if (!cached) {
      showLoading(view, true);
      loadVenue(jcd).then(function (d) {
        showLoading(view, false);
        selectRace(view, jcd, rno, opts);
      }).catch(function (err) {
        showLoading(view, false);
        showError(view, true, (err && err.code) || '');
        if (view.rnav) view.rnav.setAttribute('hidden', '');
        view.card.innerHTML = '';
      });
      return;
    }
    // opts.auto: R指定なしなら「今（Asia/Tokyo）より後で一番締切が近いレース」を自動選択
    if (opts.auto && !rno) {
      rno = nearestRace(cached.date || '', cached.races.map(function (r) { return r && r.t; }));
    }
    rno = rno || 12;
    var isFeat = cached.feat && cached.feat.r === rno;
    var tab = opts.tab || (view.name === 'free' ? 'buy' : (isFeat ? 'buy' : 'grid'));
    view.jcd = jcd; view.rno = rno; view.tab = tab;
    renderNav(view, cached, rno);
    renderCard(view, cached, rno, tab);
    syncActive(view);
    if (typeof tiltApplyBadges === 'function') tiltApplyBadges();
    showError(view, false);
    refreshTileTimes();
    if (opts.scroll) scrollToEl(view.rnav);
    if (opts.hash !== false && currentMain === view.name) {
      writeHash(view.name === 'free' ? '#free-' + jcd : '#race-' + jcd + '-' + rno);
    }
  }

  function selectTab(cardEl, tab) {
    if (!cardEl) return;
    Array.prototype.slice.call(cardEl.querySelectorAll('.sbtn[data-tab]')).forEach(function (b) {
      var on = b.getAttribute('data-tab') === tab;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    // 厳選10Rカード右上の「無料予想」ボタンもタブと連動（buy のときだけアクティブ）
    Array.prototype.slice.call(cardEl.querySelectorAll('.rc-feat[data-tab]')).forEach(function (b) {
      var on = b.getAttribute('data-tab') === tab;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    Array.prototype.slice.call(cardEl.querySelectorAll('.spane[data-pane]')).forEach(function (p) {
      if (p.getAttribute('data-pane') === tab) p.removeAttribute('hidden'); else p.setAttribute('hidden', '');
    });
    // スリム固定バーの「バーチャルベット」ボタンも連動（air のとき点灯）
    Array.prototype.slice.call(cardEl.querySelectorAll('.rcsb-go, .rc-airbtn')).forEach(function (b) {
      b.classList.toggle('is-on', tab === 'air');
      b.setAttribute('aria-pressed', tab === 'air' ? 'true' : 'false');
    });
    var v = cardEl.getAttribute('data-view');
    if (v && views[v]) views[v].tab = tab;
    // バーチャルベット（air）タブを開いたら /api/odds を取得（60秒キャッシュ）
    if (tab === 'air') rtOddsOpenCard(cardEl);
    scheduleRcSticky();
  }

  // ---------------------------------------------------------------- 無料予想: サブタブ（無料予想 10R ｜ おすすめレース）
  function freeSubSet(name) {
    name = (name === 'pick') ? 'pick' : 'free';
    Array.prototype.forEach.call(document.querySelectorAll('.fsub-btn[data-fsub]'), function (b) {
      var on = b.getAttribute('data-fsub') === name;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    var f = document.getElementById('fsub-free');
    var p = document.getElementById('fsub-pick');
    if (f) { if (name === 'free') f.removeAttribute('hidden'); else f.setAttribute('hidden', ''); }
    if (p) { if (name === 'pick') p.removeAttribute('hidden'); else p.setAttribute('hidden', ''); }
  }

  // ---------------------------------------------------------------- 無料予想 今日／累計／日別の成績（results.jsonでリアルタイム集計）
  //  今日の履歴が history.json に確定済みで入っていればそちらを優先。
  //  無ければ results.json（10分おき自動更新）から厳選10Rの確定Rを集計し、累計にも合算する。
  var HISTORY = null;
  try {
    var hj = document.getElementById('pg-history-json');
    HISTORY = hj ? JSON.parse(hj.textContent || 'null') : null;
  } catch (e) { HISTORY = null; }

  function statInt(n) { return fmtInt(Number(n) || 0); }
  function statSigned(n) { n = Math.round(Number(n) || 0); return (n > 0 ? '+' : (n < 0 ? '−' : '±')) + statInt(Math.abs(n)); }
  function statDayLabel(iso) {
    var p = String(iso || '').split('-');
    if (p.length !== 3) return String(iso || '—');
    var d = new Date(Date.UTC(+p[0], +p[1] - 1, +p[2]));
    if (isNaN(d.getTime())) return String(iso || '—');
    var wd = ['日', '月', '火', '水', '木', '金', '土'][d.getUTCDay()];
    return (+p[1]) + '/' + (+p[2]) + '（' + wd + '）';
  }
  function statDayShort(iso) {
    var p = String(iso || '').split('-');
    return p.length === 3 ? ((+p[1]) + '/' + (+p[2])) : String(iso || '');
  }
  function statPageDate() {
    var p = document.querySelector('.rpill[data-jcd][data-date]');
    return p ? (p.getAttribute('data-date') || '') : ((RESULTS && RESULTS.date) ? String(RESULTS.date) : '');
  }
  function statFromResults(dateIso) {
    var out = { races: 0, hits: 0, stake: 0, payout: 0, canceled: 0 };
    if (!RESULTS || !RESULTS.venues) return out;
    if (dateIso && RESULTS.date && String(RESULTS.date) !== String(dateIso)) return out;
    Array.prototype.forEach.call(document.querySelectorAll('.rpill[data-jcd]'), function (p) {
      var jcd = p.getAttribute('data-jcd');
      var fr = parseInt(p.getAttribute('data-feat-r') || '12', 10) || 12;
      var v = RESULTS.venues[jcd];
      var e = v && v[String(fr)];
      if (!e || typeof e !== 'object') return;
      if (e.status === 'canceled' || e.status === 'void') { out.canceled += 1; return; }
      if (!e.o || e.o.length < 3) return;
      var tickets = (p.getAttribute('data-tickets') || '').split(',').filter(Boolean);
      // 2026-12-28: 返還艇（results.json の rf。フライング等）を含む買い目は返還（掛け金戻し）。
      //            全5点が返還なら中止・不成立と同じく集計から除外（races・stake に含めない）。
      if (e.rf && e.rf.length && tickets.length) {
        var rfN = e.rf.map(Number);
        var liveTk = tickets.filter(function (t) { return !t.split('-').some(function (x) { return rfN.indexOf(Number(x)) >= 0; }); });
        if (!liveTk.length) { out.canceled += 1; return; }
        out.races += 1; out.stake += 100 * liveTk.length;
        if (e.hit === true && liveTk.indexOf(e.o.slice(0, 3).join('-')) >= 0) { out.hits += 1; out.payout += Number(e.p) || 0; }
        return;
      }
      out.races += 1; out.stake += 500;
      var key = e.o.slice(0, 3).join('-');
      var hit = e.hit === true || tickets.indexOf(key) >= 0;
      if (hit) { out.hits += 1; out.payout += Number(e.p) || 0; }
    });
    return out;
  }
  function statData() {
    var pageDate = statPageDate();
    var total = document.querySelectorAll('.rpill[data-jcd]').length || 10;
    var histDays = ((HISTORY && HISTORY.days) || []).filter(function (d) { return d && Number(d.races) > 0; });
    var histToday = null;
    histDays.forEach(function (d) { if (String(d.date) === String(pageDate)) histToday = d; });
    var live = statFromResults(pageDate);
    var today = histToday ? {
      date: pageDate, races: Number(histToday.races) || 0, hits: Number(histToday.hits) || 0,
      stake: Number(histToday.stake) || 0, payout: Number(histToday.payout) || 0,
      canceled: (histToday.canceled || []).length, total: total, source: 'history'
    } : {
      date: pageDate, races: live.races, hits: live.hits, stake: live.stake, payout: live.payout,
      canceled: live.canceled, total: total, source: 'live'
    };
    var rows = [];
    histDays.forEach(function (d) {
      if (String(d.date) === String(pageDate)) return;
      rows.push({ date: String(d.date), races: Number(d.races) || 0, hits: Number(d.hits) || 0, stake: Number(d.stake) || 0, payout: Number(d.payout) || 0, source: 'history' });
    });
    if (today.races > 0) rows.push({ date: pageDate, races: today.races, hits: today.hits, stake: today.stake, payout: today.payout, source: today.source });
    rows.sort(function (a, b) { return String(b.date).localeCompare(String(a.date)); });
    var cum = { races: 0, hits: 0, stake: 0, payout: 0, days: 0, since: '' };
    rows.forEach(function (r) {
      if (r.races <= 0) return;
      cum.races += r.races; cum.hits += r.hits; cum.stake += r.stake; cum.payout += r.payout; cum.days += 1;
      if (!cum.since || r.date < cum.since) cum.since = r.date;
    });
    return { pageDate: pageDate, today: today, cum: cum, rows: rows, total: total };
  }
  function statDayRowHtml(r) {
    var roi = r.stake > 0 ? (r.payout / r.stake * 100) : null;
    var net = r.payout - r.stake;
    var ncls = net > 0 ? 'is-plus' : (net < 0 ? 'is-minus' : 'is-zero');
    return '<li class="sday">' +
      '<div class="sday-l1"><b class="sday-date">' + esc(statDayLabel(r.date)) + '</b><span class="sday-res">' + r.hits + '/' + r.races + 'R 的中</span>' +
      '<span class="sday-roi">' + (roi == null ? '—' : roi.toFixed(1)) + '<small>%</small></span></div>' +
      '<div class="sday-l2"><span>投資 ' + statInt(r.stake) + '円</span><span>払戻 ' + statInt(r.payout) + '円</span><span class="sday-net ' + ncls + '">収支 ' + statSigned(net) + '円</span></div>' +
      '</li>';
  }
  function renderStats() {
    var box = document.getElementById('stats-box');
    if (!box) return;
    var D = statData();
    var t = D.today, c = D.cum;
    var setTxt = function (id, html) { var el = document.getElementById(id); if (el) el.innerHTML = html; };
    var hasT = t.races > 0;
    var roiT = (hasT && t.stake > 0) ? (t.payout / t.stake * 100) : null;
    setTxt('st-today-roi', roiT == null ? '—' : roiT.toFixed(1));
    setTxt('st-today-races', t.races + '<small>/' + (t.total || 10) + 'R</small>');
    setTxt('st-today-hits', t.hits + '<small>R</small>');
    setTxt('st-today-stake', statInt(t.stake) + '<small>円</small>');
    setTxt('st-today-payout', statInt(t.payout) + '<small>円</small>');
    var badge = document.getElementById('st-today-badge');
    var note = document.getElementById('st-today-note');
    if (badge) badge.classList.remove('is-wait');
    if (!hasT) {
      if (badge) { badge.textContent = '結果集計待ち'; badge.classList.add('is-wait'); }
      if (note) note.textContent = '結果集計待ち（22:30更新）';
    } else if (t.source === 'history') {
      if (badge) badge.textContent = '確定';
      if (note) note.textContent = '確定 ' + t.races + '/' + (t.total || 10) + 'R' + (t.canceled ? ' ・ 中止返還 ' + t.canceled + 'R' : '') + ((HISTORY && HISTORY.updated) ? ' ・ 集計 ' + HISTORY.updated : ' ・ 22:30集計');
    } else if ((t.races + t.canceled) < (t.total || 10)) {
      if (badge) badge.textContent = '途中経過';
      if (note) note.textContent = '途中経過 ' + t.races + '/' + (t.total || 10) + 'R 確定 ・ 10分おき自動更新（22:30確定）' + (t.canceled ? ' ・ 中止返還 ' + t.canceled + 'R' : '');
    } else {
      if (badge) badge.textContent = '確定（速報）';
      if (note) note.textContent = '確定 ' + t.races + '/' + (t.total || 10) + 'R' + (t.canceled ? ' ・ 中止返還 ' + t.canceled + 'R' : '') + ' ・ 10分おき自動更新（22:30に確定集計）';
    }
    var roiC = c.stake > 0 ? (c.payout / c.stake * 100) : null;
    var hitC = c.races > 0 ? (c.hits / c.races * 100) : null;
    setTxt('st-total-roi', roiC == null ? '—' : roiC.toFixed(1));
    setTxt('st-total-races', c.races + '<small>R</small>');
    setTxt('st-total-hitrate', hitC == null ? '—' : hitC.toFixed(1) + '<small>%</small>');
    setTxt('st-total-stake', statInt(c.stake) + '<small>円</small>');
    setTxt('st-total-payout', statInt(c.payout) + '<small>円</small>');
    var netTotC = c.payout - c.stake;
    setTxt('st-total-net', statSigned(netTotC) + '円');
    var netTotEl = document.getElementById('st-total-net');
    if (netTotEl) netTotEl.className = netTotC > 0 ? 'is-plus' : (netTotC < 0 ? 'is-minus' : 'is-zero');
    var sinceEl = document.getElementById('st-total-since');
    if (sinceEl) sinceEl.textContent = c.since ? statDayShort(c.since) + '〜' : '集計前';
    var cnt = document.getElementById('sdays-cnt');
    if (cnt) cnt.textContent = D.rows.length + '日分';
    var list = document.getElementById('sdays-list');
    if (list) list.innerHTML = D.rows.length ? D.rows.map(statDayRowHtml).join('') : '<li class="sday-empty">集計済みの日はまだありません</li>';
  }

  // ---------------------------------------------------------------- VIPルーム（おすすめ6レース限定・みんなの予想投稿・試作版）
  // 自由文ゼロ: 3連単フォーメーション（MAX12点）＋定型タグ（最大3個）＋リアクション（激アツ／乗ります）のみ。
  // バックエンドは Cloudflare Workers の /api/viproom（RANKING_KV: viproom:{date}:{jcd}-{rno}）。
  var VR_API = './api/viproom';
  var VR_TAGS = ['イン逃げ鉄板', '差し・まくり', '穴狙い', '展示◎', 'モーター注目', '自信あり', '波乱警戒'];
  var VR_MAX_COMBOS = 12;
  var VR_MAX_TAGS = 3;
  var VR = {
    inited: false, available: false, ready: false, loading: false,
    date: '', rooms: [], cur: '', data: {}, fetchedAt: 0, lastQ: '',
    comp: null, err: ''
  };
  function vrDateFromHD() {
    var s = String(HD || '');
    return s.length === 8 ? s.slice(0, 4) + '-' + s.slice(4, 6) + '-' + s.slice(6, 8) : '';
  }
  function vrBuildRooms() {
    var out = [];
    Array.prototype.forEach.call(document.querySelectorAll('#pickpanel .pk-item[data-pick-jcd]'), function (b) {
      var jcd = String(b.getAttribute('data-pick-jcd') || '');
      if (jcd.length === 1) jcd = '0' + jcd;
      var rno = parseInt(b.getAttribute('data-pick-rno'), 10) || 0;
      if (!jcd || !rno) return;
      var venEl = b.querySelector('.pk-ven');
      var tEl = b.querySelector('.pk-t');
      out.push({
        jcd: jcd, rno: rno, key: jcd + '-' + rno,
        ven: venEl ? venEl.textContent.trim() : '',
        time: tEl ? tEl.textContent.trim() : '',
        kind: b.classList.contains('pk-haran') ? 'haran' : 'katai',
        level: b.getAttribute('data-level') || ''
      });
    });
    return out;
  }
  function vrRoomByKey(key) {
    return VR.rooms.filter(function (r) { return r.key === key; })[0] || null;
  }
  function vrCurRoom() { return vrRoomByKey(VR.cur); }
  // 初期選択: 「受付中（締切前）」の部屋を優先し、締切が最も近い受付中の部屋を開く。全終了時のみ先頭の部屋。
  function vrPickDefaultRoom() {
    if (!VR.rooms.length) return '';
    var now = jstNow();
    var open = [];
    VR.rooms.forEach(function (r) {
      var m = raceMinutes(vrChaseTime(r));
      if (m === null) { open.push(r); return; }
      if (now.date > VR.date) return;
      if (now.date === VR.date && now.mins >= m) return;
      open.push(r);
    });
    if (open.length) {
      open.sort(function (a, b) {
        var ma = raceMinutes(vrChaseTime(a)), mb = raceMinutes(vrChaseTime(b));
        if (ma === mb) return 0;
        if (ma === null) return 1;
        if (mb === null) return -1;
        return ma - mb;
      });
      return open[0].key;
    }
    return VR.rooms[0].key;
  }
  function vrInit() {
    if (VR.inited) return;
    VR.inited = true;
    VR.date = vrDateFromHD();
    VR.available = rankApiOn();
    VR.rooms = vrBuildRooms();
    VR.cur = vrPickDefaultRoom();
    // 会場データの date が優先（HD とずれていたら合わせて再取得）
    var r0 = vrCurRoom();
    if (r0) {
      loadVenue(r0.jcd).then(function (d) {
        if (d && d.date && d.date !== VR.date) {
          VR.date = d.date;
          VR.lastQ = '';
          if (currentMain === 'vip') vrFetch(true);
        }
      }).catch(function () {});
    }
  }
  function vrSetStatus(text, kind) {
    var el = document.getElementById('vr-status');
    if (!el) return;
    el.textContent = text || '';
    el.className = 'vr-status' + (kind ? ' is-' + kind : '');
  }
  function vrFetch(force) {
    if (!VR.available) { VR.ready = false; return Promise.resolve(); }
    if (VR.loading) return Promise.resolve();
    var q = VR.date + '|' + rankCid();
    if (!force && VR.lastQ === q && Date.now() - VR.fetchedAt < 15000) return Promise.resolve();
    VR.loading = true;
    VR.err = '';
    if (!VR.fetchedAt) vrSetStatus('みんなの予想を読み込み中…');
    var url = VR_API + '?date=' + encodeURIComponent(VR.date) + '&clientId=' + encodeURIComponent(rankCid()) + '&t=' + Date.now();
    return fetch(url, { cache: 'no-store', headers: { accept: 'application/json' } })
      .then(function (r) {
        return r.json().then(function (j) { return { ok: r.ok, status: r.status, j: j }; }, function () { return { ok: r.ok, status: r.status, j: null }; });
      })
      .then(function (res) {
        VR.loading = false;
        var j = res.j;
        if (!res.ok || !j || j.ok === false) {
          VR.err = 'load';
          vrSetStatus('読み込みに失敗しました。時間をおいてお試しください', 'err');
          vrRender();
          return;
        }
        VR.ready = j.ready !== false;
        VR.data = (j.rooms && typeof j.rooms === 'object') ? j.rooms : {};
        VR.lastQ = q;
        VR.fetchedAt = Date.now();
        if (!VR.ready) vrSetStatus('VIPルーム準備中です');
        else vrSetStatus('');
        vrRender();
        vrOnResults();
      })
      .catch(function () {
        VR.loading = false;
        VR.err = 'network';
        vrSetStatus('通信に失敗しました。もう一度お試しください', 'err');
        vrRender();
      });
  }
  function vrPosts(key) {
    var d = VR.data[key];
    return (d && Array.isArray(d.posts)) ? d.posts : [];
  }
  // ---------------------------------------------------------------- 管理人ペガサス公式予想（VIPルーム6部屋・先頭固定）
  // 各レースの出走表データ（data/{jcd}.json の entries）から、無料予想と同じモデル採点で本命5点
  // （本線3点＋穴2点）を算出する。サーバーKVには一切保存せず、PGcoinランキング・収支にも混ぜない。
  // isAdmin はこのシステム生成カードだけが持つ（サーバー投稿には一切付かない＝なりすまし不可）。
  var VR_ADMIN_ID = 'admin-official';
  var VR_ADMIN_NAME = '競艇データバンク ペガサス（管理人）';
  var VR_MODEL_W = { nat_rate: 0.55, nat_2: 0.12, loc_rate: 0.30, motor_2: 0.38, boat_2: 0.08, neg_st: 0.18, series_top3: 0.16, series_pts: 0.16 };
  var VR_MODEL_INNER = [1.95, 0.70, 0.35, 0.05, -0.35, -0.75];
  var VR_MODEL_PTS = [0, 1.0, 0.7, 0.45, 0.25, 0.1, 0.0];
  function vrMNum(v) {
    if (v === null || v === undefined) return null;
    var s = String(v).trim();
    if (s === '' || s === '-' || s === '0.00' || s === '0') return null;
    var x = parseFloat(s);
    return isNaN(x) ? null : x;
  }
  function vrMZ(vals) {
    var vv = [];
    vals.forEach(function (x) { if (x !== null && x !== undefined) vv.push(x); });
    if (vv.length < 2) return vals.map(function () { return 0; });
    var mu = 0, sd = 0;
    vv.forEach(function (x) { mu += x; });
    mu /= vv.length;
    vv.forEach(function (x) { sd += (x - mu) * (x - mu); });
    sd = Math.sqrt(sd / vv.length) || 1;
    return vals.map(function (x) { return (x === null || x === undefined) ? 0 : Math.max(-1.5, Math.min(1.5, (x - mu) / sd)); });
  }
  // モデル採点上位5点（[本線3点, 穴2点] の順）を返す。出走表データ未読込なら null。
  function vrPicksFor(jcd, rno) {
    var d = cache[String(jcd)];
    var race = (d && d.races) ? d.races[rno - 1] : null;
    var es = (race && race.e) ? race.e.slice() : null;
    if (!es || es.length !== 6) return null;
    es.sort(function (a, b) { return (Number(a.no) || 0) - (Number(b.no) || 0); });
    var z = {};
    function col(fn) { return vrMZ(es.map(fn)); }
    z.nat_rate = col(function (e) { return vrMNum(e.nr); });
    z.nat_2 = col(function (e) { return vrMNum(e.n2); });
    z.loc_rate = col(function (e) { return vrMNum(e.lr); });
    z.motor_2 = col(function (e) { return vrMNum(e.m2); });
    z.boat_2 = col(function (e) { return vrMNum(e.b2); });
    z.neg_st = col(function (e) { var s = vrMNum(e.st); return s === null ? null : -s; });
    var serTop = [], serPts = [];
    es.forEach(function (e) {
      var fins = [];
      String(e.sr || '').split('|').forEach(function (tok) {
        if (!tok) return;
        var parts = tok.split(':');
        var fin = parts.length > 3 ? parts[3] : '';
        fins.push(/^[1-6]$/.test(fin) ? parseInt(fin, 10) : 6);
      });
      if (fins.length) {
        var t3 = 0, pt = 0;
        fins.forEach(function (x) { if (x <= 3) t3++; pt += VR_MODEL_PTS[x]; });
        serTop.push(t3 / fins.length);
        serPts.push(pt / fins.length);
      } else { serTop.push(null); serPts.push(null); }
    });
    z.series_top3 = vrMZ(serTop);
    z.series_pts = vrMZ(serPts);
    var scores = [];
    es.forEach(function (e, i) {
      var s = 0;
      Object.keys(VR_MODEL_W).forEach(function (k) { s += VR_MODEL_W[k] * z[k][i]; });
      s += 0.5 * VR_MODEL_INNER[i];
      var f = String(e.f || ''), l = String(e.l || '');
      if (/^F\d+$/.test(f)) s -= 0.15 * parseInt(f.slice(1), 10);
      if (/^L\d+$/.test(l)) s -= 0.08 * parseInt(l.slice(1), 10);
      scores.push(s);
    });
    var mx = Math.max.apply(null, scores);
    var ex = scores.map(function (x) { return Math.exp(x - mx); });
    var tot = ex.reduce(function (a, b) { return a + b; }, 0);
    var p = ex.map(function (x) { return x / tot; });
    var combos = [];
    for (var i = 0; i < 6; i++) for (var j = 0; j < 6; j++) { if (j === i) continue;
      for (var k = 0; k < 6; k++) { if (k === i || k === j) continue;
        var pr = p[i] * (p[j] / (1 - p[i])) * (p[k] / (1 - p[i] - p[j]));
        combos.push([pr, es[i].no + '-' + es[j].no + '-' + es[k].no]);
      }
    }
    combos.sort(function (a, b) { if (b[0] !== a[0]) return b[0] - a[0]; return a[1] < b[1] ? -1 : (a[1] > b[1] ? 1 : 0); });
    return combos.slice(0, 5).map(function (c) { return c[1]; });
  }
  // 管理人公式カード（1部屋1件・一番上に📌固定）。リアクションはサーバーの VIP.data[key].admin と同期。
  function vrAdminPost(room) {
    if (!room) return null;
    var picks = vrPicksFor(room.jcd, room.rno);
    if (!picks || picks.length < 5) return null;
    var d = VR.data[room.key];
    var ad = (d && d.admin && typeof d.admin === 'object') ? d.admin : null;
    return {
      id: VR_ADMIN_ID,
      isAdmin: true,
      nickname: VR_ADMIN_NAME,
      badge: { tier: 'admin', label: 'OFFICIAL 管理人' },
      form: { mode: 'single', singles: picks.slice(), first: [], second: [], third: [] },
      combos: picks.slice(),
      adminMain: picks.slice(0, 3),
      adminHole: picks.slice(3, 5),
      tags: [],
      createdAt: '',
      hot: ad ? (Number(ad.hot) || 0) : 0,
      ride: ad ? (Number(ad.ride) || 0) : 0,
      mine: { hot: !!(ad && ad.mineHot), ride: !!(ad && ad.mineRide) },
      isMine: false
    };
  }
  function vrFindPost(key, postId) {
    var p = vrPosts(key).filter(function (x) { return x && x.id === postId; })[0];
    if (p) return p;
    if (postId === VR_ADMIN_ID) return vrAdminPost(vrRoomByKey(key));
    return null;
  }
  function vrBoxCombos(arr) {
    var out = [];
    var b = (arr || []).slice();
    b.forEach(function (a) { b.forEach(function (b2) { if (b2 === a) return; b.forEach(function (c) { if (c === a || c === b2) return; out.push(a + '-' + b2 + '-' + c); }); }); });
    return out;
  }
  // VIPルームのボックスは BOX①/BOX② の最大2セット（各BOX最大3艇=6点）。合計は重複を除いて最大12点。
  function vrNormBoxes(form) {
    var out = [[], []];
    if (!form) return out;
    if (Array.isArray(form.boxes)) {
      form.boxes.forEach(function (a, i) { if (i < 2 && Array.isArray(a)) out[i] = a.slice(); });
    } else if (Array.isArray(form.box) && form.box.length) {
      out[0] = form.box.slice();   // 旧1セット形式の互換
    }
    return out;
  }
  function vrBoxesCombos(boxes) {
    var seen = {}, out = [];
    (boxes || []).forEach(function (b) {
      vrBoxCombos(b).forEach(function (c) { if (!seen[c]) { seen[c] = 1; out.push(c); } });
    });
    return out;
  }
  // 上位人気10位の買い目（3艇）を BOX①→BOX② の順に追加（各BOX最大3艇）。追加できたら true。
  function vrAddComboToBoxes(c, parts) {
    if (!c) return false;
    if (!Array.isArray(c.boxes)) c.boxes = [[], []];
    if (!Array.isArray(c.boxes[0])) c.boxes[0] = [];
    if (!Array.isArray(c.boxes[1])) c.boxes[1] = [];
    var p = (parts || []).slice().sort(function (a, b) { return a - b; });
    if (p.length !== 3) return false;
    for (var i = 0; i < 2; i++) {
      var hasAll = true;
      p.forEach(function (n) { if (c.boxes[i].indexOf(n) < 0) hasAll = false; });
      if (hasAll) return true;   // すでに同じBOXに入っている
    }
    for (var j = 0; j < 2; j++) {
      var cur = c.boxes[j];
      var onlyIn = true;
      cur.forEach(function (n) { if (p.indexOf(n) < 0) onlyIn = false; });
      if (!onlyIn) continue;     // 別の艇が混ざるBOXにはセットしない
      var merged = cur.slice();
      p.forEach(function (n) { if (merged.indexOf(n) < 0) merged.push(n); });
      if (merged.length <= 3) {
        merged.sort(function (a, b) { return a - b; });
        c.boxes[j] = merged;
        return true;
      }
    }
    return false;
  }
  function vrComboCount(form) {
    if (form && form.mode === 'box') return vrBoxesCombos(vrNormBoxes(form)).length;
    if (form && form.mode === 'single') return (form.singles || []).length;
    var n = 0;
    var a = (form && form.first) || [], b = (form && form.second) || [], c = (form && form.third) || [];
    a.forEach(function (x) { b.forEach(function (y) { c.forEach(function (z) { if (x !== y && y !== z && x !== z) n++; }); }); });
    return n;
  }
  function vrComboList(form) {
    if (form && form.mode === 'box') return vrBoxesCombos(vrNormBoxes(form));
    if (form && form.mode === 'single') return (form.singles || []).slice();
    var out = [];
    var a = (form && form.first) || [], b = (form && form.second) || [], c = (form && form.third) || [];
    a.forEach(function (x) { b.forEach(function (y) { c.forEach(function (z) { if (x !== y && y !== z && x !== z) out.push(x + '-' + y + '-' + z); }); }); });
    return out;
  }
  function vrResFor(jcd, rno) {
    if (!RESULTS || !RESULTS.venues) return null;
    if (RESULTS.date && VR.date && String(RESULTS.date) !== String(VR.date)) return null;
    var v = RESULTS.venues[String(jcd)];
    var r = v && v[String(rno)];
    if (!r || !r.o || r.o.length < 3) return null;
    return r;
  }
  function vrIsHit(post, res) {
    if (!res) return false;
    return (post.combos || []).indexOf(res.o.slice(0, 3).join('-')) >= 0;
  }
  function vrTimeLabel(iso) {
    var t = Date.parse(iso || '');
    if (isNaN(t)) return '';
    try {
      return new Intl.DateTimeFormat('ja-JP', { timeZone: 'Asia/Tokyo', hour: '2-digit', minute: '2-digit', hour12: false }).format(new Date(t));
    } catch (e) { return ''; }
  }
  function vrRenderRooms() {
    var box = document.getElementById('vr-rooms');
    if (!box) return;
    box.innerHTML = VR.rooms.map(function (r) {
      var on = r.key === VR.cur;
      var haran = r.kind === 'haran';
      var st = vrRaceState(r);
      var closed = !st.open;
      return '<button type="button" class="vr-room' + (on ? ' is-active' : '') + (closed ? ' is-closed' : '') + '" role="tab" aria-selected="' + (on ? 'true' : 'false') + '" data-vr-room="' + esc(r.key) + '" aria-label="' + esc(r.ven + ' ' + r.rno + 'R ' + r.time + ' ' + (haran ? '荒れ3選' : '堅い3選') + (closed ? ' 締切済' : ' 受付中') + ' のVIPルームを開く') + '">' +
        '<span class="vr-room-top"><span class="vr-kind' + (haran ? ' is-haran' : '') + '">' + (haran ? '荒れ' : '堅い') + '</span><span class="vr-room-time">' + esc(r.time) + '</span></span>' +
        '<span class="vr-room-bot"><b class="vr-room-ven">' + esc(r.ven) + '</b><span class="vr-room-r">' + r.rno + 'R</span>' + (closed ? '<span class="vr-room-closed">締切済</span>' : '') + '</span>' +
        '</button>';
    }).join('');
  }
  function vrRenderRoomHead() {
    var el = document.getElementById('vr-room-head');
    if (!el) return;
    var r = vrCurRoom();
    if (!r) { el.innerHTML = '<p class="vr-head-sub">ピックアップレースが取得できませんでした。</p>'; return; }
    var res = vrResFor(r.jcd, r.rno);
    var rf = null;
    if (!res && RESULTS && RESULTS.venues && (!RESULTS.date || String(RESULTS.date) === String(VR.date))) {
      var vv = RESULTS.venues[String(r.jcd)];
      var rr = vv && vv[String(r.rno)];
      if (rr && (rr.status === 'canceled' || rr.status === 'void')) rf = rr;
    }
    var posts = vrPosts(r.key);
    var haran = r.kind === 'haran';
    var order = res ? res.o.slice(0, 3).map(function (n) { return boat(n, 'xs'); }).join('<i>-</i>') : '';
    var h = '<div class="vr-head-main">' +
      '<div class="vr-head-top">' +
      '<span class="vr-kind' + (haran ? ' is-haran' : '') + '">' + (haran ? '荒れ3選' : '堅い3選') + '</span>' +
      '<h3 class="vr-head-title"><b>' + esc(r.ven) + '</b> <span>' + r.rno + 'R</span></h3>' +
      '</div>' +
      '<p class="vr-head-sub">' + esc(r.time) + ' 締切 ・ 管理人公式 <b class="vr-num">' + (vrAdminPost(r) ? 1 : 0) + '</b>件 ＋ みんなの予想 <b class="vr-num">' + posts.length + '</b>件' + (res ? '' : (rf ? ' ・ ' + (rf.status === 'void' ? '不成立（返還）' : '中止（返還）') : (' ・ ' + esc(vrRaceState(r).label)))) + '</p>' +
      '<button type="button" class="vr-see" id="vr-see-race">' + ic('flag') + ' レースデータを見る（出走表・オッズ）</button>' +
      '</div>';
    if (res) {
      var rpop = popTxt(res);
      h += '<div class="vr-head-res" aria-label="確定 3連単 ' + res.o.slice(0, 3).join('-') + (rpop ? ' ' + rpop : '') + '">' + ic('flag') + '<span>確定</span>' + order + (rpop ? '<span class="vr-head-pop">' + rpop + '</span>' : '') + (res.p != null ? '<b>' + fmtInt(res.p) + '円</b>' : '') + '</div>';
    }
    el.innerHTML = h;
  }
  // レースの締切時刻（cache の会場データ優先・無ければ選抜カードの時刻）
  function vrChaseTime(r) {
    if (!r) return '';
    var d = cache[r.jcd];
    var race = d && d.races ? d.races[r.rno - 1] : null;
    return (race && race.t) ? String(race.t) : String(r.time || '');
  }
  // VIPルームの受付状態（締切前のみ投稿可＝後出しジャンケン防止）
  function vrRaceState(r) {
    if (!r) return { state: 'closed', label: '受付終了', open: false };
    var res = vrResFor(r.jcd, r.rno);
    if (res) return { state: 'result', label: '確定・受付終了', open: false };
    if (RESULTS && RESULTS.venues && (!VR.date || !RESULTS.date || String(RESULTS.date) === String(VR.date))) {
      var v = RESULTS.venues[String(r.jcd)];
      var e = v && v[String(r.rno)];
      if (e && (e.status === 'canceled' || e.status === 'void')) {
        return { state: 'canceled', label: cxlReasonText(e) + '・受付終了', open: false };
      }
    }
    var now = jstNow();
    var m = raceMinutes(vrChaseTime(r));
    if (m == null) return { state: 'open', label: '受付中', open: true };
    if (now.date > VR.date) return { state: 'closed', label: '締切済み・受付終了', open: false };
    if (now.date === VR.date && now.mins >= m) return { state: 'closed', label: '締切済み・受付終了', open: false };
    return { state: 'open', label: '受付中', open: true };
  }
  function vrRenderActions() {
    var btn = document.getElementById('vr-post-go');
    var r = vrCurRoom();
    if (!btn) return;
    if (!r) { btn.disabled = true; btn.classList.remove('is-locked'); return; }
    var mine = vrPosts(r.key).some(function (p) { return p && p.isMine; });
    var gate = vrRaceState(r);
    btn.classList.toggle('is-done', mine);
    btn.classList.toggle('is-locked', !mine && !gate.open);
    if (mine) {
      btn.disabled = true;
      btn.innerHTML = ic('check') + ' このレースは投稿済み';
    } else if (!gate.open) {
      btn.disabled = true;
      btn.innerHTML = ic('lock') + ' <span class="vr-lock-tx">' + esc(gate.label) + '</span>';
    } else {
      btn.disabled = !VR.available;
      btn.innerHTML = ic('send') + ' 予想を投稿する';
    }
  }
  function vrPostHtml(p, res, room) {
    var hit = vrIsHit(p, res);
    var gate = room ? vrRaceState(room) : { open: true, label: '' };
    var badge = p.badge || {};
    var isAdmin = p.isAdmin === true;
    var dia = badge.tier === 'diamond';
    var plat = badge.tier === 'platinum';
    var gold = badge.tier === 'gold';
    var badgeTxt = badge.label || 'VIP';
    // 肩書きの先頭に <svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M7.2 4.2h9.6L21 9.6 12 20.8 3 9.6l4.2-5.4z"/><path d="M3 9.6h18M9.4 4.2 8 9.6 12 20.8l4-11.2-1.4-5.4"/></svg>（DIAMOND VIP）/ <svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M3.4 8.2 7.9 12 12 5.6 16.1 12l4.5-3.8-1.6 9.8H5L3.4 8.2z"/><path d="M5.6 20.4h12.8"/></svg>（PLATINUM VIP）/ 🥇（GOLD VIP）を付ける（絵文字はコードポイントから生成）
    var badgePre = dia ? String.fromCodePoint(0x1F48E) : (plat ? String.fromCodePoint(0x1F451) : (gold ? String.fromCodePoint(0x1F947) : ''));
    var form = p.form || { first: [], second: [], third: [] };
    var boxSets = (form.mode === 'box') ? vrNormBoxes(form).filter(function (a) { return a.length >= 1; }) : [];
    var formIsBox = form.mode === 'box' && (boxSets.length > 0 || Array.isArray(form.box));
    var formIsSingle = form.mode === 'single';
    function boats(arr) {
      return (arr || []).map(function (n) { return '<span class="boat b' + n + '">' + n + '</span>'; }).join('');
    }
    function cmbHtml(c) {
      var parts = String(c).split('-');
      return '<span class="vr-cmb">' + parts.map(function (x) { return '<span class="tb b' + x + '">' + x + '</span>'; }).join('<i>-</i>') + '</span>';
    }
    var combos = (p.combos || []).map(cmbHtml).join('');
    var tags = (p.tags || []).map(function (t) { return '<span class="vr-tag">' + esc(t) + '</span>'; }).join('');
    var hotN = Number(p.hot) || 0;
    var rideN = Number(p.ride) || 0;
    var myHot = !!(p.mine && p.mine.hot);
    var myRide = !!(p.mine && p.mine.ride);
    var h = '<article class="vr-card' + (isAdmin ? ' is-admin' : '') + (hit ? ' is-hit' : '') + (p.isMine ? ' is-mine' : '') + '" data-vr-post="' + esc(p.id) + '" aria-label="' + esc((isAdmin ? '管理人ペガサス公式予想' : (p.nickname || '名無しのVIP') + 'の予想') + (hit ? ' 的中' : '')) + '">';
    if (hit) {
      h += '<div class="vr-hit" role="status">' + ic('crown') + '<b>' + (isAdmin ? '管理人公式 的中！' : '的中！') + '</b><span>3連単 ' + esc(res.o.slice(0, 3).join('-')) + (popTxt(res) ? '（' + esc(popTxt(res)) + '）' : '') + (res.p != null ? ' ／ ' + fmtInt(res.p) + '円' : '') + '</span>' +
        (isAdmin ? '' : '<span class="vr-hit-bonus">' + ic('coin') + ' 的中ボーナス +50,000 PGcoin</span>') + '</div>';
    }
    if (isAdmin) {
      // 管理人専用マーク: ペガサス紋章 ＋ OFFICIAL 管理人バッジ ＋ 右端に📌公式予想ピン
      h += '<div class="vr-card-head">' +
        '<span class="vr-badge vr-badge-admin"><img class="vr-admin-crest" src="./assets/brand_boat_pegasus.png?v=20261229" alt="" width="20" height="20" loading="lazy"><span class="vr-badge-admin-en">OFFICIAL</span>管理人</span>' +
        '<span class="vr-nick vr-nick-admin">' + esc(p.nickname || '競艇データバンク ペガサス（管理人）') + '</span>' +
        '<span class="vr-admin-pin">' + String.fromCodePoint(0x1F4CC) + ' 公式予想</span>' +
        '</div>' +
        '<p class="vr-admin-sub">管理人モデル算出の本命5点（本線3点＋穴2点）・毎レース自動生成</p>' +
        '<div class="vr-admin-rows">' +
        '<div class="vr-admin-row is-main"><span class="vr-fpos">本線</span><span class="vr-admin-cmbs">' + (p.adminMain || []).map(cmbHtml).join('') + '</span><span class="vr-fcnt">' + (p.adminMain || []).length + '点</span></div>' +
        '<div class="vr-admin-row is-hole"><span class="vr-fpos">穴</span><span class="vr-admin-cmbs">' + (p.adminHole || []).map(cmbHtml).join('') + '</span><span class="vr-fcnt">' + (p.adminHole || []).length + '点</span></div>' +
        '</div>';
    } else {
      h += '<div class="vr-card-head">' +
        '<span class="vr-badge' + (dia ? ' is-diam' : (plat ? ' is-plat' : (gold ? ' is-gold' : ''))) + '">' + (dia ? ic('gem') : (plat ? ic('crown') : (gold ? ic('medal') : ic('gem')))) + (badgePre ? '<i class="vr-badge-pre" aria-hidden="true">' + badgePre + '</i>' : '') + esc(badgeTxt) + '</span>' +
        '<span class="vr-nick">' + esc(p.nickname || '名無しのVIP') + '</span>' +
        (p.isMine ? '<span class="vr-mine-tag">あなた</span>' : '') +
        '<span class="vr-post-time">' + esc(vrTimeLabel(p.createdAt)) + '</span>' +
        '</div>' +
        '<div class="vr-form">' + (formIsBox
          ? boxSets.map(function (arr, i) {
              return '<div class="vr-frow"><span class="vr-fpos">' + (boxSets.length > 1 ? ('BOX' + (i === 0 ? '①' : '②')) : 'ボックス') + '</span><span class="vr-fboats">' + boats(arr) + '</span>' +
                ((i === boxSets.length - 1) ? '<span class="vr-fcnt">有効 <b>' + (p.combos || []).length + '</b>点</span>' : '') + '</div>';
            }).join('')
          : (formIsSingle
            ? '<div class="vr-frow"><span class="vr-fpos">シングル</span><span class="vr-fboats">1点ずつ追加</span><span class="vr-fcnt">有効 <b>' + (p.combos || []).length + '</b>点</span></div>'
            : '<div class="vr-frow"><span class="vr-fpos">1着</span><span class="vr-fboats">' + boats(form.first) + '</span></div>' +
            '<div class="vr-frow"><span class="vr-fpos">2着</span><span class="vr-fboats">' + boats(form.second) + '</span></div>' +
            '<div class="vr-frow"><span class="vr-fpos">3着</span><span class="vr-fboats">' + boats(form.third) + '</span><span class="vr-fcnt">有効 <b>' + (p.combos || []).length + '</b>点</span></div>')) +
        '</div>' +
        (combos ? '<div class="vr-cmbs" aria-label="買い目 ' + (p.combos || []).length + '点">' + combos + '</div>' : '') +
        (tags ? '<div class="vr-tagrow">' + tags + '</div>' : '');
    }
    h += (res && !hit ? '<p class="vr-miss">結果 3連単 ' + esc(res.o.slice(0, 3).join('-')) + (popTxt(res) ? '（' + esc(popTxt(res)) + '）' : '') + ' ／ はずれ' + (isAdmin ? '（管理人公式予想）' : '') + '</p>' : '') +
      '<div class="vr-reactrow">' +
      '<button type="button" class="vr-react vr-react-hot" data-vr-react="hot" data-vr-post="' + esc(p.id) + '" aria-pressed="' + (myHot ? 'true' : 'false') + '" aria-label="激アツ ' + hotN + '件">' + ic('flame') + '<span>激アツ</span><b>' + hotN + '</b></button>' +
      '<button type="button" class="vr-react vr-react-ride" data-vr-react="ride" data-vr-post="' + esc(p.id) + '" aria-pressed="' + (myRide ? 'true' : 'false') + '" aria-label="乗ります ' + rideN + '件">' + ic('ride') + '<span>乗ります</span><b>' + rideN + '</b></button>' +
      '<button type="button" class="vr-bet' + (gate.open ? '' : ' is-locked') + '" data-vr-bet="' + esc(p.id) + '"' + (gate.open ? '' : ' disabled aria-disabled="true"') + '>' + ic('ticket') + ' ' + (gate.open ? 'この買い目でバーチャルベット' : '締切済み・バーチャルベット受付終了') + '</button>' +
      '</div>' +
      '</article>';
    return h;
  }
  function vrRenderList() {
    var list = document.getElementById('vr-list');
    var empty = document.getElementById('vr-empty');
    var r = vrCurRoom();
    if (!list) return;
    if (!r) { list.innerHTML = ''; if (empty) empty.setAttribute('hidden', ''); return; }
    var res = vrResFor(r.jcd, r.rno);
    var posts = vrPosts(r.key);
    var off = vrAdminPost(r);
    if (empty) { if (posts.length) empty.setAttribute('hidden', ''); else empty.removeAttribute('hidden'); }
    // 確定後は的中カード（is-hit）を必ず先頭に（的中同士は点数が少ない順→リアクション多→新着、外れはその下）
    if (res && posts.length > 1) {
      posts = posts.slice().sort(function (a, b) {
        var ha = vrIsHit(a, res) ? 0 : 1, hb = vrIsHit(b, res) ? 0 : 1;
        if (ha !== hb) return ha - hb;
        if (ha === 0) {
          var ca = (a.combos || []).length, cb = (b.combos || []).length;
          if (ca !== cb) return ca - cb;
          var ra = (Number(a.hot) || 0) + (Number(a.ride) || 0), rb = (Number(b.hot) || 0) + (Number(b.ride) || 0);
          if (ra !== rb) return rb - ra;
        }
        return String(b.createdAt || '').localeCompare(String(a.createdAt || ''));
      });
    }
    // 管理人ペガサス公式予想（📌固定）は常に一番上。みんなの予想の並び（的中優先）はその下。
    var all = off ? [off].concat(posts) : posts;
    list.innerHTML = all.map(function (p) { return vrPostHtml(p, res, r); }).join('');
  }
  function vrRender() {
    vrRenderRooms();
    vrRenderRoomHead();
    vrRenderActions();
    vrRenderList();
    // 管理人公式予想の買い目は会場データ（出走表 entries）から算出するため、未読込なら読み込んで再描画
    var cr = vrCurRoom();
    if (cr && !cache[String(cr.jcd)]) {
      loadVenue(String(cr.jcd)).then(function () {
        if (VR.cur === cr.key) { vrRenderRoomHead(); vrRenderList(); }
      }).catch(function () {});
    }
  }
  function vrOnShow() {
    vrInit();
    vrRender();
    hitUnreadAutoClear();
    if (VR.available) {
      vrFetch(false);
      vrOnResults();
    } else {
      vrSetStatus('現在はプレビュー表示です（サーバー接続時に投稿・リアクションが利用できます）');
    }
  }
  function vrOnResults() {
    if (!VR.inited) return;
    vrLogSyncFromVR();
    vrLogReconcile();
    vrBonusAward();
    vrRenderRoomHead();
    vrRenderList();
    vrRenderActions();
    rkRenderVip();
  }
  // VIPルーム 的中ボーナス: 自分の投稿が確定結果で的中したら 1レース（1投稿）につき1回だけ +50,000 PGcoin
  var VR_HIT_BONUS = 50000;
  function vrBonusInit() { if (pg && (!pg.vrBonus || typeof pg.vrBonus !== 'object')) pg.vrBonus = {}; }
  function vrBonusAward() {
    if (!pg || !VR.inited) return 0;
    vrBonusInit();
    if (!RESULTS || !RESULTS.venues) return 0;
    if (RESULTS.date && VR.date && String(RESULTS.date) !== String(VR.date)) return 0;
    var gained = [];
    Object.keys(VR.data || {}).forEach(function (key) {
      var m = /^(\d{2})-(\d{1,2})$/.exec(key);
      if (!m) return;
      var jcd = m[1], rno = parseInt(m[2], 10) || 0;
      var res = vrResFor(jcd, rno);
      if (!res) return;
      var mineHit = vrPosts(key).some(function (p) { return p && p.isMine && vrIsHit(p, res); });
      if (!mineHit) return;
      var bk = VR.date + ':' + key;
      if (pg.vrBonus[bk]) return;
      pg.vrBonus[bk] = { amt: VR_HIT_BONUS, date: VR.date, jcd: jcd, rno: rno, at: Date.now() };
      pg.balance += VR_HIT_BONUS;
      gained.push({ key: key, jcd: jcd, rno: rno });
    });
    if (gained.length) {
      pgSave();
      pgRenderAll();
      rankWalletChanged();
      var g0 = gained[0];
      var rr0 = vrRoomByKey(g0.key) || vrRoomByKey(g0.jcd + '-' + g0.rno);
      showToast('VIPルーム的中ボーナス +' + fmtInt(VR_HIT_BONUS) + ' PGcoin' + (rr0 ? '（' + rr0.ven + ' ' + rr0.rno + 'R）' : ''));
    }
    return gained.length;
  }

  // ---------------------------------------------------------------- VIPルーム収支（4つ目のサブタブ・VIP分を独立表示）
  //   VIPルームへの予想投稿は無料。的中で1レース1回 +50,000 PGcoin の的中ボーナス（はずれ・中止は ±0）。
  //   自分のVIP投稿は投稿時に端末（pg.vrLog）へ保存し、確定結果が届いたら的中判定・ボーナス表示を行う。
  //   サーバーのVIPルーム（/api/viproom）からも isMine の投稿を同期する。
  function vrLogInit() {
    if (!pg) return;
    if (!Array.isArray(pg.vrLog)) pg.vrLog = [];
    if (!pg.vrBonus || typeof pg.vrBonus !== 'object') pg.vrBonus = {};
  }
  function vrLogKeyOf(date, jcd, rno) { return String(date || '') + ':' + String(jcd || '') + '-' + (parseInt(rno, 10) || 0); }
  function rkVenueName(jcd) {
    jcd = String(jcd || '');
    if (!jcd) return '';
    try {
      var el = document.querySelector('.vtile[data-jcd="' + jcd + '"] .vt-name');
      if (el && el.textContent.trim()) return el.textContent.trim();
    } catch (e) {}
    var d = cache[jcd];
    if (d && d.name) return d.name;
    var r = (VR.rooms || []).filter(function (x) { return String(x.jcd) === jcd; })[0];
    if (r && r.ven) return r.ven;
    return '会場' + jcd;
  }
  function vrLogFind(key) {
    vrLogInit();
    for (var i = 0; i < pg.vrLog.length; i++) if (pg.vrLog[i] && pg.vrLog[i].key === key) return pg.vrLog[i];
    return null;
  }
  function vrLogUpsert(o) {
    if (!pg || !o || !o.date || !o.jcd || !o.rno) return null;
    vrLogInit();
    var key = vrLogKeyOf(o.date, o.jcd, o.rno);
    var e = vrLogFind(key);
    if (!e) {
      e = { key: key, date: String(o.date), jcd: String(o.jcd), rno: parseInt(o.rno, 10) || 0, id: '', venue: '', close: '', combos: [], form: null, tags: [], createdAt: '', odds: null, oddsAt: 0, status: 'open', hit: false, canceled: false, bonus: 0, result: null };
      pg.vrLog.push(e);
    }
    if (o.id && !e.id) e.id = o.id;
    if (o.venue && !e.venue) e.venue = o.venue;
    if (o.close && !e.close) e.close = o.close;
    if (o.createdAt && !e.createdAt) e.createdAt = o.createdAt;
    if (o.combos && o.combos.length) e.combos = o.combos.slice();
    if (o.form) e.form = o.form;
    if (o.tags && o.tags.length) e.tags = o.tags.slice();
    if (o.odds && Object.keys(o.odds).length) { e.odds = o.odds; e.oddsAt = o.oddsAt || Date.now(); }
    if (!e.venue) e.venue = rkVenueName(e.jcd);
    return e;
  }
  // 投稿時点のリアルタイムオッズ（3連単・倍）を買い目ごとに控える
  function vrOddsSnapshot(jcd, rno, combos) {
    var d = cache[String(jcd)];
    if (!d || !combos || !combos.length) return null;
    var st = rtOddsState(d, rno);
    if (!st || !st.odds) return null;
    var out = {}, any = false;
    combos.forEach(function (c) { var v = num(st.odds[c]); if (v != null && v > 0) { out[c] = v; any = true; } });
    return any ? out : null;
  }
  function vrLogRecordPost(date, jcd, rno, post, odds) {
    if (!pg || !post) return null;
    jcd = String(jcd); rno = parseInt(rno, 10) || 0;
    var room = vrRoomByKey(jcd + '-' + rno);
    var d = cache[jcd];
    var close = room ? room.time : ((d && d.races && d.races[rno - 1] && d.races[rno - 1].t) || '');
    var venue = (room && room.ven) || (d && d.name) || '';
    return vrLogUpsert({
      id: post.id || '', date: date || VR.date, jcd: jcd, rno: rno, venue: venue, close: close,
      combos: post.combos || [], form: post.form || null, tags: post.tags || [],
      createdAt: post.createdAt || new Date().toISOString(),
      odds: odds || null, oddsAt: odds ? Date.now() : 0
    });
  }
  function vrLogSyncFromVR() {
    if (!pg || !VR.date || !VR.data) return;
    vrLogInit();
    var before = JSON.stringify(pg.vrLog);
    Object.keys(VR.data).forEach(function (key) {
      var m = /^(\d{2})-(\d{1,2})$/.exec(key);
      if (!m) return;
      var jcd = m[1], rno = parseInt(m[2], 10) || 0;
      var d = VR.data[key];
      var posts = (d && Array.isArray(d.posts)) ? d.posts : [];
      posts.forEach(function (p) {
        if (!p || !p.isMine) return;
        vrLogRecordPost(VR.date, jcd, rno, p, null);
      });
    });
    vrLogBootstrapFromBonus();
    if (JSON.stringify(pg.vrLog) !== before) pgSave();
  }
  // 旧データ（pg.vrBonus だけに記録された的中ボーナス）も履歴に取り込む
  function vrLogBootstrapFromBonus() {
    if (!pg) return;
    vrLogInit();
    Object.keys(pg.vrBonus || {}).forEach(function (k) {
      var m = /^(\d{4}-\d{2}-\d{2}):(\d{2})-(\d{1,2})$/.exec(k);
      if (!m) return;
      var date = m[1], jcd = m[2], rno = parseInt(m[3], 10) || 0;
      var b = pg.vrBonus[k] || {};
      var key = vrLogKeyOf(date, jcd, rno);
      var e = vrLogFind(key);
      if (!e) {
        e = vrLogUpsert({ date: date, jcd: jcd, rno: rno, venue: rkVenueName(jcd), combos: [], form: null, tags: [] });
        e.bootstrap = true;
      }
      if (!e.result && (!e.status || e.status === 'open')) {
        e.status = 'settled'; e.hit = true; e.bonus = Number(b.amt) || VR_HIT_BONUS;
      }
    });
  }
  // 確定結果（RESULTS）と突き合わせて的中判定・ボーナス加算（1レース1回・pg.vrBonus で二重加算防止）
  function vrLogReconcile() {
    if (!pg) return 0;
    vrLogInit();
    vrLogBootstrapFromBonus();
    if (!RESULTS || !RESULTS.venues) return 0;
    var gained = 0, changed = false, gainedFirst = null;
    pg.vrLog.forEach(function (e) {
      if (!e || !e.date || !e.jcd || !e.rno) return;
      if (RESULTS.date && String(RESULTS.date) !== String(e.date)) return;
      if (e.status === 'settled' && e.result) return;
      var v = RESULTS.venues[String(e.jcd)];
      var r = v && v[String(e.rno)];
      if (!r) return;
      if (r.status === 'canceled' || r.status === 'void') {
        e.status = 'settled'; e.hit = false; e.canceled = true; e.bonus = 0;
        e.result = { status: r.status, o: null, p: null };
        e.settledAt = e.settledAt || Date.now();
        changed = true;
        return;
      }
      if (!r.o || r.o.length < 3) return;
      var o = r.o.slice(0, 3);
      var ord = o.join('-');
      var bk = e.date + ':' + e.jcd + '-' + e.rno;
      var bonusRec = (pg.vrBonus || {})[bk];
      var hit = ((e.combos || []).indexOf(ord) >= 0) || !!bonusRec;
      var p = Number(r.p);
      var hasP = r.p !== null && r.p !== undefined && r.p !== '' && isFinite(p) && p > 0;
      e.status = 'settled'; e.hit = hit; e.canceled = false;
      e.result = { o: o, p: hasP ? p : null, pop: resPop(r) };
      e.settledAt = e.settledAt || Date.now();
      if (hit) {
        if (!bonusRec) {
          pg.vrBonus[bk] = { amt: VR_HIT_BONUS, date: e.date, jcd: e.jcd, rno: e.rno, at: Date.now() };
          pg.balance += VR_HIT_BONUS;
          e.bonus = VR_HIT_BONUS;
          hitUnreadAdd('vip', e.key);
          gained++;
          if (!gainedFirst) gainedFirst = e;
        } else {
          e.bonus = Number(bonusRec.amt) || VR_HIT_BONUS;
        }
      } else {
        e.bonus = 0;
      }
      changed = true;
    });
    if (changed) pgSave();
    if (gained) {
      pgRenderAll();
      try { rankWalletChanged(); } catch (err) {}
      showToast('VIPルーム的中ボーナス +' + fmtInt(VR_HIT_BONUS) + ' PGcoin' + (gainedFirst ? '（' + (gainedFirst.venue || '') + ' ' + gainedFirst.rno + 'R）' : ''));
    }
    return gained;
  }
  function rkVipStats() {
    if (!pg) return { posts: 0, settled: 0, hits: 0, bonus: 0, hitRate: null };
    vrLogInit();
    var st = { posts: 0, settled: 0, hits: 0, bonus: 0, hitRate: null };
    (pg.vrLog || []).forEach(function (e) {
      if (!e) return;
      st.posts++;
      if (e.status === 'settled') {
        if (e.canceled) return;   // 中止・不成立は確定数・的中率の分母から除外（バーチャルベットと同じ扱い）
        st.settled++;
        if (e.hit) { st.hits++; st.bonus += Number(e.bonus) || 0; }
      }
    });
    st.hitRate = st.settled > 0 ? (st.hits / st.settled * 100) : null;
    return st;
  }
  function rkVipHitShareUrl(e) {
    var em = String.fromCodePoint(0x1F48E);
    var ord = (e && e.result && e.result.o && e.result.o.length >= 3) ? e.result.o.slice(0, 3).join('-') : ((e && e.combos && e.combos.length === 1) ? e.combos[0] : '');
    var head = '【競艇データバンク ペガサス ' + em + ' VIPルーム的中！】';
    var raceLine = (e.venue || '') + ' ' + e.rno + 'R' + (ord ? ' 3連単 ' + ord + (popTxt(e && e.result) ? '（' + popTxt(e.result) + '）' : '') : '') + ' を的中！';
    var payLine = '的中ボーナス：+' + fmtInt((e && e.bonus) || VR_HIT_BONUS) + ' ' + PG_EMOJI_COIN + 'PGcoin';
    var txt = head + '\n' + raceLine + '\n' + payLine + '\n\n' + PG_LEAD + '\n' + PG_SITE + '\n' + pgTagsWithRace(e.venue, e.rno);
    return 'https://twitter.com/intent/tweet?text=' + encodeURIComponent(txt);
  }
  function rkVipShareUrl() {
    var em = String.fromCodePoint(0x1F48E);
    var st = rkVipStats();
    var txt = '【競艇データバンク ペガサス ' + em + ' VIPルーム戦績】\n' +
      '投稿：' + st.posts + '件 ／ 的中：' + st.hits + '件' + (st.hitRate != null ? '（的中率 ' + st.hitRate.toFixed(1) + '%）' : '') + '\n' +
      '獲得ボーナス：' + (st.bonus > 0 ? '+' + fmtInt(st.bonus) : '±0') + ' ' + PG_EMOJI_COIN + 'PGcoin\n\n' +
      PG_LEAD + '\n' + PG_SITE + '\n' + PG_TAGS;
    return 'https://twitter.com/intent/tweet?text=' + encodeURIComponent(txt);
  }
  function rkVipComboChipsHtml(e) {
    var combos = (e && e.combos) || [];
    if (!combos.length) return '<span class="rb-bet-form">買い目情報なし（過去の的中ボーナス記録）</span>';
    var winOrd = (e.result && e.result.o && e.result.o.length >= 3) ? e.result.o.slice(0, 3).join('-') : '';
    var showOdds = !e.result && e.odds && typeof e.odds === 'object';
    return combos.map(function (c) {
      var parts = String(c).split('-');
      var od = (showOdds && e.odds[c] != null) ? '<em>' + esc(fmtOdds(e.odds[c])) + '倍</em>' : '';
      return '<span class="rb-bet' + (winOrd && c === winOrd ? ' is-win' : '') + '">' +
        parts.map(function (x) { return '<span class="tb b' + esc(x) + '">' + esc(x) + '</span>'; }).join('<span class="t-dash">-</span>') + od + '</span>';
    }).join('');
  }
  function rkVipResBoxHtml(e) {
    var r = (e && e.result) || {};
    var oArr = (r.o && r.o.length >= 3) ? r.o.slice(0, 3) : null;
    if (!oArr) return '';
    var ord = oArr.join('-');
    var pNum = (r.p != null && r.p !== '') ? Number(r.p) : null;
    var hasP = pNum !== null && isFinite(pNum) && pNum > 0;
    var oChips = oArr.map(function (x) { return '<span class="tb b' + esc(x) + '">' + esc(x) + '</span>'; }).join('<i class="t-dash">-</i>');
    var vpop = popTxt(r);
    return '<div class="rb-resbox' + (e.hit ? ' is-hitres' : ' is-missres') + '" aria-label="確定結果 3連単 ' + esc(ord) + (vpop ? ' ' + esc(vpop) : '') + (hasP ? ' 確定オッズ ' + esc(fmtOdds(pNum / 100)) + '倍' : '') + '">' +
      '<div class="rb-res-l"><span class="rb-res-k">確定結果<span class="rb-res-sub">3連単</span></span><span class="rb-res-ord">' + oChips + '</span>' + (vpop ? '<span class="pop-pill rb-res-pop">' + esc(vpop) + '</span>' : '') + '</div>' +
      (hasP ? '<div class="rb-res-r"><span class="rb-res-k">確定オッズ</span><span class="rb-res-ov"><b>' + esc(fmtOdds(pNum / 100)) + '</b><small>倍</small></span><span class="rb-res-sl" aria-hidden="true">/</span><span class="rb-res-ov rb-res-yen"><b>' + fmtInt(pNum) + '</b><small>円</small></span></div>' : '') +
      '</div>';
  }
  function rkRenderVip() {
    if (!pg) return;
    vrLogInit();
    var st = rkVipStats();
    var nick = document.getElementById('viprk-nick');
    if (nick) {
      var set = rankNickIsSet();
      nick.textContent = set ? rankNick() : RK_UNSET_LABEL;
      nick.classList.toggle('is-unset', !set);
    }
    var tot = document.getElementById('viprk-total');
    if (tot) {
      tot.innerHTML = (st.bonus > 0 ? '+' + fmtInt(st.bonus) : '±0') + '<small>PGcoin</small>';
      tot.className = 'viprk-total-v ' + (st.bonus > 0 ? 'is-plus' : (st.bonus < 0 ? 'is-minus' : 'is-zero'));
    }
    var pe = document.getElementById('viprk-posts'); if (pe) pe.innerHTML = st.posts + '<small>件</small>';
    var se = document.getElementById('viprk-settled'); if (se) se.innerHTML = st.settled + '<small>件</small>';
    var he = document.getElementById('viprk-hits'); if (he) he.innerHTML = st.hits + '<small>的中</small>';
    var hr = document.getElementById('viprk-hitrate');
    if (hr) { hr.innerHTML = st.hitRate == null ? '—' : st.hitRate.toFixed(1) + '<small>%</small>'; hr.setAttribute('title', '的中 ' + st.hits + ' / 確定 ' + st.settled + '件'); }
    var sh = document.getElementById('viprk-share');
    if (sh) sh.href = rkVipShareUrl();
    var openList = document.getElementById('viprk-open-list');
    var setList = document.getElementById('viprk-settled-list');
    if (!openList || !setList) return;
    var list = (pg.vrLog || []).slice().sort(function (a, b) {
      var da = String(a.date || ''), db = String(b.date || '');
      if (da !== db) return db.localeCompare(da);
      var ta = Date.parse(a.createdAt || '') || 0, tb = Date.parse(b.createdAt || '') || 0;
      if (ta !== tb) return tb - ta;
      return String(b.key || '').localeCompare(String(a.key || ''));
    });
    var open = list.filter(function (e) { return e.status !== 'settled'; });
    var settled = list.filter(function (e) { return e.status === 'settled'; });
    var oe = document.getElementById('viprk-open-empty'); if (oe) { if (open.length) oe.setAttribute('hidden', ''); else oe.removeAttribute('hidden'); }
    var se2 = document.getElementById('viprk-settled-empty'); if (se2) { if (settled.length) se2.setAttribute('hidden', ''); else se2.removeAttribute('hidden'); }
    openList.innerHTML = open.map(function (e) {
      var n = (e.combos || []).length;
      var kindEm = n ? ('VIP予想 ・ 3連単 ' + n + '点') : 'VIP予想';
      return '<li class="rb-item rb-open" data-vrid="' + esc(e.key) + '">' +
        '<div class="rb-head"><span class="rb-race"><b>' + esc(e.venue || '会場') + ' ' + e.rno + 'R</b><em>' + kindEm + '</em></span>' +
        '<span class="rb-tag is-wait">結果待ち</span></div>' +
        '<div class="rb-bets">' + rkVipComboChipsHtml(e) + '</div>' +
        '<div class="rb-fin"><span class="rb-fin-tx">的中で +50,000 PGcoin（投稿無料・はずれ ±0）</span></div>' +
        '<div class="rb-foot"><span class="rb-date">' + esc(e.date || '') + (e.close ? ' ・ 締切 ' + esc(e.close) : '') + (e.createdAt ? ' ・ 投稿 ' + esc(vrTimeLabel(e.createdAt)) : '') + '</span></div>' +
        '</li>';
    }).join('');
    setList.innerHTML = settled.map(function (e) {
      var n = (e.combos || []).length;
      var venue = esc(e.venue || '会場');
      var head = '<div class="rb-head"><span class="rb-race"><b>' + venue + ' ' + e.rno + 'R</b><em>' + (n ? ('VIP予想 ・ 3連単 ' + n + '点') : 'VIP予想') + '</em></span>';
      if (e.canceled) {
        return '<li class="rb-item rb-refund" data-vrid="' + esc(e.key) + '" data-net="0">' +
          head + '<span class="rb-pl is-zero">±0 PGcoin</span></div>' +
          '<div class="rb-bets">' + rkVipComboChipsHtml(e) + '</div>' +
          '<div class="rb-fin"><span class="rb-fin-tx">中止・不成立のため的中判定なし（±0 PGcoin）</span><span class="rb-tag is-refund">中止・返還</span></div>' +
          '<div class="rb-foot"><span class="rb-date">' + esc(e.date || '') + ' ・ VIPルーム予想</span></div></li>';
      }
      if (e.hit) {
        var bonus = Number(e.bonus) || VR_HIT_BONUS;
        return '<li class="rb-item rb-hit rb-hitlux" data-vrid="' + esc(e.key) + '" data-hit="1" data-net="' + bonus + '">' +
          '<div class="viprk-hitbar"><span class="viprk-hit-tag">' + ic('crown') + ' 的中！</span>' +
          '<b class="viprk-hit-amt is-plus">+' + fmtInt(bonus) + '<small>PGcoin</small></b></div>' +
          head + '</div>' +
          '<div class="rb-bets">' + rkVipComboChipsHtml(e) + '</div>' +
          rkVipResBoxHtml(e) +
          '<div class="rb-fin"><span class="rb-fin-tx">VIP的中ボーナス +' + fmtInt(bonus) + ' PGcoin</span>' +
          '<a class="vip-hist-x viprk-x" href="' + esc(rkVipHitShareUrl(e)) + '" target="_blank" rel="noopener noreferrer" aria-label="' + esc((e.venue || '') + ' ' + e.rno + 'R のVIP的中をXでシェア') + '">𝕏</a></div>' +
          '<div class="rb-foot"><span class="rb-date">' + esc(e.date || '') + ' ・ VIPルーム予想</span></div></li>';
      }
      return '<li class="rb-item rb-miss" data-vrid="' + esc(e.key) + '" data-hit="0" data-net="0">' +
        head + '<span class="rb-pl is-zero">±0 PGcoin</span></div>' +
        '<div class="rb-bets">' + rkVipComboChipsHtml(e) + '</div>' +
        rkVipResBoxHtml(e) +
        '<div class="rb-fin"><span class="rb-fin-tx">的中ボーナスなし（±0 PGcoin）</span><span class="rb-tag is-miss">はずれ</span></div>' +
        '<div class="rb-foot"><span class="rb-date">' + esc(e.date || '') + ' ・ VIPルーム予想</span></div></li>';
    }).join('');
  }
  function vrSelectRoom(key) {
    if (!vrRoomByKey(key)) return;
    VR.cur = key;
    vrRender();
    if (VR.available) vrFetch(false);
    if (currentMain === 'vip') writeHash('#viproom-' + key);
  }
  // ---- 投稿モーダル（自由文なし: 3連単フォーメーション MAX12点＋定型タグ最大3個）
  function vrCompMsg(text, kind) {
    var el = document.getElementById('vr-pop-msg');
    if (!el) return;
    el.textContent = text || '';
    el.className = 'vr-pop-msg' + (kind ? ' is-' + kind : '');
  }
  function vrRenderComposerRows(d) {
    var host = document.getElementById('vr-pop-rows');
    if (!host || !VR.comp) return;
    var ent = {};
    if (d && d.races) {
      var race = d.races[VR.comp.rno - 1];
      ((race && race.e) || []).forEach(function (e) { ent[String(e.no)] = e; });
    }
    var boxMode = VR.comp.mode === 'box';
    var singleMode = VR.comp.mode === 'single';
    if (singleMode && !VR.comp.sel) VR.comp.sel = { first: 0, second: 0, third: 0 };
    var head = document.getElementById('vr-pop-thead');
    // 2026-12-27 v3.1: ヘッダー行にも is-box を付けて BOX①/BOX② の見出しを真下のボタン列（46px×2列）にぴったり揃える
    if (head) {
      head.classList.toggle('is-box', boxMode);
      head.innerHTML = '<span>艇</span><span>選手</span>' + (boxMode ? '<span class="vr-box-th">BOX①</span><span class="vr-box-th">BOX②</span>' : '<span>1着</span><span>2着</span><span>3着</span>');
    }
    var tblEl = document.getElementById('vr-pop-tbl');
    if (tblEl) tblEl.setAttribute('aria-label', boxMode ? '3連単ボックス（BOX①・BOX②） 艇番選択' : (singleMode ? '3連単シングル 艇番選択（1着・2着・3着 各1艇）' : '3連単フォーメーション 艇番選択'));
    var posLabel = { first: '1着', second: '2着', third: '3着', box: 'ボックス' };
    if (!VR.comp.boxes) VR.comp.boxes = [[], []];
    var h = '';
    for (var bn = 1; bn <= 6; bn++) {
      var en = ent[String(bn)] || {};
      var gr = en.gr || '';
      var nm = en.nm || '—';
      h += '<div class="vr-trow' + (boxMode ? ' is-box' : '') + '" data-vr-no="' + bn + '">' +
        '<span class="boat sm b' + bn + '" aria-hidden="true">' + bn + '</span>' +
        '<span class="vr-tinfo">' + (gr ? '<em class="vr-tgr' + (String(gr).charAt(0) === 'A' ? ' is-a' : '') + '">' + esc(gr) + '</em>' : '') + '<b>' + esc(nm) + '</b></span>' +
        (boxMode
          ? [0, 1].map(function (bi) {
              var arr = (VR.comp.boxes && VR.comp.boxes[bi]) || [];
              var don = arr.indexOf(bn) >= 0;
              return '<button type="button" class="vr-tb vr-tbb b' + bn + (don ? ' is-on' : '') + '" data-vr-pos="box' + bi + '" data-vr-no="' + bn + '" aria-pressed="' + (don ? 'true' : 'false') + '" aria-label="BOX' + (bi === 0 ? '①' : '②') + ' ' + bn + '号艇">' + bn + '</button>';
            }).join('')
          : ['first', 'second', 'third'].map(function (pos) {
              var on = singleMode ? ((Number(VR.comp.sel && VR.comp.sel[pos]) || 0) === bn) : (VR.comp[pos].indexOf(bn) >= 0);
              return '<button type="button" class="vr-tb b' + bn + (on ? ' is-on' : '') + '" data-vr-pos="' + pos + '" data-vr-no="' + bn + '" aria-pressed="' + (on ? 'true' : 'false') + '" aria-label="' + posLabel[pos] + ' ' + bn + '号艇">' + bn + '</button>';
            }).join('')) +
        '</div>';
    }
    host.innerHTML = h;
  }
  function vrRenderComposerTags() {
    var box = document.getElementById('vr-pop-tags');
    if (!box || !VR.comp) return;
    box.innerHTML = VR_TAGS.map(function (t) {
      var on = VR.comp.tags.indexOf(t) >= 0;
      return '<button type="button" class="vr-tagbtn' + (on ? ' is-on' : '') + '" data-vr-tag="' + esc(t) + '" aria-pressed="' + (on ? 'true' : 'false') + '">' + esc(t) + '</button>';
    }).join('');
  }
  function vrSingleReady() {
    var c = VR.comp;
    if (!c || !c.sel) return false;
    var a = Number(c.sel.first) || 0, b = Number(c.sel.second) || 0, d = Number(c.sel.third) || 0;
    return !!(a && b && d && a !== b && b !== d && a !== d);
  }
  function vrSingleCartHtml() {
    var list = (VR.comp && Array.isArray(VR.comp.singles)) ? VR.comp.singles : [];
    var h = '<div class="vr-cart-head"><span class="vr-cart-t">追加済み買い目 <b data-vr-cart-n>' + list.length + '</b>点</span>' +
      (list.length ? '<button type="button" class="vr-sclear" aria-label="追加済みの買い目をすべて削除">全削除</button>' : '') + '</div>';
    if (list.length) {
      h += '<div class="vr-cart-list" role="list">' + list.map(function (cmb) {
        return '<span class="vr-cart-item" role="listitem">' + pgSingleChipHtml(cmb) +
          '<button type="button" class="vr-sdel" data-vr-combo="' + esc(cmb) + '" aria-label="' + esc(cmb) + ' を削除">×</button></span>';
      }).join('') + '</div>';
    } else {
      h += '<p class="vr-cart-empty">まだ追加されていません。1着・2着・3着を選んで「＋ 買い目に追加」で1点ずつ追加できます。</p>';
    }
    return h;
  }
  function vrRenderSingleCart() {
    if (VR.comp && VR.comp.mode === 'single') {
      var host = document.getElementById('vr-cart');
      if (host) host.innerHTML = vrSingleCartHtml();
    }
  }
  function vrAddSingle() {
    var c = VR.comp;
    if (!c || c.mode !== 'single') return;
    if (!vrSingleReady()) { vrCompMsg('1着・2着・3着を1艇ずつ選んでください（同じ艇は選べません）', 'err'); return; }
    var combo = c.sel.first + '-' + c.sel.second + '-' + c.sel.third;
    if (c.singles.indexOf(combo) >= 0) { vrCompMsg('この買い目（' + combo + '）はすでに追加済みです', 'err'); return; }
    if (c.singles.length >= VR_MAX_COMBOS) { vrCompMsg('買い目は12点までです（12点上限）', 'err'); return; }
    c.singles.push(combo);
    c.sel = { first: 0, second: 0, third: 0 };
    vrCompMsg('', '');
    vrRenderComposerRows(cache[c.jcd] || null);
    vrUpdateComposer();
    showToast(combo + ' を追加しました（' + c.singles.length + '点）');
  }
  function vrDelSingle(btn) {
    var c = VR.comp;
    if (!c || c.mode !== 'single') return;
    var combo = btn.getAttribute('data-vr-combo') || '';
    var i = c.singles.indexOf(combo);
    if (i < 0) return;
    c.singles.splice(i, 1);
    vrRenderSingleCart();
    vrUpdateComposer();
  }
  function vrClearSingle() {
    var c = VR.comp;
    if (!c || c.mode !== 'single') return;
    if (c.singles.length) showToast('追加済みの買い目をすべて削除しました');
    c.singles = [];
    c.sel = { first: 0, second: 0, third: 0 };
    vrCompMsg('', '');
    vrRenderComposerRows(cache[c.jcd] || null);
    vrRenderSingleCart();
    vrUpdateComposer();
  }
  function vrUpdateComposer() {
    if (!VR.comp) return;
    var boxMode = VR.comp.mode === 'box';
    var singleMode = VR.comp.mode === 'single';
    var n = vrComboCount(VR.comp);
    var over = n > VR_MAX_COMBOS;
    var cnt = document.getElementById('vr-count');
    if (cnt) {
      cnt.classList.toggle('is-over', over);
      var cntExtra = '';
      if (boxMode) {
        var bx = vrNormBoxes(VR.comp);
        cntExtra = '<small class="vr-count-box">BOX① ' + vrBoxCombos(bx[0]).length + '点 ・ BOX② ' + vrBoxCombos(bx[1]).length + '点</small>';
      }
      cnt.innerHTML = '有効 <b>' + n + '</b> 点 ／ 12点まで' + cntExtra;
    }
    var warn = document.getElementById('vr-count-warn');
    if (warn) { if (over) warn.removeAttribute('hidden'); else warn.setAttribute('hidden', ''); }
    var sub = document.getElementById('vr-submit');
    if (sub) {
      sub.disabled = !n || over || !!VR.comp.busy;
      sub.textContent = VR.comp.busy ? '投稿中…' : 'この予想を投稿する';
    }
    var ft = document.getElementById('vr-form-title');
    if (ft) ft.textContent = boxMode ? '3連単ボックス（BOX①＋BOX②）' : (singleMode ? '3連単シングル' : '3連単フォーメーション');
    var fs = document.getElementById('vr-form-sub');
    if (fs) fs.textContent = boxMode ? '各BOX 最大3艇（3艇=6点）・合算で最大12点' : (singleMode ? '1着・2着・3着を1艇ずつタップして「＋ 買い目に追加」（12点まで）' : '1着・2着・3着の艇番をタップ（12点まで）');
    var allrow = document.getElementById('vr-allrow');
    if (allrow) {
      if (singleMode) {
        allrow.setAttribute('hidden', '');
      } else {
        allrow.removeAttribute('hidden');
        var wantMode = boxMode ? 'box' : 'form';
        if (allrow.getAttribute('data-mode') !== wantMode) {
          allrow.setAttribute('data-mode', wantMode);
          // 2026-12-27 v3.1: フォーメーションはバーチャルベットと同じ列別 [全] ボタン（1着/2着/3着の下）
          allrow.innerHTML = boxMode
            ? '<button type="button" class="vr-allbtn" data-vr-clearbox="0">BOX①をクリア</button><button type="button" class="vr-allbtn" data-vr-clearbox="1">BOX②をクリア</button><span class="vr-all-hint">各BOXは最大3艇（6点）・合計12点まで</span>'
            : '<div class="vr-trow-all"><span class="vr-all-lbl">全選択<small>12点を超える場合は投稿不可</small></span>' +
              ['first', 'second', 'third'].map(function (pos, i) {
                return '<button type="button" class="vr-allb" data-vr-all="' + pos + '" aria-pressed="false" aria-label="' + (i + 1) + '着 全選択">全</button>';
              }).join('') + '</div>';
        }
        if (!boxMode) {
          ['first', 'second', 'third'].forEach(function (pos) {
            var b = allrow.querySelector('.vr-allb[data-vr-all="' + pos + '"]');
            if (!b) return;
            var on = (VR.comp[pos] || []).length >= 6;
            b.classList.toggle('is-on', on);
            b.setAttribute('aria-pressed', on ? 'true' : 'false');
          });
        }
      }
    }
    var sbox = document.getElementById('vr-single');
    if (sbox) { if (singleMode) sbox.removeAttribute('hidden'); else sbox.setAttribute('hidden', ''); }
    if (singleMode) {
      var sadd = document.getElementById('vr-single-add');
      if (sadd) sadd.disabled = !vrSingleReady() || (VR.comp.singles || []).length >= VR_MAX_COMBOS || !!VR.comp.busy;
      var slim = document.getElementById('vr-single-limit');
      if (slim) { if ((VR.comp.singles || []).length >= VR_MAX_COMBOS) slim.removeAttribute('hidden'); else slim.setAttribute('hidden', ''); }
      vrRenderSingleCart();
    }
    var actMode = boxMode ? 'box' : (singleMode ? 'single' : 'form');
    Array.prototype.forEach.call(document.querySelectorAll('.vr-mode-b'), function (b) {
      var on = b.getAttribute('data-vr-mode') === actMode;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    rtOddsSync();
  }
  // 買い方切替（フォーメーション｜ボックス）: VIPルーム予想投稿モーダル
  function vrSwitchMode(btn) {
    if (!VR.comp) return;
    var vm = btn.getAttribute('data-vr-mode');
    var mode = vm === 'box' ? 'box' : (vm === 'single' ? 'single' : 'form');
    if (VR.comp.mode === mode) return;
    if (mode === 'single' && !VR.comp.sel) VR.comp.sel = { first: 0, second: 0, third: 0 };
    VR.comp.mode = mode;
    vrCompMsg('', '');
    vrRenderComposerRows(cache[VR.comp.jcd] || null);
    vrUpdateComposer();
  }
  // 列別 [全]（バーチャルベットと同じ）: 1着／2着／3着の列ごとに1〜6号艇を全選択（もう一度押すとその列を全解除）。
  //   3列すべて押すと120点→警告＋投稿不可。12点超は警告表示＋投稿不可。
  function vrToggleAllCol(pos) {
    if (!VR.comp || VR.comp.mode === 'box') return;
    if (pos !== 'first' && pos !== 'second' && pos !== 'third') return;
    var allOn = (VR.comp[pos] || []).length >= 6;
    VR.comp[pos] = allOn ? [] : [1, 2, 3, 4, 5, 6];
    vrCompMsg('', '');
    vrRenderComposerRows(cache[VR.comp.jcd] || null);
    vrUpdateComposer();
  }
  // BOX①/BOX② のクリア
  function vrClearBox(bi) {
    if (!VR.comp || VR.comp.mode !== 'box') return;
    var i = (bi === 1 || bi === '1') ? 1 : 0;
    if (!Array.isArray(VR.comp.boxes)) VR.comp.boxes = [[], []];
    VR.comp.boxes[i] = [];
    vrCompMsg('', '');
    vrRenderComposerRows(cache[VR.comp.jcd] || null);
    vrUpdateComposer();
  }
  function vrOpenComposer() {
    vrInit();
    var r = vrCurRoom();
    if (!r) return;
    var gate = vrRaceState(r);
    if (!gate.open) { showToast('このレースは' + gate.label + 'です（投稿は締切前のみ）'); vrRenderActions(); return; }
    if (!VR.available) { showToast('現在はプレビュー表示のため投稿できません'); return; }
    if (!rankNickIsSet()) {
      pgNickGateOpen({
        kind: 'post',
        detail: r.ven + ' ' + r.rno + 'R への予想投稿には カード名義（ニックネーム）の登録が必要です',
        submitLabel: '登録して投稿する',
        proceed: function () { vrOpenComposer(); }
      });
      return;
    }
    var pop = document.getElementById('vr-pop');
    if (!pop) return;
    VR.comp = { jcd: r.jcd, rno: r.rno, first: [], second: [], third: [], boxes: [[], []], singles: [], sel: { first: 0, second: 0, third: 0 }, mode: 'form', tags: [], busy: false };
    var pr = document.getElementById('vr-pop-race');
    if (pr) pr.textContent = r.ven + ' ' + r.rno + 'R ・ ' + r.time + ' 締切';
    vrRenderComposerRows(null);
    vrRenderComposerTags();
    vrCompMsg('', '');
    var ob = document.getElementById('vr-pop-odds');
    if (ob) { ob.setAttribute('data-jcd', r.jcd); ob.setAttribute('data-rno', r.rno); ob.removeAttribute('hidden'); }
    vrUpdateComposer();
    pop.removeAttribute('hidden');
    var mask = document.getElementById('vr-mask');
    if (mask) mask.removeAttribute('hidden');
    try { document.documentElement.classList.add('vr-lock'); } catch (e) {}
    var cachedVenue = cache[r.jcd];
    if (cachedVenue) rtOddsFetch(cachedVenue, r.rno, false);
    loadVenue(r.jcd).then(function (d) { vrRenderComposerRows(d); vrUpdateComposer(); rtOddsFetch(d, r.rno, false); }).catch(function () {});
  }
  function vrCloseComposer() {
    var pop = document.getElementById('vr-pop');
    var mask = document.getElementById('vr-mask');
    if (pop) pop.setAttribute('hidden', '');
    if (mask) mask.setAttribute('hidden', '');
    var ob = document.getElementById('vr-pop-odds');
    if (ob) ob.setAttribute('hidden', '');
    try { document.documentElement.classList.remove('vr-lock'); } catch (e) {}
    VR.comp = null;
    try { rtP10Sync(); } catch (e) {}
  }
  function vrToggleCompBoat(btn) {
    if (!VR.comp) return;
    var pos = btn.getAttribute('data-vr-pos');
    var no = parseInt(btn.getAttribute('data-vr-no'), 10) || 0;
    if ((pos === 'box0' || pos === 'box1') && no) {
      var bi = pos === 'box1' ? 1 : 0;
      if (!Array.isArray(VR.comp.boxes)) VR.comp.boxes = [[], []];
      var arrb = VR.comp.boxes[bi] || (VR.comp.boxes[bi] = []);
      var ib = arrb.indexOf(no);
      if (ib >= 0) {
        arrb.splice(ib, 1);
      } else {
        if (arrb.length >= 3) { vrCompMsg('各BOXは最大3艇（6点）まで', 'err'); return; }
        arrb.push(no);
      }
      arrb.sort(function (a, b) { return a - b; });
      btn.classList.toggle('is-on', ib < 0);
      btn.setAttribute('aria-pressed', ib < 0 ? 'true' : 'false');
      vrCompMsg('', '');
      vrUpdateComposer();
      return;
    }
    if (!VR.comp[pos] || !no) return;
    if (VR.comp.mode === 'single') {
      if (pos !== 'first' && pos !== 'second' && pos !== 'third') return;
      if (!VR.comp.sel) VR.comp.sel = { first: 0, second: 0, third: 0 };
      var scur = Number(VR.comp.sel[pos]) || 0;
      if (scur === no) {
        VR.comp.sel[pos] = 0;
      } else {
        var sdup = ['first', 'second', 'third'].some(function (p) { return p !== pos && (Number(VR.comp.sel[p]) || 0) === no; });
        if (sdup) { vrCompMsg('同じ艇は1着・2着・3着に重複して選べません', 'err'); return; }
        VR.comp.sel[pos] = no;
      }
      vrCompMsg('', '');
      vrRenderComposerRows(cache[VR.comp.jcd] || null);
      vrUpdateComposer();
      return;
    }
    var arr = VR.comp[pos];
    var i = arr.indexOf(no);
    if (i >= 0) arr.splice(i, 1); else arr.push(no);
    arr.sort(function (a, b) { return a - b; });
    btn.classList.toggle('is-on', i < 0);
    btn.setAttribute('aria-pressed', i < 0 ? 'true' : 'false');
    vrCompMsg('', '');
    vrUpdateComposer();
  }
  function vrToggleCompTag(btn) {
    if (!VR.comp) return;
    var tag = btn.getAttribute('data-vr-tag');
    var i = VR.comp.tags.indexOf(tag);
    if (i >= 0) {
      VR.comp.tags.splice(i, 1);
    } else {
      if (VR.comp.tags.length >= VR_MAX_TAGS) { vrCompMsg('定型タグは3個までです', 'err'); return; }
      VR.comp.tags.push(tag);
    }
    vrCompMsg('', '');
    var on = VR.comp.tags.indexOf(tag) >= 0;
    btn.classList.toggle('is-on', on);
    btn.setAttribute('aria-pressed', on ? 'true' : 'false');
  }
  // 「この予想を投稿する」→ まず黒×金の確認モーダル（買い目・点数・定型タグ・最新オッズ見込）を開く。
  // 確定ボタン（#cf-ok）を押すと vrSubmitPostExec が送信し、送信中の連打は disabled＋「投稿中…」でロック。
  function vrSubmitPost() {
    var c = VR.comp;
    if (!c || c.busy || CF.open) return;
    var n = vrComboCount(c);
    if (!n) { vrCompMsg(c.mode === 'box' ? 'ボックスは各BOX 3艇ずつ選んでください（1BOX=6点）' : (c.mode === 'single' ? '1着・2着・3着を選んで「＋ 買い目に追加」してください' : '1着・2着・3着の艇番を選んでください'), 'err'); return; }
    if (n > VR_MAX_COMBOS) { vrCompMsg('12点を超えています（12点まで投稿できます）', 'err'); return; }
    if (!VR.available) { vrCompMsg('現在はプレビュー表示のため投稿できません', 'err'); return; }
    var r = vrCurRoom();
    if (!r) return;
    var gate = vrRaceState(r);
    if (!gate.open) { vrCompMsg('このレースは' + gate.label + 'です（投稿は締切前のみ）', 'err'); vrRenderActions(); return; }
    vrCompMsg('', '');
    var combos = vrComboList(c);
    var d = cache[c.jcd];
    if (d) rtOddsFetch(d, c.rno, false);
    var h = '<div class="cf-race"><b>' + esc(r.ven) + ' ' + r.rno + 'R</b><span>' + esc(r.time) + ' 締切 ・ VIPルーム予想</span></div>';
    h += '<div class="cf-sec cf-sec-cmb"><div class="cf-k">買い目<span>有効 ' + combos.length + '点（' + (c.mode === 'box' ? '3連単ボックス' : (c.mode === 'single' ? '3連単シングル' : '3連単フォーメーション')) + '）</span></div>' + cfCmbsHtml(combos, 24) + '</div>';
    if (c.mode === 'box') {
      var cboxes = vrNormBoxes(c);
      h += '<div class="cf-sec"><div class="cf-k">3連単ボックス（BOX①・BOX②）</div><div class="cf-formrows">' +
        '<span class="cf-formrow"><em>BOX①</em>' + (cboxes[0].length ? cboxes[0].map(function (x) { return '<span class="tb b' + x + '">' + x + '</span>'; }).join('') : '—') + '</span>' +
        '<span class="cf-formrow"><em>BOX②</em>' + (cboxes[1].length ? cboxes[1].map(function (x) { return '<span class="tb b' + x + '">' + x + '</span>'; }).join('') : '—') + '</span>' +
        '</div></div>';
    } else if (c.mode === 'single') {
      h += '<div class="cf-sec"><div class="cf-k">追加済み買い目（3連単シングル）</div><div class="cf-formrows">' +
        c.singles.map(function (s) { return '<span class="cf-formrow"><em>買い目</em>' + pgSingleChipHtml(s) + '</span>'; }).join('') +
        '</div></div>';
    } else {
      h += '<div class="cf-sec"><div class="cf-k">1着 → 2着 → 3着</div><div class="cf-formrows">' +
        '<span class="cf-formrow"><em>1着</em>' + (c.first.length ? c.first.map(function (x) { return '<span class="tb b' + x + '">' + x + '</span>'; }).join('') : '—') + '</span>' +
        '<span class="cf-formrow"><em>2着</em>' + (c.second.length ? c.second.map(function (x) { return '<span class="tb b' + x + '">' + x + '</span>'; }).join('') : '—') + '</span>' +
        '<span class="cf-formrow"><em>3着</em>' + (c.third.length ? c.third.map(function (x) { return '<span class="tb b' + x + '">' + x + '</span>'; }).join('') : '—') + '</span>' +
        '</div></div>';
    }
    h += '<div class="cf-sec"><div class="cf-k">定型タグ</div><div class="cf-tags">' +
      (c.tags.length ? c.tags.map(function (t) { return '<span class="cf-tag">' + esc(t) + '</span>'; }).join('') : '<span class="cf-none">なし</span>') +
      '</div></div>';
    if (d) h += cfOddsHtml(d, c.rno, combos, 1000, true);
    cfOpen({
      kind: 'vr', okLabel: '確定して投稿', busyLabel: '投稿中…',
      title: 'この内容で予想を投稿しますか？',
      bodyHtml: h,
      oddsSpec: d ? { jcd: c.jcd, rno: c.rno, combos: combos, amt: 1000, isRef: true } : null,
      returnEl: document.getElementById('vr-submit'),
      onOk: function (done) { vrSubmitPostExec(done); }
    });
  }
  function vrSubmitPostExec(done) {
    var c = VR.comp;
    if (!c || c.busy) { if (done) done(); return; }
    if (!VR.available) { vrCompMsg('現在はプレビュー表示のため投稿できません', 'err'); if (done) done(); return; }
    c.busy = true;
    vrCompMsg('', '');
    vrUpdateComposer();
    var body = {
      action: 'post', date: VR.date, jcd: c.jcd, rno: c.rno, clientId: rankCid(),
      form: c.mode === 'box'
        ? (function () {
            var bx0 = (c.boxes && c.boxes[0]) ? c.boxes[0].slice() : [];
            var bx1 = (c.boxes && c.boxes[1]) ? c.boxes[1].slice() : [];
            return { mode: 'box', boxes: [bx0, bx1], box: bx0.concat(bx1), first: [], second: [], third: [] };
          })()
        : (c.mode === 'single'
          ? { mode: 'single', singles: c.singles.slice(), first: [], second: [], third: [] }
          : { mode: 'form', first: c.first.slice(), second: c.second.slice(), third: c.third.slice() }),
      tags: c.tags.slice()
    };
    fetch(VR_API, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) })
      .then(function (r) {
        return r.json().then(function (j) { return { ok: r.ok, status: r.status, j: j }; }, function () { return { ok: r.ok, status: r.status, j: {} }; });
      })
      .then(function (res) {
        c.busy = false;
        var j = res.j || {};
        if (!res.ok || j.ok === false) {
          if (j.error === 'already_posted') {
            if (done) done();
            vrCloseComposer();
            showToast(j.message || 'このレースはすでに投稿済みです');
            vrFetch(true);
            return;
          }
          if (j.error === 'nickname_required') {
            if (done) done();
            vrCloseComposer();
            vrOpenComposer();
            return;
          }
          vrCompMsg(j.message || '投稿に失敗しました。時間をおいてお試しください', 'err');
          vrUpdateComposer();
          if (done) done();
          return;
        }
        // 自分のVIP投稿を端末の履歴（pg.vrLog）へ記録（投稿時点のオッズも控える）
        try {
          var myPost = j.post || {};
          var comboList = (myPost.combos && myPost.combos.length) ? myPost.combos : vrComboList(c);
          var snap = vrOddsSnapshot(c.jcd, c.rno, comboList);
          vrLogRecordPost(VR.date, c.jcd, c.rno, {
            id: myPost.id || '', combos: comboList,
            form: myPost.form || (c.mode === 'box' ? null : (c.mode === 'single' ? { mode: 'single', singles: c.singles.slice(), first: [], second: [], third: [] } : { mode: 'form', first: c.first.slice(), second: c.second.slice(), third: c.third.slice() })),
            tags: (myPost.tags || c.tags || []).slice(),
            createdAt: myPost.createdAt || new Date().toISOString()
          }, snap);
          vrLogReconcile();
          pgSave();
          rkRenderVip();
        } catch (eRec) {}
        VR.comp = null;
        vrCloseComposer();
        showToast('予想を投稿しました');
        vrFetch(true);
        if (done) done();
      })
      .catch(function () {
        if (!VR.comp) { if (done) done(); return; }
        VR.comp.busy = false;
        vrCompMsg('通信に失敗しました。もう一度お試しください', 'err');
        vrUpdateComposer();
        if (done) done();
      });
  }
  function vrReact(btn) {
    var type = btn.getAttribute('data-vr-react');
    var postId = btn.getAttribute('data-vr-post');
    var r = vrCurRoom();
    if (!r || !postId || (type !== 'hot' && type !== 'ride')) return;
    if (!VR.available) { showToast('現在はプレビュー表示です'); return; }
    if (btn.getAttribute('aria-pressed') === 'true') {
      showToast(type === 'hot' ? '激アツはすでに押しています' : '乗りますはすでに押しています');
      return;
    }
    var body = { action: 'react', date: VR.date, jcd: r.jcd, rno: r.rno, postId: postId, type: type, clientId: rankCid() };
    fetch(VR_API, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) })
      .then(function (res) {
        return res.json().catch(function () { return {}; }).then(function (j) { return { ok: res.ok, status: res.status, j: j }; });
      })
      .then(function (res) {
        var j = res.j || {};
        if (!res.ok || j.ok === false) { showToast(j.message || 'リアクションに失敗しました'); return; }
        if (postId === VR_ADMIN_ID) {
          if (!VR.data[r.key] || typeof VR.data[r.key] !== 'object') VR.data[r.key] = { date: VR.date, jcd: r.jcd, rno: r.rno, posts: [] };
          if (!VR.data[r.key].admin || typeof VR.data[r.key].admin !== 'object') VR.data[r.key].admin = {};
          var ad = VR.data[r.key].admin;
          if (j.hot != null) ad.hot = j.hot;
          if (j.ride != null) ad.ride = j.ride;
          ad.mineHot = !!j.mineHot;
          ad.mineRide = !!j.mineRide;
          vrRenderList();
          showToast(type === 'hot' ? '管理人公式予想に激アツ！を送りました' : '管理人公式予想に乗ります！を送りました');
          return;
        }
        vrPosts(r.key).forEach(function (p) {
          if (p.id !== postId) return;
          p.hot = (j.hot != null) ? j.hot : p.hot;
          p.ride = (j.ride != null) ? j.ride : p.ride;
          p.mine = { hot: !!j.mineHot, ride: !!j.mineRide };
        });
        vrRenderList();
        showToast(type === 'hot' ? '激アツ！を送りました' : '乗ります！を送りました');
      })
      .catch(function () { showToast('通信に失敗しました。もう一度お試しください'); });
  }
  // VIPルームから該当レースの全場データ（出走表）へジャンプ（戻るピル付き）
  function vrSeeRace() {
    var r = vrCurRoom();
    if (!r) return;
    var savedY = window.pageYOffset || 0;
    var roomKey = VR.cur;
    loadVenue(r.jcd).then(function () {
      selectRace(views.all, r.jcd, r.rno, { tab: 'grid', scroll: false, hash: false });
      activateMain('all', { scroll: false, hash: false });
      writeHash('#race-' + r.jcd + '-' + r.rno);
      scrollToEl(views.all.rnav);
      backNavShow({ tab: 'vip', room: roomKey, scrollY: savedY, hash: '#viproom-' + roomKey, label: 'VIPルームに戻る' });
    }).catch(function () { showToast('レースデータを読み込めませんでした'); });
  }
  // 「この買い目でベット」→ 買い目をバーチャルベットのフォームに呼び出して該当レースのバーチャルベットタブへ
  function vrBetOnPost(btn) {
    if (btn.disabled || (btn.classList && btn.classList.contains('is-locked'))) return;
    var postId = btn.getAttribute('data-vr-bet');
    var r = vrCurRoom();
    if (!r || !postId) return;
    if (!vrRaceState(r).open) { showToast('このレースは受付終了です'); return; }
    var post = vrFindPost(r.key, postId);
    if (!post || !post.form) return;
    var savedY = window.pageYOffset || 0;
    var roomKey = VR.cur;
    loadVenue(r.jcd).then(function () {
      var key = r.jcd + '-' + r.rno;
      var st = pgFormState(key);
      var twoBoxMsg = '';
      if (post.form.mode === 'box') {
        var pboxes = vrNormBoxes(post.form).filter(function (a) { return a.length >= 3; });
        st.mode = 'box';
        st.box = (pboxes[0] || []).slice();
        if (pboxes.length > 1) twoBoxMsg = 'BOX①をセットしました（2セット予想のためBOX②は選択欄から追加してください）';
      } else if (post.form.mode === 'single') {
        st.mode = 'single';
        var sSingles = (post.form.singles && post.form.singles.length) ? post.form.singles.slice() : (post.combos || []).slice();
        st.singles = sSingles.slice(0, PG_SINGLE_MAX);
        st.sel = { first: 0, second: 0, third: 0 };
        twoBoxMsg = 'シングル買い目 ' + st.singles.length + '点をセットしました';
      } else {
        st.mode = 'form';
        st.first = (post.form.first || []).slice();
        st.second = (post.form.second || []).slice();
        st.third = (post.form.third || []).slice();
      }
      selectRace(views.all, r.jcd, r.rno, { tab: 'air', scroll: false, hash: false });
      activateMain('all', { scroll: false, hash: false });
      writeHash('#race-' + r.jcd + '-' + r.rno);
      backNavShow({ tab: 'vip', room: roomKey, scrollY: savedY, hash: '#viproom-' + roomKey, label: 'VIPルームに戻る' });
      var tries = 0;
      (function waitAirbet() {
        var panel = document.querySelector('#all-area .rcard[data-jcd="' + r.jcd + '"][data-r="' + r.rno + '"] .airbet');
        if (panel) {
          scrollToAirbet(panel);
          panel.classList.add('vr-flash');
          setTimeout(function () { panel.classList.remove('vr-flash'); }, 2400);
          showToast(twoBoxMsg || '買い目をバーチャルベットにセットしました');
          return;
        }
        if (tries++ < 40) setTimeout(waitAirbet, 120);
      })();
    }).catch(function () { showToast('レースデータを読み込めませんでした'); });
  }

  // ---------------------------------------------------------------- 戻るピル（おすすめ・無料予想・VIPルームからレースへジャンプした時）
  // レースヘッダーやタブを手動で切り替えたら自動で消す。タップで元のタブ＆元のスクロール位置へ一発で戻る。
  var BACKNAV = { on: false, tab: '', scrollY: 0, hash: '', label: '', room: '' };
  function backNavShow(info) {
    info = info || {};
    BACKNAV = {
      on: true, tab: info.tab || '', scrollY: (info.scrollY != null ? info.scrollY : (window.pageYOffset || 0)),
      hash: info.hash || '', label: info.label || '戻る', room: info.room || ''
    };
    var b = document.getElementById('back-pill');
    if (!b) return;
    var tx = b.querySelector('.bp-tx');
    if (tx) tx.textContent = BACKNAV.label;
    b.setAttribute('aria-label', BACKNAV.label);
    b.removeAttribute('hidden');
  }
  function backNavHide() {
    BACKNAV.on = false;
    var b = document.getElementById('back-pill');
    if (b) b.setAttribute('hidden', '');
  }
  function backNavGo() {
    if (!BACKNAV.on) return;
    var s = BACKNAV;
    backNavHide();
    if (s.tab === 'vip') {
      vrInit();
      if (s.room && vrRoomByKey(s.room)) VR.cur = s.room;
      setMain('vip'); currentMain = 'vip'; vrOnShow();
      writeHash(s.hash || (VR.cur ? '#viproom-' + VR.cur : '#tab-vip'));
    } else if (s.tab === 'pick') {
      activateMain('pick', { scroll: false, hash: false });
      writeHash(s.hash || '#tab-pick');
    } else if (s.tab === 'mae') {
      activateMain('mae', { scroll: false, hash: false });
      writeHash(s.hash || '#tab-mae');
    } else if (s.tab === 'tilt') {
      activateMain('tilt', { scroll: false, hash: false });
      writeHash(s.hash || '#tab-tilt');
    } else if (s.tab === 'evr') {
      activateMain('evr', { scroll: false, hash: false });
      writeHash(s.hash || '#tab-evr');
    } else if (s.tab === 'free') {
      activateMain('free', { scroll: false, hash: false });
      writeHash(s.hash || ('#free-' + ((views.free && views.free.jcd) || firstFreeJcd())));
    }
    // スムーズスクロールを一時的に切って、一発で元のスクロール位置へ戻す
    try {
      var de = document.documentElement;
      var prevSb = de.style.scrollBehavior;
      de.style.scrollBehavior = 'auto';
      window.scrollTo(0, s.scrollY || 0);
      de.style.scrollBehavior = prevSb;
    } catch (e) {}
  }

  // ---------------------------------------------------------------- main tab control
  // 厳選10R（rpill）のうち「現在時刻より後に締切がある最も近いレース」の会場を返す。無ければ null。
  function pillCloseInfo(p, now) {
    var jcd = p.getAttribute('data-jcd');
    if (!jcd) return null;
    var fr = parseInt(p.getAttribute('data-feat-r') || '12', 10) || 12;
    var tEl = p.querySelector('.rp-time');
    var m = raceMinutes(tEl ? tEl.textContent : '');
    if (m === null) return null;
    var date = p.getAttribute('data-date') || '';
    if (date && now.date) {
      if (date < now.date) return null;
      if (date > now.date) m += 1440;
    }
    if (m <= now.mins) return null;
    return { jcd: jcd, rno: fr, mins: m };
  }
  function nearestFreePill(now) {
    now = now || jstNow();
    var best = null;
    pills.forEach(function (p) {
      var info = pillCloseInfo(p, now);
      if (!info) return;
      if (!best || info.mins < best.mins) best = info;
    });
    return best;
  }
  function firstFreeJcd() {
    var b = nearestFreePill();
    if (b) return b.jcd;
    var p = pills.filter(function (x) { return x.getAttribute('data-jcd'); })[0];
    return p ? p.getAttribute('data-jcd') : DEFAULT_JCD;
  }
  function ensureAll() {
    if (views.all && !views.all.jcd) {
      var nd = nearestUpcomingVenue();
      if (nd) {
        setEndedNote('all-ended', false);
        selectRace(views.all, nd.jcd, nd.rno, { scroll: false, hash: false });
      } else {
        setEndedNote('all-ended', DAY.isCurrent !== false);
        selectVenueNearest(views.all, DEFAULT_JCD, { scroll: false, hash: false });
      }
    }
  }
  // 会場タイル／会場リンクからの遷移：直近締切レースへ自動ジャンプ
  function selectVenueNearest(view, jcd, opts) {
    opts = opts || {};
    opts.auto = true;
    selectRace(view, jcd, null, opts);
  }
  // 狙い目ピックアップの対象が「無料予想 10R」タブ（厳選10R＝rpill に載っているレース）かどうか
  function isFreePickRace(jcd, rno) {
    return pills.some(function (p) {
      if (p.getAttribute('data-jcd') !== jcd) return false;
      var fr = parseInt(p.getAttribute('data-feat-r') || '12', 10) || 12;
      return fr === rno;
    });
  }
  function ensureFree() {
    if (views.free && !views.free.jcd) {
      var nb = nearestFreePill();
      setEndedNote('free-ended', !nb && DAY.isCurrent !== false);
      selectRace(views.free, nb ? nb.jcd : firstFreeJcd(), 12, { tab: 'buy', scroll: false });
    }
  }
  function activateMain(name, opts) {
    opts = opts || {};
    if (!opts.keepBack) backNavHide();
    setMain(name);
    currentMain = name;
    if (name === 'free') ensureFree();
    if (name === 'all' && !opts.skipAuto) ensureAll();
    if (name === 'rank') rankOnShow();
    if (name === 'vip') vrOnShow();
    refreshTileTimes();
    if (opts.scroll) {
      var panel = panels.filter(function (p) { return p.getAttribute('data-panel') === name; })[0];
      if (panel) {
        var hdr = document.querySelector('.topbar');
        var hh = (hdr ? hdr.offsetHeight : 0) + barH();
        var y = panel.getBoundingClientRect().top + window.pageYOffset - hh - 4;
        window.scrollTo({ top: Math.max(0, y), behavior: 'smooth' });
      }
    }
    if (opts.hash !== false) {
      if (name === 'free') writeHash('#free-' + ((views.free && views.free.jcd) || firstFreeJcd()));
      else if (name === 'all') writeHash((views.all && views.all.jcd) ? '#race-' + views.all.jcd + '-' + views.all.rno : '#tab-all');
      else if (name === 'vip') writeHash(VR.cur ? '#viproom-' + VR.cur : '#tab-vip');
      else writeHash('#tab-' + name);
    }
    scheduleRcSticky();
  }

  // ---------------------------------------------------------------- events
  mainTabs.forEach(function (b) {
    b.addEventListener('click', function () {
      activateMain(b.getAttribute('data-maintab'), { scroll: true });
    });
  });

  pills.forEach(function (p) {
    p.addEventListener('click', function () {
      var wasFree = (currentMain === 'free');
      var savedY = window.pageYOffset || 0;
      var savedHash = location.hash || '';
      if (currentMain !== 'free') activateMain('free', { scroll: false, hash: false });
      freeSubSet('free');
      selectRace(views.free, p.getAttribute('data-jcd'), 12, { tab: 'buy', scroll: true });
      if (wasFree) backNavShow({ tab: 'free', scrollY: savedY, hash: savedHash || ('#free-' + p.getAttribute('data-jcd')), label: '無料予想に戻る' });
    });
  });

  tiles.forEach(function (t) {
    if (t.classList.contains('is-off')) return;
    t.addEventListener('click', function () {
      var jcd = t.getAttribute('data-jcd');
      if (currentMain !== 'all') activateMain('all', { scroll: false, hash: false });
      selectVenueNearest(views.all, jcd, { scroll: true });
    });
  });

  ['all', 'free'].forEach(function (k) {
    var v = views[k];
    if (!v) return;
    if (v.r12) {
      v.r12.addEventListener('click', function (e) {
        var b = e.target.closest ? e.target.closest('.r12b[data-r]') : null;
        if (!b || !v.jcd) return;
        var rno = parseInt(b.getAttribute('data-r'), 10);
        var d = cache[v.jcd];
        var isFeat = d && d.feat && d.feat.r === rno;
        selectRace(v, v.jcd, rno, { tab: isFeat ? 'buy' : 'grid' });
      });
    }
    if (v.retry) {
      v.retry.addEventListener('click', function () {
        if (!v.jcd) return;
        selectRace(v, v.jcd, v.rno || 12, {});
      });
    }
  });

  // ---------------------------------------------------------------- 開催日切替（前日 確定結果 ｜ 本日開催）
  //  別ページ（index.html ⇄ {date}.html）へ移るが、タップした時のタブ・スクロール位置・選択中のレースを
  //  sessionStorage で引き継ぎ、遷移先でそのまま復元する（いちいち一番上へ戻らない）。
  var DS_KEY = 'pg_dayswitch_v1';
  function daySwitchState() {
    var st = { v: 1, tab: currentMain || 'all', y: Math.round(window.pageYOffset || document.documentElement.scrollTop || 0) };
    if (st.tab === 'all') { st.jcd = views.all.jcd || ''; st.rno = views.all.rno || 0; st.sub = views.all.tab || ''; }
    if (st.tab === 'free') { st.jcd = views.free.jcd || ''; st.sub = views.free.tab || ''; }
    if (st.tab === 'vip') { st.room = VR.cur || ''; }
    if (st.tab === 'pick') { st.sort = RR.sort; st.filter = RR.filter; }
    return st;
  }
  // Cloudflare Pages は /xxx.html を 308 → /xxx に転送する（往復1回ぶん遅れる）。
  // pages.dev では最初から直リンク（拡張子なし・index は ./）へ飛ばす。他ホストでは従来どおり。
  function daySwitchHref(href) {
    var h = String(href || '');
    try {
      if (/\.pages\.dev$/i.test(location.hostname)) {
        if (h === './index.html' || h === 'index.html') return './';
        h = h.replace(/\.html(?=$|[?#])/, '');
      }
    } catch (e) { /* ignore */ }
    return h;
  }
  function daySwitchGo(href, date) {
    try {
      var st = daySwitchState();
      st.date = String(date || '');
      st.href = String(href || '');
      sessionStorage.setItem(DS_KEY, JSON.stringify(st));
    } catch (e) { /* ignore */ }
    var h = daySwitchHref(href);
    if (h) location.href = h;
  }
  // 開催日ピッカー（2026-12-27 夜〜）: 「過去の結果を見る（全◯日）▾」ボタンでパネルを開閉する。
  function dsPastEls() {
    return { p: document.getElementById('ds-past-panel'), b: document.getElementById('ds-past-btn') };
  }
  function dsPastClose() {
    var e = dsPastEls();
    if (!e.p) return;
    e.p.hidden = true;
    if (e.b) e.b.setAttribute('aria-expanded', 'false');
  }
  function dsPastToggle() {
    var e = dsPastEls();
    if (!e.p || !e.b) return;
    var open = e.p.hidden;
    e.p.hidden = !open;
    e.b.setAttribute('aria-expanded', open ? 'true' : 'false');
    if (open) {
      try { e.p.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); } catch (err) { /* ignore */ }
    }
  }
  function daySwitchRestore() {
    var st = null;
    try {
      var raw = sessionStorage.getItem(DS_KEY);
      if (!raw) return false;
      sessionStorage.removeItem(DS_KEY);
      st = JSON.parse(raw);
    } catch (e) { return false; }
    if (!st || st.v !== 1 || String(st.date) !== String(DAY.date)) return false;
    return applyViewState(st);
  }
  // 保存したタブ・選択レース・スクロール位置を復元（開催日切替と1タップ更新で共用）
  function applyViewState(st) {
    var tab = st.tab || 'all';
    if (tab === 'all') {
      setMain('all'); currentMain = 'all';
      var okVenue = st.jcd && document.querySelector('.vtile.is-held[data-jcd="' + st.jcd + '"]');
      if (okVenue) {
        if (st.rno >= 1 && st.rno <= 12) selectRace(views.all, st.jcd, st.rno, { scroll: false, hash: false, tab: st.sub || undefined });
        else selectVenueNearest(views.all, st.jcd, { scroll: false, hash: false });
      } else {
        selectVenueNearest(views.all, DEFAULT_JCD, { scroll: false, hash: false });
      }
    } else if (tab === 'free') {
      setMain('free'); currentMain = 'free'; freeSubSet('free');
      var okf = st.jcd && document.querySelector('#panel-free .rpill[data-jcd="' + st.jcd + '"]');
      selectRace(views.free, okf ? st.jcd : firstFreeJcd(), 12, { tab: st.sub || 'buy', scroll: false, hash: false });
    } else if (tab === 'vip') {
      setMain('vip'); currentMain = 'vip';
      vrInit();
      if (st.room && vrRoomByKey(st.room)) VR.cur = st.room;
      vrOnShow();
    } else if (tab === 'rank') { setMain('rank'); currentMain = 'rank'; rankOnShow(); }
    else if (tab === 'evr' || tab === 'mae' || tab === 'tilt') {
      // 2026-12-27 深夜: 緊急妙味R／緊急前付R／緊急チルトR タブからの日付切替でも表示先が消えないように（過去日アーカイブでは全場データへ）
      if (DAY && DAY.isCurrent === false) { setMain('all'); currentMain = 'all'; ensureAll(); }
      else { setMain(tab); currentMain = tab; }
    }
    else if (tab === 'pick') {
      setMain('pick'); currentMain = 'pick';
      if (st.sort) RR.sort = st.sort === 'time' ? 'time' : 'score';
      RR.filter = (st.filter === 'katai' || st.filter === 'haran') ? st.filter : 'all';
      pkSubSet(RR.filter);   // サブタブ側も同じ絞り込みに揃える
      rrApply();
    }
    // スクロール位置の復元（レースデータの非同期読み込みで高さが変わるので、少しの間くり返し合わせる）
    // ※ html{scroll-behavior:smooth} のままだと scrollTo が毎回アニメーションしてガクつくため、復元中だけ auto にする
    var y = Math.max(0, Math.round(Number(st.y) || 0));
    var rootEl = document.documentElement;
    var prevSB = rootEl.style.scrollBehavior;
    rootEl.style.scrollBehavior = 'auto';
    var doScroll = function () { try { window.scrollTo(0, y); } catch (e) { /* ignore */ } };
    var tries = 0, lastH = -1;
    requestAnimationFrame(doScroll);
    var timer = setInterval(function () {
      var h = rootEl.scrollHeight;
      doScroll();
      tries++;
      // 目標位置に届き、ページ高さも落ち着いたら早めに終了（最長12回≒1秒）
      if (tries >= 12 || (tries >= 4 && Math.abs((window.pageYOffset || 0) - y) <= 1 && h === lastH)) {
        clearInterval(timer);
        rootEl.style.scrollBehavior = prevSB;
      }
      lastH = h;
    }, 80);
    return true;
  }


  // ---------------------------------------------------------------- 丸いペガサスバッジ 1タップ最新更新
  //  固定トップバーの丸いロゴ（.brand）とヒーロー右上の金箔スタンプ（.hero-seal）をタップすると、
  //  いまのタブ・選択レース・スクロール位置を sessionStorage に保存し、キャッシュを回避して
  //  （同じパス名のまま ?_r= を付けて）最新の HTML/CSS/JS とデータを取り直す。
  //  ホーム画面に追加した iPhone の WebClip でも確実に最新化される。
  var REFRESH_KEY = 'pg_refresh_state_v1';
  var _refreshBusy = false;
  function refreshToast(msg, spinning) {
    var el = document.getElementById('rfr-toast');
    if (!el) {
      el = document.createElement('div');
      el.id = 'rfr-toast';
      el.className = 'rfr-toast';
      el.setAttribute('role', 'status');
      el.setAttribute('aria-live', 'polite');
      document.body.appendChild(el);
    }
    el.innerHTML = ic('refresh') + '<span>' + esc(msg) + '</span>';
    el.classList.toggle('is-spin', !!spinning);
    el.classList.add('is-on');
    clearTimeout(refreshToast._t);
    refreshToast._t = setTimeout(function () { el.classList.remove('is-on'); }, spinning ? 1200 : 2000);
  }
  function refreshStateSave() {
    try {
      var st = daySwitchState();
      st.v = 1;
      st.date = String(DAY.date || '');
      sessionStorage.setItem(REFRESH_KEY, JSON.stringify(st));
    } catch (e) { /* ignore */ }
  }
  function refreshStateRestore() {
    var st = null;
    try {
      var raw = sessionStorage.getItem(REFRESH_KEY);
      if (!raw) return false;
      sessionStorage.removeItem(REFRESH_KEY);
      st = JSON.parse(raw);
    } catch (e) { return false; }
    if (!st || st.v !== 1) return false;
    if (st.date && DAY && DAY.date && String(st.date) !== String(DAY.date)) return false;
    return applyViewState(st);
  }
  function refreshNow() {
    if (_refreshBusy) return;
    _refreshBusy = true;
    // アイコンがクルッと1回転するフィードバック
    [document.querySelector('.hero-seal'), document.querySelector('.brand')].forEach(function (el) {
      if (!el) return;
      el.classList.remove('is-refresh-spin');
      void el.offsetWidth;
      el.classList.add('is-refresh-spin');
    });
    refreshToast('最新データに更新します…', true);
    refreshStateSave();
    // トーストと1回転を見せてから、同じパス名（index／前日アーカイブ）のままキャッシュ回避 URL で再読込
    setTimeout(function () {
      try {
        var u = new URL(location.href);
        u.searchParams.set('_r', String(Date.now()));
        var next = u.pathname + u.search + u.hash;
        if (next === location.pathname + location.search + location.hash) { location.reload(); return; }
        location.replace(next);
      } catch (e) {
        location.reload();
      }
    }, 560);
  }
  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Enter' && e.key !== ' ' && e.key !== 'Spacebar') return;
    var t = e.target;
    if (t && t.classList && t.classList.contains('hero-seal')) { e.preventDefault(); refreshNow(); }
  });

  // ---------------------------------------------------------------- バーチャルベット（air）タブへのスクロール位置
  //  stickyトップバー＋メインタブ＋レース固定バー＋サブタブ行（全場データ）のすぐ下に白銀プレート（.airbet先頭）が
  //  隠れず全部見える位置で止まるよう、固定要素の合計高さを引いて算出する。
  function airbetScrollY(panel) {
    if (!panel) return 0;
    var card = panel.closest ? panel.closest('.rcard') : null;
    var topbar = document.querySelector('.topbar');
    var mb = document.querySelector('.mtab-bar');
    var isAll = !!(card && card.getAttribute('data-view') === 'all');
    var sg = card ? card.querySelector('.sgrid') : null;
    var rcsbH = 42;
    try {
      var rv = getComputedStyle(document.documentElement).getPropertyValue('--rcsb-h') || '';
      rcsbH = parseFloat(rv) || 42;
    } catch (er) {}
    var stack = (topbar ? topbar.offsetHeight : 0) + archH() + (mb ? mb.offsetHeight : 0) + rcsbH + 2 + (isAll && sg ? sg.offsetHeight : 0);
    var y = panel.getBoundingClientRect().top + (window.pageYOffset || window.scrollY || 0) - stack - 8;
    return Math.max(0, y);
  }
  function scrollToAirbet(panel) {
    if (!panel) return;
    var y = airbetScrollY(panel);
    try { window.scrollTo({ top: y, behavior: 'smooth' }); } catch (er) { window.scrollTo(0, y); }
  }

  // ---------------------------------------------------------------- レースカード先頭のスリム固定バー表示制御（重複解消）
  //  元の大きいヘッダー（.rc-head）が固定ヘッダーの下に見えている間は隠し、
  //  .rc-head が固定バーの下に隠れたときだけ is-stuck を付けて固定表示する。
  //  2026-12-26: 全場データのサブタブ（.sgrid）もスリム固定バーの直下に sticky 追従（位置はCSS、is-stuck は見た目用）。
  var _rcStickyRaf = 0;
  function updateRcSticky() {
    _rcStickyRaf = 0;
    var tb = document.querySelector('.topbar');
    var mb = document.querySelector('.mtab-bar');
    var cutoff = (tb ? tb.offsetHeight : 0) + archH() + (mb ? mb.offsetHeight : 0);
    Array.prototype.forEach.call(document.querySelectorAll('.rcard'), function (card) {
      var head = card.querySelector('.rc-head');
      var sb = card.querySelector('.rc-stickybar');
      if (!head || !sb) return;
      var sg = card.querySelector('.sgrid');
      var sgOn = !!sg && card.getAttribute('data-view') === 'all';
      var cr = card.getBoundingClientRect();
      var hr = head.getBoundingClientRect();
      var visible = cr.width > 0 && cr.height > 0 && !(card.closest && card.closest('[hidden]'));
      var sbH = sb.offsetHeight || 42;
      if (sbH && sb._h !== sbH) { document.documentElement.style.setProperty('--rcsb-h', sbH + 'px'); sb._h = sbH; }
      var sgReserve = sgOn ? 58 : 0;   // 固定バー42＋余白4＋サブタブ約46〜54（固定時高さでぶれないよう固定値）
      var stuck = visible && hr.height > 0 && hr.bottom <= cutoff + 1 && cr.bottom > cutoff + sbH + sgReserve + 6;
      if (sb.classList.contains('is-stuck') !== stuck) sb.classList.toggle('is-stuck', stuck);
      if (stuck) {
        var cs = getComputedStyle(card);
        var bl = parseFloat(cs.borderLeftWidth) || 0, br = parseFloat(cs.borderRightWidth) || 0;
        var pl = parseFloat(cs.paddingLeft) || 0, pr = parseFloat(cs.paddingRight) || 0;
        var left = Math.round(cr.left + bl + pl), w = Math.round(cr.width - bl - br - pl - pr);
        if (sb._l !== left) { sb.style.left = left + 'px'; sb._l = left; }
        if (sb._w !== w) { sb.style.width = w + 'px'; sb._w = w; }
      }
      if (sg) {
        // .sgrid は CSS position:sticky（top = topbar + mtabbar + 固定バー高 + 4px）。ここでは見た目(is-stuck)だけ切替。
        var sgStuck = false;
        if (sgOn && visible) {
          var sr = sg.getBoundingClientRect();
          var sgTop = cutoff + sbH + 2;
          var sgH = sg.offsetHeight || 46;
          sgStuck = sr.top <= sgTop + 1 && cr.bottom > cutoff + sbH + sgH + 4 + 6;
        }
        if (sg.classList.contains('is-stuck') !== sgStuck) sg.classList.toggle('is-stuck', sgStuck);
      }
    });
  }
  function scheduleRcSticky() {
    if (_rcStickyRaf) return;
    _rcStickyRaf = requestAnimationFrame(updateRcSticky);
  }
  window.addEventListener('scroll', scheduleRcSticky, { passive: true });
  window.addEventListener('resize', scheduleRcSticky);
  window.addEventListener('resize', function () { try { fitVipLeftText(); } catch (e) {} });

  document.addEventListener('click', function (e) {
    // ---- 丸いペガサスバッジ（固定トップバーのロゴ／ヒーロー右上の金箔スタンプ）: 1タップで最新データに更新
    var rfrHit = e.target.closest ? e.target.closest('.brand, .hero-seal, .rfr-tag-hero') : null;
    if (rfrHit) { e.preventDefault(); refreshNow(); return; }
    // ---- 開催日ピッカー（左=最新開催日ボタン／右=過去の結果を見る → パネル）: スクロール位置・タブを保ったまま切り替え
    var dsPastBtn = e.target.closest ? e.target.closest('#ds-past-btn') : null;
    if (dsPastBtn) {
      e.preventDefault();
      dsPastToggle();
      return;
    }
    if (e.target.closest && e.target.closest('#ds-past-close')) {
      e.preventDefault();
      dsPastClose();
      return;
    }
    var dsPill = e.target.closest ? e.target.closest('#day-switch a.ds-pill[href], #ds-past-panel a.ds-opt[href], #archbar a.archbar-back[href]') : null;
    if (dsPill) {
      e.preventDefault();
      daySwitchGo(dsPill.getAttribute('href'), dsPill.getAttribute('data-date'));
      return;
    }
    // パネルの外側をタップしたら閉じる（他の操作はそのまま通す）
    var dsEls = dsPastEls();
    if (dsEls.p && !dsEls.p.hidden && !(e.target.closest && (e.target.closest('#ds-past-panel') || e.target.closest('#ds-past-btn')))) {
      dsPastClose();
    }
    // ---- VIPルーム（おすすめ6レース・みんなの予想投稿）
    var vrGoRoom = e.target.closest ? e.target.closest('[data-goto-vip-room]') : null;
    if (vrGoRoom) {
      e.preventDefault();
      var vrk = String(vrGoRoom.getAttribute('data-goto-vip-room') || '');
      vrInit();
      if (vrRoomByKey(vrk)) {
        VR.cur = vrk;
        activateMain('vip', { scroll: true });
        vrRender();
        if (VR.available) vrFetch(false);
        writeHash('#viproom-' + vrk);
      } else {
        activateMain('vip', { scroll: true });
      }
      return;
    }
    var vrGo = e.target.closest ? e.target.closest('[data-goto-vip]') : null;
    if (vrGo) {
      e.preventDefault();
      activateMain('vip', { scroll: true });
      return;
    }
    var rrSort = e.target.closest ? e.target.closest('.rr-seg-btn[data-rr-sort]') : null;
    if (rrSort) { RR.sort = rrSort.getAttribute('data-rr-sort') === 'time' ? 'time' : 'score'; rrApply(); return; }
    var rrFilt = e.target.closest ? e.target.closest('.rr-filt-btn[data-rr-filter]') : null;
    if (rrFilt) {
      var rrf = rrFilt.getAttribute('data-rr-filter') || 'all';
      RR.filter = (rrf === 'katai' || rrf === 'haran') ? rrf : 'all';
      rrApply();
      if (PKSUB !== RR.filter) pkSubSet(RR.filter);   // サブタブ側の絞り込みも同期
      return;
    }
    var pksBtn = e.target.closest ? e.target.closest('.pksub-btn[data-pksub]') : null;
    if (pksBtn) { pkSubSet(pksBtn.getAttribute('data-pksub')); return; }
    var evrBanner = e.target.closest ? e.target.closest('#evr-banner[data-evr-banner]') : null;
    if (evrBanner) { activateMain('evr', { scroll: true }); return; }
    var vrRoomBtn = e.target.closest ? e.target.closest('.vr-room[data-vr-room]') : null;
    if (vrRoomBtn) { vrSelectRoom(vrRoomBtn.getAttribute('data-vr-room')); return; }
    if (e.target.closest && e.target.closest('#vr-post-go')) { vrOpenComposer(); return; }
    if (e.target.closest && e.target.closest('#vr-see-race')) { vrSeeRace(); return; }
    if (e.target.closest && e.target.closest('#back-pill')) { backNavGo(); return; }
    if (e.target.closest && e.target.closest('#vr-refresh')) { vrFetch(true); return; }
    if (e.target.closest && e.target.closest('#vr-pop-close')) { vrCloseComposer(); return; }
    if (e.target.id === 'vr-mask') { vrCloseComposer(); return; }
    if (e.target.closest && e.target.closest('#vr-single-add')) { vrAddSingle(); return; }
    var vrSdel = e.target.closest ? e.target.closest('.vr-sdel[data-vr-combo]') : null;
    if (vrSdel) { vrDelSingle(vrSdel); return; }
    var vrSc = e.target.closest ? e.target.closest('.vr-sclear') : null;
    if (vrSc) { vrClearSingle(); return; }
    var vrTb = e.target.closest ? e.target.closest('.vr-tb[data-vr-pos]') : null;
    if (vrTb) { vrToggleCompBoat(vrTb); return; }
    var vrTagB = e.target.closest ? e.target.closest('.vr-tagbtn[data-vr-tag]') : null;
    if (vrTagB) { vrToggleCompTag(vrTagB); return; }
    if (e.target.closest && e.target.closest('#vr-submit')) { vrSubmitPost(); return; }
    var vrRe = e.target.closest ? e.target.closest('.vr-react[data-vr-react]') : null;
    if (vrRe) { vrReact(vrRe); return; }
    var vrBet = e.target.closest ? e.target.closest('.vr-bet[data-vr-bet]') : null;
    if (vrBet) { vrBetOnPost(vrBet); return; }
    var fsubBtn = e.target.closest ? e.target.closest('.fsub-btn[data-fsub]') : null;
    if (fsubBtn) { e.preventDefault(); freeSubSet(fsubBtn.getAttribute('data-fsub')); return; }
    var glBtn = e.target.closest ? e.target.closest('[data-gloss]') : null;
    if (glBtn) { e.preventDefault(); glossOpen(glBtn.getAttribute('data-gloss'), glBtn); return; }
    if (e.target.closest && e.target.closest('#gl-close')) { glossClose(); return; }
    if (e.target.id === 'gl-mask') { glossClose(); return; }
    if (e.target.closest && e.target.closest('#vip-guide-close')) { vipGuideClose(); return; }
    if (e.target.id === 'vip-guide-mask') { vipGuideClose(); return; }
    if (e.target.closest && (e.target.closest('#nick-gate-close') || e.target.closest('#nick-gate-cancel'))) { pgNickGateClose(); return; }
    if (e.target.id === 'nick-gate-mask') { pgNickGateClose(); return; }
    // ---- 確認モーダル（確定してベット／投稿・キャンセル・×・背景）
    if (e.target.closest && e.target.closest('#cf-ok')) { cfConfirm(); return; }
    if (e.target.closest && (e.target.closest('#cf-cancel') || e.target.closest('#cf-close'))) { cfClose(); return; }
    if (e.target.id === 'cf-mask') { cfClose(); return; }
    // ---- ご意見・バグ報告（匿名β版フィードバック）
    if (e.target.closest && e.target.closest('#fb-open')) { e.preventDefault(); fbOpen(); return; }
    if (e.target.closest && (e.target.closest('#fb-close') || e.target.closest('#fb-cancel'))) { e.preventDefault(); fbClose(); return; }
    if (e.target.id === 'fb-mask') { fbClose(); return; }
    var fbTypeBtn = e.target.closest ? e.target.closest('.fb-type-b[data-fb-type]') : null;
    if (fbTypeBtn) { e.preventDefault(); fbSetType(fbTypeBtn.getAttribute('data-fb-type')); return; }
    if (e.target.closest && e.target.closest('#fb-send')) { e.preventDefault(); fbSend(); return; }
    // ---- バーチャルベット: 買い方切替（フォーメーション｜ボックス）
    var abModeBtn = e.target.closest ? e.target.closest('.ab-mode-b[data-ab-mode]') : null;
    if (abModeBtn) { e.preventDefault(); pgSwitchMode(abModeBtn); return; }
    // ---- VIPルーム予想投稿: 買い方切替・全選択（全・全・全）
    var vrModeBtn = e.target.closest ? e.target.closest('.vr-mode-b[data-vr-mode]') : null;
    if (vrModeBtn) { e.preventDefault(); vrSwitchMode(vrModeBtn); return; }
    var vrAllCol = e.target.closest ? e.target.closest('.vr-allb[data-vr-all]') : null;
    if (vrAllCol) { e.preventDefault(); vrToggleAllCol(vrAllCol.getAttribute('data-vr-all')); return; }
    var vrClearB = e.target.closest ? e.target.closest('[data-vr-clearbox]') : null;
    if (vrClearB) { e.preventDefault(); vrClearBox(parseInt(vrClearB.getAttribute('data-vr-clearbox'), 10) || 0); return; }
    // ---- リアルタイム公式オッズ: 上位人気10位の開閉／買い目に追加
    var p10Tog = e.target.closest ? e.target.closest('.rt-p10-btn') : null;
    if (p10Tog) { e.preventDefault(); rtPop10Toggle(p10Tog); return; }
    var p10Add = e.target.closest ? e.target.closest('.rt-p10-row[data-p10-add]') : null;
    if (p10Add) { e.preventDefault(); rtPop10Add(p10Add); return; }
    // ---- リアルタイム公式オッズ: 最新オッズに更新（60秒経過で再取得可）
    var rtBtn = e.target.closest ? e.target.closest('.rt-refresh') : null;
    if (rtBtn) {
      e.preventDefault();
      if (rtBtn.disabled) return;
      var rtBox = rtBtn.closest('.rt-odds');
      if (rtBox) {
        var rtD = cache[rtBox.getAttribute('data-jcd')];
        var rtR = parseInt(rtBox.getAttribute('data-rno'), 10) || 0;
        if (rtD && rtR) rtOddsFetch(rtD, rtR, true);
      }
      return;
    }
    if (e.target.closest && e.target.closest('#vip-nick-edit')) {
      var vnf = document.getElementById('vip-nick-form');
      var vnb = document.getElementById('vip-nick-edit');
      if (vnf) {
        var willOpen = vnf.hasAttribute('hidden');
        if (willOpen) vnf.removeAttribute('hidden'); else vnf.setAttribute('hidden', '');
        if (vnb) vnb.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
        if (willOpen) { var vni = document.getElementById('vip-nick-input'); if (vni) { vni.value = rankNick(); try { vni.focus(); } catch (er) {} } }
        rankSetMsg('vip-nick-msg', '', '');
      }
      return;
    }
    var rkBoardBtn = e.target.closest ? e.target.closest('.rk-board-btn[data-rk-board]') : null;
    if (rkBoardBtn) {
      RANK.board = rkBoardBtn.getAttribute('data-rk-board') === 'cum' ? 'cum' : 'week';
      rankRenderAll();
      return;
    }
    var rkWeekBtn = e.target.closest ? e.target.closest('.rk-seg-btn[data-rk-week]') : null;
    if (rkWeekBtn) {
      RANK.view = rkWeekBtn.getAttribute('data-rk-week') === 'prev' ? 'prev' : 'cur';
      RANK.board = 'week';
      rankRenderAll();
      return;
    }
    var rkSubBtn = e.target.closest ? e.target.closest('.rk-subtab[data-rk-view]') : null;
    if (rkSubBtn) { rankSetSub(rkSubBtn.getAttribute('data-rk-view')); return; }
    // 2026-12-29: ランキング検索のクリアボタン
    if (e.target.closest && e.target.closest('#rank-search-clear')) {
      RANK.q = '';
      var rsInp = document.getElementById('rank-search-input');
      if (rsInp) { rsInp.value = ''; try { rsInp.focus(); } catch (ers) {} }
      rankRenderAll();
      return;
    }
    if (e.target.closest && (e.target.closest('#vip-go-bets') || e.target.closest('#vip-mini-rank'))) {
      rankSetSub('rank');
      activateMain('rank', { scroll: true });
      return;
    }
    // ---- VIPカード右上の金色ICチップ＝「🏆 ランキング確認」ボタン（収支・順位の週間ランキングへ）
    var vcChipRank = e.target.closest ? e.target.closest('#vc-chip-rank') : null;
    if (vcChipRank) {
      var rkpEl = document.getElementById('panel-rank');
      var alreadyRankView = (currentMain === 'rank' && RANK.sub === 'rank' && rkpEl && !rkpEl.hidden);
      if (RANK.board !== 'week') { RANK.board = 'week'; rankRenderAll(); }
      rankSetSub('rank');
      if (alreadyRankView) {
        var rbT = document.getElementById('rank-view-board') || document.getElementById('rank-list');
        if (rbT) {
          var hdrT = document.querySelector('.topbar');
          var offT = (hdrT ? hdrT.offsetHeight : 0) + barH() + 4;
          var yT = Math.max(0, rbT.getBoundingClientRect().top + (window.pageYOffset || window.scrollY || 0) - offT);
          try { window.scrollTo({ top: yT, behavior: 'smooth' }); } catch (errT) { window.scrollTo(0, yT); }
        }
      } else {
        activateMain('rank', { scroll: true });
      }
      return;
    }
    if (e.target.closest && e.target.closest('#vip-mini-guide')) { vipGuideOpen(); return; }
    // ---- 進入コース切替（折りたたみバーの開閉）
    var cswTg = e.target.closest ? e.target.closest('[data-csw-toggle]') : null;
    if (cswTg) { cswToggle(cswTg); return; }
    // ---- <svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M12 21.2c3.3 0 5.5-2.5 5.5-5.7 0-2.4-1.5-4-3-5.4-.6 1-1.3 1.7-2.2 2.1.2-2.6-.6-5.2-2.3-7.8-1 2.8-3.4 4.4-3.4 7.6 0 4.6 2.1 9.2 5.4 9.2z"/></svg> 緊急・前付R: 枠別データで見る／バーチャルベット
    var maeGoBtn = e.target.closest ? e.target.closest('.mae-gobtn[data-mae-go]') : null;
    if (maeGoBtn) { e.preventDefault(); maeGo(maeGoBtn, 'kimarite'); return; }
    var maeBetBtn = e.target.closest ? e.target.closest('.mae-betbtn[data-mae-bet]') : null;
    if (maeBetBtn) { e.preventDefault(); maeGo(maeBetBtn, 'air'); return; }
    // ---- <svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M12 21.2c3.3 0 5.5-2.5 5.5-5.7 0-2.4-1.5-4-3-5.4-.6 1-1.3 1.7-2.2 2.1.2-2.6-.6-5.2-2.3-7.8-1 2.8-3.4 4.4-3.4 7.6 0 4.6 2.1 9.2 5.4 9.2z"/></svg> 緊急・前付R 青テロップ「今すぐ見る」
    if (e.target.closest && e.target.closest('#mae-banner')) { activateMain('mae', { scroll: true }); return; }
    // ---- 🟢 緊急・チルトR: 緑テロップ／枠別データで見る／バーチャルベット／履歴折りたたみ
    if (e.target.closest && e.target.closest('#tilt-banner')) { activateMain('tilt', { scroll: true }); return; }
    var tiltGoBtn = e.target.closest ? e.target.closest('.tilt-gobtn[data-tilt-go]') : null;
    if (tiltGoBtn) { e.preventDefault(); tiltGo(tiltGoBtn, 'kimarite'); return; }
    var tiltBetBtn = e.target.closest ? e.target.closest('.tilt-betbtn[data-tilt-bet]') : null;
    if (tiltBetBtn) { e.preventDefault(); tiltGo(tiltBetBtn, 'air'); return; }
    var tiltHistBtn = e.target.closest ? e.target.closest('[data-tilt-hist-toggle]') : null;
    if (tiltHistBtn) {
      e.preventDefault();
      var tiltHistPanel = document.getElementById('tilt-hist-panel');
      if (!tiltHistPanel) return;
      var tiltHistWillOpen = tiltHistPanel.hasAttribute('hidden');
      if (tiltHistWillOpen) tiltHistPanel.removeAttribute('hidden'); else tiltHistPanel.setAttribute('hidden', '');
      tiltHistBtn.setAttribute('aria-expanded', tiltHistWillOpen ? 'true' : 'false');
      tiltHistBtn.classList.toggle('is-open', tiltHistWillOpen);
      tiltHistOpen = tiltHistWillOpen;
      return;
    }
    // ---- ヒーロー「直近のレースで今すぐバーチャルベット →」
    if (e.target.closest && e.target.closest('#hv-go')) { e.preventDefault(); heroVbetGo(); return; }
    // ---- ヒーロー「💳 VIPカード・名前登録 / 収支 →」→ 収支・順位タブのVIPカードへ
    if (e.target.closest && e.target.closest('#hv-vip')) { e.preventDefault(); goRankVipCard(); return; }
    // ---- 緊急・妙味レース: 全場データで見る → / この買い目でバーチャルベット
    var evrGo = e.target.closest ? e.target.closest('.evr-gobtn[data-evr-go]') : null;
    if (evrGo) {
      e.preventDefault();
      var egp = String(evrGo.getAttribute('data-evr-go') || '').split('-');
      var egj = egp[0] || '';
      var egr = parseInt(egp[1], 10) || 0;
      if (!egj || !egr) return;
      var evrSavedY = window.pageYOffset || 0;
      activateMain('all', { scroll: false, hash: false, skipAuto: true });
      selectRace(views.all, egj, egr, { scroll: true });
      backNavShow({ tab: 'pick', scrollY: evrSavedY, hash: '#tab-pick', label: 'ピックアップに戻る' });
      return;
    }
    // ---- 緊急・妙味レース: 本日の履歴・確定結果の折りたたみ（📂 ▾）
    var evrHistBtn = e.target.closest ? e.target.closest('[data-evr-hist-toggle]') : null;
    if (evrHistBtn) {
      e.preventDefault();
      var evrHistPanel = document.getElementById('evr-hist-panel');
      if (!evrHistPanel) return;
      var evrHistWillOpen = evrHistPanel.hasAttribute('hidden');
      if (evrHistWillOpen) evrHistPanel.removeAttribute('hidden'); else evrHistPanel.setAttribute('hidden', '');
      evrHistBtn.setAttribute('aria-expanded', evrHistWillOpen ? 'true' : 'false');
      evrHistBtn.classList.toggle('is-open', evrHistWillOpen);
      evrHistOpen = evrHistWillOpen;
      return;
    }
    // ---- 緊急・前付レース: 本日の履歴・確定結果の折りたたみ（前付Rも妙味Rと同じ方式）
    var maeHistBtn = e.target.closest ? e.target.closest('[data-mae-hist-toggle]') : null;
    if (maeHistBtn) {
      e.preventDefault();
      var maeHistPanel = document.getElementById('mae-hist-panel');
      if (!maeHistPanel) return;
      var maeHistWillOpen = maeHistPanel.hasAttribute('hidden');
      if (maeHistWillOpen) maeHistPanel.removeAttribute('hidden'); else maeHistPanel.setAttribute('hidden', '');
      maeHistBtn.setAttribute('aria-expanded', maeHistWillOpen ? 'true' : 'false');
      maeHistBtn.classList.toggle('is-open', maeHistWillOpen);
      maeHistOpen = maeHistWillOpen;
      return;
    }
    var evrBetBtn = e.target.closest ? e.target.closest('.evr-betbtn[data-evr-bet], .evr-hon-i[data-evr-bet], .evr-miyo-i[data-evr-bet]') : null;
    if (evrBetBtn) {
      e.preventDefault();
      if (evrBetBtn.disabled) return;
      evrBetOnCard(evrBetBtn);
      return;
    }
    var pkBtn = e.target.closest ? e.target.closest('.pk-item[data-pick-jcd], .rr-item[data-pick-jcd]') : null;
    if (pkBtn) {
      e.preventDefault();
      var pj = pkBtn.getAttribute('data-pick-jcd');
      var pr = parseInt(pkBtn.getAttribute('data-pick-rno'), 10) || 12;
      var pkSavedY = window.pageYOffset || 0;
      var pkFrom = currentMain;
      // ランキング行（.rr-item）は常に全場データの該当レースへ。ピックアップ6R（.pk-item）は従来どおり
      // （厳選10R内なら無料予想タブ、それ以外は全場データ）。
      var pkIsRank = pkBtn.classList && pkBtn.classList.contains('rr-item');
      if (!pkIsRank && isFreePickRace(pj, pr)) {
        // 厳選10R内 → 無料予想タブのまま該当カードへジャンプ
        if (currentMain !== 'free') activateMain('free', { scroll: false, hash: false });
        freeSubSet('free');
        selectRace(views.free, pj, pr, { tab: 'buy', scroll: true });
      } else {
        // 厳選10R外 → 全場データタブへ切り替えて該当会場・Rへジャンプ
        if (currentMain !== 'all') {
          activateMain('all', { scroll: false, hash: false });
          showToast('「全場データ」タブで表示しました');
        }
        selectRace(views.all, pj, pr, { scroll: true });
      }
      if (pkFrom === 'pick') backNavShow({ tab: 'pick', scrollY: pkSavedY, hash: '#tab-pick', label: 'ピックアップに戻る' });
      return;
    }
    var airGo = e.target.closest ? e.target.closest('.air-cta[data-goto-tab]') : null;
    if (airGo) {
      var agoCard = airGo.closest('.rcard');
      if (agoCard) {
        selectTab(agoCard, airGo.getAttribute('data-goto-tab'));
        var agoSg = agoCard.querySelector('.sgrid');
        if (agoSg) {
          var h1 = (document.querySelector('.topbar') || { offsetHeight: 46 }).offsetHeight;
          var mb = document.querySelector('.mtab-bar');
          var h2 = (mb ? mb.offsetHeight : 0) + archH();
          var gy = agoSg.getBoundingClientRect().top + (window.pageYOffset || window.scrollY || 0) - h1 - h2 - 6;
          try { window.scrollTo({ top: Math.max(0, gy), behavior: 'smooth' }); } catch (err2) { window.scrollTo(0, Math.max(0, gy)); }
        }
      }
      return;
    }
    var rcsbGo = e.target.closest ? e.target.closest('.rcsb-go[data-rc-air], .rc-airbtn[data-rc-air]') : null;
    if (rcsbGo) {
      var rcsbCard = rcsbGo.closest('.rcard');
      if (rcsbCard) {
        selectTab(rcsbCard, 'air');
        var rcsbPanel = rcsbCard.querySelector('.spane[data-pane="air"] .airbet');
        if (rcsbPanel) scrollToAirbet(rcsbPanel);
      }
      return;
    }
    // ---- 枠別データ: 共通連動スイッチ（全国｜当地のみ × 1ヶ月｜3ヶ月｜6ヶ月｜1年）1タップ切替
    var kvswBtn = e.target.closest ? e.target.closest('.kvsw-b[data-kv-scope], .kvsw-b[data-kv-period]') : null;
    if (kvswBtn) { e.preventDefault(); kvswTap(kvswBtn); return; }
    // ---- 枠別データ: 進入コース切替（前付シミュレート）のピル／枠なりリセット
    var cswPill = e.target.closest ? e.target.closest('.csw-pill[data-csw-boat]') : null;
    if (cswPill) { e.preventDefault(); cswTap(cswPill); return; }
    var cswResetBtn = e.target.closest ? e.target.closest('.csw-reset') : null;
    if (cswResetBtn) { e.preventDefault(); cswReset(cswResetBtn); return; }
    var tabBtn = e.target.closest ? e.target.closest('.sbtn[data-tab]') : null;
    if (tabBtn) {
      var card = tabBtn.closest('.rcard');
      if (card) selectTab(card, tabBtn.getAttribute('data-tab'));
      return;
    }
    var featTabBtn = e.target.closest ? e.target.closest('.rc-feat[data-tab]') : null;
    if (featTabBtn) {
      var featCard = featTabBtn.closest('.rcard');
      if (featCard) selectTab(featCard, featTabBtn.getAttribute('data-tab'));
      return;
    }
    var gotoRace = e.target.closest ? e.target.closest('[data-goto-race]') : null;
    if (gotoRace) {
      e.preventDefault();
      var j = gotoRace.getAttribute('data-goto-race');
      activateMain('free', { scroll: false, hash: false });
      freeSubSet('free');
      selectRace(views.free, j, 12, { tab: 'buy', scroll: true });
      return;
    }
    var gotoVenue = e.target.closest ? e.target.closest('[data-goto-venue]') : null;
    if (gotoVenue) {
      e.preventDefault();
      var vj = gotoVenue.getAttribute('data-goto-venue');
      var vrAttr = gotoVenue.getAttribute('data-goto-rno');
      var vr = vrAttr ? (parseInt(vrAttr, 10) || 0) : 0;
      var vtab = gotoVenue.getAttribute('data-goto-tab') || undefined;
      activateMain('all', { scroll: false, hash: false });
      if (vr) selectRace(views.all, vj, vr, { tab: vtab, scroll: true });
      else selectVenueNearest(views.all, vj, { tab: vtab, scroll: true });
      return;
    }
    // ---- 予算配分シミュレーター
    var simEl = e.target.closest ? e.target.closest('.odds-sim') : null;
    var budgetBtn = e.target.closest ? e.target.closest('.sim-bbtn') : null;
    if (budgetBtn && simEl) {
      simState.budget = clampBudget(budgetBtn.getAttribute('data-budget'));
      saveSimState();
      renderSim(simEl);
      return;
    }
    var modeBtn = e.target.closest ? e.target.closest('.sim-mbtn') : null;
    if (modeBtn && simEl) {
      var md = modeBtn.getAttribute('data-mode');
      if (md === 'even' || md === 'flat') simState.mode = md;
      saveSimState();
      renderSim(simEl);
      return;
    }
    var copyBtn = e.target.closest ? e.target.closest('.sim-copy') : null;
    if (copyBtn && simEl) {
      var cj = simEl.getAttribute('data-jcd');
      var cr = parseInt(simEl.getAttribute('data-rno'), 10) || 0;
      var cd = cache[cj];
      if (!cd || !cd.feat || cd.feat.r !== cr) return;
      var txt = simCopyText(cd, cd.feat, oddsFor(cd, cr));
      copyText(txt).then(function (ok) {
        showToast(ok ? 'コピーしました！' : 'コピーできませんでした（手動で選択してください）');
      });
      return;
    }
    // ---- VIP PEGASUS CARD / PGcoin バーチャルベット
    var chipBtn = e.target.closest ? e.target.closest('#vip-chip-toggle') : null;
    if (chipBtn) { vipSetCompact(!vipCompactOn()); return; }
    var tbBal = e.target.closest ? e.target.closest('#topbar-bal') : null;
    if (tbBal) {
      if (vipCompactOn()) vipSetCompact(false);
      goRankVipCard();
      return;
    }
    var tbNickBtn = e.target.closest ? e.target.closest('#topbar-nick') : null;
    if (tbNickBtn) {
      goRankVipCard();
      if (!rankNickIsSet()) {
        setTimeout(function () {
          var vnf = document.getElementById('vip-nick-form');
          var vne = document.getElementById('vip-nick-edit');
          if (vnf && vnf.hasAttribute('hidden') && vne) { try { vne.click(); } catch (e) {} }
        }, 520);
      }
      return;
    }
    var vipDt = e.target.closest ? e.target.closest('#vip-details-toggle') : null;
    if (vipDt) { vipDetailsToggle(); return; }
    // ---- プラチナVIPカード画像シェア（プレビューモーダル）
    var platSh = e.target.closest ? e.target.closest('#vip-plat-share,#my-plat-share,#vip-card-share') : null;
    if (platSh) { platShareOpen(); return; }
    var platMd = e.target.closest ? e.target.closest('.vp-mode-btn[data-plat-mode]') : null;
    if (platMd) {
      var pmMode = platMd.getAttribute('data-plat-mode');
      if (pmMode === 'live' || pmMode === 'final') {
        RANK.platMode = pmMode;
        rankApplyPlatinum();
        if (platCard.open) platShareRender();
      }
      return;
    }
    var platClose = e.target.closest ? e.target.closest('#plat-share-close,#plat-share-mask') : null;
    if (platClose) { platShareClose(); return; }
    var platNative = e.target.closest ? e.target.closest('#plat-share-native') : null;
    if (platNative) { platNativeShare(); return; }
    var platSave = e.target.closest ? e.target.closest('#plat-save-img') : null;
    if (platSave) {
      if (platDownload()) platShareStatus('カード画像（PNG）を保存しました。', '');
      else platShareStatus('画像を保存できませんでした。もう一度お試しください。', 'err');
      return;
    }
    var platX = e.target.closest ? e.target.closest('#plat-open-x') : null;
    if (platX) { platOpenXText(); return; }
    var pgRev = e.target.closest ? e.target.closest('#pg-revive') : null;
    if (pgRev) { pgRevive(); return; }
    var pgBnX = e.target.closest ? e.target.closest('#pg-banner-x') : null;
    if (pgBnX) { pgDismissBanner(); return; }
    var abAdd = e.target.closest ? e.target.closest('.ab-single-add[data-ab-add]') : null;
    if (abAdd) { pgAddSingle(abAdd); return; }
    var abSdel = e.target.closest ? e.target.closest('.ab-sdel[data-combo]') : null;
    if (abSdel) { pgDelSingle(abSdel); return; }
    var abSclear = e.target.closest ? e.target.closest('.ab-sclear') : null;
    if (abSclear) { pgClearSingle(abSclear); return; }
    var abAll = e.target.closest ? e.target.closest('.ab-all[data-pos]') : null;
    if (abAll) { pgToggleAll(abAll); return; }
    var abBoat = e.target.closest ? e.target.closest('.ab-b[data-pos]') : null;
    if (abBoat) { pgToggleBoat(abBoat); return; }
    var abQ = e.target.closest ? e.target.closest('.ab-qbtn[data-amt]') : null;
    if (abQ) { pgPickQuick(abQ); return; }
    var abGo = e.target.closest ? e.target.closest('.ab-go[data-pg-act]') : null;
    if (abGo) { pgPlace(abGo); return; }
    // ---- 🪙 フリープレイ（PGcoin消費なし・成績反映なし）
    var abFree = e.target.closest ? e.target.closest('.ab-free[data-pg-free]') : null;
    if (abFree) { pgFreePlace(abFree); return; }
    // ---- 無料予想でチャレンジ！（buy ペインの1タップ発券バー）
    var chBtn = e.target.closest ? e.target.closest('.ch-btn[data-chal-amt]') : null;
    if (chBtn) { pgChalPick(chBtn); return; }
    var chGo = e.target.closest ? e.target.closest('.ch-go[data-pg-chal]') : null;
    if (chGo) { pgChalPlace(chGo); return; }
    var chFree = e.target.closest ? e.target.closest('.ch-free[data-pg-chal-free]') : null;
    if (chFree) { pgFreePlace(chFree); return; }
    // ---- ベット履歴: 通常ベット｜🪙 フリープレイ 切替
    var rbSrc = e.target.closest ? e.target.closest('.rb-src-btn[data-rb-src]') : null;
    if (rbSrc) { RANK.betSrc = rbSrc.getAttribute('data-rb-src') === 'free' ? 'free' : 'normal'; rankRenderBets(); hitUnreadAutoClear(); return; }
    var goTk = e.target.closest ? e.target.closest('[data-goto-tickets]') : null;
    if (goTk) { RANK.betSrc = goTk.getAttribute('data-goto-free') ? 'free' : 'normal'; rankRenderBets(); rankSetSub('tickets'); activateMain('rank', { scroll: true }); return; }
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' || e.key === 'Esc' || e.keyCode === 27) {
      if (CF && CF.open) { cfClose(); return; }
      glossClose(); vipGuideClose(); pgNickGateClose(); platShareClose(); vrCloseComposer(); fbClose();
    }
    if (e.key === 'Enter' || e.key === ' ' || (e.keyCode === 13 || e.keyCode === 32)) {
      var tgt = e.target;
      if (tgt && tgt.classList && tgt.classList.contains('pk-item') && !(e.target.closest && e.target.closest('button'))) {
        e.preventDefault();
        tgt.click();
      }
    }
  });

  // 2026-12-29: ランキング プレイヤー名検索（1文字入力ごとにリアルタイム絞り込み）
  document.addEventListener('input', function (e) {
    var t = e.target;
    if (!t || t.id !== 'rank-search-input') return;
    RANK.q = String(t.value || '');
    rankRenderAll();
  });
  document.addEventListener('keydown', function (e) {
    var t = e.target;
    if (t && t.id === 'rank-search-input' && (e.key === 'Escape' || e.key === 'Esc')) {
      RANK.q = '';
      t.value = '';
      rankRenderAll();
    }
  });

  // 予算の自由入力（入力中は数字だけ反映し、確定（change）で100円単位に丸める）
  document.addEventListener('input', function (e) {
    var t = e.target;
    if (!t || !t.classList || !t.classList.contains('sim-bin')) return;
    var simEl = t.closest ? t.closest('.odds-sim') : null;
    if (!simEl) return;
    var raw = String(t.value).replace(/[^\d]/g, '');
    var v = raw ? parseInt(raw, 10) : 0;
    simState.budget = clampBudget(v);
    saveSimState();
    renderSim(simEl);
  });
  document.addEventListener('change', function (e) {
    var t = e.target;
    if (!t || !t.classList || !t.classList.contains('sim-bin')) return;
    var simEl = t.closest ? t.closest('.odds-sim') : null;
    if (!simEl) return;
    t.value = String(simState.budget);
    renderSim(simEl);
  });

  // バーチャルベットフォーメーションの1点あたり金額（100 PGcoin〜残高の範囲で上限なし。異常桁は残高上限に丸める）
  document.addEventListener('input', function (e) {
    var t = e.target;
    if (!t || !t.classList || !t.classList.contains('ab-amt-in')) return;
    var panel = t.closest ? t.closest('.airbet') : null;
    if (!panel) return;
    var key = panel.getAttribute('data-jcd') + '-' + panel.getAttribute('data-rno');
    var st = pgFormState(key);
    var raw = String(t.value).replace(/[^\d]/g, '');
    var v = raw ? parseInt(raw, 10) : 0;
    var cap = pgMaxBet();
    if (v > cap) { v = cap; t.value = String(v); }
    st.amt = v || 0;
    pgUpdateForm(panel);
  });
  document.addEventListener('change', function (e) {
    var t = e.target;
    if (!t || !t.classList || !t.classList.contains('ab-amt-in')) return;
    var panel = t.closest ? t.closest('.airbet') : null;
    if (!panel) return;
    var key = panel.getAttribute('data-jcd') + '-' + panel.getAttribute('data-rno');
    var st = pgFormState(key);
    st.amt = pgClampAmt(st.amt);
    t.value = String(st.amt);
    pgUpdateForm(panel);
  });

  // ---------------------------------------------------------------- 💬 ご意見・バグ報告（匿名β版フィードバック）
  //  種別（バグ報告／機能・改善要望／その他）＋投稿内容のみ送信。メールアドレス等の個人情報は一切不要。
  //  登録済みニックネームがあれば自動で投稿者として表示し、未登録なら匿名として送信する。
  var FB = { open: false, type: 'bug', busy: false, returnEl: null };
  var FB_API = './api/feedback';
  var FB_MAX = 500;
  var FB_TYPE_LABEL = { bug: 'バグ報告', feature: '機能・改善要望', other: 'その他' };
  function fbEl(id) { return document.getElementById(id); }
  function fbSyncWho() {
    var w = fbEl('fb-who');
    if (!w) return;
    if (rankNickIsSet()) { w.innerHTML = ic('crown') + ' 投稿者：<b>' + esc(rankNick()) + '</b>（カード名義で送信）'; w.className = 'fb-who is-named'; }
    else { w.innerHTML = ic('chat') + ' 投稿者：<b>匿名</b>（ニックネーム未登録）'; w.className = 'fb-who is-anon'; }
  }
  function fbCount() {
    var ta = fbEl('fb-msg'), c = fbEl('fb-count');
    if (ta && c) c.textContent = String(Array.from(ta.value || '').length) + ' / ' + FB_MAX;
  }
  function fbSetType(type) {
    FB.type = (type === 'feature' || type === 'other') ? type : 'bug';
    Array.prototype.forEach.call(document.querySelectorAll('.fb-type-b[data-fb-type]'), function (b) {
      var on = b.getAttribute('data-fb-type') === FB.type;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-checked', on ? 'true' : 'false');
    });
  }
  function fbMsg(text, kind) {
    var el = fbEl('fb-res');
    if (!el) return;
    el.textContent = text || '';
    el.className = 'fb-res' + (kind ? ' is-' + kind : '');
  }
  function fbOpen() {
    var pop = fbEl('fb-pop'), mask = fbEl('fb-mask');
    if (!pop) return;
    FB.open = true;
    FB.returnEl = document.activeElement;
    fbSetType(FB.type);
    fbSyncWho();
    fbCount();
    fbMsg('', '');
    pop.removeAttribute('hidden');
    if (mask) mask.removeAttribute('hidden');
    try { document.documentElement.classList.add('fb-lock'); } catch (e) {}
    var send = fbEl('fb-send');
    if (send) { send.disabled = false; send.textContent = '送信する'; }
    var ta = fbEl('fb-msg');
    if (ta) { try { ta.focus({ preventScroll: true }); } catch (e) {} }
  }
  function fbClose() {
    var pop = fbEl('fb-pop'), mask = fbEl('fb-mask');
    if (!pop || pop.hasAttribute('hidden')) return;
    if (FB.busy) return;
    pop.setAttribute('hidden', '');
    if (mask) mask.setAttribute('hidden', '');
    try { document.documentElement.classList.remove('fb-lock'); } catch (e) {}
    FB.open = false;
    var ret = FB.returnEl; FB.returnEl = null;
    if (ret && ret.focus) { try { ret.focus({ preventScroll: true }); } catch (e) {} }
  }
  function fbSend() {
    if (!FB.open || FB.busy) return;
    var ta = fbEl('fb-msg');
    var text = ta ? String(ta.value || '').replace(/\r\n/g, '\n').trim() : '';
    if (!text) { fbMsg('投稿内容を入力してください', 'err'); if (ta) { try { ta.focus(); } catch (e) {} } return; }
    if (Array.from(text).length > FB_MAX) { fbMsg('投稿内容は' + FB_MAX + '文字以内で入力してください', 'err'); return; }
    FB.busy = true;
    var send = fbEl('fb-send');
    if (send) { send.disabled = true; send.textContent = '送信中…'; }
    fbMsg('', '');
    var body = { type: FB.type, message: text };
    if (rankNickIsSet()) { body.nickname = rankNick(); body.clientId = rankCid(); }
    fetch(FB_API, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) })
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, status: r.status, j: j }; }, function () { return { ok: r.ok, status: r.status, j: null }; }); })
      .then(function (res) {
        FB.busy = false;
        var j = res.j || {};
        if (res.ok && j.ok !== false) {
          fbMsg('送信ありがとうございます。いただいたご意見は改善に活かします。', 'ok');
          if (ta) ta.value = '';
          fbCount();
          if (send) { send.disabled = true; send.textContent = '送信済み'; }
          return;
        }
        var msg = j.message || '';
        if (j.error === 'rate_limited' || res.status === 429) msg = '短時間に送信されすぎています。少し時間をおいてから再度お試しください';
        else if (!msg) msg = '送信できませんでした。時間をおいて再度お試しください';
        fbMsg(msg, 'err');
        if (send) { send.disabled = false; send.textContent = '送信する'; }
      })
      .catch(function () {
        FB.busy = false;
        fbMsg('通信に失敗しました。時間をおいて再度お試しください', 'err');
        if (send) { send.disabled = false; send.textContent = '送信する'; }
      });
  }
  document.addEventListener('input', function (e) {
    var t = e.target;
    if (!t || t.id !== 'fb-msg') return;
    fbCount();
    var send = fbEl('fb-send');
    if (send && send.textContent === '送信済み' && String(t.value || '').trim()) { send.disabled = false; send.textContent = '送信する'; }
    if (FB.open) fbMsg('', '');
  });

  // ---------------------------------------------------------------- hash / initial
  function applyHash() {
    backNavHide();
    var h = (location.hash || '').replace('#', '');
    if (!h) return false;
    if (h.indexOf('race-') === 0) {
      var parts = h.slice(5).split('-');
      var jcd = parts[0];
      var rno = parts[1] ? parseInt(parts[1], 10) : 0;
      var auto = false;
      if (!rno || rno < 1 || rno > 12) { rno = 0; auto = true; }
      setMain('all'); currentMain = 'all';
      if (auto) selectVenueNearest(views.all, jcd, { scroll: false, hash: false });
      else selectRace(views.all, jcd, rno, { scroll: false, hash: false });
      return true;
    }
    if (h.indexOf('free-') === 0) {
      var fj = h.slice(5).split('-')[0] || firstFreeJcd();
      setMain('free'); currentMain = 'free';
      freeSubSet('free');
      selectRace(views.free, fj, 12, { tab: 'buy', scroll: false, hash: false });
      return true;
    }
    if (h === 'tab-free' || h === 'free') { setMain('free'); currentMain = 'free'; freeSubSet('free'); ensureFree(); return true; }
    if (h === 'tab-pick' || h === 'pick') { setMain('pick'); currentMain = 'pick'; return true; }
    if (h === 'tab-evr' || h === 'evr') { setMain('evr'); currentMain = 'evr'; return true; }
    if (h === 'tab-mae' || h === 'mae') { setMain('mae'); currentMain = 'mae'; return true; }
    if (h === 'tab-tilt' || h === 'tilt') { setMain('tilt'); currentMain = 'tilt'; return true; }
    if (h === 'tab-all' || h === 'all') { setMain('all'); currentMain = 'all'; ensureAll(); return true; }
    // 2026-12-28: 水面データタブはメインタブから削除（パネル自体は残す）。
    //   旧ディープリンク（#water-… / #tab-water）はエラーにせず全場データへフォールバック。
    if (h.indexOf('water-') === 0 || h === 'tab-water' || h === 'water') {
      setMain('all'); currentMain = 'all'; ensureAll(); return true;
    }
    if (h === 'tab-rank') { setMain('rank'); currentMain = 'rank'; rankOnShow(); return true; }
    if (h === 'tab-vip' || h === 'vip') { setMain('vip'); currentMain = 'vip'; vrOnShow(); return true; }
    if (h.indexOf('viproom-') === 0) {
      var vk = h.slice(8);
      setMain('vip'); currentMain = 'vip';
      vrInit();
      if (vrRoomByKey(vk)) VR.cur = vk;
      vrOnShow();
      return true;
    }
    if (h === 'rank-bets') { setMain('rank'); currentMain = 'rank'; RANK.sub = 'tickets'; rankOnShow(); return true; }
    if (h === 'rank-vip') { setMain('rank'); currentMain = 'rank'; RANK.sub = 'vip'; rankOnShow(); return true; }
    if (h === 'rank-board') { setMain('rank'); currentMain = 'rank'; RANK.sub = 'rank'; rankOnShow(); return true; }
    if (h === 'tab-note') { setMain('all'); currentMain = 'all'; ensureAll(); return true; }
    return false;
  }

  // ニックネーム保存フォーム（ランキングタブ／VIPカード内）
  document.addEventListener('submit', function (e) {
    var f = e.target;
    if (!f || !f.id) return;
    if (f.id === 'rank-nick-form') {
      e.preventDefault();
      var i1 = document.getElementById('rank-nick-input');
      rankSaveNickname(i1 ? i1.value : '', 'rank-nick-msg');
    } else if (f.id === 'vip-nick-form') {
      e.preventDefault();
      var i2 = document.getElementById('vip-nick-input');
      rankSaveNickname(i2 ? i2.value : '', 'vip-nick-msg');
    } else if (f.id === 'nick-gate-form') {
      pgNickGateSubmit(e);
    }
  });
  document.addEventListener('input', function (e) {
    var t = e.target;
    if (!t || !t.id) return;
    if (t.id === 'rank-nick-input') rankSetMsg('rank-nick-msg', '', '');
    else if (t.id === 'vip-nick-input') rankSetMsg('vip-nick-msg', '', '');
    else if (t.id === 'nick-gate-input') pgNickGateMsg('', '');
    else if (t.id === 'trf-in') trfSetMsg('trf-restore-msg', '', '');
  });

  document.addEventListener('click', function (e) {
    var t = e.target && e.target.closest ? e.target.closest('#trf-issue, #trf-copy, #trf-restore') : null;
    if (!t) return;
    if (t.id === 'trf-issue') trfIssue();
    else if (t.id === 'trf-copy') trfCopy();
    else if (t.id === 'trf-restore') trfRestore();
  });
  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Enter') return;
    var t = e.target;
    if (t && t.id === 'trf-in') { e.preventDefault(); trfRestore(); }
  });

  // 日付切替の遷移先では自前でスクロール位置を復元するため、ブラウザ既定の復元とぶつからないようにする
  try { if ('scrollRestoration' in history) history.scrollRestoration = 'manual'; } catch (e) { /* ignore */ }
  rankInit();
  pgLoad();
  pgFreeLoad();
  pgRenderAll();
  // 前回の縮小状態を復元（インライン初期化が走らない場合の保険）
  (function () {
    var c = document.getElementById('vip-card');
    if (!c) return;
    var compact = false;
    try { compact = localStorage.getItem(VIP_COMPACT_KEY) === '1'; } catch (e) {}
    if (compact !== c.classList.contains('is-compact')) vipSetCompact(compact, false);
  })();
  // 開催日切替（前日⇄本日）で来た場合は、タブとスクロール位置を引き継いで復元。
  // ※ 先に復元を試し、復元できたら既定の「直近締切レース」自動選択は走らせない
  //   （両方走ると非同期ロードの順番で selected race が入れ替わる競合が起きるため）
  // 「↻ 更新」の再読込で付けたキャッシュ回避クエリ（_r）を URL から掃除（履歴は増やさない）
  (function () {
    try {
      if (!/[?&]_r=/.test(location.search)) return;
      var u = new URL(location.href);
      u.searchParams.delete('_r');
      var q = u.searchParams.toString();
      history.replaceState(null, '', u.pathname + (q ? '?' + q : '') + u.hash);
    } catch (e) { /* ignore */ }
  })();
  // 1タップ更新からの再読込なら、更新前のタブ・選択レース・スクロール位置を復元
  var _rlRestored = refreshStateRestore();
  if (_rlRestored) setTimeout(function () { refreshToast('最新データに更新しました', false); }, 90);
  var _dsRestored = _rlRestored ? false : daySwitchRestore();
  if (!_rlRestored && !_dsRestored) {
    if (!applyHash()) {
      setMain('all');
      currentMain = 'all';
      // 初期表示は徳山固定にせず、現在のJSTより後に締切がある最も近いレースの会場・Rで開く。
      // 全場・全R終了後は従来どおり確定結果（DEFAULT_JCD）＋「本日の開催は終了しました」の案内。
      ensureAll();
    }
  }
  // 日付切替ピルはタブバーの下に追従（sticky）させるため、タブバーの高さをCSS変数へ
  (function () {
    function syncMtabH() {
      var b = document.querySelector('.mtab-bar');
      if (b && b.offsetHeight) document.documentElement.style.setProperty('--mtabbar-h', b.offsetHeight + 'px');
      var ab = document.getElementById('archbar');
      if (ab && ab.offsetHeight) document.documentElement.style.setProperty('--archbar-h', ab.offsetHeight + 'px');
    }
    syncMtabH();
    window.addEventListener('resize', syncMtabH);
    setTimeout(syncMtabH, 300);
    // 日付切替ピルが3日分以上で横スクロールになっても、選択中（is-active）の日付が見える位置へ寄せる
    (function centerDaySwitch() {
      var ds = document.getElementById('day-switch');
      if (!ds) return;
      var act = ds.querySelector('.ds-pill.is-active');
      if (!act || ds.scrollWidth <= ds.clientWidth + 1) return;
      var dr = ds.getBoundingClientRect(), ar = act.getBoundingClientRect();
      ds.scrollLeft += (ar.left - dr.left) - (ds.clientWidth - ar.width) / 2;
    })();
  })();
  window.addEventListener('hashchange', applyHash);
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' || e.keyCode === 27) dsPastClose();
  });

  // 24場グリッドの時刻表示を現在のJST時刻に合わせる（30秒ごと＋タブ復帰時）
  refreshTileTimes();
  setInterval(refreshTileTimes, 30000);
  evrAgoRefresh();
  setInterval(evrAgoRefresh, 30000);
  setInterval(updateEvrCountdowns, 1000);
  // 週間ランキング: リセットまでのカウントダウン更新（30秒）＋月曜 0:00 JST の週替わり検知
  setInterval(rankTick, 30000);
  // 10分おき自動更新のレース結果・オッズを非同期取得してUIへ反映（無くても通常表示）
  loadResults();
  loadOdds();
  loadValueRaces();
  loadMaezuke();
  loadTiltRaces();
  loadKimv();
  loadRec10();
  renderStats();
  rrApply();
  pkSubSet('all');
  updateEvrAlert();
  hitNeonInit();
  hitUnreadSync();
  try { fitVipKicker(); } catch (e) {}
  try { if (document.fonts && document.fonts.ready && document.fonts.ready.then) document.fonts.ready.then(function () { try { fitVipKicker(); } catch (e) {} }); } catch (e) {}
  syncPickVipButtons();
  topbarNickUpdate();
  setInterval(loadResults, 180000);
  setInterval(loadOdds, 300000);
  setInterval(loadValueRaces, 300000);
  setInterval(loadMaezuke, 300000);
  setInterval(loadTiltRaces, 300000);
  document.addEventListener('visibilitychange', function () { if (!document.hidden) { refreshTileTimes(); evrAgoRefresh(); loadResults(); loadValueRaces(); loadMaezuke(); loadTiltRaces(); } });
  // 0:00 JST 跨ぎ（固定ヘッダーの時計が日付変化を検知）で日付ラベルを即再判定
  document.addEventListener('pg-date-change', function () { updateDateLabels(); });
  // 開催日切替（前日⇄本日）の裏先読み: 初回描画が落ち着いてから別開催日のページを取得してHTTPキャッシュへ。
  // Worker が HTML に本文ハッシュ ETag を付けるので、タップ時は If-None-Match → 304 で即表示になる。
  (function () {
    var warmed = false;
    function warmNextDay() {
      if (warmed) return; warmed = true;
      try {
        if (navigator && navigator.connection && navigator.connection.saveData) return;
        var a = document.querySelector('#day-switch a.ds-pill[href]') || document.querySelector('#ds-past-panel a.ds-opt[href]');
        if (!a) return;
        var href = daySwitchHref(a.getAttribute('href'));
        if (!href) return;
        fetch(href, { credentials: 'same-origin' }).then(function (r) { return r.text(); }).catch(function () {});
      } catch (e) { /* ignore */ }
    }
    function scheduleWarm() {
      setTimeout(function () {
        if (typeof requestIdleCallback === 'function') requestIdleCallback(warmNextDay, { timeout: 3500 });
        else warmNextDay();
      }, 2500);
    }
    if (document.readyState === 'complete') scheduleWarm();
    else window.addEventListener('load', scheduleWarm);
  })();
})();

/* ---------- access counter（Cloudflare Workers /api/visits: 今日 = JST日別 / 累計。1アクセスごとに Worker が KV へ +1 して即保存） ---------- */
(function () {
  var box = document.getElementById('pv-counter');
  if (!box) return;
  var todayEl = document.getElementById('pv-today');
  var totalEl = document.getElementById('pv-total');

  function fmt(n) {
    return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  }
  function show(el, v) {
    if (!el) return;
    el.textContent = fmt(v);
    el.classList.add('is-on');
    fitCounter(el);
  }
  function fitCounter(el) {
    if (!el) return;
    var len = String(el.textContent || '').length;
    el.style.fontSize = (len <= 6 ? 17 : (len <= 8 ? 15.5 : (len <= 10 ? 14 : 12))) + 'px';
  }

  // 流入元の判定（2026-12-27: URLの ?from= / utm_source と document.referrer のホスト名だけを読む。個人情報・フルURLパス・IP・Cookieは送らない）
  function visitSrc() {
    var raw = '';
    try {
      var sp = new URLSearchParams(location.search || '');
      raw = String(sp.get('from') || sp.get('utm_source') || '').trim().toLowerCase();
    } catch (e) { raw = ''; }
    if (!raw) {
      try {
        var rf = String(document.referrer || '');
        if (rf) raw = new URL(rf).hostname.toLowerCase();
      } catch (e) { raw = ''; }
    }
    if (!raw) return 'direct';
    if (raw === 'x' || raw === 'twitter' || /(^|\.)(x\.com|twitter\.com|t\.co)$/.test(raw)) return 'x';
    if (raw === 'note' || /(^|\.)note\.com$/.test(raw)) return 'note';
    if (raw === 'yt' || raw === 'youtube' || /(^|\.)(youtube\.com|youtu\.be)$/.test(raw)) return 'yt';
    if (raw === 'ig' || raw === 'instagram' || /(^|\.)instagram\.com$/.test(raw)) return 'ig';
    if (raw === 'tiktok' || raw === 'tt' || /(^|\.)tiktok\.com$/.test(raw)) return 'tiktok';
    if (raw === 'google' || /(^|\.)google\.[a-z.]+$/.test(raw)) return 'google';
    if (raw === 'yahoo' || /(^|\.)yahoo\.(co\.jp|com)$/.test(raw)) return 'yahoo';
    if (raw === 'bing' || /(^|\.)bing\.com$/.test(raw)) return 'bing';
    if (raw === 'direct') return 'direct';
    return 'other';
  }
  // 計測取得後、URLバーから ?from= / utm_source を消す（他のクエリは残す）
  function visitStripFrom() {
    try {
      var q = location.search || '';
      if (!/[?&](from|utm_source)=/.test(q)) return;
      var u = new URL(location.href);
      u.searchParams.delete('from');
      u.searchParams.delete('utm_source');
      var qs = u.searchParams.toString();
      history.replaceState(history.state || null, '', u.pathname + (qs ? '?' + qs : '') + (u.hash || ''));
    } catch (e) { /* ignore */ }
  }
  var vSrc = visitSrc();
  // アクセスごとに 1 カウント（Worker 側が KV の単一キー visits:state を +1 して即保存し、保存後の値を返す）
  //  ?src= には区分名（x / note / yt / ig / tiktok / google / yahoo / bing / other / direct）だけを付ける
  fetch('./api/visits?src=' + encodeURIComponent(vSrc), { cache: 'no-store', headers: { accept: 'application/json' }, credentials: 'omit' })
    .then(function (r) { if (!r.ok) throw new Error('visits ' + r.status); return r.json(); })
    .then(function (j) {
      if (!j || !j.ok) throw new Error('visits bad');
      // 未取得（null）のときは数字を出さず「—」のまま（1 などの嘘の初期値を表示しない）
      if (j.today !== null && j.today !== undefined && j.today !== '') {
        var v1 = Number(j.today);
        if (isFinite(v1) && v1 >= 0) show(todayEl, v1);
      }
      if (j.total !== null && j.total !== undefined && j.total !== '') {
        var v2 = Number(j.total);
        if (isFinite(v2) && v2 >= 0) show(totalEl, v2);
      }
    })
    .catch(function () { /* 取得できない時は「—」のまま（レイアウトは保持） */ })
    .then(visitStripFrom, visitStripFrom);
})();

/* ---------- 固定ヘッダーの日付・リアルタイム時刻（JST・12/27(日) 11:08） ---------- */
(function () {
  var dateEl = document.getElementById('topbar-clock-date');
  var timeEl = document.getElementById('topbar-clock-time');
  if (!dateEl && !timeEl) return;
  var WD = ['日', '月', '火', '水', '木', '金', '土'];
  var lastDate = '';
  function tick() {
    try {
      var f = new Intl.DateTimeFormat('ja-JP', { timeZone: 'Asia/Tokyo', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false });
      var p = {};
      f.formatToParts(new Date()).forEach(function (x) { p[x.type] = x.value; });
      var h = parseInt(p.hour, 10); if (h === 24) h = 0;
      var mo = parseInt(p.month, 10), dy = parseInt(p.day, 10);
      var wd = WD[new Date(Date.UTC(parseInt(p.year, 10), mo - 1, dy)).getUTCDay()];
      if (dateEl) dateEl.textContent = mo + '/' + dy + '(' + wd + ')';
      if (timeEl) timeEl.textContent = (h < 10 ? '0' : '') + h + ':' + p.minute;
      // 2026-12-28: 0:00 JST を跨いだら日付ラベル（本日開催／明日／確定結果）を即座に再判定させる
      var curDate = p.year + '-' + p.month + '-' + p.day;
      if (lastDate && curDate !== lastDate) {
        try { document.dispatchEvent(new Event('pg-date-change')); } catch (e2) { /* ignore */ }
      }
      lastDate = curDate;
    } catch (e) { /* ignore */ }
  }
  tick();
  setInterval(tick, 5000);
  document.addEventListener('visibilitychange', function () { if (!document.hidden) tick(); });
})();
