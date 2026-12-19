import { NextResponse } from "next/server";
import { isResponse, requireRole } from "@/lib/auth";
import { getReport, reportCsv, validDate } from "@/lib/report";

export async function GET(request: Request): Promise<NextResponse> {
  const session = await requireRole(["reviewer"]);
  if (isResponse(session)) return session;
  const requested = new URL(request.url).searchParams.get("date");
  const date = validDate(requested);
  if (!date) return NextResponse.json({ error: "วันที่ต้องอยู่ในรูปแบบ YYYY-MM-DD", code: "VALIDATION" }, { status: 400 });
  const csv = reportCsv(await getReport(date));
  return new NextResponse(csv, {
    headers: {
      "Content-Type": "text/csv; charset=utf-8",
      "Content-Disposition": `attachment; filename="voc-report-${date}.csv"`,
    },
  });
}
