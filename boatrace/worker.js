/**
 * 競艇ペガサス — 週間PGcoinランキング API + 静的アセット配信 (Cloudflare Workers)
 *
 * 個人情報ゼロ: ブラウザ生成のランダムID（UUID）・ニックネーム・週間スコアのみを KV (RANKING_KV) に保存します。
 *
 * Routes:
 *   GET  /api/ranking?clientId=...   → 今週・先週のTOP100、累計資産TOP100（cumRanking）、自分の順位（me / cumMe）、先週の週間確定TOP10（prevTop10 / prevMeFinal）
 *   POST /api/ranking                → { clientId, nickname, weekKey, weeklyNet, balance, cumulativeAssets } を保存して順位を返す
 *   GET  /api/visits                   → 来場者カウンター（今日/累計）。1アクセスごとに KV の単一キー visits:state を +1 して即保存
 *   GET  /api/odds?date=YYYYMMDD&jcd=XX&rno=N → ボートレース公式3連単オッズ（odds3t）を取得して120通りを返す（caches.default 60秒TTL）
 *   GET  /api/viproom?date=&clientId= → VIPルーム（おすすめ6R限定・みんなの予想投稿）の日別6部屋を返す
 *   POST /api/viproom                → action: "post"（1人1レース1投稿・3連単フォーメーション12点以内・定型タグ最大3個）
 *                                       / "react"（激アツ・乗りますの重複防止カウント） / "delete"（自分の投稿の取り消し）
 *   POST /api/transfer/create        → { clientId, nickname, balance, weeklyNet, wallet } を短い引き継ぎコード（PGS-XXXX-XXXX）に保存（TTL 180日）
 *   POST /api/transfer/restore       → { code } から保存済みデータ（clientId/nickname/balance/weeklyNet/wallet）を返す（同一IP 1時間30回まで）
 *   POST /api/feedback               → 匿名・β版のご意見／バグ報告 { type, message, nickname? }（同一IP 1時間10回まで・500文字まで・日付キー feedback:YYYY-MM-DD）
 *   *（Pages 本番 boat-pegasus.pages.dev とそのプレビュー）→ env.ASSETS.fetch(request)（静的アセット配信）
 *   *（旧 mansyu Worker・mansyu.boat-vip.workers.dev 等）   → 404 Not Found（旧URLのサイト表示は閉鎖。APIのみ残す）
 *
 * Cron Trigger（scheduled・毎10分 0/10/20/30/40/50 分・wrangler.jsonc の triggers.crons）:
 *   GitHub Actions の schedule は無料枠の混雑で 50〜60分おきに間引かれるため、
 *   この Worker の無料 Cron Trigger から GitHub API の workflow_dispatch を叩いて
 *   update_boatrace_results.yml を本当に10分ぴったり発火させる（fetch_maezuke.py の前付け検知も同じ便で走る）。
 *   トークンは Secret `GITHUB_DISPATCH_TOKEN`（fine-grained PAT・repo限定・Actions: read&write）。
 *   稼働時間帯は原本の schedule と同じ 08:30〜21:45 JST（23:30〜12:45 UTC）だけ。
 *
 * KV（RANKING_KV）が未バインドの間も GET は 200 { ok:true, ready:false } を返し、
 * フロントはローカルプレビュー表示＋「ランキング準備中」案内にフォールバックします。
 *
 * KV schema:
 *   entry:{weekKey}:{clientId} → { clientId, nickname, weeklyNet, balance, cumulativeAssets, updatedAt }  (TTL 60日)
 *   cum:{clientId}            → { clientId, nickname, cumulativeAssets, updatedAt }  (TTL 3650日)
 *                               累計資産ランキング（毎週月曜リセットで確定した純収支を積み上げた通算資産）用の全期間ストア
 *   final:{weekKey}            → { weekKey, finalizedAt, top10:[{rank, clientId, nickname, displayNickname, weeklyNet}] }
 *                                週が切り替わった最初の GET で先週分を確定スナップショットとして保存（TTL 180日）＝翌週も FINAL RANK を出せる
 *   nick:{normalizedNickname}  → clientId   （ニックネーム一意性: 別クライアントが同じ名前を使うと 409）
 *   cnick:{clientId}           → normalizedNickname（現在のニックネーム。変更時に古い nick: を解放）
 *   viproom:{date}:{jcd}-{rno} → { date, jcd, rno, posts:[{ id, clientId, nickname, badge:{rank,tier,label}, form:{first,second,third},
 *                                                      combos:[...], tags:[...], createdAt, reactions:{hot:[],ride:[]} }], updatedAt }  (TTL 3日)
 *   trf:{PGS-XXXX-XXXX}        → { v, clientId, nickname, balance, weeklyNet, wallet, createdAt, updatedAt }  (TTL 180日)
 *   trfcur:{clientId}          → 最新の引き継ぎコード（再発行時に旧コードを無効化・TTL 180日）
 *   trfrl:{ip}                 → 引き継ぎ復元の試行回数（1時間で30回上限・総当たり対策・TTL 1時間）
 */

const JST_OFFSET_MS = 9 * 60 * 60 * 1000;
const DAY_MS = 24 * 60 * 60 * 1000;
const WEEK_MS = 7 * DAY_MS;
const MAX_WEEKLY_NET = 2e9;      // 異常値上限（±20億PGcoin）※2026-12-28: 1回のPOSTで1位になれる自己申告を防ぐため wallet 証明必須＋上限を実態に合わせた
const MAX_BALANCE = 2.1e9;        // 異常値上限（21億PGcoin）
const MAX_ENTRIES = 1000;        // KV list の上限
const ENTRY_TTL = 60 * 24 * 60 * 60; // 60日
const FINAL_TTL = 180 * 24 * 60 * 60; // 180日（週間確定スナップショット）
const FINAL_TOP_N = 10;
const DIAMOND_TOP_N = 1;      // 週間1位: DIAMOND VIP
const PLATINUM_TOP_N = 5;     // 週間2〜5位: PLATINUM VIP
const GOLD_TOP_N = 10;        // 週間6〜10位: GOLD VIP
function tierOfRank(rank) {
  const r = Number(rank) || 0;
  if (r === 1) return 'diamond';
  if (r <= PLATINUM_TOP_N) return 'platinum';
  if (r <= GOLD_TOP_N) return 'gold';
  return 'vip';
}
const CUM_TTL = 3650 * 24 * 60 * 60; // 累計資産（通算）の保存期間（長期）
const MAX_CUM = 5e9;         // 累計資産の異常値上限（50億PGcoin）
const NICK_MAX = 10;
const DEFAULT_NICK = '名無しのVIP';
const RESERVED_NICKS = ['名無しのvip'];
const CLIENT_ID_RE = /^[A-Za-z0-9_-]{8,64}$/;
const WEEK_KEY_RE = /^\d{4}-\d{2}-\d{2}$/;
// ニックネームに使えない文字（HTML/タグ・制御系の混入を弾く。表示側は常にエスケープ）
const NICK_BAD_RE = /[<>"'`\\&]/;
// ニックネームの簡易NGチェック（2026-12-27）: 記号・絵文字だけの名前／明らかなNG語を弾く。
//   ・文字・数字（ひらがな・カタカナ・漢字・英数字）を1文字も含まない名前は不可
//   ・明らかなNG語（暴言・侮辱・性的語・差別語・英俗語）は部分一致で不可（10文字上限の名前で誤爆しない最小限のリスト）
const NICK_WORD_CHARS_RE = /[0-9A-Za-z\u3041-\u3096\u30A1-\u30FA\u30FC\u4E00-\u9FFF\uFF10-\uFF19\uFF21-\uFF3A\uFF41-\uFF5A\uFF66-\uFF9F]/;
const NICK_NG_WORDS = [
  '死ね', 'しね', 'シネ', '殺す', 'ころす', 'コロス', 'くたばれ', '消えろ', '爆破予告',
  'うんこ', 'うんち', 'ちんこ', 'ちんぽ', 'まんこ', 'せっくす', 'セックス', 'ポルノ', 'エロ画像',
  'バカ', 'ばか', 'アホ', 'あほ', 'クソ', 'くそ', 'カス', 'ブス', 'デブ', 'ハゲ', 'きもい', 'キモい', 'うざい', 'ウザい',
  'ガイジ', 'キチガイ', 'きちがい', '基地外',
  'fuck', 'fck', 'shit', 'bitch', 'asshole', 'cunt', 'dick', 'pussy', 'nigger', 'nigga', 'porn', 'sex'
];
function nickHasNgWord(low) {
  for (let i = 0; i < NICK_NG_WORDS.length; i++) {
    if (low.indexOf(NICK_NG_WORDS[i].toLowerCase()) >= 0) return true;
  }
  return false;
}

function jsonResponse(obj, status = 200) {
  return new Response(JSON.stringify(obj), {
    status,
    headers: {
      'content-type': 'application/json; charset=utf-8',
      'cache-control': 'no-store'
    }
  });
}

// ---------------------------------------------------------------- KV 書き込み上限（1日1,000 put）対策
//  Cloudflare KV 無料枠の put は 1日1,000回まで（毎日 09:00 JST リセット）。上限超過時は
//  429/503 系の例外になるため、どの書き込みでも例外を投げっぱなしにせず、既存データを壊さずに
//  明確な JSON（error: 'kv_write_limit'）＋分かりやすい案内を 503 で返す。
const KV_WRITE_LIMIT_MSG = 'ただいまアクセス集中のため登録・投稿が一時混み合っています。しばらくしてからお試しください';
function kvWriteLimitResponse() {
  return jsonResponse({ ok: false, error: 'kv_write_limit', message: KV_WRITE_LIMIT_MSG }, 503);
}
async function kvPutStrict(kv, key, value, opts) {
  try {
    if (opts) await kv.put(key, value, opts);
    else await kv.put(key, value);
    return true;
  } catch (e) {
    console.error('kv put failed', key, e && e.message ? e.message : String(e));
    return false;
  }
}

function pad2(n) { return String(n).padStart(2, '0'); }

// ---------------------------------------------------------------- 簡易レート制限（同一IP・同一クライアントの短時間連打対策）
//  Cloudflare が付与する cf-connecting-ip をキーに、KV の短命カウンタ（専用プレフィックス rl:）で制限する。
//  既存の trfrl:（引き継ぎ復元）・fbrl:（ご意見）と同じ方式。
//  ※ランキング等の既存 KV データ（entry:/cum:/idx:/nick: 等）には一切触れず、rl: 配下のキーだけを使う。
//  ※キーには IP を含むが TTL（最大10分）で自動消滅し、サイトの「IPを制御キーとして最大1時間保持」の範囲内。
const RL_PREFIX = 'rl:';
function clientIpOf(request) {
  try {
    const h = request && request.headers;
    const v = h && typeof h.get === 'function' ? h.get('cf-connecting-ip') : '';
    return String(v || '').trim().slice(0, 64);
  } catch (e) { return ''; }
}
/** 上限超過なら true。カウンタは呼ぶたびに1つ加算（最大 max 回まで）。 */
async function rateLimitExceeded(kv, bucket, id, max, ttlSec) {
  if (!kv || !id) return false;
  const key = RL_PREFIX + bucket + ':' + id;
  try {
    const cnt = parseInt((await kv.get(key)) || '0', 10) || 0;
    if (cnt >= max) return true;
    try { await kv.put(key, String(cnt + 1), { expirationTtl: ttlSec }); } catch (e) { /* 書き込み上限時はここでは弾かず本文側の 503 に任せる */ }
    return false;
  } catch (e) { return false; }
}
function rateLimitedResponse() {
  return jsonResponse({ ok: false, error: 'rate_limited', message: '短時間に操作が集中しています。少し時間をおいてから再度お試しください' }, 429);
}

// スコアと残高の整合（正常時: 今週の純増 = 残高 − 開始額 1,000,000）
const PG_START_AMOUNT = 1000000;
const SCORE_DRIFT_TOL = 10000;          // 端数・旧データの小さなズレだけ許容
const SCORE_ABSURD_DIFF = 50000000;     // 残高と純増の食い違いがこれを超えたら明らかな不正値として弾く（5,000万）

// ================================================================ 2026-12-28: ランキングPOSTの偽装対策（wallet 証明の再計算・公式結果照合）
//  これまでは weeklyNet / balance / cumulativeAssets がクライアント申告のままだったため、
//  1回の curl POST で週間1位・累計1位を名乗れた。今後は POST に同梱される wallet 証明
//  （今週分のベット控え・復活ボーナス・VIP的中ボーナス・残高・過去週累計）をサーバーで再計算し、
//  公式 results（当日 data/results.json / 過去日 data/archive/{date}/results.json）と突き合わせる。
//  ・残高と純増が一致しない / 払戻が公式配当と合わない / 控えに無い当たり は 400 invalid_score・invalid_proof。
//  ・まったくの新規 clientId（今週 entry も累計 cum も無い）は初回 ±500万まで。
const PG_MANBARI_P_PROOF = 10000;    // 万舟祝儀の対象（3連単払戻 10,000円以上）
const PG_MANBARI_BONUS_PROOF = 100000;
const PG_REVIVE_AMT_PROOF = 100000;
const VR_HIT_BONUS_PROOF = 50000;
const MAX_FIRST_SCORE = 5000000;     // 新規 clientId の初回申告上限（±500万PGcoin）
const PROOF_TOL = 10;                // 証明の再計算と申告値の許容誤差（丸め誤差のみ）
const PROOF_MAX_TICKETS = 300;       // 証明に載せられる1週間のチケット数上限
const PROOF_MAX_BETS = 120;          // 1チケットの買い目上限（3連単フォーメーション最大120点）
const PROOF_MAX_REVIVES = 10;
const PROOF_MAX_VRBONUS = 200;
const POST_ALLOWED_FIELDS = ['clientId', 'nickname', 'weekKey', 'weeklyNet', 'balance', 'cumulativeAssets', 'wallet'];
const PROOF_DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
const PROOF_JCD_RE = /^\d{2}$/;

/** YYYY-MM-DD → その日が属する週の月曜日（JST基準・クライアントの rankWeekKey と同一）。 */
export function proofWeekKeyOf(dateStr) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(dateStr || ''));
  if (!m) return '';
  const t = Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
  if (!isFinite(t)) return '';
  const dow = new Date(t).getUTCDay();
  const diff = (dow + 6) % 7;
  return new Date(t - diff * DAY_MS).toISOString().slice(0, 10);
}

/** 公式 results（当日 or アーカイブ）を取得（1リクエスト内で日付ごとにメモ）。無い日は null。 */
async function proofLoadResults(env, date, memo) {
  if (Object.prototype.hasOwnProperty.call(memo, date)) return memo[date];
  let out = null;
  try {
    if (env && env.ASSETS && typeof env.ASSETS.fetch === 'function' && PROOF_DATE_RE.test(date)) {
      const base = 'https://boat-pegasus.pages.dev';
      const urls = ['data/archive/' + date + '/results.json', 'data/results.json'];
      for (const u of urls) {
        const r = await env.ASSETS.fetch(new Request(base + '/' + u));
        if (r && r.ok) {
          const j = await r.json().catch(() => null);
          if (j && String(j.date) === date && j.venues && typeof j.venues === 'object') { out = j; break; }
        }
      }
    }
  } catch (e) { out = null; }
  memo[date] = out;
  return out;
}

/**
 * wallet 証明の検証。
 * 戻り値: { ok:true, net, cumulative } または { ok:false, error, message }
 *  - net: 控えから再計算した今週の純増（weeklyNet と ±PROOF_TOL で一致必須）
 *  - cumulative: 残高 − 100万 + 過去週累計（cumulativeAssets と ±PROOF_TOL で一致必須）
 */
