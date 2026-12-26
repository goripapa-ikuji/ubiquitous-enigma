/**
 * 競艇ペガサス — 週間PGcoinランキング API + 静的アセット配信 (Cloudflare Workers)
 *
 * 個人情報ゼロ: ブラウザ生成のランダムID（UUID）・ニックネーム・週間スコアのみを KV (RANKING_KV) に保存します。
 *
 * Routes:
 *   GET  /api/ranking?clientId=...   → 今週・先週のTOP100、自分の順位、先週の週間確定TOP10（prevTop10 / prevMeFinal）
 *   POST /api/ranking                → { clientId, nickname, weekKey, weeklyNet, balance } を保存して順位を返す
 *   GET  /api/viproom?date=&clientId= → VIPルーム（おすすめ6R限定・みんなの予想投稿）の日別6部屋を返す
 *   POST /api/viproom                → action: "post"（1人1レース1投稿・3連単フォーメーション12点以内・定型タグ最大3個）
 *                                       / "react"（激アツ・乗りますの重複防止カウント） / "delete"（自分の投稿の取り消し）
 *   *                                → env.ASSETS.fetch(request)（静的アセット配信）
 *
 * Cron Trigger（scheduled・毎時 0/15/30/45 分・wrangler.jsonc の triggers.crons）:
 *   GitHub Actions の schedule は無料枠の混雑で 50〜60分おきに間引かれるため、
 *   この Worker の無料 Cron Trigger から GitHub API の workflow_dispatch を叩いて
 *   update_boatrace_results.yml を本当に15分ぴったり発火させる。
 *   トークンは Secret `GITHUB_DISPATCH_TOKEN`（fine-grained PAT・repo限定・Actions: read&write）。
 *   稼働時間帯は原本の schedule と同じ 08:30〜21:45 JST（23:30〜12:45 UTC）だけ。
 *
 * KV（RANKING_KV）が未バインドの間も GET は 200 { ok:true, ready:false } を返し、
 * フロントはローカルプレビュー表示＋「ランキング準備中」案内にフォールバックします。
 *
 * KV schema:
 *   entry:{weekKey}:{clientId} → { clientId, nickname, weeklyNet, balance, updatedAt }  (TTL 60日)
 *   final:{weekKey}            → { weekKey, finalizedAt, top10:[{rank, clientId, nickname, displayNickname, weeklyNet}] }
 *                                週が切り替わった最初の GET で先週分を確定スナップショットとして保存（TTL 180日）＝翌週も FINAL RANK を出せる
 *   nick:{normalizedNickname}  → clientId   （ニックネーム一意性: 別クライアントが同じ名前を使うと 409）
 *   cnick:{clientId}           → normalizedNickname（現在のニックネーム。変更時に古い nick: を解放）
 *   viproom:{date}:{jcd}-{rno} → { date, jcd, rno, posts:[{ id, clientId, nickname, badge:{rank,tier,label}, form:{first,second,third},
 *                                                      combos:[...], tags:[...], createdAt, reactions:{hot:[],ride:[]} }], updatedAt }  (TTL 3日)
 */

const JST_OFFSET_MS = 9 * 60 * 60 * 1000;
const DAY_MS = 24 * 60 * 60 * 1000;
const WEEK_MS = 7 * DAY_MS;
const MAX_WEEKLY_NET = 1e9;      // 異常値上限（±10億PGcoin）
const MAX_BALANCE = 1e12;        // 異常値上限（1兆PGcoin）
const MAX_ENTRIES = 1000;        // KV list の上限
const ENTRY_TTL = 60 * 24 * 60 * 60; // 60日
const FINAL_TTL = 180 * 24 * 60 * 60; // 180日（週間確定スナップショット）
const FINAL_TOP_N = 10;
const NICK_MAX = 12;
const DEFAULT_NICK = '名無しのVIP';
const RESERVED_NICKS = ['名無しのvip'];
const CLIENT_ID_RE = /^[A-Za-z0-9_-]{8,64}$/;
const WEEK_KEY_RE = /^\d{4}-\d{2}-\d{2}$/;
// ニックネームに使えない文字（HTML/タグ・制御系の混入を弾く。表示側は常にエスケープ）
const NICK_BAD_RE = /[<>"'`\\&]/;

function jsonResponse(obj, status = 200) {
  return new Response(JSON.stringify(obj), {
    status,
    headers: {
      'content-type': 'application/json; charset=utf-8',
      'cache-control': 'no-store'
    }
  });
}

function pad2(n) { return String(n).padStart(2, '0'); }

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
  if (!v) return { ok: false, error: 'invalid_nickname', message: 'ニックネームを入力してください（1〜12文字）' };
  if (NICK_BAD_RE.test(v)) return { ok: false, error: 'invalid_nickname', message: 'ニックネームに使用できない文字が含まれています' };
  if (Array.from(v).length > NICK_MAX) return { ok: false, error: 'invalid_nickname', message: 'ニックネームは12文字以内で入力してください' };
  if (RESERVED_NICKS.indexOf(v.toLowerCase()) >= 0) return { ok: false, error: 'reserved_nickname', message: 'そのニックネームは使用できません。別の名前にしてください' };
  return { ok: true, value: v };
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
      updatedAt: typeof e.updatedAt === 'string' ? e.updatedAt : ''
    };
  } catch (e) {
    return null;
  }
}

