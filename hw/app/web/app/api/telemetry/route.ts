import { NextResponse } from "next/server";
import { isResponse, requireRole } from "@/lib/auth";
import { query } from "@/lib/db";

export async function GET(): Promise<NextResponse> {
  const session = await requireRole(["admin"]);
  if (isResponse(session)) return session;
  const [pendingResult, statsResult] = await Promise.all([
    query<{ pending: string }>("SELECT count(*)::text AS pending FROM items WHERE urgent = false AND status IN ('QUEUED', 'PROCESSING')"),
    query<{ upstream: string; response_count: string; last_result: "ok" | "fail"; last_response_at: Date | null }>(
      "SELECT upstream, response_count::text, last_result, last_response_at FROM upstream_stats ORDER BY upstream",
    ),
  ]);
  const now = Date.now();
  const active = statsResult.rows.some((row) => row.last_response_at && now - new Date(row.last_response_at).getTime() <= 30_000);
  const upstreams = statsResult.rows.map((row) => {
    const fresh = row.last_response_at && now - new Date(row.last_response_at).getTime() <= 30_000;
    const down = row.last_result === "fail" || (!fresh && active);
    return { upstream: row.upstream, state: down ? "down" : "up", count: Number(row.response_count) };
  });
  return NextResponse.json({ pending: Number(pendingResult.rows[0]?.pending ?? 0), upstreams });
}
