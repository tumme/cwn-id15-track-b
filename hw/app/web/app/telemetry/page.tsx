import { redirect } from "next/navigation";
import { getSession } from "@/lib/auth";
import { query } from "@/lib/db";
import { TelemetryClient, type UpstreamStat } from "./TelemetryClient";

export const dynamic = "force-dynamic";

export default async function TelemetryPage() {
  const session = await getSession();
  if (!session) {
    redirect("/login");
  }
  if (session.role !== "admin") {
    return (
      <section className="card">
        <h1 className="page-title">ไม่มีสิทธิ์เข้าถึง</h1>
        <p className="page-desc">หน้านี้สำหรับผู้ดูแลระบบเท่านั้น</p>
      </section>
    );
  }

  const [pendingResult, statsResult] = await Promise.all([
    query<{ pending: string }>(
      "SELECT count(*)::text AS pending FROM items WHERE urgent = false AND status IN ('QUEUED', 'PROCESSING')",
    ),
    query<{ upstream: string; response_count: string; last_result: "ok" | "fail"; last_response_at: Date | null }>(
      "SELECT upstream, response_count::text, last_result, last_response_at FROM upstream_stats ORDER BY upstream",
    ),
  ]);

  const now = Date.now();
  const active = statsResult.rows.some(
    (row) => row.last_response_at && now - new Date(row.last_response_at).getTime() <= 30_000,
  );
  const upstreams: UpstreamStat[] = statsResult.rows.map((row) => {
    const fresh = row.last_response_at && now - new Date(row.last_response_at).getTime() <= 30_000;
    const down = row.last_result === "fail" || (!fresh && active);
    return {
      upstream: row.upstream,
      state: down ? "down" : "up",
      count: Number(row.response_count),
    };
  });

  return (
    <TelemetryClient
      initialPending={Number(pendingResult.rows[0]?.pending ?? 0)}
      initialUpstreams={upstreams}
    />
  );
}
