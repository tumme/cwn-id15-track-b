import { NextResponse } from "next/server";
import { pool, ensureDb } from "../../../lib/db";
import { getSession } from "../../../lib/auth";

export async function GET() {
  await ensureDb();
  const user = await getSession();
  if (!user) return NextResponse.json({ error: "กรุณาเข้าสู่ระบบ" }, { status: 401 });
  if (user.role !== "admin") {
    return NextResponse.json({ error: "เฉพาะผู้ดูแลระบบเท่านั้นที่ดู /telemetry ได้ (G12)" }, { status: 403 });
  }

  const pRes = await pool.query(
    "SELECT COUNT(*)::int AS pending FROM items WHERE urgent = FALSE AND status IN ('QUEUED', 'PROCESSING')"
  );
  const stRes = await pool.query("SELECT paused, consecutive_urgent, next_seq FROM dispatcher_state WHERE id = 1");
  const upRes = await pool.query(
    "SELECT upstream, success_count, last_ok, last_seen FROM upstream_stats ORDER BY upstream ASC"
  );

  const now = Date.now();
  // the dispatcher sends continuously while busy: an upstream silent for 10 s while another answered is down
  const STALE_MS = 10_000;
  const anyRecentOther = upRes.rows.some(
    (r) => r.last_ok && now - new Date(r.last_seen).getTime() <= STALE_MS
  );

  const upstreams = upRes.rows.map((r) => {
    const ageMs = now - new Date(r.last_seen).getTime();
    const isDown = !r.last_ok || (anyRecentOther && ageMs > STALE_MS);
    return {
      upstream: r.upstream,
      count: r.success_count,
      state: isDown ? "down" : "up",
      last_seen: r.last_seen,
    };
  });

  return NextResponse.json({
    pending: pRes.rows[0].pending,
    dispatcher: stRes.rows[0],
    upstreams,
  });
}
