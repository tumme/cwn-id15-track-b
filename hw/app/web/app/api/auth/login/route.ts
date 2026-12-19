import bcrypt from "bcryptjs";
import { NextResponse } from "next/server";
import { query } from "@/lib/db";
import { attachSessionCookie, type Session } from "@/lib/auth";
import { requestJson } from "@/lib/http";

export const runtime = "nodejs";

export async function POST(request: Request): Promise<NextResponse> {
  const body = await requestJson(request);
  const username = typeof body?.username === "string" ? body.username.trim() : "";
  const password = typeof body?.password === "string" ? body.password : "";
  if (!username || !password) return NextResponse.json({ error: "กรุณากรอกชื่อผู้ใช้และรหัสผ่าน", code: "AUTH" }, { status: 401 });

  const found = await query<{ id: string; username: string; password_hash: string; role: Session["role"]; unit: Session["unit"] }>(
    "SELECT id::text, username, password_hash, role, unit FROM users WHERE username = $1",
    [username],
  );
  const user = found.rows[0];
  if (!user || !(await bcrypt.compare(password, user.password_hash))) {
    return NextResponse.json({ error: "ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง", code: "AUTH" }, { status: 401 });
  }
  const session: Session = { id: user.id, username: user.username, role: user.role, unit: user.unit, exp: Date.now() + 8 * 60 * 60 * 1000 };
  const home = user.role === "submitter" ? "/submit" : user.role === "reviewer" ? "/results" : "/telemetry";
  return attachSessionCookie(NextResponse.json({ role: user.role, unit: user.unit, home }), session, request);
}
