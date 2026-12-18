import { NextResponse } from "next/server";
import { getSession } from "../../../lib/auth.js";
import { COMPARE_DATA } from "../../../lib/compareData";

export async function GET() {
  const user = await getSession();
  if (!user) return NextResponse.json({ error: "กรุณาเข้าสู่ระบบ" }, { status: 401 });
  return NextResponse.json(COMPARE_DATA);
}
