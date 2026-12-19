import { NextResponse } from "next/server";
import { isResponse, requireRole } from "@/lib/auth";
import { admitBatch } from "@/lib/admission";
import { requestJson } from "@/lib/http";

export const runtime = "nodejs";

export async function POST(request: Request): Promise<NextResponse> {
  const session = await requireRole(["submitter"]);
  if (isResponse(session)) return session;
  // Text-only intake (TEST-DATA L52): reject multipart/form-data uploads and any
  // non-JSON or malformed body with 400 before batch validation (G1-G3/G6).
  const contentType = (request.headers.get("content-type") ?? "").split(";")[0].trim().toLowerCase();
  if (contentType !== "application/json") {
    return NextResponse.json({ error: "รับเฉพาะข้อความในรูปแบบ JSON ไม่รับไฟล์แนบ", code: "UNSUPPORTED_BODY" }, { status: 400 });
  }
  const body = await requestJson(request);
  if (!body) return NextResponse.json({ error: "รูปแบบคำขอไม่ถูกต้อง", code: "VALIDATION" }, { status: 400 });
  const result = await admitBatch(session, body?.text, body?.urgent);
  if (!result.ok) {
    const response = NextResponse.json({ error: result.error, code: result.code, ...(result.line ? { line: result.line } : {}),
      ...(result.retry_after ? { retry_after: result.retry_after, pending: result.pending } : {}) }, { status: result.status });
    if (result.retry_after) response.headers.set("Retry-After", String(result.retry_after));
    return response;
  }
  return NextResponse.json({ batch_id: result.batch_id, count: result.count }, { status: 201 });
}
