"use client";

import { useCallback, useEffect, useState } from "react";

export type UpstreamStat = {
  upstream: string;
  state: "up" | "down";
  count: number;
};

export function TelemetryClient({
  initialPending,
  initialUpstreams,
}: {
  initialPending: number;
  initialUpstreams: UpstreamStat[];
}) {
  const [pending, setPending] = useState(initialPending);
  const [upstreams, setUpstreams] = useState<UpstreamStat[]>(initialUpstreams);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    try {
      const response = await fetch("/api/telemetry", { cache: "no-store" });
      if (!response.ok) {
        const payload = (await response.json().catch(() => null)) as { error?: string } | null;
        setError(payload?.error || "โหลดสถานะระบบไม่สำเร็จ");
        return;
      }
      const payload = (await response.json()) as {
        pending: number;
        upstreams: UpstreamStat[];
      };
      setPending(payload.pending);
      setUpstreams(payload.upstreams);
      setError("");
    } catch {
      setError("ไม่สามารถเชื่อมต่อเซิร์ฟเวอร์ได้");
    }
  }, []);

  useEffect(() => {
    const timer = setInterval(() => {
      void refresh();
    }, 2000);
    return () => clearInterval(timer);
  }, [refresh]);

  return (
    <section>
      <div className="page-header">
        <div>
          <h1 className="page-title">สถานะระบบและการกระจายโหลด</h1>
          <p className="page-desc">
            อัปเดตอัตโนมัติทุก 2 วินาที · แสดงจำนวนงานปกติในคิวและสถานะ upstream ของ AI (ไม่แสดงข้อความลูกค้า)
          </p>
        </div>
        <button type="button" className="btn btn-secondary btn-sm" onClick={() => void refresh()}>
          รีเฟรช
        </button>
      </div>

      {error && (
        <div className="alert-box alert-error" role="alert">
          {error}
        </div>
      )}

      <div className="stat-grid">
        <div className="stat-card">
          <div className="stat-label">งานปกติที่รอดำเนินการ (QUEUED + PROCESSING)</div>
          <div className="stat-value">
            <span data-testid="telemetry-pending">{pending}</span>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">จำนวน Upstream ที่พบตั้งแต่ Reset</div>
          <div className="stat-value">{upstreams.length}</div>
        </div>
      </div>

      <div className="table-wrap">
        <table className="table">
          <thead>
            <tr>
              <th>Upstream Address</th>
              <th>สถานะ</th>
              <th>จำนวนคำตอบสะสม</th>
            </tr>
          </thead>
          <tbody>
            {upstreams.length === 0 ? (
              <tr>
                <td colSpan={3} className="muted">
                  ยังไม่มีคำขอที่ส่งไปยัง upstream ตั้งแต่เริ่มระบบหรือ reset
                </td>
              </tr>
            ) : (
              upstreams.map((row) => (
                <tr
                  key={row.upstream}
                  data-testid="upstream-row"
                  data-upstream={row.upstream}
                  data-state={row.state}
                  data-count={String(row.count)}
                >
                  <td className="mono" style={{ fontWeight: 600 }}>
                    {row.upstream}
                  </td>
                  <td>
                    <span className={row.state === "up" ? "badge badge-OK" : "badge badge-ALERT"}>
                      {row.state}
                    </span>
                  </td>
                  <td className="mono">{row.count}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
