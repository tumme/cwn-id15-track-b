import { NextResponse } from "next/server";
import { pool, ensureDb } from "../../../lib/db.js";
import { getSession } from "../../../lib/auth.js";
import { bangkokToday } from "../../../lib/rules.js";
import { buildReportRows } from "../../../lib/reportRows.js";

export async function GET(req) {
  await ensureDb();
  const user = await getSession();
  if (!user) return NextResponse.json({ error: "กรุณาเข้าสู่ระบบ" }, { status: 401 });
  if (user.role !== "reviewer") {
    return NextResponse.json({ error: "เฉพาะผู้ตรวจทานเท่านั้นที่ดูรายงานรายวันได้ (G12)" }, { status: 403 });
  }

  const { searchParams } = new URL(req.url);
  const dateStr = searchParams.get("date") || bangkokToday();
  const rows = await buildReportRows(dateStr);
  return NextResponse.json({ date: dateStr, rows });
}