async function verifyWalletProof(env, body, base) {
  const w = body.wallet;
  if (!w || typeof w !== 'object' || Array.isArray(w)) {
    return { ok: false, error: 'proof_required', message: 'スコアの検証データがありません。画面を再読み込みしてお試しください' };
  }
  const wBal = Number(w.balance);
  if (!Number.isFinite(wBal) || wBal < 0 || wBal > MAX_BALANCE) {
    return { ok: false, error: 'invalid_proof', message: '残高の検証に失敗しました（値が範囲外）' };
  }
  if (Math.abs(Math.round(wBal) - body.balance) > 1) {
    return { ok: false, error: 'invalid_proof', message: '残高の検証に失敗しました（残高の不一致）' };
  }
  const wCum = Number(w.cumulative);
  if (!Number.isFinite(wCum) || Math.abs(wCum) > MAX_CUM) {
    return { ok: false, error: 'invalid_cumulative', message: '累計資産の検証に失敗しました' };
  }
  const tickets = Array.isArray(w.tickets) ? w.tickets : null;
  const revives = Array.isArray(w.revives) ? w.revives : [];
  const vrBonus = Array.isArray(w.vrBonus) ? w.vrBonus : [];
  if (!tickets) return { ok: false, error: 'invalid_proof', message: 'ベット控えの検証データが不足しています' };
  if (tickets.length > PROOF_MAX_TICKETS) return { ok: false, error: 'invalid_proof', message: 'ベット控えが多すぎるため検証できません' };
  if (revives.length > PROOF_MAX_REVIVES) return { ok: false, error: 'invalid_proof', message: '復活ボーナスの控えが不正です' };
  if (vrBonus.length > PROOF_MAX_VRBONUS) return { ok: false, error: 'invalid_proof', message: 'VIP的中ボーナスの控えが不正です' };

  // ---- チケット（今週分のみ）の形式チェックと純増の再計算 ----
  const memo = {};
  let ticketsNet = 0, totalStake = 0, totalReturn = 0;
  const manbariKeys = {};
  const checks = [];
  for (let i = 0; i < tickets.length; i++) {
    const t = tickets[i];
    if (!t || typeof t !== 'object' || Array.isArray(t)) return { ok: false, error: 'invalid_proof', message: 'ベット控えの形式が不正です' };
    const d = String(t.d == null ? '' : t.d);
    if (!PROOF_DATE_RE.test(d)) return { ok: false, error: 'invalid_proof', message: 'ベット控えの日付が不正です' };
    if (proofWeekKeyOf(d) !== base.weekKey) continue;   // 今週以外は計算に含めない（クライアントは今週分だけ送る）
    const j = String(t.j == null ? '' : t.j);
    const r = Number(t.r);
    if (!PROOF_JCD_RE.test(j) || !(r >= 1 && r <= 12 && r === Math.floor(r))) return { ok: false, error: 'invalid_proof', message: 'ベット控えのレース指定が不正です' };
    const st = Number(t.st), pay = Number(t.pay), bn = Number(t.bn);
    if (!Number.isFinite(st) || st < 100 || st % 100 !== 0 || st > MAX_BALANCE) return { ok: false, error: 'invalid_proof', message: 'ベット控えの掛け金が不正です' };
    if (!Number.isFinite(pay) || pay < 0 || pay > MAX_BALANCE) return { ok: false, error: 'invalid_proof', message: 'ベット控えの払戻が不正です' };
    if (!Number.isFinite(bn) || bn < 0 || bn > PG_MANBARI_BONUS_PROOF) return { ok: false, error: 'invalid_proof', message: 'ベット控えの祝儀が不正です' };
    const settled = t.stt === 'settled';
    const hit = !!t.hit, rf = !!t.rf;
    if (!settled) {
      if (pay !== 0 || bn !== 0 || hit || rf) return { ok: false, error: 'invalid_proof', message: 'ベット控えの状態が不正です' };
    } else {
      if (rf) {
        if (pay !== st || bn !== 0 || hit) return { ok: false, error: 'invalid_proof', message: '返還の控えが不正です' };
      } else if (hit) {
        if (!(pay > 0)) return { ok: false, error: 'invalid_proof', message: '的中の払戻が不正です' };
      } else if (pay !== 0 || bn !== 0) {
        return { ok: false, error: 'invalid_proof', message: '不的中の控えが不正です' };
      }
      if (bn !== 0 && bn !== PG_MANBARI_BONUS_PROOF) return { ok: false, error: 'invalid_proof', message: '万舟祝儀の控えが不正です' };
    }
    // 買い目（[combo, amt] または {t, amt}）
    const rawBets = Array.isArray(t.bets) ? t.bets : [];
    if (rawBets.length > PROOF_MAX_BETS) return { ok: false, error: 'invalid_proof', message: '買い目が多すぎます' };
    const bets = [];
    let betSum = 0;
    for (let b = 0; b < rawBets.length; b++) {
      const rb = rawBets[b];
      let combo = '', amt = NaN;
      if (Array.isArray(rb)) { combo = String(rb[0] == null ? '' : rb[0]); amt = Number(rb[1]); }
      else if (rb && typeof rb === 'object') { combo = String(rb.t == null ? '' : rb.t); amt = Number(rb.amt); }
      if (!/^[1-6]-[1-6]-[1-6]$/.test(combo) || !Number.isFinite(amt) || amt < 100 || amt % 100 !== 0 || amt > MAX_BALANCE) {
        return { ok: false, error: 'invalid_proof', message: '買い目の内容が不正です' };
      }
      bets.push([combo, amt]);
      betSum += amt;
    }
    if (betSum !== st) return { ok: false, error: 'invalid_proof', message: '掛け金と買い目の合計が一致しません' };
    ticketsNet += -st + (settled ? pay + bn : 0);
    totalStake += st;
    totalReturn += settled ? pay + bn : 0;
    if (bn === PG_MANBARI_BONUS_PROOF) {
      const mk = d + ':' + j + '-' + r;
      if (manbariKeys[mk]) return { ok: false, error: 'invalid_proof', message: '万舟祝儀が重複しています' };
      manbariKeys[mk] = true;
    }
    if (settled && !rf) checks.push({ d, j, r, st, pay, bn, hit, bets });
  }

  // ---- 復活ボーナス・VIP的中ボーナス ----
  let bonusNet = 0;
  const reviveDays = {};
  for (const rv of revives) {
    if (!rv || typeof rv !== 'object') return { ok: false, error: 'invalid_proof', message: '復活ボーナスの控えが不正です' };
    const d = String(rv.d == null ? '' : rv.d);
    const amt = Number(rv.amt);
    if (!PROOF_DATE_RE.test(d) || amt !== PG_REVIVE_AMT_PROOF) return { ok: false, error: 'invalid_proof', message: '復活ボーナスの控えが不正です' };
    if (proofWeekKeyOf(d) !== base.weekKey) continue;
    if (reviveDays[d]) return { ok: false, error: 'invalid_proof', message: '復活ボーナスが重複しています' };
    reviveDays[d] = true;
    bonusNet += amt;
  }
  for (const vb of vrBonus) {
    if (!vb || typeof vb !== 'object') return { ok: false, error: 'invalid_proof', message: 'VIP的中ボーナスの控えが不正です' };
    const d = String(vb.d == null ? '' : vb.d);
    const amt = Number(vb.amt);
    if (!PROOF_DATE_RE.test(d) || amt !== VR_HIT_BONUS_PROOF) return { ok: false, error: 'invalid_proof', message: 'VIP的中ボーナスの控えが不正です' };
    if (proofWeekKeyOf(d) !== base.weekKey) continue;
    bonusNet += amt;
  }

  const net = Math.round(ticketsNet + bonusNet);
  if (Math.abs(net - body.weeklyNet) > PROOF_TOL) {
    return { ok: false, error: 'invalid_score', message: 'スコアの検証に失敗しました（控えと申告値が一致しません）' };
  }
  // 掛け金の裏付け: 1週間の総掛け金は 開始額 + 払戻・祝儀等 を超えられない（残高以上は賭けられない）
  if (totalStake > PG_START_AMOUNT + totalReturn + bonusNet + PROOF_TOL) {
    return { ok: false, error: 'invalid_proof', message: '掛け金の裏付けが確認できませんでした' };
  }
  // 累計資産 = 過去週累計 + (残高 − 開始額)
  const cumulative = Math.round(wCum + (body.balance - PG_START_AMOUNT));
  if (Math.abs(cumulative - body.cumulativeAssets) > PROOF_TOL) {
    return { ok: false, error: 'invalid_cumulative', message: '累計資産の検証に失敗しました（控えと申告値が一致しません）' };
  }

  // ---- 公式 results との照合（結果が取得できる日のみ。古いアーカイブが無い日は形式チェックのみ） ----
  for (const c of checks) {
    const rj = await proofLoadResults(env, c.d, memo);
    if (!rj) continue;
    const vv = rj.venues[String(c.j)];
    const rr = vv && vv[String(c.r)];
    if (!rr) continue;
    if (rr.status === 'canceled' || rr.status === 'void') {
      // 中止・不成立は返還（控えでは rf=true になっているはず。ここは hit でない settled のまま来た場合の保険）
      return { ok: false, error: 'invalid_proof', message: '中止・不成立レースの控えが不正です' };
    }
    if (!Array.isArray(rr.o) || rr.o.length < 3) continue;
    const ord = rr.o.slice(0, 3).join('-');
    let hitAmt = 0;
    for (const b of c.bets) if (b[0] === ord) hitAmt += b[1];
    const expHit = hitAmt > 0;
    if (c.hit !== expHit) return { ok: false, error: 'invalid_proof', message: '的中判定が公式結果と一致しません' };
    const p = Number(rr.p);
    if (expHit && Number.isFinite(p) && p > 0) {
      const expPay = Math.round((hitAmt / 100) * p);
      if (c.pay !== expPay) return { ok: false, error: 'invalid_proof', message: '払戻が公式配当と一致しません' };
      if (c.bn > 0 && p < PG_MANBARI_P_PROOF) return { ok: false, error: 'invalid_proof', message: '万舟祝儀の対象ではないレースです' };
    }
    if (!expHit && (c.pay !== 0 || c.bn !== 0)) return { ok: false, error: 'invalid_proof', message: '不的中の控えが公式結果と一致しません' };
  }
  return { ok: true, net, cumulative };
}

/** 現在時刻(ms)が属する週の月曜日（JST基準）を YYYY-MM-DD で返す。週は月曜 0:00 JST リセット。 */
export function weekKeyAt(ms) {
  const shifted = new Date(ms + JST_OFFSET_MS);
  const dow = shifted.getUTCDay(); // 0=日 .. 6=土
  const diff = (dow + 6) % 7;      // 月曜=0
  const mondayUtc = Date.UTC(shifted.getUTCFullYear(), shifted.getUTCMonth(), shifted.getUTCDate()) - diff * DAY_MS;
  return new Date(mondayUtc).toISOString().slice(0, 10);
}

export function addDaysKey(key, n) {
  const p = String(key).split('-').map(Number);
  return new Date(Date.UTC(p[0], p[1] - 1, p[2]) + n * DAY_MS).toISOString().slice(0, 10);
}

/** 週のリセット時刻（翌週月曜 0:00 JST）を ISO 文字列で返す。 */
export function resetAtOf(weekKey) {
  const p = String(weekKey).split('-').map(Number);
  const mondayJstMs = Date.UTC(p[0], p[1] - 1, p[2]) - JST_OFFSET_MS;
  return new Date(mondayJstMs + WEEK_MS).toISOString();
}

/** ニックネームの正規化（一意性チェック・表示の両方で同じものを使う）。 */
export function normalizeNickname(raw) {
  if (typeof raw !== 'string') return '';
  let v = raw;
  try { v = v.normalize('NFKC'); } catch (e) { /* ignore */ }
  v = v.replace(/[\u0000-\u001F\u007F\u200B-\u200F\u2028-\u202E\u2060\uFEFF]/g, '');
  v = v.replace(/\s+/g, ' ').trim();
  return v;
}

/** ニックネーム検証: { ok:true, value } または { ok:false, error, message } */
export function validateNickname(raw) {
  const v = normalizeNickname(raw);
  if (!v) return { ok: false, error: 'invalid_nickname', message: 'ニックネームを入力してください（1〜10文字）' };
  if (NICK_BAD_RE.test(v)) return { ok: false, error: 'invalid_nickname', message: 'ニックネームに使用できない文字が含まれています' };
  if (Array.from(v).length > NICK_MAX) return { ok: false, error: 'invalid_nickname', message: 'ニックネームは10文字以内で入力してください' };
  if (!NICK_WORD_CHARS_RE.test(v)) return { ok: false, error: 'invalid_nickname', message: 'ニックネームは文字・数字を含めて入力してください（記号や絵文字だけは使えません）' };
  if (nickHasNgWord(v.toLowerCase())) return { ok: false, error: 'ng_word', message: 'そのニックネームは使用できません。別の名前にしてください' };
  if (RESERVED_NICKS.indexOf(v.toLowerCase()) >= 0) return { ok: false, error: 'reserved_nickname', message: 'そのニックネームは使用できません。別の名前にしてください' };
  return { ok: true, value: v };
}

// 2026-12-29: 管理人なりすまし防止。公式・管理人・運営・サイト名などを含む「新しい」ニックネーム登録/変更を弾く。
//   既存の登録済みニックネームは、そのまま使い続ける分には影響しない（変更する時だけチェック）。
//   管理人バッジ（isAdmin）はシステム生成の公式カードのみが持ち、ニックネーム文字列からは絶対に付かない。
const NICK_ADMIN_WORDS = ['管理人', '公式', 'official', 'ペガサス', 'ぺがさす', '運営', '🔱'];
export function nickLooksAdmin(raw) {
  const s = normalizeNickname(raw).toLowerCase();
  for (let i = 0; i < NICK_ADMIN_WORDS.length; i++) {
    if (s.indexOf(NICK_ADMIN_WORDS[i]) >= 0) return true;
  }
  return false;
}

function nickKeyOf(norm) { return 'nick:' + norm.toLowerCase(); }
function entryKeyOf(weekKey, clientId) { return 'entry:' + weekKey + ':' + clientId; }

function parseEntry(raw) {
  if (!raw) return null;
  try {
    const e = JSON.parse(raw);
    if (!e || typeof e !== 'object' || typeof e.clientId !== 'string') return null;
    return {
      clientId: e.clientId,
      nickname: typeof e.nickname === 'string' ? e.nickname : '',
      weeklyNet: Number.isFinite(Number(e.weeklyNet)) ? Math.round(Number(e.weeklyNet)) : 0,
      balance: Number.isFinite(Number(e.balance)) ? Number(e.balance) : 0,
      cumulativeAssets: Number.isFinite(Number(e.cumulativeAssets)) ? Math.round(Number(e.cumulativeAssets)) : 0,
      updatedAt: typeof e.updatedAt === 'string' ? e.updatedAt : ''
    };
  } catch (e) {
    return null;
  }
}

// ---------------------------------------------------------------- 累計資産（通算PGcoin資産）
//   毎週月曜0:00 JSTのリセットで確定した純収支（残高 − 100万）が前週までの累計資産に積み上がる。
//   クライアントは「累計資産 = 過去週の確定分の累計 + 今週の途中経過（残高 − 100万）」を送る。
function cumKeyOf(clientId) { return 'cum:' + clientId; }

function parseCum(raw, clientId) {
  if (!raw) return null;
  try {
    const o = JSON.parse(raw);
    if (!o || typeof o !== 'object') return null;
    const cid = typeof o.clientId === 'string' ? o.clientId : clientId;
    if (typeof cid !== 'string' || !CLIENT_ID_RE.test(cid)) return null;
    return {
      clientId: cid,
      nickname: typeof o.nickname === 'string' ? o.nickname : '',
      cumulativeAssets: Number.isFinite(Number(o.cumulativeAssets)) ? Math.round(Number(o.cumulativeAssets)) : 0,
      updatedAt: typeof o.updatedAt === 'string' ? o.updatedAt : ''
    };
  } catch (e) {
    return null;
  }
}

function rankCum(list) {
  const arr = list.slice().sort((a, b) => {
    if (b.cumulativeAssets !== a.cumulativeAssets) return b.cumulativeAssets - a.cumulativeAssets;
    const ta = Date.parse(a.updatedAt || 0) || 0;
    const tb = Date.parse(b.updatedAt || 0) || 0;
    if (ta !== tb) return ta - tb;
    return String(a.clientId).localeCompare(String(b.clientId));
  });
  arr.forEach((e, i) => { e.rank = i + 1; });
  return arr;
}

// 公開用（clientId は絶対に返さない。リクエスト元本人の行だけ isMe:true）。
function publicCum(e, clientId) {
  return {
    rank: e.rank,
    nickname: e.nickname || '',
    displayNickname: e.nickname || DEFAULT_NICK,
    cumulativeAssets: e.cumulativeAssets,
    isMe: !!clientId && e.clientId === clientId,
    updatedAt: e.updatedAt || ''
  };
}

// ---------------------------------------------------------------- KV list を使わないためのインデックス＋スナップショットキャッシュ
//  Cloudflare KV（無料プラン）は list が 1日1,000回まで。ランキング GET のたびに list を3回叩くと上限に達して
//  /api/ranking が 500（error 1101）になり、フロントがサンプル表示に落ちてしまう。そこで:
//   ・週間エントリ／累計資産の clientId 一覧を KV の idx:w:<weekKey> / idx:cum に持ち、GET は get だけで読む（list 0回）
//   ・インデックスが無い時だけ list で1回だけ作る（ブートストラップ。上限未達時のみ成功）
//   ・ランキング結果自体も caches.default＋Isolate内メモリに短時間（45秒）キャッシュして KV 読み取りを減らす
const RANK_SNAP_TTL = 45; // 秒
const VIP_SNAP_TTL = 20;  // 秒
let __rankMemo = { kv: null, key: '', at: 0, data: null };
let __vipMemo = { kv: null, date: '', at: 0, data: null };
function weekIdxKey(weekKey) { return 'idx:w:' + weekKey; }
const CUM_IDX_KEY = 'idx:cum';
function kvCacheApi() {
  try { if (typeof caches !== 'undefined' && caches && caches.default) return caches.default; } catch (e) { /* ignore */ }
  return null;
}
async function readIdx(kv, key) {
  try {
    const raw = await kv.get(key);
    if (!raw) return null;
    const arr = JSON.parse(raw);
    if (!Array.isArray(arr)) return null;
    return arr.filter((x) => typeof x === 'string' && CLIENT_ID_RE.test(x));
  } catch (e) { return null; }
}
async function writeIdx(kv, key, arr) {
  if (!kv || typeof kv.put !== 'function') return;
  try { await kv.put(key, JSON.stringify(Array.from(new Set(arr)).slice(0, MAX_ENTRIES))); } catch (e) { /* best-effort */ }
}
async function addIdx(kv, key, clientId) {
  if (!clientId || !CLIENT_ID_RE.test(clientId)) return;
  const cur = await readIdx(kv, key);
  if (!cur) return; // インデックス未作成（ブートストラップ前）は触らない（list で全件から作られる）
  if (cur.indexOf(clientId) >= 0) return;
  await writeIdx(kv, key, cur.concat([clientId]));
}
async function listIds(kv, prefix, strip) {
  const out = [];
  let cursor; let pages = 0;
  do {
    const res = await kv.list({ prefix, limit: 1000, cursor });
    ((res && res.keys) || []).forEach((k) => { const id = k.name.slice(strip); if (CLIENT_ID_RE.test(id)) out.push(id); });
    cursor = res && res.list_complete === false ? res.cursor : undefined;
    pages++;
  } while (cursor && out.length < MAX_ENTRIES && pages < 4);
  return out;
}

async function loadCum(kv) {
  const out = [];
  if (!kv) return out;
  let ids = await readIdx(kv, CUM_IDX_KEY);
  if (!ids) {
    let found;
    try { found = await listIds(kv, 'cum:', 4); } catch (e) { found = null; }
    if (!found) throw new Error('kv_list_unavailable');
    ids = found;
    await writeIdx(kv, CUM_IDX_KEY, ids);
  }
  if (!ids.length) return out;
  const vals = await Promise.all(ids.slice(0, MAX_ENTRIES).map((cid) => kv.get(cumKeyOf(cid))));
  ids.forEach((cid, i) => {
    const e = parseCum(vals[i], cid);
    if (!e || e.clientId !== cid) return;
    out.push(e);
  });
  return out;
}

function cumMeOf(list, clientId) {
  if (!clientId) return null;
  const e = list.find((x) => x.clientId === clientId);
  if (!e) return null;
  return {
    rank: e.rank,
    cumulativeAssets: e.cumulativeAssets,
    nickname: e.nickname || '',
    displayNickname: e.nickname || DEFAULT_NICK,
    total: list.length,
    inTop100: e.rank <= 100
  };
}

async function loadWeek(kv, weekKey) {
  const out = [];
  if (!kv) return out;
  const prefix = 'entry:' + weekKey + ':';
  let ids = await readIdx(kv, weekIdxKey(weekKey));
  if (!ids) {
    let found;
    try { found = await listIds(kv, prefix, prefix.length); } catch (e) { found = null; }
    if (!found) throw new Error('kv_list_unavailable');
    ids = found;
    await writeIdx(kv, weekIdxKey(weekKey), ids);
  }
  if (!ids.length) return out;
  const vals = await Promise.all(ids.slice(0, MAX_ENTRIES).map((cid) => kv.get(entryKeyOf(weekKey, cid))));
  ids.forEach((cid, i) => {
    const e = parseEntry(vals[i]);
    if (!e) return;
    // キーの clientId と中身が一致するものだけ採用
    if (cid !== e.clientId) return;
    out.push(e);
  });
  return out;
}

