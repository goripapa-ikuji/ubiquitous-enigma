/**
 * 競馬ペガサス — 週間PGcoinランキング API + 静的アセット配信 (Cloudflare Pages _worker.js)
 *
 * 競艇ペガサス（boatrace/worker.js）と同じロジックを、KVキーに keiba: プレフィックスを付けて
 * 完全に独立させた競馬専用版。Cloudflare Pages プロジェクト keiba-pegasus の RANKING_KV にバインドされる。
 *
 * 個人情報ゼロ: ブラウザ生成のランダムID（UUID）・ニックネーム・週間スコアのみを KV (RANKING_KV) に保存します。
 *
 * Routes:
 *   GET  /api/ranking?clientId=...   → 今週・先週のTOP100、自分の順位、先週の週間確定TOP10（prevTop10 / prevMeFinal）
 *   POST /api/ranking                → { clientId, nickname, weekKey, weeklyNet, balance } を保存して順位を返す
 *   *                                → env.ASSETS.fetch(request)（静的アセット配信）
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

function nickKeyOf(norm) { return 'keiba:nick:' + norm.toLowerCase(); }
function entryKeyOf(weekKey, clientId) { return 'keiba:entry:' + weekKey + ':' + clientId; }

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
    const res = await kv.list({ prefix: 'keiba:entry:' + weekKey + ':', limit: 1000, cursor });
    const keys = (res && res.keys) || [];
    const vals = await Promise.all(keys.map((k) => kv.get(k.name)));
    keys.forEach((k, i) => {
      const e = parseEntry(vals[i]);
      if (!e) return;
      // キー末尾の clientId と中身が一致するものだけ採用
      const tail = k.name.slice(('keiba:entry:' + weekKey + ':').length);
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

function finalKeyOf(weekKey) { return 'keiba:final:' + weekKey; }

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
  let prevNormRaw = await kv.get('keiba:cnick:' + clientId);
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
    await kv.put('keiba:cnick:' + clientId, finalNorm);
    prevNorm = finalNorm;
  } else if (finalNorm && !prevNormRaw) {
    // 旧バージョンで保存されたエントリ（cnick なし）の保険
    await kv.put('keiba:cnick:' + clientId, finalNorm);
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

async function injectHtmlMarker(res) {
  const ct = (res.headers.get('content-type') || '').toLowerCase();
  if (!ct.includes('text/html')) return res;
  if (typeof HTMLRewriter !== 'undefined') {
    class HeadMetaInject {
      element(el) { el.append(MARKER, { html: true }); }
    }
    const transformed = new HTMLRewriter().on('head', new HeadMetaInject()).transform(res);
    const headers = new Headers(transformed.headers);
    headers.delete('etag');
    return new Response(transformed.body, { status: transformed.status, headers });
  }
  // Node テスト等（HTMLRewriter 無し）用のフォールバック
  const text = await res.text();
  const out = text.includes('</head>') ? text.replace('</head>', MARKER + '</head>') : text;
  const headers = new Headers(res.headers);
  headers.delete('content-length');
  headers.delete('content-encoding');
  headers.delete('etag');
  return new Response(out, { status: res.status, headers });
}

export default {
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
    if (path === '/api' || path.startsWith('/api/')) {
      return jsonResponse({ ok: false, error: 'not_found', message: 'APIが見つかりません' }, 404);
    }

    if (env && env.ASSETS && typeof env.ASSETS.fetch === 'function') {
      const res = await env.ASSETS.fetch(request);
      if (request.method === 'GET') return injectHtmlMarker(res);
      return res;
    }
    return jsonResponse({ ok: false, error: 'not_found' }, 404);
  }
};
