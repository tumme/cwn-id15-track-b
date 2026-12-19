import { NextResponse } from "next/server";

export function jsonError(message: string, code: string, status: number): NextResponse {
  return NextResponse.json({ error: message, code }, { status });
}

export async function requestJson(request: Request): Promise<Record<string, unknown> | null> {
  try {
    const value: unknown = await request.json();
    return value && typeof value === "object" && !Array.isArray(value) ? value as Record<string, unknown> : null;
  } catch { return null; }
}

export function hasTestKey(request: Request): boolean {
  const enabled = process.env.ENABLE_TEST_API === "1";
  const expected = process.env.TEST_KEY ?? "hw-test-key";
  return enabled && request.headers.get("x-test-key") === expected;
}