async function loadWeek(kv, weekKey) {
  const out = [];
  if (!kv) return out;
  let cursor;
  let pages = 0;
  // kv.list は最大1000件/ページ。ページングしつつ最大 MAX_ENTRIES 件まで取得。
  do {
    const res = await kv.list({ prefix: 'entry:' + weekKey + ':', limit: 1000, cursor });
    const keys = (res && res.keys) || [];
    const vals = await Promise.all(keys.map((k) => kv.get(k.name)));
    keys.forEach((k, i) => {
      const e = parseEntry(vals[i]);
      if (!e) return;
      // キー末尾の clientId と中身が一致するものだけ採用
      const tail = k.name.slice(('entry:' + weekKey + ':').length);
      if (tail !== e.clientId) return;
      out.push(e);
    });
    cursor = res && res.list_complete === false ? res.cursor : undefined;
    pages++;
  } while (cursor && out.length < MAX_ENTRIES && pages < 4);
  return out;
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

function publicEntry(e) {
  return {
    rank: e.rank,
    clientId: e.clientId,
    nickname: e.nickname || '',
    displayNickname: e.nickname || DEFAULT_NICK,
    weeklyNet: e.weeklyNet,
    updatedAt: e.updatedAt || ''
  };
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
    top10: e.rank <= 10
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
      updatedAt: new Date(now).toISOString()
    }, base));
  }
  const rawCid = url.searchParams.get('clientId') || '';
  const clientId = CLIENT_ID_RE.test(rawCid) ? rawCid : '';
  const [curRaw, prevRaw] = await Promise.all([loadWeek(kv, base.weekKey), loadWeek(kv, base.prevWeekKey)]);
  const cur = rankEntries(curRaw);
  const prev = rankEntries(prevRaw);
  // 週替わり後の最初の GET で先週 TOP10 を確定スナップショットとして保存（翌週の FINAL RANK 用）
  const prevSnap = await ensurePrevFinal(kv, base.prevWeekKey, prev, now);
  const prevTop10 = prevSnap ? prevSnap.top10 : [];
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
    ranking: cur.slice(0, 100).map(publicEntry),
    prevRanking: prev.slice(0, 100).map(publicEntry),
    prevTop10,
    prevFinal: prevSnap ? { weekKey: prevSnap.weekKey, finalizedAt: prevSnap.finalizedAt } : null,
    me: meOf(cur, clientId),
    prevMe,
    prevMeFinal,
    updatedAt: new Date(now).toISOString()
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
  // weekKey（形式のみ検証。保存先はサーバー時刻の現在週を正とする）
  if (body.weekKey !== undefined && body.weekKey !== null && (typeof body.weekKey !== 'string' || !WEEK_KEY_RE.test(body.weekKey))) {
    return jsonResponse({ ok: false, error: 'invalid_week_key', message: '週キーが不正です' }, 400);
  }
  // weeklyNet（数値・整数・異常値上限チェック）
  if (typeof body.weeklyNet !== 'number' || !Number.isFinite(body.weeklyNet)) {
    return jsonResponse({ ok: false, error: 'invalid_score', message: 'スコアが不正です' }, 400);
  }
  const weeklyNet = Math.round(body.weeklyNet);
  if (Math.abs(weeklyNet) > MAX_WEEKLY_NET) {
    return jsonResponse({ ok: false, error: 'invalid_score', message: 'スコアが上限を超えています' }, 400);
  }
  // balance（数値・0以上・異常値上限チェック）
  if (typeof body.balance !== 'number' || !Number.isFinite(body.balance) || body.balance < 0 || body.balance > MAX_BALANCE) {
    return jsonResponse({ ok: false, error: 'invalid_balance', message: '残高が不正です' }, 400);
  }
  const balance = Math.round(body.balance);

  // 現在の保存済みエントリ（今週）
  const eKey = entryKeyOf(base.weekKey, clientId);
  const existing = parseEntry(await kv.get(eKey));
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
  if (finalNorm !== prevNorm) {
    if (finalNorm) {
      await kv.put(nickKeyOf(finalNorm), clientId);
    }
    if (prevNorm) {
      const cur = await kv.get(nickKeyOf(prevNorm));
      if (cur === clientId) await kv.delete(nickKeyOf(prevNorm));
    }
    await kv.put('cnick:' + clientId, finalNorm);
    prevNorm = finalNorm;
  } else if (finalNorm && !prevNormRaw) {
    // 旧バージョンで保存されたエントリ（cnick なし）の保険
    await kv.put('cnick:' + clientId, finalNorm);
  }

  const updatedAt = new Date(now).toISOString();
  const record = { clientId, nickname: finalNick, weeklyNet, balance, updatedAt };
  await kv.put(eKey, JSON.stringify(record), { expirationTtl: ENTRY_TTL });

  // 順位計算: KV の結果に今回の書き込みを必ず重ねる（結果整合の取りこぼし対策）
  const list = await loadWeek(kv, base.weekKey);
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
    nickname: record.nickname,
    displayNickname: record.nickname || DEFAULT_NICK,
    updatedAt
  });
}

