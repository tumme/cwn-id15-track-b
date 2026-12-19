import { NextResponse } from "next/server";
import { isResponse, requireRole } from "@/lib/auth";
import { inTransaction } from "@/lib/db";
import { requestJson } from "@/lib/http";
import type { FinalItemStatus } from "@/lib/types";

const allowed = new Set<FinalItemStatus>(["OK", "WARN", "ALERT", "INVALID"]);
const finalStates = new Set(["OK", "WARN", "ALERT", "INVALID", "ERROR"]);

export async function POST(request: Request, context: { params: Promise<{ id: string }> }): Promise<NextResponse> {
  const session = await requireRole(["reviewer"]);
  if (isResponse(session)) return session;
  const { id } = await context.params;
  if (!/^\d+$/.test(id)) return NextResponse.json({ error: "ไม่พบรายการ", code: "NOT_FOUND" }, { status: 404 });
  const body = await requestJson(request);
  const status = typeof body?.status === "string" ? body.status : "";
  const reason = typeof body?.reason === "string" ? body.reason.trim() : "";
  if (!allowed.has(status as FinalItemStatus)) return NextResponse.json({ error: "เลือกสถานะใหม่ไม่ถูกต้อง", code: "G8" }, { status: 400 });
  if ([...reason].length < 10) return NextResponse.json({ error: "เหตุผลต้องมีอย่างน้อย 10 ตัวอักษร", code: "G8" }, { status: 400 });

  const result = await inTransaction(async (client) => {
    const found = await client.query("SELECT * FROM items WHERE id = $1 FOR UPDATE", [id]);
    const item = found.rows[0];
    if (!item) return { kind: "missing" as const };
    if (!finalStates.has(item.status)) return { kind: "pending" as const };
    await client.query(
      "INSERT INTO overrides (item_id, from_status, to_status, reason, by_user) VALUES ($1, $2, $3, $4, $5)",
      [id, item.status, status, reason, session.id],
    );
    const updated = await client.query(
      "UPDATE items SET status = $2 WHERE id = $1 RETURNING id::text, status, original_status, label, conf_pct",
      [id, status],
    );
    return { kind: "ok" as const, item: updated.rows[0] };
  });
  if (result.kind === "missing") return NextResponse.json({ error: "ไม่พบรายการ", code: "NOT_FOUND" }, { status: 404 });
  if (result.kind === "pending") return NextResponse.json({ error: "รายการยังประมวลผลไม่เสร็จ", code: "G8" }, { status: 409 });
  return NextResponse.json({ item: result.item });
}
