import { NextResponse } from "next/server";
import { ensureDb, pool } from "../../../lib/db.js";

export async function GET() {
  await ensureDb();
  const { rows: statusRows } = await pool.query(
    "SELECT status, COUNT(*)::int AS cnt FROM items GROUP BY status"
  );
  const { rows: ovRows } = await pool.query("SELECT COUNT(*)::int AS cnt FROM overrides");
  const byStatus = Object.fromEntries(statusRows.map((r) => [r.status, r.cnt]));
  const queueDepth = (byStatus.QUEUED || 0) + (byStatus.PROCESSING || 0);
  const failed = byStatus.FAILED || 0;
  const overrides = ovRows[0]?.cnt || 0;

  const lines = [
    "# HELP cwn_items_total Total items grouped by status",
    "# TYPE cwn_items_total gauge",
    ...["QUEUED", "PROCESSING", "OK", "WARN", "ALERT", "INVALID", "FAILED"].map(
      (s) => `cwn_items_total{status="${s}"} ${byStatus[s] || 0}`
    ),
    "# HELP cwn_queue_depth Current pending and processing queue depth",
    "# TYPE cwn_queue_depth gauge",
    `cwn_queue_depth ${queueDepth}`,
    "# HELP cwn_failed_total Total items in Dead Letter Queue (FAILED)",
    "# TYPE cwn_failed_total gauge",
    `cwn_failed_total ${failed}`,
    "# HELP cwn_overrides_total Total reviewer overrides (Active Learning feedback)",
    "# TYPE cwn_overrides_total counter",
    `cwn_overrides_total ${overrides}`,
  ];
  return new NextResponse(lines.join("\n") + "\n", {
    status: 200,
    headers: { "Content-Type": "text/plain; version=0.0.4; charset=utf-8" },
  });
}
