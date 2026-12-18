"use client";
import { useEffect, useState } from "react";
import AppShell from "../../components/AppShell";

const TARGET_TH = { "Higher is better": "ยิ่งสูงยิ่งดี", "Lower is better": "ยิ่งต่ำยิ่งดี" };

export default function ComparePage() {
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(false);
  const [filter, setFilter] = useState("all");

  useEffect(() => {
    fetch("/api/compare")
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then(setData)
      .catch(() => setFailed(true));
  }, []);

  const all = data?.samples || [];
  const fixedCount = all.filter((s) => !s.before_ok && s.after_ok).length;
  const samples = all.filter((s) => {
    if (filter === "fixed") return !s.before_ok && s.after_ok;
    if (filter === "other") return s.before_ok || !s.after_ok;
    return true;
  });

  return (
    <AppShell requiredRoles={["staff", "reviewer", "admin"]}>
      <div className="page-head">
        <div>
          <small>ผลโมเดล · ก่อนเทรน เทียบ หลังเทรน</small>
          <h1>{data ? data.problem : "Before & After"}</h1>
          {data && (
            <div className="cmp-sub">
              {data.subtitle} · <b>{data.gpu}</b>
              <br />
              ชุดทดสอบ: <b>{data.eval_set}</b>
            </div>
          )}
        </div>
      </div>

      {!data ? (
        <div className="panel empty">{failed ? "โหลดผลเปรียบเทียบไม่สำเร็จ" : "กำลังโหลดผลเปรียบเทียบ…"}</div>
      ) : (
        <>
          <div className="cmp-metrics">
            {data.metrics.map((m) => {
              const delta = m.after - m.before;
              const improved = m.lower_is_better ? delta < 0 : delta > 0;
              const beforePct = Math.min(100, Math.max(2, (m.before / m.max) * 100));
              const afterPct = Math.min(100, Math.max(2, (m.after / m.max) * 100));
              const fmt = (v) => (m.unit ? `${v.toFixed(1)}${m.unit}` : v.toFixed(4));
              const deltaTxt = `${delta >= 0 ? "+" : ""}${m.unit ? delta.toFixed(1) + m.unit : delta.toFixed(4)}`;
              return (
                <div key={m.name} className="kpi-card cmp-card">
                  <div className="cmp-head">
                    <span>{m.name}</span>
                    <span className={`badge ${improved ? "badge-OK" : "badge-WARN"}`}>{deltaTxt}</span>
                  </div>
                  <div className="cmp-val">
                    <s>{fmt(m.before)}</s>
                    <span>→</span>
                    <b style={{ color: improved ? "var(--green)" : "var(--primary)" }}>{fmt(m.after)}</b>
                  </div>
                  <div className="cmp-bars">
                    <span>ก่อน</span>
                    <span className="meter-track"><i style={{ width: `${beforePct}%`, background: "var(--faint)" }} /></span>
                    <span>หลัง</span>
                    <span className="meter-track"><i style={{ width: `${afterPct}%`, background: improved ? "var(--green)" : "var(--primary)" }} /></span>
                  </div>
                  <div className="cmp-target">เกณฑ์: {TARGET_TH[m.target] || m.target}</div>
                </div>
              );
            })}
          </div>

          <div className="panel">
            <div className="toolbar">
              <div style={{ marginRight: "auto" }}>
                <h3>ตัวอย่างผลทำนายจริง</h3>
                <div className="hint">คำตอบของโมเดลก่อนเทรน เทียบกับหลังเทรน บนชุดทดสอบเดียวกัน</div>
              </div>
              <div className="chips">
                {[
                  ["all", "ทั้งหมด", all.length],
                  ["fixed", "หลังเทรนแก้ถูก", fixedCount],
                  ["other", "รายการอื่น", all.length - fixedCount],
                ].map(([k, lbl, cnt]) => (
                  <button key={k} type="button" onClick={() => setFilter(k)} className={`chip ${filter === k ? "active" : ""}`}>
                    {lbl} <span className="cnt">{cnt}</span>
                  </button>
                ))}
              </div>
            </div>

            <div style={{ overflowX: "auto" }}>
              <table>
                <thead>
                  <tr>
                    <th>อินพุต</th>
                    <th>เฉลยจริง</th>
                    <th>ก่อนเทรน (Baseline)</th>
                    <th>หลังเทรน</th>
                  </tr>
                </thead>
                <tbody>
                  {samples.map((s) => (
                    <tr key={s.id}>
                      <td style={{ maxWidth: 280, wordBreak: "break-word" }}>{s.input}</td>
                      <td style={{ fontWeight: 500 }}>{s.truth}</td>
                      <td>
                        <span className={`badge ${s.before_ok ? "badge-OK" : "badge-ALERT"}`}>
                          {s.before_ok ? "✓ " : "✗ "}{s.before}
                        </span>
                        <div className="ms">{s.before_ms} ms</div>
                      </td>
                      <td>
                        <span className={`badge ${s.after_ok ? "badge-OK" : "badge-WARN"}`}>
                          {s.after_ok ? "✓ " : "✗ "}{s.after}
                        </span>
                        <div className="ms">{s.after_ms} ms</div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {samples.length === 0 && <div className="empty">ไม่มีรายการในตัวกรองนี้</div>}
          </div>
        </>
      )}
    </AppShell>
  );
}
