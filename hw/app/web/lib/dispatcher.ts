import { inTransaction, pool } from "./db";
import { config } from "./config";
import { callAi, failureOutcome } from "./ai-call";
import { computeStatus } from "./rules";

type PickedItem = {
  id: string; text: string; char_len: number; attempts: number; seq: string;
  urgent: boolean; epoch: string;
};
type PickResult = { item: PickedItem; epoch: string } | null;

declare global {
  // eslint-disable-next-line no-var
  var vocDispatcherStarted: boolean | undefined;
}

const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

async function recoverStaleProcessing(): Promise<void> {
  await pool.query(
    `UPDATE items SET
       status = CASE WHEN attempts >= 3 THEN 'ERROR' ELSE 'QUEUED' END,
       original_status = CASE WHEN attempts >= 3 THEN 'ERROR' ELSE original_status END,
       next_attempt_at = CASE WHEN attempts >= 3 THEN next_attempt_at ELSE now() + (attempts * interval '500 milliseconds') END,
       last_error = 'dispatcher_recovered_timeout',
       completed_at = CASE WHEN attempts >= 3 THEN now() ELSE completed_at END
     WHERE status = 'PROCESSING' AND picked_at < now() - interval '90 seconds'`,
  );
}

async function pickNext(): Promise<PickResult> {
  return inTransaction(async (client) => {
    const stateResult = await client.query<{ paused: boolean; seq_counter: string; urgent_streak: number; epoch: string }>(
      "SELECT paused, seq_counter::text, urgent_streak, epoch::text FROM dispatcher_state WHERE id = 1 FOR UPDATE",
    );
    const state = stateResult.rows[0];
    if (!state || state.paused) return null;

    const retry = await client.query<{ id: string; urgent: boolean }>(
      `SELECT id::text, urgent FROM items
       WHERE status = 'QUEUED' AND seq IS NOT NULL AND next_attempt_at <= now()
       ORDER BY seq LIMIT 1 FOR UPDATE SKIP LOCKED`,
    );
    let chosen = retry.rows[0];
    let isRetry = Boolean(chosen);

    if (!chosen) {
      const normalWaiting = await client.query(
        "SELECT 1 FROM items WHERE status = 'QUEUED' AND seq IS NULL AND urgent = false LIMIT 1",
      );
      const wantUrgent = !(normalWaiting.rowCount && state.urgent_streak >= 4);
      const firstPick = await client.query<{ id: string; urgent: boolean }>(
        `SELECT id::text, urgent FROM items
         WHERE status = 'QUEUED' AND seq IS NULL AND urgent = $1
         ORDER BY batch_id, item_no, id LIMIT 1 FOR UPDATE SKIP LOCKED`,
        [wantUrgent],
      );
      chosen = firstPick.rows[0];
      if (!chosen && wantUrgent) {
        const fallback = await client.query<{ id: string; urgent: boolean }>(
          `SELECT id::text, urgent FROM items
           WHERE status = 'QUEUED' AND seq IS NULL AND urgent = false
           ORDER BY batch_id, item_no, id LIMIT 1 FOR UPDATE SKIP LOCKED`,
        );
        chosen = fallback.rows[0];
      }
    }
    if (!chosen) return null;

    const seq = isRetry ? null : Number(state.seq_counter) + 1;
    const updated = await client.query<{
      id: string; text: string; char_len: number; attempts: number; seq: string; urgent: boolean;
    }>(
      `UPDATE items SET status = 'PROCESSING', attempts = attempts + 1,
         seq = COALESCE(seq, $2), picked_at = now()
       WHERE id = $1 RETURNING id::text, text, char_len, attempts, seq::text, urgent`,
      [chosen.id, seq],
    );
    if (!isRetry) {
      await client.query(
        `UPDATE dispatcher_state SET seq_counter = seq_counter + 1,
           urgent_streak = CASE WHEN $1 THEN urgent_streak + 1 ELSE 0 END WHERE id = 1`,
        [chosen.urgent],
      );
    }
    return { item: { ...updated.rows[0], epoch: state.epoch }, epoch: state.epoch };
  });
}

function finalUpstream(xUpstream: string | null): string | null {
  const parts = (xUpstream ?? "").split(",").map((value) => value.trim()).filter(Boolean);
  const value = parts.at(-1);
  return value && value !== "-" ? value : null;
}

