import { NextResponse } from "next/server";
import { hasTestKey, requestJson } from "@/lib/http";
import { query } from "@/lib/db";

export async function POST(request: Request): Promise<NextResponse> {
  if (!hasTestKey(request)) return NextResponse.json({ error: "ไม่มีสิทธิ์เรียก API ทดสอบ", code: "AUTH" }, { status: 403 });
  const body = await requestJson(request);
  if (typeof body?.paused !== "boolean") return NextResponse.json({ error: "ต้องระบุ paused เป็น true หรือ false", code: "VALIDATION" }, { status: 400 });
  const result = await query<{ paused: boolean }>(
    "UPDATE dispatcher_state SET paused = $1 WHERE id = 1 RETURNING paused",
    [body.paused],
  );
  return NextResponse.json({ paused: result.rows[0]?.paused ?? body.paused });
}