// ランキングのスナップショット（caches.default＋Isolateメモリ 45秒）。失敗時は null（or 直近のメモリ内データ）。
async function loadRankSnapshot(env, origin, now) {
  const kv = env && env.RANKING_KV;
  const base = baseInfo(now);
  const key = 'w:' + base.weekKey + ':p:' + base.prevWeekKey;
  const cacheKey = (origin || 'https://boat-pegasus.pages.dev') + '/__cache/rank-snapshot?week=' + base.weekKey + '&prev=' + base.prevWeekKey;
  const cache = kvCacheApi();
  if (cache && typeof cache.match === 'function') {
    try {
      const hit = await cache.match(new Request(cacheKey, { method: 'GET' }));
      if (hit) { const j = await hit.json(); if (j && j.ok) return j; }
    } catch (e) { /* ignore cache errors */ }
  }
  if (__rankMemo && __rankMemo.kv === kv && __rankMemo.key === key && __rankMemo.data && (now - __rankMemo.at) < RANK_SNAP_TTL * 1000) return __rankMemo.data;
  try {
    const [curRaw, prevRaw, cumRaw] = await Promise.all([loadWeek(kv, base.weekKey), loadWeek(kv, base.prevWeekKey), loadCum(kv)]);
    const cur = rankEntries(curRaw);
    const prev = rankEntries(prevRaw);
    const cumList = rankCum(cumRaw);
    const prevSnap = await ensurePrevFinal(kv, base.prevWeekKey, prev, now);
    const data = { ok: true, cur, prev, cum: cumList, prevSnap, updatedAt: new Date(now).toISOString() };
    __rankMemo = { kv, key, at: now, data };
    if (cache && typeof cache.put === 'function') {
      try {
        const store = new Response(JSON.stringify(data), { headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'public, max-age=' + RANK_SNAP_TTL } });
        await cache.put(new Request(cacheKey, { method: 'GET' }), store);
      } catch (e) { /* ignore cache errors */ }
    }
    return data;
  } catch (e) {
    if (__rankMemo && __rankMemo.kv === kv && __rankMemo.key === key && __rankMemo.data) return Object.assign({}, __rankMemo.data, { stale: true });
    return null;
  }
}
function clearRankSnapshot(origin, base) {
  __rankMemo = { kv: null, key: '', at: 0, data: null };
  const cache = kvCacheApi();
  if (cache && typeof cache.delete === 'function' && base) {
    try {
      const cacheKey = (origin || 'https://boat-pegasus.pages.dev') + '/__cache/rank-snapshot?week=' + base.weekKey + '&prev=' + base.prevWeekKey;
      Promise.resolve(cache.delete(new Request(cacheKey, { method: 'GET' }))).catch(() => {});
    } catch (e) { /* ignore */ }
  }
}
function clearVipMemo() {
  __vipMemo = { kv: null, date: '', at: 0, data: null };
}
// VIPルームの生ルーム一覧（Isolateメモリ 20秒キャッシュ）。失敗時は null（or 直近のメモリ内データ）。
async function loadVipRooms(kv, date, now) {
  const key = date;
  if (__vipMemo && __vipMemo.kv === kv && __vipMemo.date === key && __vipMemo.data && (now - __vipMemo.at) < VIP_SNAP_TTL * 1000) return __vipMemo.data;
  try {
    const prefix = 'viproom:' + date + ':';
    const rooms = {};
    let cursor; let pages = 0;
    do {
      const res = await kv.list({ prefix, limit: 1000, cursor });
      const keys = (res && res.keys) || [];
      const vals = await Promise.all(keys.map((k) => kv.get(k.name)));
      keys.forEach((k, i) => {
        const tail = k.name.slice(prefix.length);
        const m = /^(\d{2})-(\d{1,2})$/.exec(tail);
        if (!m) return;
        rooms[tail] = vipParseRoom(vals[i], date, m[1], Number(m[2]));
      });
      cursor = res && res.list_complete === false ? res.cursor : undefined;
      pages++;
    } while (cursor && pages < 4);
    __vipMemo = { kv, date: key, at: now, data: rooms };
    return rooms;
  } catch (e) {
    if (__vipMemo && __vipMemo.kv === kv && __vipMemo.date === key && __vipMemo.data) return __vipMemo.data;
    return null;
  }
}

/** weeklyNet 降順（同点は先に記録した順）で順位を振る。 */
function rankEntries(entries) {
  const arr = entries.slice().sort((a, b) => {
    if (b.weeklyNet !== a.weeklyNet) return b.weeklyNet - a.weeklyNet;
    const ta = Date.parse(a.updatedAt || 0) || 0;
    const tb = Date.parse(b.updatedAt || 0) || 0;
    if (ta !== tb) return ta - tb;
    return String(a.clientId).localeCompare(String(b.clientId));
  });
  arr.forEach((e, i) => { e.rank = i + 1; });
  return arr;
}

// 公開用（clientId は絶対に返さない。リクエスト元本人の行だけ isMe:true）。
function publicEntry(e, clientId) {
  return {
    rank: e.rank,
    nickname: e.nickname || '',
    displayNickname: e.nickname || DEFAULT_NICK,
    weeklyNet: e.weeklyNet,
    cumulativeAssets: e.cumulativeAssets || 0,
    tier: tierOfRank(e.rank),
    isMe: !!clientId && e.clientId === clientId,
    updatedAt: e.updatedAt || ''
  };
}

/** 先週の確定TOP10 も clientId を伏せて公開用に変換する。 */
function publicFinalTop10(snap, clientId) {
  const arr = (snap && Array.isArray(snap.top10)) ? snap.top10 : [];
  return arr.slice(0, FINAL_TOP_N).map((e) => ({
    rank: e.rank,
    nickname: e.nickname || '',
    displayNickname: e.nickname || DEFAULT_NICK,
    weeklyNet: e.weeklyNet,
    isMe: !!clientId && e.clientId === clientId
  }));
}

function meOf(list, clientId) {
  if (!clientId) return null;
  const e = list.find((x) => x.clientId === clientId);
  if (!e) return null;
  return {
    rank: e.rank,
    weeklyNet: e.weeklyNet,
    nickname: e.nickname || '',
    displayNickname: e.nickname || DEFAULT_NICK,
    total: list.length,
    inTop100: e.rank <= 100,
    top10: e.rank <= 10,
    tier: tierOfRank(e.rank)
  };
}

function finalKeyOf(weekKey) { return 'final:' + weekKey; }

/** 先週の週間確定スナップショット（TOP10）を KV から取得。無ければ先週エントリから作成して保存する。 */
async function ensurePrevFinal(kv, prevWeekKey, prevRanked, now) {
  const key = finalKeyOf(prevWeekKey);
  let snap = null;
  try {
    const raw = await kv.get(key);
    if (raw) {
      const p = JSON.parse(raw);
      if (p && Array.isArray(p.top10)) snap = p;
    }
  } catch (e) { snap = null; }
  if (snap) return snap;
  if (!prevRanked || !prevRanked.length) return null;
  const top10 = prevRanked.slice(0, FINAL_TOP_N).map((e) => ({
    rank: e.rank,
    clientId: e.clientId,
    nickname: e.nickname || '',
    displayNickname: e.nickname || DEFAULT_NICK,
    weeklyNet: e.weeklyNet
  }));
  snap = { weekKey: prevWeekKey, finalizedAt: new Date(now).toISOString(), top10 };
  try { await kv.put(key, JSON.stringify(snap), { expirationTtl: FINAL_TTL }); } catch (e) { /* snapshot is best-effort */ }
  return snap;
}

function snapshotRankOf(snap, clientId) {
  if (!snap || !clientId || !Array.isArray(snap.top10)) return null;
  const e = snap.top10.find((x) => x && x.clientId === clientId);
  if (!e || !(e.rank <= FINAL_TOP_N)) return null;
  return {
    rank: e.rank,
    weeklyNet: e.weeklyNet,
    nickname: e.nickname || '',
    displayNickname: e.nickname || DEFAULT_NICK,
    weekKey: snap.weekKey,
    final: true
  };
}

function baseInfo(now) {
  const weekKey = weekKeyAt(now);
  const prevWeekKey = addDaysKey(weekKey, -7);
  return {
    weekKey,
    prevWeekKey,
    weekStart: weekKey,
    weekEnd: addDaysKey(weekKey, 7),
    resetAt: resetAtOf(weekKey)
  };
}

/** GET /api/ranking?clientId=... */
export async function handleGet(url, env, now) {
  now = typeof now === 'number' ? now : Date.now();
  const base = baseInfo(now);
  const kv = env && env.RANKING_KV;
  if (!kv) {
    return jsonResponse(Object.assign({
      ok: true, ready: false, reason: 'kv_not_bound',
      total: 0, ranking: [], prevRanking: [], prevTop10: [], prevFinal: null, me: null, prevMe: null, prevMeFinal: null,
      cumTotal: 0, cumRanking: [], cumMe: null,
      updatedAt: new Date(now).toISOString()
    }, base));
  }
  const rawCid = url.searchParams.get('clientId') || '';
  const clientId = CLIENT_ID_RE.test(rawCid) ? rawCid : '';
  // KV list 上限対策: スナップショットキャッシュ経由で取得（失敗時は null → 503 JSON、500 にはしない）
  const snap = await loadRankSnapshot(env, url.origin, now);
  if (!snap) {
    return jsonResponse(Object.assign({
      ok: false, ready: false, error: 'kv_unavailable',
      message: 'ランキングを一時的に取得できませんでした。少し時間をおいて再読み込みしてください。',
      total: 0, ranking: [], prevRanking: [], prevTop10: [], prevFinal: null, me: null, prevMe: null, prevMeFinal: null,
      cumTotal: 0, cumRanking: [], cumMe: null, updatedAt: new Date(now).toISOString()
    }, base), 503);
  }
  const cur = snap.cur || [];
  const prev = snap.prev || [];
  const cumList = snap.cum || [];
  // 週替わり後の最初の GET で先週 TOP10 を確定スナップショットとして保存（翌週の FINAL RANK 用）
  const prevSnap = snap.prevSnap || null;
  // prevTop10 も含め、応答のリスト要素には他人の clientId を一切含めない（なりすまし防止・2026-12-27）
  const prevTop10 = publicFinalTop10(prevSnap, clientId);
  const prevMeFinal = snapshotRankOf(prevSnap, clientId);
  let prevMe = meOf(prev, clientId);
  if (prevMeFinal) {
    prevMe = {
      rank: prevMeFinal.rank, weeklyNet: prevMeFinal.weeklyNet, nickname: prevMeFinal.nickname,
      displayNickname: prevMeFinal.displayNickname, total: prev.length, inTop100: true, top10: true, final: true
    };
  }
  return jsonResponse(Object.assign({
    ok: true, ready: true,
    total: cur.length,
    ranking: cur.slice(0, 100).map((e) => publicEntry(e, clientId)),
    prevRanking: prev.slice(0, 100).map((e) => publicEntry(e, clientId)),
    cumTotal: cumList.length,
    cumRanking: cumList.slice(0, 100).map((e) => publicCum(e, clientId)),
    cumMe: cumMeOf(cumList, clientId),
    prevTop10,
    prevFinal: prevSnap ? { weekKey: prevSnap.weekKey, finalizedAt: prevSnap.finalizedAt } : null,
    me: meOf(cur, clientId),
    prevMe,
    prevMeFinal,
    updatedAt: snap.updatedAt || new Date(now).toISOString()
  }, base));
}

/** POST /api/ranking */
export async function handlePost(request, env, now) {
  now = typeof now === 'number' ? now : Date.now();
  const base = baseInfo(now);
  let body;
  try {
    body = await request.json();
  } catch (e) {
    return jsonResponse({ ok: false, error: 'invalid_json', message: 'リクエストの形式が不正です' }, 400);
  }
  if (!body || typeof body !== 'object' || Array.isArray(body)) {
    return jsonResponse({ ok: false, error: 'invalid_json', message: 'リクエストの形式が不正です' }, 400);
  }
  const kv = env && env.RANKING_KV;
  if (!kv) {
    return jsonResponse({ ok: false, ready: false, error: 'kv_not_bound', message: 'ランキング準備中です' }, 503);
  }

  // clientId
  const clientId = typeof body.clientId === 'string' ? body.clientId : '';
  if (!CLIENT_ID_RE.test(clientId)) {
    return jsonResponse({ ok: false, error: 'invalid_client_id', message: 'クライアントIDが不正です' }, 400);
  }
  // 2026-12-28: 送信項目は許可リストのみ（total / rank / week / bets / vipPosts 等の余分な項目による上書きを拒否）
  for (const k of Object.keys(body)) {
    if (POST_ALLOWED_FIELDS.indexOf(k) < 0) {
      return jsonResponse({ ok: false, error: 'invalid_field', message: '送信内容に不正な項目が含まれています' }, 400);
    }
  }
  // 連打対策（同一IP 30回/分・同一clientId 15回/分 を超えたら 429）
  if (await rateLimitExceeded(kv, 'rank_ip', clientIpOf(request), 30, 60)) return rateLimitedResponse();
  if (await rateLimitExceeded(kv, 'rank_cid', clientId, 15, 60)) return rateLimitedResponse();
  // weekKey（形式のみ検証。保存先はサーバー時刻の現在週を正とする）
  if (body.weekKey !== undefined && body.weekKey !== null && (typeof body.weekKey !== 'string' || !WEEK_KEY_RE.test(body.weekKey))) {
    return jsonResponse({ ok: false, error: 'invalid_week_key', message: '週キーが不正です' }, 400);
  }
  // weeklyNet（数値・整数・異常値上限チェック）
  if (typeof body.weeklyNet !== 'number' || !Number.isFinite(body.weeklyNet)) {
    return jsonResponse({ ok: false, error: 'invalid_score', message: 'スコアが不正です' }, 400);
  }
  const weeklyNet0 = Math.round(body.weeklyNet);
  if (Math.abs(weeklyNet0) > MAX_WEEKLY_NET) {
    return jsonResponse({ ok: false, error: 'invalid_score', message: 'スコアが上限を超えています' }, 400);
  }
  let weeklyNet = weeklyNet0;
  // balance（数値・0以上・異常値上限チェック）
  if (typeof body.balance !== 'number' || !Number.isFinite(body.balance) || body.balance < 0 || body.balance > MAX_BALANCE) {
    return jsonResponse({ ok: false, error: 'invalid_balance', message: '残高が不正です' }, 400);
  }
  const balance = Math.round(body.balance);
  // 明らかな不正値ガード: 今週の純増（weeklyNet）は残高 − 開始額（1,000,000）と一致するのが正常。
  //  ・残高の裏付けを超える純増（残高−1,000,000 より +10,000 超）→ 弾く
  //  ・残高と純増の食い違いが極端（±5,000万超）→ 弾く
  const backedNet = balance - PG_START_AMOUNT;
  if (weeklyNet - backedNet > SCORE_DRIFT_TOL || Math.abs(weeklyNet - backedNet) > SCORE_ABSURD_DIFF) {
    return jsonResponse({ ok: false, error: 'invalid_score', message: 'スコアと残高が一致しないため保存できませんでした。画面を再読み込みしてお試しください' }, 400);
  }
  // 累計資産（通算）: 省略時は既存の累計値を維持（0で上書きしない）
  let cumulativeAssets = null;
  if (body.cumulativeAssets !== undefined && body.cumulativeAssets !== null) {
    if (typeof body.cumulativeAssets !== 'number' || !Number.isFinite(body.cumulativeAssets) || Math.abs(body.cumulativeAssets) > MAX_CUM) {
      return jsonResponse({ ok: false, error: 'invalid_cumulative', message: '累計資産が不正です' }, 400);
    }
    cumulativeAssets = Math.round(body.cumulativeAssets);
  }

  // 2026-12-28: wallet 証明（ベット控え・祝儀・復活ボーナス・残高・過去週累計）を再計算して公式結果と照合し、
  //  サーバー側で検証できた値だけを保存する（自己申告の weeklyNet / cumulativeAssets を信用しない）。
  const proof = await verifyWalletProof(env, body, base);
  if (!proof.ok) {
    return jsonResponse({ ok: false, error: proof.error, message: proof.message }, 400);
  }
  weeklyNet = proof.net;
  cumulativeAssets = proof.cumulative;
  // 現在の保存済みエントリ（今週）
  const eKey = entryKeyOf(base.weekKey, clientId);
  const existing = parseEntry(await kv.get(eKey));
  // 2026-12-28: まったくの新規 clientId（今週 entry も累計 cum も無い）の初回申告は ±500万まで（一発で1位を名乗る偽装を防ぐ）
  if (!existing) {
    let hasCum = false;
    try { hasCum = !!(await kv.get(cumKeyOf(clientId))); } catch (e) { hasCum = false; }
    if (!hasCum && (Math.abs(weeklyNet) > MAX_FIRST_SCORE || Math.abs(cumulativeAssets) > MAX_FIRST_SCORE)) {
      return jsonResponse({ ok: false, error: 'invalid_score', message: '初回登録できるスコアの上限（±500万PGcoin）を超えています' }, 400);
    }
  }
  // 明らかな不正値ガード: 累計資産 − 今週の純増（= 過去週の確定分）は同じ週の間ずっと一定。
  //  ここが極端に動く申告（累計資産だけを差し替える等、±5,000万超）は 400 で弾く。
  if (existing && cumulativeAssets !== null) {
    const prevPast = Math.round(existing.cumulativeAssets || 0) - Math.round(existing.weeklyNet || 0);
    const newPast = cumulativeAssets - weeklyNet;
    if (Math.abs(newPast - prevPast) > SCORE_ABSURD_DIFF) {
      return jsonResponse({ ok: false, error: 'invalid_cumulative', message: '累計資産の整合性が確認できませんでした。画面を再読み込みしてお試しください' }, 400);
    }
  }
  // 現在のニックネーム（cnick → 無ければ既存エントリの名前）
  let prevNormRaw = await kv.get('cnick:' + clientId);
  let prevNorm = typeof prevNormRaw === 'string' ? prevNormRaw : (existing && existing.nickname ? existing.nickname.toLowerCase() : '');

  // nickname: undefined/null は既存を維持、'' は未設定（名無しのVIP）として扱う
  let finalNick = existing ? (existing.nickname || '') : '';
  if (body.nickname !== undefined && body.nickname !== null) {
    if (typeof body.nickname !== 'string') {
      return jsonResponse({ ok: false, error: 'invalid_nickname', message: 'ニックネームが不正です' }, 400);
    }
    // ''（未設定）は「名無しのVIP」として仮参加可
    if (normalizeNickname(body.nickname) !== '') {
      const nv = validateNickname(body.nickname);
      if (!nv.ok) return jsonResponse({ ok: false, error: nv.error, message: nv.message }, 400);
      if (nv.value.toLowerCase() !== prevNorm && nickLooksAdmin(nv.value)) {
        return jsonResponse({ ok: false, error: 'reserved_nickname', message: 'そのニックネームは使用できません。別の名前にしてください' }, 400);
      }
      finalNick = nv.value;
    } else {
      finalNick = '';
    }
  }
  const finalNorm = finalNick ? finalNick.toLowerCase() : '';

  // ニックネーム一意性（重複禁止）: 別の clientId が同じ正規化ニックネームを使っていたら 409
  if (finalNorm) {
    const owner = await kv.get(nickKeyOf(finalNorm));
    if (owner && owner !== clientId) {
      return jsonResponse({
        ok: false, error: 'duplicate_nickname',
        message: 'このニックネームはすでに使用されています'
      }, 409);
    }
  }

  // ニックネームの変更: 新しい nick: を確保し、古い nick: を解放
  //   KV put 上限時は中途半端な状態を残さないよう、書けた分を戻して kv_write_limit を返す
  const nickWas = prevNorm;
  const nickChange = finalNorm !== prevNorm;
  if (nickChange) {
    if (finalNorm) {
      if (!(await kvPutStrict(kv, nickKeyOf(finalNorm), clientId))) return kvWriteLimitResponse();
    }
    if (!(await kvPutStrict(kv, 'cnick:' + clientId, finalNorm))) {
      if (finalNorm) { try { await kv.delete(nickKeyOf(finalNorm)); } catch (e) { /* ignore */ } }
      return kvWriteLimitResponse();
    }
    if (prevNorm) {
      try {
        const cur = await kv.get(nickKeyOf(prevNorm));
        if (cur === clientId) await kv.delete(nickKeyOf(prevNorm));
      } catch (e) { /* ignore */ }
    }
    prevNorm = finalNorm;
  } else if (finalNorm && !prevNormRaw) {
    // 旧バージョンで保存されたエントリ（cnick なし）の保険
    if (!(await kvPutStrict(kv, 'cnick:' + clientId, finalNorm))) return kvWriteLimitResponse();
  }

  const updatedAt = new Date(now).toISOString();
  if (cumulativeAssets === null) {
    const prevCum = parseCum(await kv.get(cumKeyOf(clientId)), clientId);
    cumulativeAssets = prevCum ? prevCum.cumulativeAssets : 0;
  }
  const record = { clientId, nickname: finalNick, weeklyNet, balance, cumulativeAssets, updatedAt };
  if (!(await kvPutStrict(kv, eKey, JSON.stringify(record), { expirationTtl: ENTRY_TTL }))) {
    // 記録が書けなかった → 先に書き換えたニックネーム予約を元へ戻す（best-effort）
    if (nickChange) {
      try {
        if (finalNorm) await kv.delete(nickKeyOf(finalNorm));
        if (nickWas) await kv.put('cnick:' + clientId, nickWas);
      } catch (e) { /* ignore */ }
    }
    return kvWriteLimitResponse();
  }
  // 累計資産（通算）ストア: 累計ランキング用（週をまたいで保持）。失敗しても今週分は保存済みなので続行
  const cumRecord = { clientId, nickname: finalNick, cumulativeAssets, updatedAt };
  if (!(await kvPutStrict(kv, cumKeyOf(clientId), JSON.stringify(cumRecord), { expirationTtl: CUM_TTL }))) {
    console.error('kv put failed (cum) - entry saved, continuing', clientId);
  }
  // KV list 上限対策: clientId インデックスへ追記（未作成の時は list 側でブートストラップ）
  await addIdx(kv, weekIdxKey(base.weekKey), clientId);
  await addIdx(kv, CUM_IDX_KEY, clientId);
  try { clearRankSnapshot((function () { try { return new URL(request.url).origin; } catch (e) { return ''; } })(), base); } catch (e) { /* ignore */ }

  // 順位計算: KV の結果に今回の書き込みを必ず重ねる（結果整合の取りこぼし対策）
  let list = [];
  try { list = await loadWeek(kv, base.weekKey); } catch (e) { list = []; }
  const merged = list.filter((e) => e.clientId !== clientId);
  merged.push(record);
  const ranked = rankEntries(merged);
  const me = meOf(ranked, clientId);

  return jsonResponse({
    ok: true, ready: true,
    weekKey: base.weekKey,
    prevWeekKey: base.prevWeekKey,
    weekEnd: base.weekEnd,
    resetAt: base.resetAt,
    rank: me ? me.rank : null,
    total: ranked.length,
    inTop100: !!(me && me.inTop100),
    top10: !!(me && me.top10),
    weeklyNet: record.weeklyNet,
    cumulativeAssets: record.cumulativeAssets,
    tier: me ? tierOfRank(me.rank) : 'vip',
    nickname: record.nickname,
    displayNickname: record.nickname || DEFAULT_NICK,
    updatedAt
  });
}


