import { NextResponse } from "next/server";
import { getSession } from "../../../../lib/auth.js";
import { ensureDb, pool } from "../../../../lib/db.js";

export async function GET() {
  const user = await getSession();
  if (!user || !["admin", "reviewer"].includes(user.role)) {
    return NextResponse.json({ error: "admin or reviewer only" }, { status: 403 });
  }
  await ensureDb();
  const { rows } = await pool.query(
    `SELECT o.id AS override_id, o.item_id, i.item_name, i.unit, o.old_status, o.new_status,
            o.reason, o.overridden_by, o.created_at, i.answer_json, i.raw_json
     FROM overrides o JOIN items i ON i.id = o.item_id
     ORDER BY o.created_at DESC LIMIT 5000`
  );
  const jsonl = rows.map((r) => JSON.stringify(r)).join("\n") + (rows.length ? "\n" : "");
  return new NextResponse(jsonl, {
    status: 200,
    headers: {
      "Content-Type": "application/x-ndjson; charset=utf-8",
      "Content-Disposition": 'attachment; filename="active_learning_feedback.jsonl"',
    },
  });
}