async function updateUpstreamStats(client: import("pg").PoolClient, xUpstream: string | null, status: number, at: Date): Promise<void> {
  const hops = (xUpstream ?? "").split(",").map((value) => value.trim()).filter((value) => value && value !== "-");
  const last = finalUpstream(xUpstream);
  const upstreamAnswered = status >= 200 && status < 600 && ![502, 503, 504].includes(status);
  for (const upstream of new Set(hops)) {
    if (upstreamAnswered && upstream === last) {
      await client.query(
        `INSERT INTO upstream_stats (upstream, response_count, last_result, last_response_at, last_attempt_at)
         VALUES ($1, 1, 'ok', $2, $2)
         ON CONFLICT (upstream) DO UPDATE SET response_count = upstream_stats.response_count + 1,
           last_result = 'ok', last_response_at = EXCLUDED.last_response_at, last_attempt_at = EXCLUDED.last_attempt_at`,
        [upstream, at],
      );
    } else {
      await client.query(
        `INSERT INTO upstream_stats (upstream, response_count, last_result, last_attempt_at)
         VALUES ($1, 0, 'fail', $2)
         ON CONFLICT (upstream) DO UPDATE SET last_result = 'fail', last_attempt_at = EXCLUDED.last_attempt_at`,
        [upstream, at],
      );
    }
  }
}

async function complete(item: PickedItem, epoch: string): Promise<void> {
  const result = await callAi(item);
  await inTransaction(async (client) => {
    const state = await client.query<{ epoch: string }>("SELECT epoch::text FROM dispatcher_state WHERE id = 1 FOR UPDATE");
    if (state.rows[0]?.epoch !== epoch) return;
    await client.query(
      `INSERT INTO ai_calls (item_id, attempt, epoch, request_id, x_upstream, http_status, t_send, t_recv, ok, error)
       VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)`,
      [item.id, item.attempts, epoch, result.requestId, result.xUpstream, result.status, result.sentAt,
        result.receivedAt, Boolean(result.status === 200 && result.answer), result.error],
    );
    await updateUpstreamStats(client, result.xUpstream, result.status, result.receivedAt);

    if (result.status === 200 && result.answer) {
      const status = computeStatus({ label: result.answer.label, conf_pct: result.answer.conf_pct, L: item.char_len });
      await client.query(
        `UPDATE items SET status = $2, original_status = COALESCE(original_status, $2),
           label = $3, conf_pct = $4, raw = $5::jsonb, x_upstream = $6, request_id = $7,
           last_error = NULL, completed_at = now()
         WHERE id = $1 AND status = 'PROCESSING'`,
        [item.id, status, result.answer.label, result.answer.conf_pct, JSON.stringify(result.answer.raw),
          finalUpstream(result.xUpstream), result.requestId],
      );
      return;
    }

    const finalFailure = failureOutcome(item.attempts) === "ERROR";
    await client.query(
      `UPDATE items SET status = $2, original_status = CASE WHEN $3 THEN 'ERROR' ELSE original_status END,
         x_upstream = $4, request_id = $5, last_error = $6,
         next_attempt_at = CASE WHEN $3 THEN next_attempt_at ELSE now() + ($7 * interval '500 milliseconds') END,
         completed_at = CASE WHEN $3 THEN now() ELSE completed_at END
       WHERE id = $1 AND status = 'PROCESSING'`,
      [item.id, finalFailure ? "ERROR" : "QUEUED", finalFailure, finalUpstream(result.xUpstream),
        result.requestId, result.error ?? "processing_failed", item.attempts],
    );
  });
}

async function worker(): Promise<void> {
  while (true) {
    try {
      const picked = await pickNext();
      if (!picked) { await wait(200); continue; }
      await complete(picked.item, picked.epoch);
    } catch {
      await wait(500);
    }
  }
}

export function startDispatcher(): void {
  if (globalThis.vocDispatcherStarted) return;
  globalThis.vocDispatcherStarted = true;
  void recoverStaleProcessing().catch(() => undefined);
  setInterval(() => { void recoverStaleProcessing().catch(() => undefined); }, 30_000).unref();
  for (let index = 0; index < config.dispatchConcurrency; index += 1) void worker();
}
