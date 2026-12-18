"use client";
import { useEffect, useState, useCallback } from "react";
import AppShell from "../../components/AppShell";

function fmtTime(v) {
  if (!v) return "—";
  const d = new Date(v);
  if (Number.isNaN(d.getTime())) return String(v);
  const sec = Math.max(0, Math.round((Date.now() - d.getTime()) / 1000));
  const ago = sec < 60 ? `${sec} วินาทีก่อน` : sec < 3600 ? `${Math.round(sec / 60)} นาทีก่อน` : `${Math.round(sec / 3600)} ชม.ก่อน`;
  return `${d.toLocaleTimeString("th-TH", { timeZone: "Asia/Bangkok", hour12: false })} · ${ago}`;
}

export default function TelemetryPage() {
  const [data, setData] = useState<any>({ pending: 0, upstreams: [], dispatcher: {} });
  const [dlq, setDlq] = useState({ count: 0, items: [] });
  const [msg, setMsg] = useState("");
  const [retrying, setRetrying] = useState(false);
  const [updatedAt, setUpdatedAt] = useState(null);

  const load = useCallback(async () => {
    const [res, dlqRes] = await Promise.all([
      fetch("/api/telemetry", { cache: "no-store" }),
      fetch("/api/admin/dlq", { cache: "no-store" }),
    ]);
    if (res.ok) setData(await res.json());
    if (dlqRes.ok) setDlq(await dlqRes.json());
    if (res.ok) setUpdatedAt(new Date());
  }, []);

  useEffect(() => {
    load();
    const id = setInterval(load, 1500);
    return () => clearInterval(id);
  }, [load]);

  async function retryDlq() {
    setMsg("");
    setRetrying(true);
    try {
      const res = await fetch("/api/admin/dlq", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
      if (res.ok) {
        const j = await res.json();
        setMsg(`ส่งกลับเข้าคิวใหม่แล้ว ${j.requeued} รายการ`);
        load();
      } else {
        setMsg(`ส่งกลับเข้าคิวไม่สำเร็จ (HTTP ${res.status})`);
      }
    } finally {
      setRetrying(false);
    }
  }

  const ups: any[] = data.upstreams || [];
  const upCount = ups.filter((u) => u.state === "up").length;
  const paused = Boolean(data.dispatcher?.paused);

  return (
    <AppShell requiredRoles={["admin"]}>
      <div className="page-head">
        <div>
          <small>สำหรับผู้ดูแลระบบ</small>
          <h1>สถานะระบบ</h1>
        </div>
        <span className="live">
          <i /> อัปเดตอัตโนมัติทุก 1.5 วินาที{updatedAt ? ` · ล่าสุด ${updatedAt.toLocaleTimeString("th-TH", { hour12: false })}` : ""}
        </span>
      </div>

      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">งานค้างในคิว (QUEUED + PROCESSING)</div>
          <div data-testid="telemetry-pending" className="kpi-val">{data.pending}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">งานล้มเหลว · DLQ (FAILED)</div>
          <div data-testid="telemetry-dlq" className="kpi-val" style={{ color: dlq.count > 0 ? "var(--red)" : undefined }}>
            {dlq.count}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Dispatcher</div>
          <div className="kpi-val" style={{ fontSize: 22, marginTop: 14, color: paused ? "var(--warn)" : "var(--green)" }}>
            {paused ? "⏸ PAUSED" : "● RUNNING"}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Upstream ที่ทำงาน</div>
          <div className="kpi-val" style={{ color: upCount < ups.length ? "var(--red)" : "var(--green)" }}>
            {upCount} / {ups.length}
          </div>
        </div>
      </div>

      <div className="panel" style={{ marginBottom: 16 }}>
        <div className="toolbar">
          <h3>Upstream (เครื่อง AI)</h3>
        </div>
        <table>
          <thead>
            <tr>
              <th>Upstream</th>
              <th>สถานะ</th>
              <th className="num">ตอบสำเร็จ</th>
              <th>เห็นล่าสุด</th>
            </tr>
          </thead>
          <tbody>
            {ups.map((u) => (
              <tr
                key={u.upstream}
                data-testid="upstream-row"
                data-upstream={u.upstream}
                data-state={u.state}
                data-count={String(u.count)}
              >
                <td style={{ fontFamily: "var(--mono)", fontSize: 12.5 }}>{u.upstream}</td>
                <td>
                  <span className={`badge ${u.state === "up" ? "badge-OK" : "badge-ALERT"}`}>
                    {u.state === "up" ? "● up · ทำงาน" : `● ${u.state} · ไม่ตอบ`}
                  </span>
                </td>
                <td className="num">{u.count}</td>
                <td style={{ color: "var(--muted)", fontSize: 12 }} title={u.last_seen}>{fmtTime(u.last_seen)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {ups.length === 0 && <div className="empty">ยังไม่มี upstream ตอบกลับ</div>}
      </div>

      <div className="panel">
        <div className="toolbar">
          <h3>เครื่องมือดูแลระบบ</h3>
        </div>
        <div className="ops">
          <div className="op">
            <div>
              <b>ส่งงานที่ล้มเหลวกลับเข้าคิว</b>
              <small>นำงานใน DLQ ทั้งหมดไปประมวลผลใหม่</small>
            </div>
            <button type="button" className="pill" onClick={retryDlq} disabled={dlq.count === 0 || retrying}>
              {retrying ? "กำลังส่ง…" : `Retry DLQ (${dlq.count})`}
            </button>
          </div>
          <div className="op">
            <div>
              <b>ส่งออกข้อมูล Active Learning</b>
              <small>ไฟล์ JSONL ของรายการที่ถูกแก้ผล ใช้เทรนโมเดลรอบถัดไป</small>
            </div>
            <a href="/api/admin/active-learning" className="pill ghost">↓ Export JSONL</a>
          </div>
          <div className="op">
            <div>
              <b>Prometheus metrics</b>
              <small>เปิด /api/metrics ในแท็บใหม่</small>
            </div>
            <a href="/api/metrics" target="_blank" rel="noreferrer" className="pill ghost">เปิด ↗</a>
          </div>
        </div>
        {msg && <div className="ops-msg">{msg}</div>}
      </div>
    </AppShell>
  );
}
