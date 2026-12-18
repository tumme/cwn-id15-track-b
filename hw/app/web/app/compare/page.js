"use client";
import { useEffect, useState } from "react";
import AppShell from "../../components/AppShell";

export default function ComparePage() {
  const [data, setData] = useState(null);
  const [filter, setFilter] = useState("all");

  useEffect(() => {
    fetch("/api/compare").then((r) => r.json()).then(setData).catch(() => {});
  }, []);

  const samples = (data?.samples || []).filter((s) => {
    if (filter === "fixed") return !s.before_ok && s.after_ok;
    if (filter === "other") return s.before_ok || !s.after_ok;
    return true;
  });

  return (
    <AppShell requiredRoles={["staff", "reviewer", "admin"]}>
      <div className="page-head" style={{ marginBottom: 20 }}>
        <div>
          <div style={{ fontSize: 12, color: "var(--muted)", fontWeight: 600, letterSpacing: ".04em", textTransform: "uppercase" }}>
            Model Evaluation · Before vs After Training
          </div>
          <h1 style={{ margin: "4px 0 6px", fontSize: 26, fontWeight: 700 }}>
            {data ? data.problem : "Before & After"}
          </h1>
          {data && (
            <div style={{ fontSize: 13.5, color: "var(--muted)" }}>
              {data.subtitle} · <b>{data.gpu}</b>
            </div>
          )}
        </div>
      </div>

      {!data ? (
        <div className="tile" style={{ padding: 32, textAlign: "center", color: "var(--muted)" }}>กำลังโหลดผลเปรียบเทียบ…</div>
      ) : (
        <>
          <div style={{ fontSize: 12.5, color: "var(--muted)", marginBottom: 14 }}>
            ชุดทดสอบ: <b>{data.eval_set}</b>
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(230px, 1fr))", gap: 14, marginBottom: 22 }}>
            {data.metrics.map((m) => {
              const delta = m.after - m.before;
              const improved = m.lower_is_better ? delta < 0 : delta > 0;
              const beforePct = Math.min(100, Math.max(2, (m.before / m.max) * 100));
              const afterPct = Math.min(100, Math.max(2, (m.after / m.max) * 100));
              const fmt = (v) => (m.unit ? `${v.toFixed(1)}${m.unit}` : v.toFixed(4));
              const deltaTxt = `${delta >= 0 ? "+" : ""}${m.unit ? delta.toFixed(1) + m.unit : delta.toFixed(4)}`;
              return (
                <div key={m.name} className="tile" style={{ padding: 18, display: "flex", flexDirection: "column", gap: 10 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                    <span style={{ fontSize: 13, fontWeight: 600, color: "var(--ink)" }}>{m.name}</span>
                    <span
                      style={{
                        fontSize: 11.5, fontWeight: 700, padding: "2px 8px", borderRadius: 999,
                        background: improved ? "#E6F4EA" : "#FEF7E0",
                        color: improved ? "#137333" : "#B06000",
                      }}
                    >
                      {deltaTxt}
                    </span>
                  </div>

                  <div style={{ display: "flex", alignItems: "baseline", gap: 10 }}>
                    <span style={{ fontSize: 14, color: "var(--muted)", textDecoration: "line-through" }}>{fmt(m.before)}</span>
                    <span style={{ fontSize: 14, color: "var(--muted)" }}>→</span>
                    <span style={{ fontSize: 22, fontWeight: 700, color: improved ? "#137333" : "#1A73E8" }}>{fmt(m.after)}</span>
                  </div>

                  <div style={{ display: "flex", flexDirection: "column", gap: 5 }}>
                    <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 11, color: "var(--muted)" }}>
                      <span style={{ width: 44 }}>Before</span>
                      <div style={{ flex: 1, height: 7, background: "#E8EAED", borderRadius: 999, overflow: "hidden" }}>
                        <div style={{ width: `${beforePct}%`, height: "100%", background: "#9AA0A6", borderRadius: 999 }} />
                      </div>
                    </div>
                    <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 11, color: "var(--ink)", fontWeight: 600 }}>
                      <span style={{ width: 44 }}>After</span>
                      <div style={{ flex: 1, height: 7, background: "#E8EAED", borderRadius: 999, overflow: "hidden" }}>
                        <div style={{ width: `${afterPct}%`, height: "100%", background: improved ? "#34A853" : "#4285F4", borderRadius: 999 }} />
                      </div>
                    </div>
                  </div>

                  <div style={{ fontSize: 11, color: "var(--muted)" }}>เกณฑ์: {m.target}</div>
                </div>
              );
            })}
          </div>

          <div className="tile" style={{ padding: 18 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10, marginBottom: 14 }}>
              <div>
                <h2 style={{ margin: 0, fontSize: 16, fontWeight: 700 }}>ตัวอย่างผลทำนายจริง (Before vs After)</h2>
                <div style={{ fontSize: 12, color: "var(--muted)", marginTop: 2 }}>
                  เปรียบเทียบคำตอบของโมเดลก่อนเทรน กับโมเดลหลังเทรน 2× NVIDIA L4 บนชุดทดสอบเดียวกัน
                </div>
              </div>
              <div style={{ display: "flex", gap: 6 }}>
                {[
                  ["all", `ทั้งหมด (${data.samples.length})`],
                  ["fixed", `หลังเทรนแก้ถูก (${data.samples.filter((s) => !s.before_ok && s.after_ok).length})`],
                  ["other", "รายการอื่น"],
                ].map(([k, lbl]) => (
                  <button
                    key={k}
                    type="button"
                    onClick={() => setFilter(k)}
                    className={filter === k ? "btn" : "btn-secondary"}
                    style={{ padding: "5px 12px", fontSize: 12 }}
                  >
                    {lbl}
                  </button>
                ))}
              </div>
            </div>

            <div style={{ overflowX: "auto" }}>
              <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
                <thead>
                  <tr style={{ borderBottom: "1px solid var(--line)", textAlign: "left", color: "var(--muted)", fontSize: 12 }}>
                    <th style={{ padding: "8px 10px" }}>อินพุต</th>
                    <th style={{ padding: "8px 10px" }}>เฉลยจริง</th>
                    <th style={{ padding: "8px 10px" }}>Before (Baseline)</th>
                    <th style={{ padding: "8px 10px" }}>After (Trained 2× L4)</th>
                  </tr>
                </thead>
                <tbody>
                  {samples.map((s) => (
                    <tr key={s.id} style={{ borderBottom: "1px solid var(--line)" }}>
                      <td style={{ padding: "10px", maxWidth: 280, wordBreak: "break-word" }}>{s.input}</td>
                      <td style={{ padding: "10px", fontWeight: 600 }}>{s.truth}</td>
                      <td style={{ padding: "10px" }}>
                        <span style={{
                          display: "inline-block", padding: "3px 8px", borderRadius: 6, fontSize: 12,
                          background: s.before_ok ? "#E6F4EA" : "#FCE8E6",
                          color: s.before_ok ? "#137333" : "#C5221F",
                        }}>
                          {s.before_ok ? "✓ " : "✗ "}{s.before}
                        </span>
                        <div style={{ fontSize: 11, color: "var(--muted)", marginTop: 2 }}>{s.before_ms} ms</div>
                      </td>
                      <td style={{ padding: "10px" }}>
                        <span style={{
                          display: "inline-block", padding: "3px 8px", borderRadius: 6, fontSize: 12, fontWeight: 600,
                          background: s.after_ok ? "#E6F4EA" : "#FEF7E0",
                          color: s.after_ok ? "#137333" : "#B06000",
                        }}>
                          {s.after_ok ? "✓ " : "✗ "}{s.after}
                        </span>
                        <div style={{ fontSize: 11, color: "var(--muted)", marginTop: 2 }}>{s.after_ms} ms</div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </AppShell>
  );
}
