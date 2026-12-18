"use client";
import { useEffect, useState, useCallback } from "react";
import AppShell from "../../components/AppShell.js";

export default function TelemetryPage() {
  const [data, setData] = useState({ pending: 0, upstreams: [], dispatcher: {} });
  const [dlq, setDlq] = useState({ count: 0, items: [] });
  const [msg, setMsg] = useState("");

  const load = useCallback(async () => {
    const [res, dlqRes] = await Promise.all([
      fetch("/api/telemetry", { cache: "no-store" }),
      fetch("/api/admin/dlq", { cache: "no-store" }),
    ]);
    if (res.ok) setData(await res.json());
    if (dlqRes.ok) setDlq(await dlqRes.json());
  }, []);

  useEffect(() => {
    load();
    const id = setInterval(load, 1500);
    return () => clearInterval(id);
  }, [load]);

  async function retryDlq() {
    setMsg("");
    const res = await fetch("/api/admin/dlq", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
    if (res.ok) {
      const j = await res.json();
      setMsg(`ส่งกลับเข้าคิวใหม่แล้ว ${j.requeued} รายการ`);
      load();
    }
  }

  return (
    <AppShell requiredRoles={["admin"]}>
      <div className="card" style={{ marginBottom: 16 }}>
        <h2 style={{ marginTop: 0 }}>สถานะระบบและ Upstream (/telemetry)</h2>
        <div style={{ display: "flex", gap: 28, flexWrap: "wrap", marginBottom: 20 }}>
          <div>
            <div style={{ color: "var(--muted)", fontSize: 13 }}>คิวงานปกติที่ค้าง (QUEUED + PROCESSING)</div>
            <div data-testid="telemetry-pending" style={{ fontSize: 32, fontWeight: 700 }}>
              {data.pending}
            </div>
          </div>
          <div>
            <div style={{ color: "var(--muted)", fontSize: 13 }}>Dead Letter Queue (FAILED)</div>
            <div data-testid="telemetry-dlq" style={{ fontSize: 32, fontWeight: 700, color: dlq.count > 0 ? "#C5221F" : "inherit" }}>
              {dlq.count}
            </div>
          </div>
          <div>
            <div style={{ color: "var(--muted)", fontSize: 13 }}>สถานะ Dispatcher</div>
            <div style={{ fontSize: 20, fontWeight: 600, marginTop: 8 }}>
              {data.dispatcher?.paused ? "PAUSED" : "RUNNING"}
            </div>
          </div>
        </div>

        <table>
          <thead>
            <tr>
              <th>Upstream</th>
              <th>สถานะ</th>
              <th>จำนวนคำตอบสำเร็จ</th>
              <th>อัปเดตล่าสุด</th>
            </tr>
          </thead>
          <tbody>
            {(data.upstreams || []).map((u) => (
              <tr
                key={u.upstream}
                data-testid="upstream-row"
                data-upstream={u.upstream}
                data-state={u.state}
                data-count={String(u.count)}
              >
                <td style={{ fontFamily: "monospace" }}>{u.upstream}</td>
                <td>
                  <span className={`badge ${u.state === "up" ? "badge-OK" : "badge-ALERT"}`}>
                    {u.state}
                  </span>
                </td>
                <td>{u.count}</td>
                <td style={{ color: "var(--muted)", fontSize: 12 }}>{u.last_seen}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="card">
        <h3 style={{ marginTop: 0 }}>Production Operations · DLQ, Active Learning &amp; Metrics</h3>
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
          <button type="button" className="btn" onClick={retryDlq} disabled={dlq.count === 0}>
            Retry DLQ ({dlq.count})
          </button>
          <a href="/api/admin/active-learning" className="btn-secondary" style={{ textDecoration: "none", padding: "8px 14px", borderRadius: 8 }}>
            Export Active Learning JSONL
          </a>
          <a href="/api/metrics" target="_blank" rel="noreferrer" className="btn-secondary" style={{ textDecoration: "none", padding: "8px 14px", borderRadius: 8 }}>
            Prometheus /api/metrics
          </a>
          {msg && <span style={{ fontSize: 13, color: "#137333", fontWeight: 600 }}>{msg}</span>}
        </div>
      </div>
    </AppShell>
  );
}
