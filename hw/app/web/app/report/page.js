"use client";
import { useEffect, useState, useCallback } from "react";
import AppShell from "../../components/AppShell.js";
import { OK_RATE_RED_THRESHOLD } from "../../lib/rules.js";

function todayBangkok() {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Bangkok",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
}

const COLS = [
  ["ok", "ปกติ", "OK", "var(--green)"],
  ["warn", "ต้องดู", "WARN", "var(--warn)"],
  ["alert", "จัดการทันที", "ALERT", "var(--red)"],
  ["invalid", "ไม่ผ่านเงื่อนไข", "INVALID", "var(--muted)"],
  ["error", "ผิดพลาด", "ERROR", "var(--muted)"],
];

export default function ReportPage() {
  const [date, setDate] = useState(todayBangkok);
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async (d) => {
    setLoading(true);
    try {
      const res = await fetch(`/api/report?date=${encodeURIComponent(d)}`, { cache: "no-store" });
      if (!res.ok) return;
      const data = await res.json();
      setRows(data.rows || []);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load(date);
  }, [date, load]);

  const sum = (k) => rows.reduce((a, r) => a + (Number(r[k]) || 0), 0);
  const redUnits = rows.filter((r) => r.alert_color === "red").length;
  const isToday = date === todayBangkok();

  return (
    <AppShell requiredRoles={["reviewer"]}>
      <div className="page-head">
        <div>
          <small>รายงานรายวัน · แยกตามเขต</small>
          <h1>รายงานประจำวัน</h1>
        </div>
        <div className="quick-bar">
          <input
            data-testid="report-date"
            type="date"
            className="input"
            style={{ width: "auto" }}
            value={date}
            onChange={(e) => setDate(e.target.value)}
          />
          {!isToday && (
            <button type="button" className="pill ghost" onClick={() => setDate(todayBangkok())}>
              วันนี้
            </button>
          )}
          <a
            data-testid="report-export-csv"
            className="pill"
            style={{ whiteSpace: "nowrap" }}
            href={`/api/report/csv?date=${encodeURIComponent(date)}`}
            download
          >
            ↓ ดาวน์โหลด CSV
          </a>
        </div>
      </div>

      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">รายการทั้งหมด</div>
          <div className="kpi-val">{sum("total")}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">ปกติ</div>
          <div className="kpi-val" style={{ color: "var(--green)" }}>{sum("ok")}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">ต้องดู + จัดการทันที</div>
          <div className="kpi-val" style={{ color: sum("warn") + sum("alert") ? "var(--red)" : undefined }}>
            {sum("warn") + sum("alert")}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">เขตที่ต่ำกว่าเกณฑ์ ({OK_RATE_RED_THRESHOLD.toFixed(1)}%)</div>
          <div className="kpi-val" style={{ color: redUnits ? "var(--red)" : "var(--green)" }}>
            {redUnits} / {rows.length}
          </div>
        </div>
      </div>

      <div className="panel">
        <div className="toolbar">
          <h3>แยกตามเขต</h3>
          <span className="hint">
            อัตราปกติ = OK ÷ (OK + WARN + ALERT) · เขตที่ต่ำกว่า {OK_RATE_RED_THRESHOLD.toFixed(1)}% จะเป็นสีแดง
          </span>
        </div>
        <div style={{ overflowX: "auto" }}>
          <table>
            <thead>
              <tr>
                <th>เขต</th>
                <th className="num">ทั้งหมด</th>
                {COLS.map(([k, th, code, col]) => (
                  <th key={k} className="num" title={code}>
                    <i className="dot" style={{ background: col }} />
                    {th}
                  </th>
                ))}
                <th style={{ minWidth: 200 }}>อัตราปกติ</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => {
                const rate = Number(r.ok_rate);
                const red = r.alert_color === "red";
                return (
                  <tr
                    key={r.unit}
                    className={red ? "row-red" : ""}
                    data-testid="report-row"
                    data-unit={r.unit}
                    data-ok-rate={r.ok_rate}
                    data-alert={r.alert_color}
                    data-total={String(r.total)}
                    data-n-ok={String(r.ok)}
                    data-n-warn={String(r.warn)}
                    data-n-alert={String(r.alert)}
                    data-n-invalid={String(r.invalid)}
                    data-n-error={String(r.error)}
                  >
                    <td><b style={{ fontWeight: 500 }}>{r.unit}</b></td>
                    <td className="num">{r.total}</td>
                    {COLS.map(([k]) => (
                      <td key={k} className={`num ${Number(r[k]) ? "" : "zero"}`}>{r[k]}</td>
                    ))}
                    <td>
                      <div className="rate">
                        <strong style={{ color: red ? "var(--red)" : undefined }}>
                          {r.ok_rate}{Number.isFinite(rate) ? "%" : ""}
                        </strong>
                        {Number.isFinite(rate) && (
                          <span className="meter-track">
                            <i className={red ? "red" : ""} style={{ width: `${Math.min(100, rate)}%` }} />
                          </span>
                        )}
                        {red && <span className="badge badge-ALERT">ต่ำกว่าเกณฑ์</span>}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        {!loading && rows.length === 0 && <div className="empty">ไม่มีข้อมูลของวันที่ {date}</div>}
      </div>
    </AppShell>
  );
}