// ================================================================ 2027-01-01 一時メンテナンス: ランキングKVのテストアカウント削除
//   検証で登録されたテストアカウント（RANK_PURGE_TEST_ALLOW に完全一致するニックネームのみ）を KV から削除する。
//   ・POST /api/ranking/purge-test  body: { key: '<合言葉>', dryRun?: true }
//   ・合言葉そのものはコードに置かず、SHA-256 ハッシュだけを保持（比較は crypto.subtle）。
//   ・許可リスト以外は絶対に消さない。nick:{名前} が指す clientId のものだけを対象にする。
//   ★ 削除作業の完了後、このルーティング・ハンドラ・定数はリポジトリから削除する。
const RANK_PURGE_TEST_ALLOW = ['テスト太郎', 'ペガサス太郎'];
const RANK_PURGE_TEST_SHA256 = 'c7a2867a8ae0c04d1bed9637af7a99b3c3343bb7846581e148df916abaffe31c';

async function rankPurgeSha256Hex(s) {
  const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(String(s)));
  return Array.from(new Uint8Array(buf)).map((x) => x.toString(16).padStart(2, '0')).join('');
}

async function handleRankPurgeTest(request, env, url) {
  if (request.method !== 'POST') return jsonResponse({ ok: false, error: 'method_not_allowed' }, 405);
  let body;
  try { body = await request.json(); } catch (e) { return jsonResponse({ ok: false, error: 'invalid_json' }, 400); }
  const keyHash = await rankPurgeSha256Hex(body && body.key ? body.key : '');
  if (keyHash !== RANK_PURGE_TEST_SHA256) return jsonResponse({ ok: false, error: 'forbidden' }, 403);
  const kv = env && env.RANKING_KV;
  if (!kv) return jsonResponse({ ok: false, error: 'kv_not_bound' }, 503);
  const now = Date.now();
  const base = baseInfo(now);
  const dryRun = !!(body && body.dryRun);
  const idxW = [];
  try {
    let cursor; let pages = 0;
    do {
      const res = await kv.list({ prefix: 'idx:w:', limit: 1000, cursor });
      ((res && res.keys) || []).forEach((k) => idxW.push(k.name));
      cursor = res && res.list_complete === false ? res.cursor : undefined;
      pages++;
    } while (cursor && pages < 4);
  } catch (e) { /* ignore */ }
  const report = [];
  for (const rawNick of RANK_PURGE_TEST_ALLOW) {
    const norm = normalizeNickname(rawNick).toLowerCase();
    const cidRaw = await kv.get(nickKeyOf(norm));
    if (!cidRaw) { report.push({ nickname: rawNick, found: false }); continue; }
    const cid = String(cidRaw);
    const cnick = await kv.get('cnick:' + cid);
    if (cnick !== null && cnick !== norm) { report.push({ nickname: rawNick, found: true, skipped: 'cnick_mismatch' }); continue; }
    const keys = new Set([nickKeyOf(norm), 'cnick:' + cid, cumKeyOf(cid), entryKeyOf(base.weekKey, cid), entryKeyOf(base.prevWeekKey, cid)]);
    for (const ik of idxW) keys.add(entryKeyOf(ik.slice('idx:w:'.length), cid));
    const found = [];
    for (const k of Array.from(keys)) {
      let v = null;
      try { v = await kv.get(k); } catch (e) { v = null; }
      if (v !== null && v !== undefined) found.push({ key: k, value: String(v).slice(0, 400) });
    }
    const finals = [];
    if (!dryRun) {
      for (const f of found) { try { await kv.delete(f.key); } catch (e) { /* ignore */ } }
      for (const ik of idxW.concat([CUM_IDX_KEY])) {
        try {
          const arr = await readIdx(kv, ik);
          if (arr && arr.indexOf(cid) >= 0) {
            await writeIdx(kv, ik, arr.filter((x) => x !== cid));
            finals.push('idx_updated:' + ik);
          }
        } catch (e) { /* ignore */ }
      }
      try {
        const fk = finalKeyOf(base.prevWeekKey);
        const fRaw = await kv.get(fk);
        if (fRaw) {
          const snap = JSON.parse(fRaw);
          if (snap && Array.isArray(snap.top10)) {
            const keep = snap.top10.filter((e) => e && e.clientId !== cid);
            if (keep.length !== snap.top10.length) {
              keep.forEach((e, i) => { e.rank = i + 1; });
              snap.top10 = keep;
              await kv.put(fk, JSON.stringify(snap), { expirationTtl: FINAL_TTL });
              finals.push('final_snapshot_updated:' + fk);
            }
          }
        }
      } catch (e) { /* ignore */ }
      clearRankSnapshot(url.origin, base);
    }
    report.push({ nickname: rawNick, found: true, clientId: cid.slice(0, 3) + '…' + cid.slice(-2), count: found.length, items: found, extra: finals });
  }
  return jsonResponse({ ok: true, dryRun: dryRun, weekKey: base.weekKey, prevWeekKey: base.prevWeekKey, report: report });
}

const MARKER = '<meta name="pegasus-rank-api" content="1">';

// ================================================================ データ引き継ぎ（別ブラウザ・機種変更用）
//   短いコード PGS-XXXX-XXXX（I・L・O・0・1 を除く31種の英大文字数字8桁＝約8.5e11通り）を RANKING_KV に保存。
//   ・create : 現在の clientId・nickname・balance・weeklyNet・wallet（PGcoin残高・投票履歴など）を保存してコードを返す。
//              再発行すると同じ clientId の古いコードは無効化（有効なコードは常に最新の1つ）。TTL 180日。
//   ・restore: コードから保存データを返す。総当たり対策として同一IP 1時間30回まで（KV カウンタ・TTL 1時間）。
const TRANSFER_TTL = 180 * 24 * 60 * 60;
const TRANSFER_ALPHABET = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789';
const TRANSFER_MAX_WALLET = 400 * 1024; // 400KB を超える wallet は拒否
const TRANSFER_RL_MAX = 30;
const TRANSFER_RL_TTL = 3600;

export function transferNormCode(raw) {
  const s = String(raw == null ? '' : raw).toUpperCase().replace(/[^A-Z0-9]/g, '');
  if (s.length !== 11 || !s.startsWith('PGS')) return '';
  return 'PGS-' + s.slice(3, 7) + '-' + s.slice(7, 11);
}

function transferGenCode() {
  const bytes = new Uint8Array(8);
  crypto.getRandomValues(bytes);
  let out = '';
  for (let i = 0; i < 8; i++) out += TRANSFER_ALPHABET[bytes[i] % TRANSFER_ALPHABET.length];
  return 'PGS-' + out.slice(0, 4) + '-' + out.slice(4);
}

function transferCleanWallet(w) {
  if (w == null) return null;
  if (typeof w !== 'object' || Array.isArray(w)) return undefined;
  let s;
  try { s = JSON.stringify(w); } catch (e) { return undefined; }
  if (typeof s !== 'string' || s.length > TRANSFER_MAX_WALLET) return undefined;
  return w;
}

/** POST /api/transfer/create */
export async function handleTransferCreate(request, env, now) {
  now = typeof now === 'number' ? now : Date.now();
  let body;
  try {
    body = await request.json();
  } catch (e) {
    return jsonResponse({ ok: false, error: 'invalid_json', message: 'リクエストの形式が不正です' }, 400);
  }
  if (!body || typeof body !== 'object' || Array.isArray(body)) {
    return jsonResponse({ ok: false, error: 'invalid_json', message: 'リクエストの形式が不正です' }, 400);
  }
  const kv = env && env.RANKING_KV;
  if (!kv) {
    return jsonResponse({ ok: false, ready: false, error: 'kv_not_bound', message: '引き継ぎ機能は準備中です' }, 503);
  }
  const clientId = typeof body.clientId === 'string' ? body.clientId : '';
  if (!CLIENT_ID_RE.test(clientId)) {
    return jsonResponse({ ok: false, error: 'invalid_client_id', message: 'クライアントIDが不正です' }, 400);
  }
  // 連打対策（引き継ぎコード発行: 同一IP 10回/10分・同一clientId 5回/10分 を超えたら 429）
  if (await rateLimitExceeded(kv, 'trfc_ip', clientIpOf(request), 10, 600)) return rateLimitedResponse();
  if (await rateLimitExceeded(kv, 'trfc_cid', clientId, 5, 600)) return rateLimitedResponse();
  if (typeof body.balance !== 'number' || !Number.isFinite(body.balance) || body.balance < 0 || body.balance > MAX_BALANCE) {
    return jsonResponse({ ok: false, error: 'invalid_balance', message: '残高が不正です' }, 400);
  }
  const balance = Math.round(body.balance);
  let weeklyNet = 0;
  let weeklyNetGiven = false;
  if (body.weeklyNet !== undefined && body.weeklyNet !== null) {
    if (typeof body.weeklyNet !== 'number' || !Number.isFinite(body.weeklyNet) || Math.abs(body.weeklyNet) > MAX_WEEKLY_NET) {
      return jsonResponse({ ok: false, error: 'invalid_score', message: 'スコアが不正です' }, 400);
    }
    weeklyNet = Math.round(body.weeklyNet);
    weeklyNetGiven = true;
  }
  // 明らかな不正値ガード: weeklyNet を申告する場合は 残高 − 開始額（1,000,000）と一致するのが正常
  if (weeklyNetGiven) {
    const backedNet = balance - PG_START_AMOUNT;
    if (weeklyNet - backedNet > SCORE_DRIFT_TOL || Math.abs(weeklyNet - backedNet) > SCORE_ABSURD_DIFF) {
      return jsonResponse({ ok: false, error: 'invalid_score', message: 'スコアと残高が一致しないため保存できませんでした。画面を再読み込みしてお試しください' }, 400);
    }
  }
  let nickname = '';
  if (body.nickname !== undefined && body.nickname !== null) {
    if (typeof body.nickname !== 'string') {
      return jsonResponse({ ok: false, error: 'invalid_nickname', message: 'ニックネームが不正です' }, 400);
    }
    if (normalizeNickname(body.nickname) !== '') {
      const nv = validateNickname(body.nickname);
      if (!nv.ok) return jsonResponse({ ok: false, error: nv.error, message: nv.message }, 400);
      nickname = nv.value;
    }
  }
  const wallet = transferCleanWallet(body.wallet);
  if (wallet === undefined) {
    return jsonResponse({ ok: false, error: 'invalid_wallet', message: '保存データが大きすぎるか形式が不正です' }, 400);
  }

  // コード生成（万一の衝突は最大3回まで再試行）
  let code = '';
  for (let i = 0; i < 3 && !code; i++) {
    const c = transferGenCode();
    const dup = await kv.get('trf:' + c);
    if (!dup) code = c;
  }
  if (!code) {
    return jsonResponse({ ok: false, error: 'code_generation_failed', message: '引き継ぎコードの発行に失敗しました。もう一度お試しください' }, 500);
  }
  const prevCodeRaw = await kv.get('trfcur:' + clientId);
  const createdAt = new Date(now).toISOString();
  const record = { v: 1, clientId, nickname, balance, weeklyNet, wallet, createdAt, updatedAt: createdAt };
  if (!(await kvPutStrict(kv, 'trf:' + code, JSON.stringify(record), { expirationTtl: TRANSFER_TTL }))) {
    return kvWriteLimitResponse();
  }
  if (!(await kvPutStrict(kv, 'trfcur:' + clientId, code, { expirationTtl: TRANSFER_TTL }))) {
    try { await kv.delete('trf:' + code); } catch (e) { /* ignore */ }
    return kvWriteLimitResponse();
  }
  // 再発行: 同じ clientId の古いコードは無効化（最新の1コードのみ有効）
  if (prevCodeRaw && prevCodeRaw !== code) {
    try { await kv.delete('trf:' + prevCodeRaw); } catch (e) { /* ignore */ }
  }
  return jsonResponse({
    ok: true,
    code,
    expiresAt: new Date(now + TRANSFER_TTL * 1000).toISOString(),
    nickname,
    balance,
    weeklyNet,
    createdAt
  });
}

/** POST /api/transfer/restore */
export async function handleTransferRestore(request, env, now) {
  now = typeof now === 'number' ? now : Date.now();
  let body;
  try {
    body = await request.json();
  } catch (e) {
    return jsonResponse({ ok: false, error: 'invalid_json', message: 'リクエストの形式が不正です' }, 400);
  }
  if (!body || typeof body !== 'object' || Array.isArray(body)) {
    return jsonResponse({ ok: false, error: 'invalid_json', message: 'リクエストの形式が不正です' }, 400);
  }
  const kv = env && env.RANKING_KV;
  if (!kv) {
    return jsonResponse({ ok: false, ready: false, error: 'kv_not_bound', message: '引き継ぎ機能は準備中です' }, 503);
  }
  const code = transferNormCode(body.code);
  if (!code) {
    return jsonResponse({ ok: false, error: 'invalid_code', message: '引き継ぎコードの形式が正しくありません（例：PGS-XXXX-XXXX）' }, 400);
  }
  // 総当たり対策: 同一IPあたり1時間30回まで
  const ip = String(request.headers.get('cf-connecting-ip') || '').trim();
  if (ip) {
    const rlKey = 'trfrl:' + ip;
    const cnt = parseInt((await kv.get(rlKey)) || '0', 10) || 0;
    if (cnt >= TRANSFER_RL_MAX) {
      return jsonResponse({ ok: false, error: 'too_many_attempts', message: '試行回数が多すぎます。しばらくしてからお試しください' }, 429);
    }
    try { await kv.put(rlKey, String(cnt + 1), { expirationTtl: TRANSFER_RL_TTL }); } catch (e) { /* ignore */ }
  }
  const raw = await kv.get('trf:' + code);
  if (!raw) {
    return jsonResponse({ ok: false, error: 'code_not_found', message: '引き継ぎコードが見つかりません。入力違いか有効期限切れ（180日）の可能性があります' }, 404);
  }
  let rec;
  try { rec = JSON.parse(raw); } catch (e) { rec = null; }
  if (!rec || typeof rec !== 'object' || typeof rec.clientId !== 'string' || !CLIENT_ID_RE.test(rec.clientId)) {
    return jsonResponse({ ok: false, error: 'code_not_found', message: '引き継ぎコードが見つかりません。入力違いか有効期限切れ（180日）の可能性があります' }, 404);
  }
  return jsonResponse({
    ok: true,
    code,
    clientId: rec.clientId,
    nickname: typeof rec.nickname === 'string' ? rec.nickname : '',
    balance: Number.isFinite(Number(rec.balance)) ? Math.max(0, Math.round(Number(rec.balance))) : 0,
    weeklyNet: Number.isFinite(Number(rec.weeklyNet)) ? Math.round(Number(rec.weeklyNet)) : 0,
    wallet: (rec.wallet && typeof rec.wallet === 'object' && !Array.isArray(rec.wallet)) ? rec.wallet : null,
    createdAt: typeof rec.createdAt === 'string' ? rec.createdAt : '',
    updatedAt: typeof rec.updatedAt === 'string' ? rec.updatedAt : ''
  });
}

