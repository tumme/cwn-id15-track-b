import { createHmac, timingSafeEqual } from "node:crypto";
import { cookies } from "next/headers";
import { NextResponse } from "next/server";
import type { Role } from "./types";
import { config } from "./config";

export type Session = { id: string; username: string; role: Role; unit: "U1" | "U2" | null; exp: number };
const COOKIE_NAME = "voc_session";

function sign(value: string): string {
  return createHmac("sha256", config.sessionSecret).update(value).digest("base64url");
}

export function createSessionToken(session: Session): string {
  const encoded = Buffer.from(JSON.stringify(session)).toString("base64url");
  return `${encoded}.${sign(encoded)}`;
}

function decodeSession(token: string | undefined): Session | null {
  if (!token) return null;
  const [encoded, signature, extra] = token.split(".");
  if (!encoded || !signature || extra) return null;
  const expected = sign(encoded);
  const actualBytes = Buffer.from(signature);
  const expectedBytes = Buffer.from(expected);
  if (actualBytes.length !== expectedBytes.length || !timingSafeEqual(actualBytes, expectedBytes)) return null;
  try {
    const session = JSON.parse(Buffer.from(encoded, "base64url").toString("utf8")) as Session;
    if (!session.id || !session.username || !session.role || session.exp <= Date.now()) return null;
    return session;
  } catch { return null; }
}

export async function getSession(): Promise<Session | null> {
  const jar = await cookies();
  return decodeSession(jar.get(COOKIE_NAME)?.value);
}

export async function requireRole(roles: Role[]): Promise<Session | NextResponse> {
  const session = await getSession();
  if (!session) return NextResponse.json({ error: "กรุณาเข้าสู่ระบบ", code: "AUTH" }, { status: 401 });
  if (!roles.includes(session.role)) return NextResponse.json({ error: "บัญชีนี้ไม่มีสิทธิ์ทำรายการ", code: "AUTH" }, { status: 403 });
  return session;
}

export function isResponse(value: Session | NextResponse): value is NextResponse {
  return value instanceof NextResponse;
}

export function attachSessionCookie(response: NextResponse, session: Session, request: Request): NextResponse {
  const forwardedProto = request.headers.get("x-forwarded-proto")?.split(",")[0].trim();
  const secure = forwardedProto ? forwardedProto === "https" : new URL(request.url).protocol === "https:";
  response.cookies.set(COOKIE_NAME, createSessionToken(session), {
    httpOnly: true,
    sameSite: "lax",
    secure,
    path: "/",
    maxAge: Math.max(0, Math.floor((session.exp - Date.now()) / 1000)),
  });
  return response;
}

export function clearSessionCookie(response: NextResponse): NextResponse {
  response.cookies.set(COOKIE_NAME, "", { httpOnly: true, sameSite: "lax", path: "/", maxAge: 0 });
  return response;
}
