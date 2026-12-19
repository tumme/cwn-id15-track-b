import { NextResponse } from "next/server";
import { getSession } from "@/lib/auth";

export async function GET(): Promise<NextResponse> {
  const session = await getSession();
  if (!session) return NextResponse.json({ error: "กรุณาเข้าสู่ระบบ", code: "AUTH" }, { status: 401 });
  return NextResponse.json({ username: session.username, role: session.role, unit: session.unit });
}