// ================================================================ VIPルーム（おすすめ6R限定・みんなの予想投稿・試作版）
// 自由文ゼロ: 3連単フォーメーション（MAX12点）＋定型タグ（最大3個）＋リアクション（hot=激アツ / ride=乗ります）。
const VIP_DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
const VIP_TAGS = ['イン逃げ鉄板', '差し・まくり', '穴狙い', '展示◎', 'モーター注目', '自信あり', '波乱警戒'];
const VIP_MAX_TAGS = 3;
const VIP_MAX_COMBOS = 12;
const VIP_MAX_POSTS = 200;       // 1部屋あたりの投稿上限
const VIP_ROOM_TTL = 3 * 24 * 60 * 60; // 3日
// 2026-12-29: 管理人ペガサス公式予想カード（フロント生成・KV非保存）のリアクション専用ID。
//   公式カードは posts 配列には入れず、リアクションだけを room.adminReacts に保存する（順位・収支には無関係）。
const VIP_ADMIN_POST_ID = 'admin-official';

function vipRoomKey(date, jcd, rno) { return 'viproom:' + date + ':' + jcd + '-' + rno; }

function vipParseAdminReacts(o) {
  const a = (o && o.adminReacts && typeof o.adminReacts === 'object') ? o.adminReacts : {};
  const clean = (arr) => (Array.isArray(arr) ? arr.filter((x) => typeof x === 'string').slice(0, 500) : []);
  return { hot: clean(a.hot), ride: clean(a.ride) };
}

function vipParseRoom(raw, date, jcd, rno) {
  const empty = { date, jcd, rno, posts: [], adminReacts: { hot: [], ride: [] }, updatedAt: '' };
  if (!raw) return empty;
  try {
    const o = JSON.parse(raw);
    if (!o || typeof o !== 'object' || !Array.isArray(o.posts)) return empty;
    return { date: o.date || date, jcd: o.jcd || jcd, rno: Number(o.rno) || rno, posts: o.posts, adminReacts: vipParseAdminReacts(o), updatedAt: o.updatedAt || '' };
  } catch (e) { return empty; }
}

function vipValidateJcd(v) {
  const s = String(v == null ? '' : v).trim();
  if (!/^\d{1,2}$/.test(s)) return '';
  const n = parseInt(s, 10);
  if (n < 1 || n > 24) return '';
  return String(n).padStart(2, '0');
}
function vipValidateRno(v) {
  const n = Number(v);
  if (!Number.isInteger(n) || n < 1 || n > 12) return 0;
  return n;
}
function vipValidatePos(arr) {
  if (!Array.isArray(arr)) return null;
  const out = [];
  for (const v of arr) {
    const n = Number(v);
    if (!Number.isInteger(n) || n < 1 || n > 6) return null;
    if (out.indexOf(n) < 0) out.push(n);
  }
  out.sort((a, b) => a - b);
  return out;
}
// 2026-12-28: 3連単シングル（1点ずつ追加した買い目文字列 "1-2-3" の配列）を検証。
//   1〜6号艇・3艇はすべて異なること。重複は除去。1件でも不正があれば null。
function vipValidateSingles(arr) {
  if (!Array.isArray(arr)) return null;
  const out = [];
  for (const v of arr) {
    if (typeof v !== 'string') return null;
    const m = /^([1-6])-([1-6])-([1-6])$/.exec(v.trim());
    if (!m) return null;
    const a = m[1], b = m[2], c = m[3];
    if (a === b || b === c || a === c) return null;
    const c2 = a + '-' + b + '-' + c;
    if (out.indexOf(c2) < 0) out.push(c2);
  }
  return out;
}
function vipCombosOf(form) {
  const out = [];
  for (const a of form.first) for (const b of form.second) for (const c of form.third) {
    if (a === b || b === c || a === c) continue;
    out.push(a + '-' + b + '-' + c);
  }
  return out;
}
// 3連単ボックス: 選んだ艇から3艇を並べる全順列（3艇=6点・4艇=24点）
function vipBoxCombos(box) {
  const out = [];
  for (const a of box) for (const b of box) {
    if (b === a) continue;
    for (const c of box) {
      if (c === a || c === b) continue;
      out.push(a + '-' + b + '-' + c);
    }
  }
  return out;
}
// 2026-12-27: VIPルームのボックスは BOX①/BOX② の最大2セット（各BOX最大3艇=6点）。
//   新形式: form.boxes = [[1,2,3],[1,4,5]]（空のBOXは無視）/ 旧形式: form.box = [1,2,3] も引き続き受理。
function vipValidateBoxes(raw) {
  if (!Array.isArray(raw) || raw.length < 1 || raw.length > 2) return null;
  const out = [];
  for (const bx of raw) {
    const v = vipValidatePos(bx);
    if (!v) return null;
    if (v.length > 3) return null;
    if (v.length) out.push(v);
  }
  if (!out.length) return null;
  return out;
}
function vipBoxesCombos(boxes) {
  const seen = new Set();
  const out = [];
  for (const b of boxes) for (const c of vipBoxCombos(b)) {
    if (!seen.has(c)) { seen.add(c); out.push(c); }
  }
  return out;
}
function vipValidateTags(arr) {
  if (arr === undefined || arr === null) return { ok: true, value: [] };
  if (!Array.isArray(arr)) return { ok: false, error: 'invalid_tags', message: '定型タグの形式が不正です' };
  const out = [];
  for (const t of arr) {
    if (typeof t !== 'string' || VIP_TAGS.indexOf(t) < 0) return { ok: false, error: 'invalid_tags', message: '使用できない定型タグが含まれています' };
    if (out.indexOf(t) < 0) out.push(t);
  }
  if (out.length > VIP_MAX_TAGS) return { ok: false, error: 'too_many_tags', message: '定型タグは' + VIP_MAX_TAGS + '個までです' };
  return { ok: true, value: out };
}
function vipNewPostId(now) {
  return 'p' + Number(now).toString(36) + Math.random().toString(36).slice(2, 8);
}

/** 投稿時の週間ランキング順位（RANKING_KV の今週 entry）から肩書きバッジを作る。 */
async function vipBadgeFor(kv, clientId, now) {
  try {
    const list = rankEntries(await loadWeek(kv, weekKeyAt(now)));
    const me = list.find((e) => e.clientId === clientId);
    if (me && me.rank) {
      const rank = me.rank;
      const tier = tierOfRank(rank);
      const nm = tier === 'diamond' ? 'DIAMOND VIP' : (tier === 'platinum' ? 'PLATINUM VIP' : (tier === 'gold' ? 'GOLD VIP' : 'VIP'));
      return { rank, tier, label: (tier === 'vip' ? 'VIP' : ('週間' + rank + '位 ' + nm)) };
    }
  } catch (e) { /* fall through */ }
  return { rank: null, tier: 'vip', label: 'VIP' };
}

/** 公開用の投稿（clientId や他ユーザーのリアクションIDは返さない）。 */
function vipPublicPost(p, clientId) {
  const hotList = (p.reactions && Array.isArray(p.reactions.hot)) ? p.reactions.hot : [];
  const rideList = (p.reactions && Array.isArray(p.reactions.ride)) ? p.reactions.ride : [];
  const b = (p.badge && typeof p.badge === 'object') ? p.badge : {};
  const f = (p.form && typeof p.form === 'object') ? p.form : {};
  return {
    id: p.id,
    nickname: p.nickname || '',
    badge: {
      rank: (Number.isFinite(Number(b.rank)) && Number(b.rank) > 0) ? Number(b.rank) : null,
      tier: (b.tier === 'diamond' || b.tier === 'platinum' || b.tier === 'gold') ? b.tier : 'vip',
      label: typeof b.label === 'string' && b.label ? b.label : 'VIP'
    },
    form: (f.mode === 'box' && (Array.isArray(f.boxes) || Array.isArray(f.box)))
      ? (Array.isArray(f.boxes)
          ? {
              mode: 'box',
              boxes: f.boxes.filter((a) => Array.isArray(a) && a.length).map((a) => a.slice()),
              box: [].concat(...f.boxes.filter((a) => Array.isArray(a))),
              first: [], second: [], third: []
            }
          : { mode: 'box', box: f.box, first: [], second: [], third: [] })
      : (f.mode === 'single'
        ? {
            mode: 'single',
            singles: Array.isArray(f.singles) ? f.singles.slice() : [],
            first: [], second: [], third: []
          }
        : {
            first: Array.isArray(f.first) ? f.first : [],
            second: Array.isArray(f.second) ? f.second : [],
            third: Array.isArray(f.third) ? f.third : []
          }),
    combos: Array.isArray(p.combos) ? p.combos : [],
    tags: Array.isArray(p.tags) ? p.tags : [],
    createdAt: p.createdAt || '',
    hot: hotList.length,
    ride: rideList.length,
    mine: {
      hot: !!clientId && hotList.indexOf(clientId) >= 0,
      ride: !!clientId && rideList.indexOf(clientId) >= 0
    },
    isMine: !!clientId && p.clientId === clientId
  };
}

// VIPルーム投稿の表示順: 👑 PLATINUM VIP（1〜5位・順位昇順）→ 🥇 GOLD VIP（6〜10位・順位昇順）→ 一般（新着順）
function vipTierRank(p) {
  const b = (p && p.badge && typeof p.badge === 'object') ? p.badge : {};
  const tier = b.tier === 'diamond' ? 0 : (b.tier === 'platinum' ? 1 : (b.tier === 'gold' ? 2 : 3));
  const rank = Number.isFinite(Number(b.rank)) && Number(b.rank) > 0 ? Number(b.rank) : 999;
  return { tier, rank };
}
function vipPostOrder(a, b) {
  const ta = vipTierRank(a), tb = vipTierRank(b);
  if (ta.tier !== tb.tier) return ta.tier - tb.tier;
  if (ta.tier < 3 && ta.rank !== tb.rank) return ta.rank - tb.rank;
  return String(b.createdAt || '').localeCompare(String(a.createdAt || ''));
}

async function vipPutRoom(kv, rKey, room, now) {
  room.updatedAt = new Date(now).toISOString();
  let ok = true;
  try {
    await kv.put(rKey, JSON.stringify({ date: room.date, jcd: room.jcd, rno: room.rno, posts: room.posts, adminReacts: vipParseAdminReacts(room), updatedAt: room.updatedAt }), { expirationTtl: VIP_ROOM_TTL });
  } catch (e) {
    console.error('viproom kv put failed', e && e.message ? e.message : String(e));
    ok = false;
  }
  try { clearVipMemo(); } catch (e) { /* ignore */ }
  return ok;
}

/** GET /api/viproom?date=YYYY-MM-DD&clientId=... → その日の VIPルーム投稿を全部屋分返す。 */
export async function handleVipGet(url, env, now) {
  now = typeof now === 'number' ? now : Date.now();
  const date = url.searchParams.get('date') || '';
  if (!VIP_DATE_RE.test(date)) {
    return jsonResponse({ ok: false, error: 'invalid_date', message: '日付が不正です' }, 400);
  }
  const kv = env && env.RANKING_KV;
  const rawCid = url.searchParams.get('clientId') || '';
  const clientId = CLIENT_ID_RE.test(rawCid) ? rawCid : '';
  if (!kv) {
    return jsonResponse({ ok: true, ready: false, date, rooms: {}, total: 0, updatedAt: new Date(now).toISOString() });
  }
  const allRooms = await loadVipRooms(kv, date, now);
  if (!allRooms) {
    return jsonResponse({ ok: false, ready: false, error: 'kv_unavailable', message: 'VIPルームを一時的に取得できませんでした。少し時間をおいて再読み込みしてください。', date, rooms: {}, total: 0, updatedAt: new Date(now).toISOString() }, 503);
  }
  const rooms = {};
  let total = 0;
  Object.keys(allRooms).forEach((tail) => {
    const m = /^(\d{2})-(\d{1,2})$/.exec(tail);
    if (!m) return;
    const room = allRooms[tail];
    const posts = room.posts
      .filter((p) => p && typeof p === 'object' && typeof p.id === 'string')
      .slice()
      .sort(vipPostOrder)
      .map((p) => vipPublicPost(p, clientId));
    total += posts.length;
    const ar = vipParseAdminReacts(room);
    rooms[tail] = {
      date, jcd: m[1], rno: Number(m[2]), posts,
      admin: {
        hot: ar.hot.length,
        ride: ar.ride.length,
        mineHot: !!clientId && ar.hot.indexOf(clientId) >= 0,
        mineRide: !!clientId && ar.ride.indexOf(clientId) >= 0
      }
    };
  });
  return jsonResponse({ ok: true, ready: true, date, rooms, total, updatedAt: new Date(now).toISOString() });
}


// ---- VIPルーム 締切ロック（後出しジャンケン防止）: 締切時刻を過ぎた / 確定 / 中止・不成立 のレースは投稿不可 ----
const VIP_JST_OFFSET = 9 * 60 * 60 * 1000;
function vipJstParts(ms) {
  const d = new Date(ms + VIP_JST_OFFSET);
  return { date: d.toISOString().slice(0, 10), mins: d.getUTCHours() * 60 + d.getUTCMinutes() };
}
async function vipCloseCheck(env, date, jcd, rno, now) {
  const jp = vipJstParts(now);
  if (date < jp.date) return { open: false, error: 'race_closed', message: '締切済み・受付終了' };
  // 2026-12-28: 未来日のVIP投稿を拒否（未来日は締切判定が効かず後出し投稿の抜け道になっていた）
  if (date > jp.date) return { open: false, error: 'race_not_open', message: '開催日当日になるまで投稿できません' };
  let closeMin = null;
  try {
    if (env && env.ASSETS && typeof env.ASSETS.fetch === 'function') {
      const res = await env.ASSETS.fetch(new Request('https://boat-pegasus.pages.dev/data/' + jcd + '.json'));
      if (res && res.ok) {
        const data = await res.json();
        if (data && String(data.date) === date && Array.isArray(data.races)) {
          const race = data.races[rno - 1];
          const m = race && /^(\d{1,2}):(\d{2})$/.exec(String(race.t || ''));
          if (m) closeMin = parseInt(m[1], 10) * 60 + parseInt(m[2], 10);
        }
      }
      const rr = await env.ASSETS.fetch(new Request('https://boat-pegasus.pages.dev/data/results.json'));
      if (rr && rr.ok) {
        const rj = await rr.json();
        if (rj && String(rj.date) === date && rj.venues) {
          const e = rj.venues[jcd] && rj.venues[jcd][String(rno)];
          if (e && (e.status === 'canceled' || e.status === 'void')) {
            return { open: false, error: 'race_closed', message: (e.status === 'void' ? '不成立' : '中止') + '・受付終了' };
          }
        }
      }
    }
  } catch (e) { /* ASSETS 未対応（テスト等）は日付のみで判定 */ }
  if (closeMin != null && date === jp.date && jp.mins >= closeMin) {
    return { open: false, error: 'race_closed', message: '締切済み・受付終了' };
  }
  return { open: true };
}

/** POST /api/viproom */
export async function handleVipPost(request, env, now) {
  now = typeof now === 'number' ? now : Date.now();
  let body;
  try {
    body = await request.json();
  } catch (e) {
    return jsonResponse({ ok: false, error: 'invalid_json', message: 'リクエストの形式が不正です' }, 400);
  }
  if (!body || typeof body !== 'object' || Array.isArray(body)) {
    return jsonResponse({ ok: false, error: 'invalid_json', message: 'リクエストの形式が不正です' }, 400);
  }
  const kv = env && env.RANKING_KV;
  if (!kv) {
    return jsonResponse({ ok: false, ready: false, error: 'kv_not_bound', message: 'VIPルーム準備中です' }, 503);
  }
  const clientId = typeof body.clientId === 'string' ? body.clientId : '';
  if (!CLIENT_ID_RE.test(clientId)) {
    return jsonResponse({ ok: false, error: 'invalid_client_id', message: 'クライアントIDが不正です' }, 400);
  }
  // 連打対策（VIPルーム投稿・リアクション・削除: 同一IP 60回/分・同一clientId 30回/分 を超えたら 429）
  if (await rateLimitExceeded(kv, 'vip_ip', clientIpOf(request), 60, 60)) return rateLimitedResponse();
  if (await rateLimitExceeded(kv, 'vip_cid', clientId, 30, 60)) return rateLimitedResponse();
  const action = (typeof body.action === 'string' && body.action) ? body.action : 'post';
  if (action !== 'post' && action !== 'react' && action !== 'delete') {
    return jsonResponse({ ok: false, error: 'invalid_action', message: '操作が不正です' }, 400);
  }
  const date = typeof body.date === 'string' ? body.date : '';
  if (!VIP_DATE_RE.test(date)) {
    return jsonResponse({ ok: false, error: 'invalid_date', message: '日付が不正です' }, 400);
  }
  const jcd = vipValidateJcd(body.jcd);
  const rno = vipValidateRno(body.rno);
  if (!jcd || !rno) {
    return jsonResponse({ ok: false, error: 'invalid_race', message: 'レース指定が不正です' }, 400);
  }
  const rKey = vipRoomKey(date, jcd, rno);
  // 投稿は締切前のみ（後出し防止）。リアクション・取消は従来どおり可能。
  if (action === 'post') {
    const gate = await vipCloseCheck(env, date, jcd, rno, now);
    if (!gate.open) return jsonResponse({ ok: false, error: gate.error, message: gate.message }, 403);
  }
  const room = vipParseRoom(await kv.get(rKey), date, jcd, rno);
  if (action === 'react') return vipHandleReact(kv, rKey, room, body, clientId, now);
  if (action === 'delete') return vipHandleDelete(kv, rKey, room, body, clientId, now);
  return vipHandlePost(kv, rKey, room, body, clientId, date, jcd, rno, now);
}

