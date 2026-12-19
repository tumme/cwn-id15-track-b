import { NextResponse } from "next/server";
import { hasTestKey } from "@/lib/http";
import { inTransaction } from "@/lib/db";

export const runtime = "nodejs";

export async function POST(request: Request): Promise<NextResponse> {
  if (!hasTestKey(request)) return NextResponse.json({ error: "ไม่มีสิทธิ์เรียก API ทดสอบ", code: "AUTH" }, { status: 403 });
  await inTransaction(async (client) => {
    await client.query("SELECT id FROM dispatcher_state WHERE id = 1 FOR UPDATE");
    await client.query("TRUNCATE ai_calls, overrides, items, batches, upstream_stats RESTART IDENTITY");
    await client.query("UPDATE dispatcher_state SET paused = false, seq_counter = 0, urgent_streak = 0, epoch = epoch + 1 WHERE id = 1");
  });
  return NextResponse.json({ ok: true });
}
