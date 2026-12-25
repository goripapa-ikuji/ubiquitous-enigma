/**
 * 競艇ペガサス — Cloudflare Pages（Advanced mode）エントリポイント
 *
 * Cloudflare Pages プロジェクト boat-pegasus（Build output directory: boatrace）では、
 * この _worker.js が全リクエストを処理します。中身は Workers 版の worker.js と完全に同一の
 * ロジックをそのまま読み込みます（/api/ranking の GET/POST、RANKING_KV バインド、
 * 静的アセット配信 env.ASSETS、HTML への <meta name="pegasus-rank-api"> 注入）。
 *
 * ＊ worker.js 側を更新すれば Pages 版にも自動で反映されます（ロジックの二重管理なし）。
 */
import worker from './worker.js';

export default worker;