async function vipHandlePost(kv, rKey, room, body, clientId, date, jcd, rno, now) {
  // 1人1レース1投稿まで
  if (room.posts.some((p) => p && p.clientId === clientId)) {
    return jsonResponse({ ok: false, error: 'already_posted', message: 'このレースはすでに投稿済みです（1人1レース1投稿まで）' }, 409);
  }
  if (room.posts.length >= VIP_MAX_POSTS) {
    return jsonResponse({ ok: false, error: 'room_full', message: 'この部屋の投稿が上限に達しました' }, 429);
  }
  // 買い目: 3連単フォーメーション（1〜6号艇・MAX12点）
  const f = body.form;
  if (!f || typeof f !== 'object' || Array.isArray(f)) {
    return jsonResponse({ ok: false, error: 'invalid_formation', message: '買い目の形式が不正です' }, 400);
  }
  let form, combos;
  if (f.mode === 'box') {
    if (Array.isArray(f.boxes)) {
      // 新形式: BOX①/BOX②（各BOX最大3艇・最大2セット・合計は重複を除いて最大12点）
      const boxes = vipValidateBoxes(f.boxes);
      if (!boxes) {
        return jsonResponse({ ok: false, error: 'invalid_formation', message: 'ボックスは各BOX最大3艇・2セットまでで指定してください' }, 400);
      }
      form = { mode: 'box', boxes, box: [].concat(...boxes) };
      combos = vipBoxesCombos(boxes);
      if (!combos.length) {
        return jsonResponse({ ok: false, error: 'empty_formation', message: 'ボックスは各BOX 3艇ずつ選んでください' }, 400);
      }
    } else {
      // 旧形式（1セット）互換: box=[1,2,3]
      const box = vipValidatePos(f.box);
      if (!box) {
        return jsonResponse({ ok: false, error: 'invalid_formation', message: '買い目は1〜6号艇で指定してください' }, 400);
      }
      form = { mode: 'box', box };
      combos = vipBoxCombos(box);
      if (!combos.length) {
        return jsonResponse({ ok: false, error: 'empty_formation', message: 'ボックスは3艇以上選んでください' }, 400);
      }
    }
  } else if (f.mode === 'single') {
    // 2026-12-28: 3連単シングル（1点ずつ追加した買い目の配列）
    const singles = vipValidateSingles(f.singles);
    if (!singles) {
      return jsonResponse({ ok: false, error: 'invalid_formation', message: '買い目は1〜6号艇の3連単（例: 1-2-3）で指定してください' }, 400);
    }
    if (!singles.length) {
      return jsonResponse({ ok: false, error: 'empty_formation', message: '「＋ 買い目に追加」で買い目を追加してください' }, 400);
    }
    form = { mode: 'single', singles };
    combos = singles;
  } else {
    const first = vipValidatePos(f.first), second = vipValidatePos(f.second), third = vipValidatePos(f.third);
    if (!first || !second || !third) {
      return jsonResponse({ ok: false, error: 'invalid_formation', message: '買い目は1〜6号艇で指定してください' }, 400);
    }
    form = { first, second, third };
    combos = vipCombosOf(form);
    if (!combos.length) {
      return jsonResponse({ ok: false, error: 'empty_formation', message: '1着・2着・3着の艇番を選んでください' }, 400);
    }
  }
  if (combos.length > VIP_MAX_COMBOS) {
    return jsonResponse({ ok: false, error: 'too_many_combos', message: '買い目は12点以内にしてください' }, 400);
  }
  // 定型タグ（自由文なし・最大3個）
  const tagsV = vipValidateTags(body.tags);
  if (!tagsV.ok) return jsonResponse({ ok: false, error: tagsV.error, message: tagsV.message }, 400);
  // ニックネーム登録済みのユーザーのみ（KV の今週 entry / cnick から取得。なりすまし防止のため body の名前は使わない）
  const curEntry = parseEntry(await kv.get(entryKeyOf(weekKeyAt(now), clientId)));
  let cnick = '';
  try { cnick = (await kv.get('cnick:' + clientId)) || ''; } catch (e) { cnick = ''; }
  const nickVal = validateNickname((curEntry && curEntry.nickname) || cnick);
  if (!nickVal.ok) {
    return jsonResponse({ ok: false, error: 'nickname_required', message: 'ニックネームを登録してから投稿してください' }, 403);
  }
  const badge = await vipBadgeFor(kv, clientId, now);
  let pid = vipNewPostId(now);
  for (let i = 0; i < 5 && room.posts.some((p) => p && p.id === pid); i++) pid = vipNewPostId(now + i + 1);
  const post = {
    id: pid, clientId, nickname: nickVal.value, badge, form, combos, tags: tagsV.value,
    createdAt: new Date(now).toISOString(), reactions: { hot: [], ride: [] }
  };
  room.posts.push(post);
  if (!(await vipPutRoom(kv, rKey, room, now))) {
    // KV put 上限時は投稿を確定させない（画面上に残さず、既存の投稿はそのまま）
    room.posts.pop();
    return kvWriteLimitResponse();
  }
  return jsonResponse({ ok: true, ready: true, date, jcd, rno, post: vipPublicPost(post, clientId) });
}

async function vipHandleReact(kv, rKey, room, body, clientId, now) {
  const postId = typeof body.postId === 'string' ? body.postId : '';
  const type = (body.type === 'hot' || body.type === 'ride') ? body.type : '';
  if (!postId || !type) {
    return jsonResponse({ ok: false, error: 'invalid_react', message: 'リアクションの指定が不正です' }, 400);
  }
  // 2026-12-29: 管理人ペガサス公式予想カードへのリアクション（post ではなく room.adminReacts に保存）
  if (postId === VIP_ADMIN_POST_ID) {
    const ar = vipParseAdminReacts(room);
    room.adminReacts = ar;
    const arList = ar[type];
    const arAlready = arList.indexOf(clientId) >= 0;
    if (!arAlready) {
      arList.push(clientId);
      if (!(await vipPutRoom(kv, rKey, room, now))) {
        arList.pop();
        return kvWriteLimitResponse();
      }
    }
    return jsonResponse({
      ok: true, ready: true, postId, type, already: arAlready,
      hot: ar.hot.length, ride: ar.ride.length,
      mineHot: ar.hot.indexOf(clientId) >= 0,
      mineRide: ar.ride.indexOf(clientId) >= 0
    });
  }
  const post = room.posts.find((p) => p && p.id === postId);
  if (!post) return jsonResponse({ ok: false, error: 'post_not_found', message: '投稿が見つかりません' }, 404);
  if (!post.reactions || typeof post.reactions !== 'object') post.reactions = {};
  if (!Array.isArray(post.reactions.hot)) post.reactions.hot = [];
  if (!Array.isArray(post.reactions.ride)) post.reactions.ride = [];
  const list = post.reactions[type];
  const already = list.indexOf(clientId) >= 0;
  if (!already) {
    list.push(clientId);
    if (!(await vipPutRoom(kv, rKey, room, now))) {
      list.pop();
      return kvWriteLimitResponse();
    }
  }
  return jsonResponse({
    ok: true, ready: true, postId, type, already,
    hot: post.reactions.hot.length,
    ride: post.reactions.ride.length,
    mineHot: post.reactions.hot.indexOf(clientId) >= 0,
    mineRide: post.reactions.ride.indexOf(clientId) >= 0
  });
}

/** 自分の投稿の取り消し（1人1レース1投稿のリセット・テストデータの後始末用）。 */
async function vipHandleDelete(kv, rKey, room, body, clientId, now) {
  const postId = typeof body.postId === 'string' ? body.postId : '';
  const idx = postId ? room.posts.findIndex((p) => p && p.id === postId) : -1;
  if (idx < 0) return jsonResponse({ ok: false, error: 'post_not_found', message: '投稿が見つかりません' }, 404);
  if (room.posts[idx].clientId !== clientId) {
    return jsonResponse({ ok: false, error: 'forbidden', message: '自分の投稿のみ取り消せます' }, 403);
  }
  const post0 = room.posts[idx];
  room.posts.splice(idx, 1);
  if (room.posts.length === 0) {
    // 2026-12-29: 管理人公式カードへのリアクション（adminReacts）が残っていればキーは消さずに保存し直す
    const arLeft = vipParseAdminReacts(room);
    if (arLeft.hot.length || arLeft.ride.length) {
      if (!(await vipPutRoom(kv, rKey, room, now))) {
        room.posts.splice(idx, 0, post0);
        return kvWriteLimitResponse();
      }
      return jsonResponse({ ok: true, ready: true, deleted: true, postId });
    }
    try {
      await kv.delete(rKey);
    } catch (e) {
      room.posts.splice(idx, 0, post0);
      console.error('viproom kv delete failed', e && e.message ? e.message : String(e));
      return kvWriteLimitResponse();
    }
    try { clearVipMemo(); } catch (e) { /* ignore */ }
  } else {
    if (!(await vipPutRoom(kv, rKey, room, now))) {
      room.posts.splice(idx, 0, post0);
      return kvWriteLimitResponse();
    }
  }
  return jsonResponse({ ok: true, ready: true, deleted: true, postId });
}


// ================================================================ 来場者カウンター（GET /api/visits）
//  ■ 1人来たら確実に +1（2026-12-27 夜 修正）
//    ・旧実装は isolate メモリに 20件 or 5分 溜めてから KV へまとめて書き込んでいたため、
//      その間に isolate が入れ替わると未保存分が消え、カウンターが 25 / 2,957 のまま止まった。
//    ・新実装: 1回の GET /api/visits ごとに、KV の単一キー visits:state を読み → today / total を +1 →
//      その場で KV へ書き戻す（1 visit = 1 put）。応答は保存後の値を返すので、誰がいつ見ても同じ数字になる。
//    ・KV 無料枠は put 1,000回/日。1日1,000アクセスまでは確実に保存でき、上限（429）に達した時だけ
//      isolate メモリに未保存分を保持し、次のアクセスで再挑戦する（表示は止めない）。
//    ・JST の日付が替わったら today は 1 から、total は前日までの累計に +1 で積み上げる。
//    ・KV が空（初回）のときだけ旧キー visits:d:YYYY-MM-DD / visits:total → 旧・外部カウンター（Abacus）の順で
//      引き継ぐ。それでも取れない時は today/total を null で返し、1 などの嘘の数字を作らない。
//  KV: visits:state = {"day":"YYYY-MM-DD","today":N,"total":M,"sources":{"today":{src:N},"total":{src:N}}}（JST日付・単一キー）
//  ※ sources（流入元集計: 2026-12-27）は同じ visits:state に相乗り保存。KV put は 1回のまま（無料枠の追加消費ゼロ）。
//    src は区分名だけ（x / note / yt / ig / tiktok / google / yahoo / bing / other / direct）。IP・Cookie・フルURLは扱わない。
//    一般ユーザーへの応答（/api/visits）に sources は含めない。確認用は /api/visits/sources（X-Admin-Key または ?key=）。
const VISIT_STATE_KEY = 'visits:state';
const VISIT_SRC_KEYS = ['x', 'note', 'yt', 'ig', 'tiktok', 'google', 'yahoo', 'bing', 'other', 'direct'];
const VISIT_SNAP_TTL = 30;   // 共有スナップショットの TTL（秒）
const VISIT_ABACUS = 'https://abacus.jasoncameron.dev/get/';
// KV put が上限等で失敗した時だけ使う isolate ローカルの未保存値（{ day, today, total, sources }）
let __visitPending = null;
// 2026-12-28: 同一IPの短時間連打・リロードによる KV put 浪費を抑えるための isolate メモリ重複抑止。
//  ・同一IPから 5分以内の /api/visits は KV に書かず、直近に返した値をそのまま返す（カウントしない）。
//  ・これは「同一人物の連打・連続リロードで KV 無料枠 1,000put/日 を食いつぶさない」ためのもので、
//    別の人の来場は従来どおり 1回=1put で確実に +1 する。
//  ・cf-connecting-ip が無いリクエスト（ローカル検証等）は従来どおり毎回 +1（重複抑止しない）。
const VISIT_DEDUPE_SEC = 300;
const VISIT_DEDUPE_MAX = 5000;
const __visitSeen = new Map();

/** 流入元の区分名を正規化（未知の値は other、空は direct）。 */
export function visitNormalizeSrc(v) {
  const s = String(v == null ? '' : v).trim().toLowerCase().slice(0, 64);
  if (!s) return 'direct';
  if (VISIT_SRC_KEYS.indexOf(s) >= 0) return s;
  if (s === 'twitter' || s === 't.co' || /(^|\.)(x\.com|twitter\.com|t\.co)$/.test(s)) return 'x';
  if (/(^|\.)note\.com$/.test(s)) return 'note';
  if (s === 'youtube' || s === 'youtu.be' || /(^|\.)(youtube\.com|youtu\.be)$/.test(s)) return 'yt';
  if (s === 'instagram' || /(^|\.)instagram\.com$/.test(s)) return 'ig';
  if (s === 'tt' || /(^|\.)tiktok\.com$/.test(s)) return 'tiktok';
  if (/(^|\.)google\.[a-z.]+$/.test(s)) return 'google';
  if (/(^|\.)yahoo\.(co\.jp|com)$/.test(s)) return 'yahoo';
  if (/(^|\.)bing\.com$/.test(s)) return 'bing';
  return 'other';
}

function visitCleanCounts(obj) {
  const out = {};
  if (!obj || typeof obj !== 'object') return out;
  for (const k of VISIT_SRC_KEYS) {
    const n = Number(obj[k]);
    if (isFinite(n) && n > 0) out[k] = Math.floor(n);
  }
  return out;
}

function visitParseSources(sources, sameDay) {
  const s = (sources && typeof sources === 'object') ? sources : {};
  return { today: sameDay ? visitCleanCounts(s.today) : {}, total: visitCleanCounts(s.total) };
}

export function visitDayKey(now) {
  return new Date(now + JST_OFFSET_MS).toISOString().slice(0, 10);
}

async function visitFetchAbacus(path) {
  try {
    const ctrl = typeof AbortController !== 'undefined' ? new AbortController() : null;
    const timer = ctrl ? setTimeout(() => ctrl.abort(), 1500) : null;
    const r = await fetch(VISIT_ABACUS + path, ctrl ? { signal: ctrl.signal } : {});
    if (timer) clearTimeout(timer);
    if (!r.ok) return 0;
    const j = await r.json();
    const v = Number(j && j.value);
    return isFinite(v) && v > 0 ? Math.floor(v) : 0;
  } catch (e) { return 0; }
}

function visitCacheApi() {
  try { if (typeof caches !== 'undefined' && caches && caches.default) return caches.default; } catch (e) { /* ignore */ }
  return null;
}
function visitSnapRequest(origin) {
  return new Request(String(origin || 'https://boat-pegasus.pages.dev') + '/api/visits?__snapshot=1', { method: 'GET' });
}
async function visitSnapPut(cache, origin, snap) {
  if (!cache || !snap) return;
  try {
    await cache.put(visitSnapRequest(origin), new Response(JSON.stringify(snap), {
      status: 200,
      headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'public, max-age=' + VISIT_SNAP_TTL }
    }));
  } catch (e) { /* ignore */ }
}

/** visits:state（無ければ旧キー → Abacus）から今日の基準値を読む。取れなければ null。 */
async function visitReadState(kv, day) {
  try {
    const raw = await kv.get(VISIT_STATE_KEY);
    if (raw) {
      const j = JSON.parse(raw);
      const total = Number(j && j.total);
      if (j && typeof j.day === 'string' && isFinite(total) && total > 0) {
        const today = (j.day === day) ? Math.max(0, Math.floor(Number(j.today) || 0)) : 0;
        const sources = visitParseSources(j.sources, j.day === day);
        return { day: day, today: today, total: Math.floor(total), sources: sources };
      }
    }
  } catch (e) { /* ignore */ }
  // 旧キー（visits:d:YYYY-MM-DD / visits:total）からの引き継ぎ
  let bd = null, ba = null;
  try {
    const [d0, a0] = await Promise.all([kv.get('visits:d:' + day), kv.get('visits:total')]);
    bd = parseInt(d0, 10); ba = parseInt(a0, 10);
  } catch (e) { /* ignore */ }
  if (isFinite(ba) && ba > 0) {
    return { day: day, today: (isFinite(bd) && bd > 0 ? bd : 0), total: ba, sources: { today: {}, total: {} } };
  }
  // KV 未作成: 旧・外部カウンターから引き継ぎを試す（失敗したら null のまま＝1 に化けさせない）
  const [bt, bday] = await Promise.all([visitFetchAbacus('mansyu-boat/visits'), visitFetchAbacus('mansyu-boat-d-' + day + '/visits')]);
  if (bt > 0) return { day: day, today: (bday > 0 ? bday : 0), total: bt, sources: { today: {}, total: {} } };
  return null;
}

export async function handleVisit(url, env, now, request) {
  now = typeof now === 'number' ? now : Date.now();
  const kv = env && env.RANKING_KV;
  if (!kv) {
    return jsonResponse({ ok: false, ready: false, error: 'kv_not_bound', today: null, total: null }, 503);
  }
  const day = visitDayKey(now);
  const origin = (url && url.origin) || 'https://boat-pegasus.pages.dev';
  const cache = visitCacheApi();
  // 流入元は ?src= の区分名だけを見る（URL・IP・Cookieは保存しない）
  let src = 'direct';
  try { src = visitNormalizeSrc(url && url.searchParams ? url.searchParams.get('src') : ''); } catch (e) { src = 'direct'; }

  // 0) 同一IP・短時間（5分）の重複抑止: KV には書かず、直近に保存/返却した値を返す
  let vIp = '';
  try { vIp = clientIpOf(request); } catch (e) { vIp = ''; }
  if (vIp) {
    const seen = __visitSeen.get(vIp);
    if (seen && seen.day === day && (now - seen.at) < VISIT_DEDUPE_SEC * 1000) {
      return jsonResponse({ ok: true, ready: true, date: day, today: seen.today, total: seen.total, pending: 0 });
    }
  }

  // 1) 基準値: この isolate の未保存値（前回の put が 429 だった時）→ KV の順で読む
  if (__visitPending && __visitPending.day !== day) __visitPending = null;
  let base = __visitPending ? __visitPending : null;
  if (!base) base = await visitReadState(kv, day);
  if (!base) {
    // データが一切無い初回: 嘘の 1 を作らず null で返す（フロントは「—」表示のまま）
    return jsonResponse({ ok: true, ready: true, date: day, today: null, total: null, pending: 0 });
  }

  // 2) 来場 +1（日付が替わったら today は 1 から）＋ 流入元 sources を同じオブジェクトに相乗り（put 回数は増えない）
  const prevSrc = (base.sources && typeof base.sources === 'object') ? base.sources : { today: {}, total: {} };
  const srcToday = Object.assign({}, prevSrc.today || {});
  const srcTotal = Object.assign({}, prevSrc.total || {});
  srcToday[src] = (Number(srcToday[src]) || 0) + 1;
  srcTotal[src] = (Number(srcTotal[src]) || 0) + 1;
  const next = { day: day, today: base.today + 1, total: base.total + 1,
                 sources: { today: srcToday, total: srcTotal } };

  // 3) 確実に KV へ保存（1 visit = 1 put）。保存できた値をそのまま返す。
  let saved = false;
  try {
    await kv.put(VISIT_STATE_KEY, JSON.stringify(next));
    saved = true;
  } catch (e) {
    // 無料枠 429 等: メモリに残して次のアクセスで再挑戦する
    console.error('visit put failed', e && e.message ? e.message : String(e));
  }
  if (saved) {
    __visitPending = null;
    if (cache) { try { await visitSnapPut(cache, origin, next); } catch (e) { /* ignore */ } }
  } else {
    __visitPending = next;
  }
  if (vIp) {
    try {
      if (__visitSeen.size >= VISIT_DEDUPE_MAX) {
        // 古い順に間引く（Map は挿入順）
        let drop = Math.ceil(VISIT_DEDUPE_MAX / 4);
        for (const k of __visitSeen.keys()) { __visitSeen.delete(k); if (--drop <= 0) break; }
      }
      __visitSeen.set(vIp, { at: now, day: day, today: next.today, total: next.total });
    } catch (e) { /* ignore */ }
  }
  return jsonResponse({
    ok: true, ready: true, date: day,
    today: next.today, total: next.total,
    pending: saved ? 0 : 1
  });
}

/** 流入元集計の確認用（GET /api/visits/sources・管理者キー必須）。
 *  キー: リクエストヘッダ X-Admin-Key または ?key= 。Worker の秘密変数 env.VISITS_ADMIN_KEY と一致した時だけ返す。
 *  未設定・不一致は 403（存在自体を漏らさないよう中身は返さない）。 */
