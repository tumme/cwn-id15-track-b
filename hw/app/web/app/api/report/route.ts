import { NextResponse } from "next/server";
import { isResponse, requireRole } from "@/lib/auth";
import { getReport, validDate } from "@/lib/report";

export async function GET(request: Request): Promise<NextResponse> {
  const session = await requireRole(["reviewer"]);
  if (isResponse(session)) return session;
  const requested = new URL(request.url).searchParams.get("date");
  const date = validDate(requested);
  if (!date) return NextResponse.json({ error: "วันที่ต้องอยู่ในรูปแบบ YYYY-MM-DD", code: "VALIDATION" }, { status: 400 });
  return NextResponse.json(await getReport(date));
}
