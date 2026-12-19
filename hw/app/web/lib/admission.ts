import { BUG_MODE } from "./config";
import { inTransaction, pool } from "./db";
import { validateBatch } from "./validate-batch";
import type { Session } from "./auth";

export type AdmissionResult =
  | { ok: true; batch_id: string; count: number }
  | { ok: false; status: 422 | 429; code: "G1" | "G2" | "G3" | "G6"; error: string; line?: number; retry_after?: number; pending?: number };

export function urgentLimitExceeded(count: number, urgent: boolean, bugMode = BUG_MODE): boolean {
  return urgent && (bugMode ? count >= 5 : count > 5);
}

export async function admitBatch(session: Session, text: unknown, urgentValue: unknown): Promise<AdmissionResult> {
  const validation = validateBatch(text);
  if (!validation.ok) return { ok: false, status: 422, code: validation.code, error: validation.message, line: validation.line };

  const urgent = urgentValue === true;
  const count = validation.lines.length;
  if (urgentLimitExceeded(count, urgent)) {
    return { ok: false, status: 422, code: "G3", error: "ชุดด่วนส่งได้ไม่เกิน 5 ข้อความ กรุณาแบ่งชุดแล้วส่งใหม่" };
  }
  if (!session.unit) throw new Error("Submitter session has no unit");

  const result = await inTransaction(async (client) => {
    await client.query("SELECT pg_advisory_xact_lock(hashtext('voc_admission'))");
    let pending = 0;
    if (!urgent) {
      const pendingResult = await client.query<{ pending: string }>(
        "SELECT count(*)::text AS pending FROM items WHERE urgent = false AND status IN ('QUEUED', 'PROCESSING')",
      );
      pending = Number(pendingResult.rows[0]?.pending ?? 0);
      if (pending + count > 200) {
        const retryAfter = Math.max(60, Math.ceil((pending + count - 200) / 8) * 60);
        return { accepted: false as const, pending, retryAfter };
      }
    }

    const batchResult = await client.query<{ id: string }>(
      "INSERT INTO batches (created_by, unit, urgent, item_count) VALUES ($1, $2, $3, $4) RETURNING id::text",
      [session.id, session.unit, urgent, count],
    );
    const batchId = batchResult.rows[0].id;
    for (const [index, line] of validation.lines.entries()) {
      await client.query(
        `INSERT INTO items (batch_id, unit, urgent, item_no, text, char_len, status, attempts)
         VALUES ($1, $2, $3, $4, $5, $6, 'QUEUED', 0)`,
        [batchId, session.unit, urgent, index + 1, line.text, line.charLen],
      );
    }
    return { accepted: true as const, batchId };
  });

  if (!result.accepted) {
    return {
      ok: false,
      status: 429,
      code: "G6",
      error: `ระบบเต็ม มีงานปกติรอ ${result.pending} รายการ กรุณาลองใหม่อีก ${Math.ceil(result.retryAfter / 60)} นาที`,
      retry_after: result.retryAfter,
      pending: result.pending,
    };
  }
  await pool.query("SELECT pg_notify('outbox', $1)", [result.batchId]).catch(() => undefined);
  return { ok: true, batch_id: result.batchId, count };
}
