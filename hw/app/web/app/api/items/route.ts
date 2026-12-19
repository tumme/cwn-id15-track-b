import { NextResponse } from "next/server";
import { isResponse, requireRole } from "@/lib/auth";
import { query } from "@/lib/db";
import type { ItemStatus } from "@/lib/types";

const statuses = new Set<ItemStatus>(["QUEUED", "PROCESSING", "OK", "WARN", "ALERT", "INVALID", "ERROR"]);

export async function GET(request: Request): Promise<NextResponse> {
  const session = await requireRole(["submitter", "reviewer"]);
  if (isResponse(session)) return session;
  const url = new URL(request.url);
  const filter = url.searchParams.get("status");
  if (filter && !statuses.has(filter as ItemStatus)) {
    return NextResponse.json({ error: "สถานะที่กรองไม่ถูกต้อง", code: "VALIDATION" }, { status: 400 });
  }
  const result = await query(
    `SELECT id::text, item_no, unit, urgent, text, char_len, status, original_status, seq::text,
       attempts, label, conf_pct, x_upstream, request_id, received_at, completed_at
     FROM items WHERE ($1::text IS NULL OR status = $1)
       AND ($2::text IS NULL OR unit = $2)
     ORDER BY received_at DESC, id DESC`,
    [filter, session.role === "submitter" ? session.unit : null],
  );
  return NextResponse.json({ items: result.rows });
}
