import crypto from "crypto";
import { cookies } from "next/headers";

const SECRET = process.env.SESSION_SECRET || "roadcount-cwn-id15-secret";
export const COOKIE_NAME = "rc_session";
const SESSION_TTL_MS = 24 * 60 * 60 * 1000;

const AUTO_USERS = {
  staff1: { username: "staff1", role: "staff", unit: "U1" },
  staff2: { username: "staff2", role: "staff", unit: "U2" },
  reviewer1: { username: "reviewer1", role: "reviewer", unit: null },
  admin1: { username: "admin1", role: "admin", unit: null },
};

function sign(payloadB64) {
  return crypto.createHmac("sha256", SECRET).update(payloadB64).digest("hex");
}

function safeEqualHex(a, b) {
  if (!a || !b || a.length !== b.length) return false;
  try {
    return crypto.timingSafeEqual(Buffer.from(a, "hex"), Buffer.from(b, "hex"));
  } catch {
    return false;
  }
}

export function encodeSession(user) {
  const payload = Buffer.from(
    JSON.stringify({
      username: user.username,
      role: user.role,
      unit: user.unit,
      exp: Date.now() + SESSION_TTL_MS,
    })
  ).toString("base64url");
  return `${payload}.${sign(payload)}`;
}

export function decodeSession(token) {
  if (!token || !token.includes(".")) return null;
  const [payload, sig] = token.split(".");
  if (!safeEqualHex(sign(payload), sig)) return null;
  try {
    const data = JSON.parse(Buffer.from(payload, "base64url").toString("utf8"));
    if (data.exp && Date.now() > data.exp) return null;
    return data;
  } catch {
    return null;
  }
}

export async function getSession() {
  const cookieStore = await cookies();
  const tok = cookieStore.get(COOKIE_NAME)?.value;
  const decoded = decodeSession(tok);
  if (decoded) return decoded;
  const autoUser = process.env.AUTO_LOGIN_USER;
  if (autoUser && AUTO_USERS[autoUser]) {
    return AUTO_USERS[autoUser];
  }
  return null;
}
