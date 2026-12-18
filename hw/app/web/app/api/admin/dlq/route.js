import { NextResponse } from "next/server";
import { getSession } from "../../../../lib/auth.js";
import { ensureDb, pool } from "../../../../lib/db.js";
import { logJson } from "../../../../lib/logger.js";

export async function GET() {
  const user = await getSession();
  if (!user || user.role !== "admin") {
    return NextResponse.json({ error: "admin only" }, { status: 403 });
  }
  await ensureDb();
  const { rows } = await pool.query(
    `SELECT id, batch_id, item_name, unit, attempts, error_text, updated_at
     FROM items WHERE status = 'FAILED' ORDER BY updated_at DESC LIMIT 100`
  );
  return NextResponse.json({ count: rows.length, items: rows });
}

export async function POST(req) {
  const user = await getSession();
  if (!user || user.role !== "admin") {
    return NextResponse.json({ error: "admin only" }, { status: 403 });
  }
  await ensureDb();
  const body = await req.json().catch(() => ({}));
  let res;
  if (body.id) {
    res = await pool.query(
      `UPDATE items SET status = 'QUEUED', attempts = 0, error_text = NULL, updated_at = NOW()
       WHERE id = $1 AND status = 'FAILED' RETURNING id`,
      [Number(body.id)]
    );
  } else {
    res = await pool.query(
      `UPDATE items SET status = 'QUEUED', attempts = 0, error_text = NULL, updated_at = NOW()
       WHERE status = 'FAILED' RETURNING id`
    );
  }
  logJson("info", "dlq_requeue", { admin: user.username, requeued: res.rowCount });
  return NextResponse.json({ requeued: res.rowCount });
}