export async function handleVisitSources(url, env, request, now) {
  const kv = env && env.RANKING_KV;
  const want = env && env.VISITS_ADMIN_KEY;
  const given = (request && request.headers && (request.headers.get('x-admin-key') || ''))
    || (url && url.searchParams && (url.searchParams.get('key') || ''));
  if (!want || !given || String(given) !== String(want)) {
    return jsonResponse({ ok: false, error: 'forbidden' }, 403);
  }
  if (!kv) return jsonResponse({ ok: false, error: 'kv_not_bound' }, 503);
  const day = visitDayKey(typeof now === 'number' ? now : Date.now());
  let st = null;
  try {
    const raw = await kv.get(VISIT_STATE_KEY);
    if (raw) st = JSON.parse(raw);
  } catch (e) { /* ignore */ }
  const sameDay = !!(st && st.day === day);
  return jsonResponse({
    ok: true, date: day,
    today: st ? (sameDay ? Math.max(0, Math.floor(Number(st.today) || 0)) : 0) : null,
    total: st ? Math.floor(Number(st.total) || 0) : null,
    sources: visitParseSources(st && st.sources, sameDay),
  });
}
// ================================================================ リアルタイム公式3連単オッズ（/api/odds・60秒キャッシュ）
// GET /api/odds?date=YYYYMMDD&jcd=XX&rno=N
//   → ボートレース公式 odds3t ページを取得して3連単120通りのオッズを返す。
//   { ok:true, date:"YYYYMMDD", jcd:"18", rno:"3", status:"open"|"closed"|"presale"|"unavailable",
//     updated:"10:46", odds:{"1-2-3":14.5, ...}, fetchedAt:ISO }
//   - 発売中（ページに「オッズ更新時間」あり）→ status:"open" / 更新時刻 updated
//   - 締切後（ページに締切時オッズのみ・更新時間なし）→ status:"closed"（締切時オッズをそのまま返す）
//   - 発売前（ページにデータなし・開催日が未来）→ status:"presale" / 中止・未開催・過去日 → "unavailable"（odds は {}・捏造しない）
//   - caches.default に 60秒 TTL でキャッシュ（date/jcd/rno で正規化したキー）。
const ODDS_TTL_SEC = 60;
const ODDS_STALE_TTL_SEC = 600;        // 古い値でも即返す用の長期キャッシュ（10分）
const ODDS_IDLE_TTL_SEC = 300;         // unavailable / presale（未掲載・発売前）は長めにキャッシュ（5分）
const ODDS_PAST_DAYS_MAX = 7;          // 過去日は直近7日まで許可（過去日アーカイブ用）
const ODDS_FUTURE_DAYS_MAX = 1;        // 未来日は翌日まで許可（発売前表示用）
const ODDS_RL_MAX = 60;                // 同一IPあたり1分間の /api/odds 上流取得上限（isolateメモリ・KV書き込みなし）
const __oddsRl = new Map();
const ODDS_UPSTREAM_TIMEOUT_MS = 12000; // 公式 odds3t 取得のタイムアウト
const ODDS_DATE_RE = /^\d{8}$/;
const ODDS_REQ_HEADERS = {
  'user-agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0 Safari/537.36',
  'accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
  'accept-language': 'ja,en-US;q=0.9,en;q=0.8'
};

function oddsJstYmd(ms) {
  const d = new Date(ms + JST_OFFSET_MS);
  return String(d.getUTCFullYear()) + pad2(d.getUTCMonth() + 1) + pad2(d.getUTCDate());
}

function oddsDecode(s) {
  return String(s == null ? '' : s)
    .replace(/&nbsp;/g, ' ')
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#0*39;/g, "'")
    .replace(/&#x27;/gi, "'");
}

function oddsText(html) {
  return oddsDecode(String(html || '').replace(/<[^>]*>/g, ' ')).replace(/\s+/g, ' ').trim();
}

function oddsNum(html) {
  const s = oddsText(html).replace(/[,¥￥]/g, '').trim();
  if (!s || s === '—' || s === '-' || s === '－' || s === '****') return null;
  const v = Number(s);
  if (!isFinite(v) || v <= 0) return null;
  return Math.round(v * 10) / 10;
}

/** odds3t ページの「オッズ更新時間 HH:MM」を返す（発売中のみ。無ければ ''）。 */
export function parseOddsUpdated(page) {
  const m = /<p[^>]*class="tab4_refreshText"[^>]*>([\s\S]*?)<\/p>/.exec(String(page || ''));
  if (!m) return '';
  const t = oddsText(m[1]);
  const tm = /オッズ更新時間\s*(\d{1,2}:\d{2})/.exec(t);
  return tm ? tm[1] : '';
}

/** odds3t ページから 3連単120通りのオッズをパースする（fetch_odds.py の parse_odds と同一ロジック）。 */
export function parseOdds3tTable(page) {
  const tables = String(page || '').match(/<table[^>]*>[\s\S]*?<\/table>/g) || [];
  let tbl = null;
  for (const t of tables) { if (t.indexOf('oddsPoint') >= 0) { tbl = t; break; } }
  if (!tbl) return {};
  const bodyM = /<tbody[^>]*>([\s\S]*?)<\/tbody>/.exec(tbl);
  if (!bodyM) return {};
  const rows = bodyM[1].match(/<tr[^>]*>[\s\S]*?<\/tr>/g) || [];
  if (!rows.length) return {};
  const carry = {};   // col -> { txt, rem }
  const result = {};
  for (const r of rows) {
    const cells = [];
    const cellRe = /<td([^>]*)>([\s\S]*?)<\/td>/g;
    let cm;
    while ((cm = cellRe.exec(r))) {
      const txt = oddsText(cm[2]);
      const rs = /rowspan="(\d+)"/.exec(cm[1]);
      cells.push({ txt, rs: rs ? parseInt(rs[1], 10) : 1 });
    }
    const rowvals = {};
    let col = 0, idx = 0;
    while (idx < cells.length) {
      while (carry[col]) {
        rowvals[col] = carry[col].txt;
        carry[col].rem -= 1;
        if (carry[col].rem <= 0) delete carry[col];
        col += 1;
      }
      const c = cells[idx++];
      rowvals[col] = c.txt;
      if (c.rs > 1) carry[col] = { txt: c.txt, rem: c.rs - 1 };
      col += 1;
    }
    while (carry[col]) {
      rowvals[col] = carry[col].txt;
      carry[col].rem -= 1;
      if (carry[col].rem <= 0) delete carry[col];
      col += 1;
    }
    for (let g = 0; g < 6; g++) {
      const first = String(g + 1);
      const second = rowvals[3 * g];
      const third = rowvals[3 * g + 1];
      const odd = oddsNum(rowvals[3 * g + 2]);
      if (!second || !third || odd === null) continue;
      const s2 = parseInt(second, 10), s3 = parseInt(third, 10);
      if (!(s2 >= 1 && s2 <= 6 && s3 >= 1 && s3 <= 6)) continue;
      if (first === String(s2) || first === String(s3) || s2 === s3) continue;
      result[first + '-' + s2 + '-' + s3] = odd;
    }
  }
  return result;
}

/** odds3t ページ全体 → { status, updated, odds } */
export function parseOddsPage(page) {
  const p = String(page || '');
  const updated = parseOddsUpdated(p);
  const hasPoint = p.indexOf('oddsPoint') >= 0;
  const odds = hasPoint ? parseOdds3tTable(p) : {};
  const n = Object.keys(odds).length;
  if (updated && n > 0) return { status: 'open', updated, odds };
  if (n > 0) return { status: 'closed', updated: '', odds };   // 締切時オッズ（更新時間なし）
  return { status: 'unavailable', updated: '', odds: {} };
}

function oddsJson(obj, status, ttlSec, cacheState) {
  const headers = { 'content-type': 'application/json; charset=utf-8' };
  headers['cache-control'] = ttlSec > 0 ? ('public, max-age=' + ttlSec) : 'no-store';
  if (cacheState) headers['x-odds-cache'] = cacheState;
  return new Response(JSON.stringify(obj), { status: status || 200, headers });
}

function oddsCacheApi() {
  try {
    if (typeof caches !== 'undefined' && caches && caches.default) return caches.default;
  } catch (e) { /* ignore */ }
  return null;
}

function oddsYmdDayNum(ymd) {
  const m = /^(\d{4})(\d{2})(\d{2})$/.exec(String(ymd || ''));
  if (!m) return NaN;
  return Math.floor(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3])) / DAY_MS);
}
function oddsDateAllowed(date, now) {
  const d0 = oddsYmdDayNum(date);
  const today = oddsYmdDayNum(oddsJstYmd(now));
  if (!Number.isFinite(d0) || !Number.isFinite(today)) return false;
  return d0 >= today - ODDS_PAST_DAYS_MAX && d0 <= today + ODDS_FUTURE_DAYS_MAX;
}
function oddsRateExceeded(ip, now) {
  if (!ip) return false;
  const slot = Math.floor(now / 60000);
  const cur = __oddsRl.get(ip);
  if (!cur || cur.slot !== slot) {
    if (__oddsRl.size > 5000) __oddsRl.clear();
    __oddsRl.set(ip, { slot: slot, n: 1 });
    return false;
  }
  cur.n += 1;
  if (cur.n > ODDS_RL_MAX) return true;
  __oddsRl.set(ip, cur);
  return false;
}

export async function handleOdds(url, env, opts) {
  opts = opts || {};
  const now = typeof opts.now === 'number' ? opts.now : Date.now();
  const date = String(url.searchParams.get('date') || '').trim();
  const jcdRaw = String(url.searchParams.get('jcd') || '').trim();
  const rnoRaw = String(url.searchParams.get('rno') || '').trim();
  if (!ODDS_DATE_RE.test(date)) return jsonResponse({ ok: false, error: 'invalid_date', message: 'date は YYYYMMDD で指定してください' }, 400);
  // 2026-12-28: 任意の8桁日付（例: 20200101）で上流へ外部フェッチできてしまう抜け道を塞ぐ（当日〜直近開催日のみ）
  if (!oddsDateAllowed(date, now)) {
    return jsonResponse({ ok: false, error: 'invalid_date', message: 'date は当日〜過去' + ODDS_PAST_DAYS_MAX + '日・翌日まで指定できます' }, 400);
  }
  if (oddsRateExceeded(String(opts.ip || ''), now)) {
    return jsonResponse({ ok: false, error: 'rate_limited', message: '短時間にリクエストが集中しています。少し時間をおいてお試しください' }, 429);
  }
  const jcdN = /^\d{1,2}$/.test(jcdRaw) ? parseInt(jcdRaw, 10) : 0;
  if (!(jcdN >= 1 && jcdN <= 24)) return jsonResponse({ ok: false, error: 'invalid_jcd', message: 'jcd は 01〜24 で指定してください' }, 400);
  const rnoN = /^\d{1,2}$/.test(rnoRaw) ? parseInt(rnoRaw, 10) : 0;
  if (!(rnoN >= 1 && rnoN <= 12)) return jsonResponse({ ok: false, error: 'invalid_rno', message: 'rno は 1〜12 で指定してください' }, 400);
  const jcd = pad2(jcdN);
  const rno = String(rnoN);
  // キャッシュキーは date/jcd/rno を正規化した同一オリジンURL（t などの余計なクエリで割れないように）
  const origin = opts.origin || url.origin;
  const keyUrl = origin + '/api/odds?date=' + date + '&jcd=' + jcd + '&rno=' + rno;
  const staleKeyUrl = origin + '/api/odds?date=' + date + '&jcd=' + jcd + '&rno=' + rno + '&__stale=1';
  const cache = (opts.cache !== undefined) ? opts.cache : oddsCacheApi();
  const keyReq = new Request(keyUrl, { method: 'GET' });
  const staleReq = new Request(staleKeyUrl, { method: 'GET' });
  if (cache && typeof cache.match === 'function') {
    try {
      const hit = await cache.match(keyReq);
      if (hit) {
        const h = new Headers(hit.headers);
        h.set('x-odds-cache', 'HIT');
        return new Response(hit.body, { status: hit.status, headers: h });
      }
    } catch (e) { /* ignore cache errors */ }
  }

  // 上流（ボートレース公式 odds3t）取得。公式側の応答が8〜10秒かかるため、
  //   ・タイムアウト 12秒（AbortController）で無限待ちを防止
  //   ・古いキャッシュ（__stale・10分保持）があれば、まずそれを即返して裏で最新化（stale-while-revalidate）
  let staleBody = null;
  if (cache && typeof cache.match === 'function') {
    try {
      const sh = await cache.match(staleReq);
      if (sh) {
        const sj = await sh.json().catch(() => null);
        if (sj && sj.ok && sj.odds && typeof sj.odds === 'object' && Object.keys(sj.odds).length) {
          staleBody = sj;
          const h = new Headers(sh.headers);
          h.set('x-odds-cache', 'STALE');
          h.set('cache-control', 'no-store');
          if (typeof opts.waitUntil === 'function') {
            opts.waitUntil(oddsRefreshAndCache(origin, cache, keyReq, staleReq, date, jcd, rno, now).catch(() => {}));
            return new Response(JSON.stringify(sj), { status: 200, headers: h });
          }
        }
      }
    } catch (e) { /* ignore cache errors */ }
  }

  const fresh = await oddsFetchUpstream(date, jcd, rno, now);
  if (!fresh.ok) return fresh.response;
  const body = fresh.body;
  // unavailable / presale（未掲載・発売前）は長め（5分）にキャッシュする
  const ttl = (body.status === 'unavailable' || body.status === 'presale') ? ODDS_IDLE_TTL_SEC : ODDS_TTL_SEC;
  if (cache && typeof cache.put === 'function') {
    const putBoth = (async () => {
      try {
        await cache.put(keyReq, new Response(JSON.stringify(body), {
          status: 200,
          headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'public, max-age=' + ttl }
        }));
        await cache.put(staleReq, new Response(JSON.stringify(body), {
          status: 200,
          headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'public, max-age=' + ODDS_STALE_TTL_SEC }
        }));
      } catch (e) { /* ignore cache errors */ }
    })();
    if (typeof opts.waitUntil === 'function') opts.waitUntil(putBoth);
    else await putBoth;
  }
  return oddsJson(body, 200, ttl, 'MISS');
}

/** 上流 odds3t を1回だけ取得してパースする（タイムアウト 12秒）。 */
async function oddsFetchUpstream(date, jcd, rno, now) {
  const upstream = 'https://www.boatrace.jp/owpc/pc/race/odds3t?rno=' + rno + '&jcd=' + jcd + '&hd=' + date;
  let page = '';
  let upStatus = 0;
  let timedOut = false;
  const ctrl = typeof AbortController !== 'undefined' ? new AbortController() : null;
  const timer = ctrl ? setTimeout(() => { try { ctrl.abort(); } catch (e) {} }, ODDS_UPSTREAM_TIMEOUT_MS) : null;
  try {
    const fetchOpts = { headers: ODDS_REQ_HEADERS };
    if (ctrl) fetchOpts.signal = ctrl.signal;
    const res = await fetch(upstream, fetchOpts);
    upStatus = res.status;
    if (res.ok) page = await res.text();
  } catch (e) {
    timedOut = !!(e && (e.name === 'AbortError' || String(e).indexOf('abort') >= 0));
  } finally {
    if (timer) clearTimeout(timer);
  }
  if (!page) {
    const msg = timedOut
      ? '公式オッズの取得に時間がかかっています。少し待って再度お試しください'
      : '公式オッズを取得できませんでした。時間をおいてお試しください';
    return { ok: false, response: jsonResponse({ ok: false, error: timedOut ? 'upstream_timeout' : 'upstream_error', upstreamStatus: upStatus, message: msg }, timedOut ? 504 : 502) };
  }
  const parsed = parseOddsPage(page);
  let status = parsed.status;
  if (status === 'unavailable') {
    // 「データがありません」等: 開催日が未来（またはページに発売前の記載）なら発売前、当日以前は未掲載（中止・非開催を含む）
    const todayYmd = oddsJstYmd(now);
    status = (date > todayYmd || page.indexOf('発売前') >= 0) ? 'presale' : 'unavailable';
  }
  const body = {
    ok: true, date, jcd, rno, status,
    updated: parsed.updated || '',
    odds: parsed.odds || {},
    fetchedAt: new Date(now).toISOString()
  };
  return { ok: true, body };
}

/** STALE 応答を返したあと、裏で最新オッズを取り直してキャッシュを更新する。 */
async function oddsRefreshAndCache(origin, cache, keyReq, staleReq, date, jcd, rno, now) {
  const fresh = await oddsFetchUpstream(date, jcd, rno, now);
  if (!fresh.ok) return;
  try {
    await cache.put(keyReq, new Response(JSON.stringify(fresh.body), {
      status: 200,
      headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'public, max-age=' + ODDS_TTL_SEC }
    }));
    await cache.put(staleReq, new Response(JSON.stringify(fresh.body), {
      status: 200,
      headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'public, max-age=' + ODDS_STALE_TTL_SEC }
    }));
  } catch (e) { /* ignore */ }
}

async function injectHtmlMarker(res, request) {
  const ct = (res.headers.get('content-type') || '').toLowerCase();
  if (!ct.includes('text/html')) return res;
  // HTMLRewriter のストリーミング変換は ETag を付けられない（再検証できない）ため、本文をバッファして
  // meta を挿入し、本文ハッシュの ETag を付与。If-None-Match と一致すれば 304 を返す。
  // → 日付切替の裏先読み(fetch)・再訪が 304 で済み、通信量と待ち時間を減らせる（2026-12-26 軽量化）。
  const text = await res.text();
  const out = text.includes('</head>') ? text.replace('</head>', MARKER + '</head>') : text;
  const headers = new Headers(res.headers);
  headers.delete('content-length');
  headers.delete('content-encoding');
  headers.delete('etag');
  // ブラウザキャッシュを短時間（2分）だけ新しめに保つ: 日付切替の裏先読み(fetch)結果を
  // そのままタップ時の画面遷移で再利用できる（0バイト・即表示）。書き換え後2分で最新に追いつく。
  headers.set('cache-control', 'public, max-age=120');
  let etag = '';
  try {
    if (typeof crypto !== 'undefined' && crypto.subtle && typeof TextEncoder !== 'undefined') {
      const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(out));
      const b = new Uint8Array(buf);
      let hex = '';
      for (let i = 0; i < 8; i++) hex += b[i].toString(16).padStart(2, '0');
      etag = '"' + hex + '"';
      headers.set('etag', etag);
    }
  } catch (e) { /* ignore */ }
  const inm = request && request.headers && typeof request.headers.get === 'function' ? request.headers.get('if-none-match') : null;
  if (etag && inm && inm.split(/\s*,\s*/).indexOf(etag) >= 0) {
    return new Response(null, { status: 304, headers });
  }
  return new Response(out, { status: res.status, headers });
}

