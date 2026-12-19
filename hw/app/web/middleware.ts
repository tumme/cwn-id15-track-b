import { NextRequest, NextResponse } from "next/server";

type SessionClaims = { role?: string; exp?: number };
const cookieName = "voc_session";

function decodeBase64Url(value: string): Uint8Array {
  const padded = value.replace(/-/g, "+").replace(/_/g, "/").padEnd(Math.ceil(value.length / 4) * 4, "=");
  const binary = atob(padded);
  return Uint8Array.from(binary, (character) => character.charCodeAt(0));
}

async function validSession(token: string | undefined): Promise<SessionClaims | null> {
  if (!token) return null;
  const [encoded, signature, extra] = token.split(".");
  if (!encoded || !signature || extra) return null;
  try {
    const secret = process.env.SESSION_SECRET ?? "local-development-session-secret-change-me";
    const key = await crypto.subtle.importKey(
      "raw", new TextEncoder().encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"],
    );
    const expected = new Uint8Array(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(encoded)));
    const actual = decodeBase64Url(signature);
    if (actual.length !== expected.length) return null;
    let difference = 0;
    for (let i = 0; i < actual.length; i += 1) difference |= actual[i] ^ expected[i];
    if (difference !== 0) return null;
    const claims = JSON.parse(new TextDecoder().decode(decodeBase64Url(encoded))) as SessionClaims;
    if (!claims.exp || claims.exp <= Date.now()) return null;
    return claims;
  } catch {
    return null;
  }
}

function allowed(pathname: string, role: string): boolean {
  if (pathname.startsWith("/submit")) return role === "submitter";
  if (pathname.startsWith("/results")) return role === "submitter" || role === "reviewer";
  if (pathname.startsWith("/report")) return role === "reviewer";
  if (pathname.startsWith("/telemetry")) return role === "admin";
  return true;
}

export async function middleware(request: NextRequest): Promise<NextResponse> {
  const session = await validSession(request.cookies.get(cookieName)?.value);
  if (!session) {
    const login = request.nextUrl.clone();
    login.pathname = "/login";
    login.search = "";
    return NextResponse.redirect(login);
  }
  if (!allowed(request.nextUrl.pathname, session.role ?? "")) {
    return NextResponse.json({ error: "บัญชีนี้ไม่มีสิทธิ์เปิดหน้านี้", code: "AUTH" }, { status: 403 });
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/submit/:path*", "/results/:path*", "/report/:path*", "/telemetry/:path*"],
};
