import { NextResponse } from "next/server";
import { clearSessionCookie, getSession } from "@/lib/auth";

export async function POST(): Promise<NextResponse> {
  if (!(await getSession())) return NextResponse.json({ error: "กรุณาเข้าสู่ระบบ", code: "AUTH" }, { status: 401 });
  return clearSessionCookie(NextResponse.json({ ok: true }));
}