/** 外部化した CSS/JS（?v=ハッシュ付きURL）は 1 年間キャッシュしてよい（内容が変われば URL も変わる）。 */
function withAssetCache(res, path) {
  if (res.status !== 200) return res;
  if (path !== '/assets/boat.css' && path !== '/assets/boat.js') return res;
  const headers = new Headers(res.headers);
  headers.set('cache-control', 'public, max-age=31536000, immutable');
  return new Response(res.body, { status: res.status, headers });
}

// ---------------------------------------------------------------- 15分Cron → GitHub Actions workflow_dispatch
const DISPATCH_REPO_DEFAULT = 'goripapa-ikuji/ubiquitous-enigma';
const DISPATCH_WORKFLOW = 'update_boatrace_results.yml';
const DISPATCH_REF = 'main';

/** 原本の schedule（30,40,50 23 * * * / 毎10分 0-11 * * * / 0,10,20,30,40 12 * * * UTC）と同じ 08:30〜21:40 JST の時間帯か。 */
export function inDispatchWindow(d) {
  // 日中: 08:30〜21:45 JST（15分おきの結果取得を起動）
  // 夜間/早朝（2026-12-27〜）: 22:30 夜ビルド＝翌日分の取得・ビルド / 23:00・23:30・00:00・06:30 リトライ保険 /
  //   07:30 朝更新（中止順延・最終確定）。Worker cron は毎時 0,10,20,30,40,50 分に発火するので、
  //   各スロットの「:30」または「:00」の1回だけ dispatch する（5分窓）。
  //   ※ GitHub App に workflows 権限が無く .github/workflows を新規追加できないため、
  //     既存の update_boatrace_results.yml を夜間スロットでも起動し、fetch_results.py 側のフックで
  //     daily_update.py（夜ビルド／朝更新）を実行する方式。
  const h = d.getUTCHours();
  const m = d.getUTCMinutes();
  if (h === 23) return m >= 30;                        // 08:30-08:59 JST
  if (h < 12) return true;                             // 09:00-20:59 JST
  if (h === 12) return m <= 45;                        // 21:00-21:45 JST
  if (h === 13) return m >= 30 && m < 40;              // 22:30 JST 夜ビルド（翌日分）
  if (h === 14) return m < 10 || (m >= 30 && m < 40);  // 23:00 / 23:30 JST リトライ
  if (h === 15) return m < 10;                         // 00:00 JST リトライ
  if (h === 21) return m >= 30 && m < 40;              // 06:30 JST リトライ
  if (h === 22) return m >= 30 && m < 40;              // 07:30 JST 朝更新
  return false;
}

/** GitHub API へ workflow_dispatch（ref: main）を POST する。トークン未設定なら何もしない（捏造しない）。 */
export async function dispatchBoatraceUpdate(env, now) {
  const token = env && env.GITHUB_DISPATCH_TOKEN;
  if (!token) return { ok: false, skipped: 'no_token' };
  const at = now || new Date();
  if (!inDispatchWindow(at)) return { ok: false, skipped: 'outside_window' };
  const repo = (env && env.GITHUB_DISPATCH_REPO) || DISPATCH_REPO_DEFAULT;
  const url = 'https://api.github.com/repos/' + repo + '/actions/workflows/' + DISPATCH_WORKFLOW + '/dispatches';
  const res = await fetch(url, {
    method: 'POST',
    headers: {
      'authorization': 'Bearer ' + token,
      'accept': 'application/vnd.github+json',
      'x-github-api-version': '2022-11-28',
      'user-agent': 'boatrace-pegasus-cron/1.0',
      'content-type': 'application/json'
    },
    body: JSON.stringify({ ref: DISPATCH_REF })
  });
  if (res.status !== 204) {
    let t = '';
    try { t = await res.text(); } catch (e) { /* ignore */ }
    console.error('boatrace dispatch failed', res.status, String(t).slice(0, 200));
    return { ok: false, status: res.status };
  }
  console.log('boatrace dispatch ok', DISPATCH_WORKFLOW, DISPATCH_REF, at.toISOString());
  return { ok: true, status: 204 };
}

// ================================================================ ご意見・バグ報告（匿名β版フィードバック・POST /api/feedback）
//  { type: 'bug'|'feature'|'other', message, nickname?, clientId? }
//  ・メールアドレス等の個人情報は受け取らない（入力欄もサイトに置かない）。
//  ・KV list は使わない: 日付キー feedback:YYYY-MM-DD に配列で追記（1日 FB_DAY_MAX 件まで）
//  ・レート制限: 同一IP 1時間 FB_RL_MAX 回まで／文字数制限: 1〜FB_MAX_LEN 文字
const FB_TYPES = ['bug', 'feature', 'other'];
const FB_MAX_LEN = 500;
const FB_RL_MAX = 10;
const FB_RL_TTL = 3600;
const FB_DAY_MAX = 300;
const FB_TTL = 60 * 24 * 60 * 60;
function fbJstDate(now) {
  const d = new Date(now + JST_OFFSET_MS);
  return d.getUTCFullYear() + '-' + pad2(d.getUTCMonth() + 1) + '-' + pad2(d.getUTCDate());
}
export async function handleFeedback(request, env, now) {
  now = typeof now === 'number' ? now : Date.now();
  let body;
  try {
    body = await request.json();
  } catch (e) {
    return jsonResponse({ ok: false, error: 'invalid_json', message: 'リクエストの形式が不正です' }, 400);
  }
  if (!body || typeof body !== 'object' || Array.isArray(body)) {
    return jsonResponse({ ok: false, error: 'invalid_json', message: 'リクエストの形式が不正です' }, 400);
  }
  const type = typeof body.type === 'string' ? body.type : '';
  if (FB_TYPES.indexOf(type) < 0) {
    return jsonResponse({ ok: false, error: 'invalid_type', message: '種別を選択してください（バグ報告／機能・改善要望／その他）' }, 400);
  }
  let message = typeof body.message === 'string' ? body.message : '';
  message = message.replace(/\r\n/g, '\n').replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/g, '').trim();
  const mLen = Array.from(message).length;
  if (!mLen) return jsonResponse({ ok: false, error: 'empty_message', message: '投稿内容を入力してください' }, 400);
  if (mLen > FB_MAX_LEN) return jsonResponse({ ok: false, error: 'too_long', message: '投稿内容は' + FB_MAX_LEN + '文字以内で入力してください' }, 400);
  const kv = env && env.RANKING_KV;
  if (!kv) return jsonResponse({ ok: false, ready: false, error: 'kv_not_bound', message: 'ご意見の受付は準備中です' }, 503);
  // レート制限（同一IP 1時間 FB_RL_MAX 回まで）
  const ip = String(request.headers.get('cf-connecting-ip') || '').trim();
  if (ip) {
    const rlKey = 'fbrl:' + ip;
    const cnt = parseInt((await kv.get(rlKey)) || '0', 10) || 0;
    if (cnt >= FB_RL_MAX) {
      return jsonResponse({ ok: false, error: 'rate_limited', message: '短時間に送信されすぎています。少し時間をおいてから再度お試しください' }, 429);
    }
    try { await kv.put(rlKey, String(cnt + 1), { expirationTtl: FB_RL_TTL }); } catch (e) { /* ignore */ }
  }
  // ニックネーム（登録済みの時だけ添える。無ければ匿名）
  let nickname = '';
  const rawNick = typeof body.nickname === 'string' ? body.nickname : '';
  if (rawNick) {
    const nv = validateNickname(rawNick);
    if (nv.ok) nickname = nv.value;
  }
  const day = fbJstDate(now);
  const key = 'feedback:' + day;
  let arr = [];
  try {
    const raw = await kv.get(key);
    const p = raw ? JSON.parse(raw) : null;
    if (Array.isArray(p)) arr = p;
  } catch (e) { arr = []; }
  if (arr.length >= FB_DAY_MAX) {
    return jsonResponse({ ok: false, error: 'daily_limit', message: '本日の受付上限に達しました。明日以降に再度お試しください' }, 429);
  }
  const seq = arr.length + 1;
  const id = 'FB-' + day.replace(/-/g, '') + '-' + String(seq).padStart(3, '0');
  arr.push({ id, type, message, nickname: nickname || '', at: new Date(now).toISOString() });
  const okPut = await kvPutStrict(kv, key, JSON.stringify(arr), { expirationTtl: FB_TTL });
  if (!okPut) return kvWriteLimitResponse();
  return jsonResponse({ ok: true, received: true, id, type });
}

// ---------------------------------------------------------------- 旧URL（mansyu Worker）のサイト表示停止
// 静的サイト（/・/*.html・/assets/*・/data/* など）は Pages 本番 boat-pegasus.pages.dev（とそのプレビュー
// <hash>.boat-pegasus.pages.dev）だけで配信する。旧 mansyu Worker（mansyu.boat-vip.workers.dev など）は
// /api/* のみ生き残し、それ以外のリクエストはすべて 404（リンク切れ）を返す。
const PAGES_SITE_HOST = 'boat-pegasus.pages.dev';
export function isPagesSiteHost(hostname) {
  const h = String(hostname || '').toLowerCase();
  return h === PAGES_SITE_HOST || h.endsWith('.' + PAGES_SITE_HOST);
}

function legacyNotFoundResponse() {
  return new Response('404 Not Found', {
    status: 404,
    headers: {
      'content-type': 'text/plain; charset=utf-8',
      'cache-control': 'no-store',
      'x-robots-tag': 'noindex'
    }
  });
}

// ---------------------------------------------------------------- 本番URLからの裏ファイル 404 ブロック（2026-12-27）
//  Pages の Advanced mode では .assetsignore が効かず、env.ASSETS.fetch に渡すと /worker.js・/wrangler.jsonc・
//  /scripts/* 等がそのまま配信されてしまう（実際に本番で 200 だった）。ここで先に弾いて常に 404 を返す。
function isInternalPath(pathname) {
  let p = String(pathname || '');
  try { p = decodeURIComponent(p); } catch (e) { /* 生のまま判定 */ }
  p = p.replace(/\\/g, '/').replace(/\/{2,}/g, '/').toLowerCase();
  p = p.replace(/\/+$/, '') || '/';
  if (p === '/worker.js' || p === '/worker' || p === '/worker.js.txt' || p === '/_worker.js' || p === '/_worker') return true;
  if (p === '/wrangler.jsonc' || p === '/wrangler.json' || p === '/wrangler.toml') return true;
  if (p === '/.assetsignore' || p === '/_headers' || p === '/_redirects') return true;
  if (p === '/readme.md' || p === '/readme' || p === '/readme_all.md') return true;
  if (p === '/scripts' || p.startsWith('/scripts/')) return true;
  if (p === '/workflows' || p.startsWith('/workflows/')) return true;
  if (p === '/.git' || p.startsWith('/.git/') || p === '/.github' || p.startsWith('/.github/')) return true;
  return false;
}

// ---------------------------------------------------------------- セキュリティヘッダ（全レスポンス共通）
// CSP は既存のスクリプト（外部化した ./assets/boat.js・インライン初期化スクリプト）・インラインstyle・
// Google Fonts・同一オリジン API・Canvas シェア（data:/blob: 画像）を壊さない範囲で設定。
const SECURITY_HEADERS = {
  'x-content-type-options': 'nosniff',
  'x-frame-options': 'DENY',
  'referrer-policy': 'strict-origin-when-cross-origin',
  'permissions-policy': 'camera=(), microphone=(), geolocation=(), payment=(), usb=()',
  'strict-transport-security': 'max-age=31536000; includeSubDomains',
  'content-security-policy': "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com data:; img-src 'self' data: blob:; connect-src 'self'; media-src 'self' data: blob:; worker-src 'self' blob:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none'"
};

function withSecurityHeaders(res) {
  let out;
  try {
    const h = new Headers(res.headers);
    // Pages が付与する全許可 CORS は不要（同一オリジン構成のため）なので外す
    h.delete('access-control-allow-origin');
    for (const k in SECURITY_HEADERS) h.set(k, SECURITY_HEADERS[k]);
    out = new Response(res.body, { status: res.status, statusText: res.statusText, headers: h });
  } catch (e) {
    return res;
  }
  return out;
}

// ---------------------------------------------------------------- ソフト404対策（2026-12-27）
//  Pages は未存在パスにも 200 text/html で index.html を返す（SPAフォールバック）。
//  ・404.html を置いたので静的アセット側は 404 になる想定だが、Worker 側でも
//    「拡張子付きファイル（.json/.txt/.xml/.png 等）なのに text/html が返った」場合を 404 に矯正する。
function isAssetExtPath(pathname) {
  return /\.(json|map|txt|xml|png|jpe?g|gif|webp|svg|ico|css|js|mjs|woff2?|ttf|otf)$/i.test(String(pathname || ''));
}
function notFoundJsonResponse() {
  return new Response(JSON.stringify({ ok: false, error: 'not_found' }), {
    status: 404,
    headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store', 'x-robots-tag': 'noindex' }
  });
}
function notFoundPlainResponse() {
  return new Response('404 Not Found', {
    status: 404,
    headers: { 'content-type': 'text/plain; charset=utf-8', 'cache-control': 'no-store', 'x-robots-tag': 'noindex' }
  });
}
function softNotFoundFix(res, path) {
  if (!res || res.status !== 200) return null;
  const ct = (res.headers.get('content-type') || '').toLowerCase();
  if (!isAssetExtPath(path)) return null;
  if (!ct.includes('text/html')) return null;
  return /\.json$/i.test(path) ? notFoundJsonResponse() : notFoundPlainResponse();
}

export default {
  async scheduled(event, env, ctx) {
    const at = new Date((event && event.scheduledTime) || Date.now());
    try {
      await dispatchBoatraceUpdate(env || {}, at);
    } catch (e) {
      console.error('boatrace dispatch error', e && e.message ? e.message : String(e));
    }
  },
  async fetch(request, env, ctx) {
    let res;
    try {
      res = await handleRequest(request, env || {}, ctx || {});
    } catch (e) {
      console.error('boatrace fetch error', e && e.message ? e.message : String(e));
      res = jsonResponse({ ok: false, error: 'internal_error' }, 500);
    }
    return withSecurityHeaders(res);
  }
};

async function handleRequest(request, env, ctx) {
  const url = new URL(request.url);
  const path = url.pathname;

  // 内部ファイル（Worker ソース・設定・ビルドスクリプト等）への直接アクセスは 404 で隠す（env.ASSETS に渡さない）
  if (isInternalPath(path)) return legacyNotFoundResponse();

  if (path === '/api/ranking' || path === '/api/ranking/') {
    if (request.method === 'GET') return handleGet(url, env || {});
    if (request.method === 'POST') return handlePost(request, env || {});
    if (request.method === 'OPTIONS') {
      return new Response(null, { status: 204, headers: { allow: 'GET, POST, OPTIONS' } });
    }
    return jsonResponse({ ok: false, error: 'method_not_allowed', message: 'GET / POST のみ対応しています' }, 405);
  }
  // 2027-01-01 一時メンテナンス: ランキングKVのテストアカウント削除（作業完了後にこのブロックごと削除する）
  if (path === '/api/ranking/purge-test' || path === '/api/ranking/purge-test/') {
    return handleRankPurgeTest(request, env || {}, url);
  }
  if (path === '/api/odds' || path === '/api/odds/') {
    if (request.method === 'GET') {
      const waitUntil = (ctx && typeof ctx.waitUntil === 'function') ? (p) => ctx.waitUntil(p) : undefined;
      return handleOdds(url, env || {}, { origin: url.origin, waitUntil: waitUntil, ip: clientIpOf(request) });
    }
    if (request.method === 'OPTIONS') {
      return new Response(null, { status: 204, headers: { allow: 'GET, OPTIONS' } });
    }
    return jsonResponse({ ok: false, error: 'method_not_allowed', message: 'GET のみ対応しています' }, 405);
  }
  if (path === '/api/visits/sources' || path === '/api/visits/sources/') {
    if (request.method === 'GET') return handleVisitSources(url, env || {}, request);
    if (request.method === 'OPTIONS') {
      return new Response(null, { status: 204, headers: { allow: 'GET, OPTIONS' } });
    }
    return jsonResponse({ ok: false, error: 'method_not_allowed', message: 'GET のみ対応しています' }, 405);
  }
  if (path === '/api/visits' || path === '/api/visits/') {
    if (request.method === 'GET') return handleVisit(url, env || {}, undefined, request, ctx);
    if (request.method === 'OPTIONS') {
      return new Response(null, { status: 204, headers: { allow: 'GET, OPTIONS' } });
    }
    return jsonResponse({ ok: false, error: 'method_not_allowed', message: 'GET のみ対応しています' }, 405);
  }
  if (path === '/api/viproom' || path === '/api/viproom/') {
    if (request.method === 'GET') return handleVipGet(url, env || {});
    if (request.method === 'POST') return handleVipPost(request, env || {});
    if (request.method === 'OPTIONS') {
      return new Response(null, { status: 204, headers: { allow: 'GET, POST, OPTIONS' } });
    }
    return jsonResponse({ ok: false, error: 'method_not_allowed', message: 'GET / POST のみ対応しています' }, 405);
  }
  if (path === '/api/feedback' || path === '/api/feedback/') {
    if (request.method === 'POST') return handleFeedback(request, env || {});
    if (request.method === 'OPTIONS') {
      return new Response(null, { status: 204, headers: { allow: 'POST, OPTIONS' } });
    }
    return jsonResponse({ ok: false, error: 'method_not_allowed', message: 'POST のみ対応しています' }, 405);
  }
  if (path === '/api/transfer/create' || path === '/api/transfer/create/') {
    if (request.method === 'POST') return handleTransferCreate(request, env || {});
    if (request.method === 'OPTIONS') {
      return new Response(null, { status: 204, headers: { allow: 'POST, OPTIONS' } });
    }
    return jsonResponse({ ok: false, error: 'method_not_allowed', message: 'POST のみ対応しています' }, 405);
  }
  if (path === '/api/transfer/restore' || path === '/api/transfer/restore/') {
    if (request.method === 'POST') return handleTransferRestore(request, env || {});
    if (request.method === 'OPTIONS') {
      return new Response(null, { status: 204, headers: { allow: 'POST, OPTIONS' } });
    }
    return jsonResponse({ ok: false, error: 'method_not_allowed', message: 'POST のみ対応しています' }, 405);
  }
  if (path === '/api' || path.startsWith('/api/')) {
    return jsonResponse({ ok: false, error: 'not_found', message: 'APIが見つかりません' }, 404);
  }

  // 旧URL（mansyu Worker 等）はサイト表示をここで 404 に閉じる（/api/* は上で処理済みのまま生きている）
  if (!isPagesSiteHost(url.hostname)) {
    return legacyNotFoundResponse();
  }

  if (env && env.ASSETS && typeof env.ASSETS.fetch === 'function') {
    const res = await env.ASSETS.fetch(request);
    if (request.method === 'GET') {
      const sf = softNotFoundFix(res, path);
      if (sf) return sf;
      // 静的 404（404.html）はそのまま 404 で返す（marker 注入・200化しない）
      if (res.status === 404) return res;
      return withAssetCache(await injectHtmlMarker(res, request), path);
    }
    return res;
  }
  return jsonResponse({ ok: false, error: 'not_found' }, 404);
}