const MARKER = '<meta name="pegasus-rank-api" content="1">';

// ================================================================ VIPルーム（おすすめ6R限定・みんなの予想投稿・試作版）
// 自由文ゼロ: 3連単フォーメーション（MAX12点）＋定型タグ（最大3個）＋リアクション（hot=激アツ / ride=乗ります）。
const VIP_DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
const VIP_TAGS = ['イン逃げ鉄板', '差し・まくり', '穴狙い', '展示◎', 'モーター注目', '自信あり', '波乱警戒'];
const VIP_MAX_TAGS = 3;
const VIP_MAX_COMBOS = 12;
const VIP_MAX_POSTS = 200;       // 1部屋あたりの投稿上限
const VIP_ROOM_TTL = 3 * 24 * 60 * 60; // 3日

function vipRoomKey(date, jcd, rno) { return 'viproom:' + date + ':' + jcd + '-' + rno; }

function vipParseRoom(raw, date, jcd, rno) {
  const empty = { date, jcd, rno, posts: [], updatedAt: '' };
  if (!raw) return empty;
  try {
    const o = JSON.parse(raw);
    if (!o || typeof o !== 'object' || !Array.isArray(o.posts)) return empty;
    return { date: o.date || date, jcd: o.jcd || jcd, rno: Number(o.rno) || rno, posts: o.posts, updatedAt: o.updatedAt || '' };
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
function vipCombosOf(form) {
  const out = [];
  for (const a of form.first) for (const b of form.second) for (const c of form.third) {
    if (a === b || b === c || a === c) continue;
    out.push(a + '-' + b + '-' + c);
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
      const tier = rank <= 10 ? 'platinum' : 'vip';
      return { rank, tier, label: '#' + rank + (tier === 'platinum' ? ' プラチナVIP' : ' VIP') };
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
      tier: b.tier === 'platinum' ? 'platinum' : 'vip',
      label: typeof b.label === 'string' && b.label ? b.label : 'VIP'
    },
    form: {
      first: Array.isArray(f.first) ? f.first : [],
      second: Array.isArray(f.second) ? f.second : [],
      third: Array.isArray(f.third) ? f.third : []
    },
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

function vipPutRoom(kv, rKey, room, now) {
  room.updatedAt = new Date(now).toISOString();
  return kv.put(rKey, JSON.stringify({ date: room.date, jcd: room.jcd, rno: room.rno, posts: room.posts, updatedAt: room.updatedAt }), { expirationTtl: VIP_ROOM_TTL });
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
  const prefix = 'viproom:' + date + ':';
  const rooms = {};
  let total = 0;
  let cursor;
  let pages = 0;
  do {
    const res = await kv.list({ prefix, limit: 1000, cursor });
    const keys = (res && res.keys) || [];
    const vals = await Promise.all(keys.map((k) => kv.get(k.name)));
    keys.forEach((k, i) => {
      const tail = k.name.slice(prefix.length);
      const m = /^(\d{2})-(\d{1,2})$/.exec(tail);
      if (!m) return;
      const room = vipParseRoom(vals[i], date, m[1], Number(m[2]));
      const posts = room.posts
        .filter((p) => p && typeof p === 'object' && typeof p.id === 'string')
        .slice()
        .sort((a, b) => String(b.createdAt || '').localeCompare(String(a.createdAt || '')))
        .map((p) => vipPublicPost(p, clientId));
      total += posts.length;
      rooms[tail] = { date, jcd: m[1], rno: Number(m[2]), posts };
    });
    cursor = res && res.list_complete === false ? res.cursor : undefined;
    pages++;
  } while (cursor && pages < 4);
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
  const first = vipValidatePos(f.first), second = vipValidatePos(f.second), third = vipValidatePos(f.third);
  if (!first || !second || !third) {
    return jsonResponse({ ok: false, error: 'invalid_formation', message: '買い目は1〜6号艇で指定してください' }, 400);
  }
  const form = { first, second, third };
  const combos = vipCombosOf(form);
  if (!combos.length) {
    return jsonResponse({ ok: false, error: 'empty_formation', message: '1着・2着・3着の艇番を選んでください' }, 400);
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
  await vipPutRoom(kv, rKey, room, now);
  return jsonResponse({ ok: true, ready: true, date, jcd, rno, post: vipPublicPost(post, clientId) });
}

async function vipHandleReact(kv, rKey, room, body, clientId, now) {
  const postId = typeof body.postId === 'string' ? body.postId : '';
  const type = (body.type === 'hot' || body.type === 'ride') ? body.type : '';
  if (!postId || !type) {
    return jsonResponse({ ok: false, error: 'invalid_react', message: 'リアクションの指定が不正です' }, 400);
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
    await vipPutRoom(kv, rKey, room, now);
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
  room.posts.splice(idx, 1);
  if (room.posts.length === 0) {
    await kv.delete(rKey);
  } else {
    await vipPutRoom(kv, rKey, room, now);
  }
  return jsonResponse({ ok: true, ready: true, deleted: true, postId });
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

/** 原本の schedule（30,45 23 * * * / 0,15,30,45 0-12 * * * UTC）と同じ 08:30〜21:45 JST の時間帯か。 */
export function inDispatchWindow(d) {
  const h = d.getUTCHours();
  const m = d.getUTCMinutes();
  if (h === 23) return m >= 30;
  if (h < 12) return true;
  if (h === 12) return m <= 45;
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

export default {
  async scheduled(event, env, ctx) {
    const at = new Date((event && event.scheduledTime) || Date.now());
    try {
      await dispatchBoatraceUpdate(env || {}, at);
    } catch (e) {
      console.error('boatrace dispatch error', e && e.message ? e.message : String(e));
    }
  },
  async fetch(request, env) {
    const url = new URL(request.url);
    const path = url.pathname;

    if (path === '/api/ranking' || path === '/api/ranking/') {
      if (request.method === 'GET') return handleGet(url, env || {});
      if (request.method === 'POST') return handlePost(request, env || {});
      if (request.method === 'OPTIONS') {
        return new Response(null, { status: 204, headers: { allow: 'GET, POST, OPTIONS' } });
      }
      return jsonResponse({ ok: false, error: 'method_not_allowed', message: 'GET / POST のみ対応しています' }, 405);
    }
    if (path === '/api/viproom' || path === '/api/viproom/') {
      if (request.method === 'GET') return handleVipGet(url, env || {});
      if (request.method === 'POST') return handleVipPost(request, env || {});
      if (request.method === 'OPTIONS') {
        return new Response(null, { status: 204, headers: { allow: 'GET, POST, OPTIONS' } });
      }
      return jsonResponse({ ok: false, error: 'method_not_allowed', message: 'GET / POST のみ対応しています' }, 405);
    }
    if (path === '/api' || path.startsWith('/api/')) {
      return jsonResponse({ ok: false, error: 'not_found', message: 'APIが見つかりません' }, 404);
    }

    if (env && env.ASSETS && typeof env.ASSETS.fetch === 'function') {
      const res = await env.ASSETS.fetch(request);
      if (request.method === 'GET') return withAssetCache(await injectHtmlMarker(res, request), path);
      return res;
    }
    return jsonResponse({ ok: false, error: 'not_found' }, 404);
  }
};
