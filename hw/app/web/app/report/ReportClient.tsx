"use client";

import { useState } from "react";
import type { ReportRow } from "@/lib/report";

const UNIT_NAMES: Record<"U1" | "U2", string> = {
  U1: "U1 · ทีม Facebook",
  U2: "U2 · ทีม LINE",
};

export function ReportClient({
  initialDate,
  initialRows,
}: {
  initialDate: string;
  initialRows: ReportRow[];
}) {
  const [date, setDate] = useState(initialDate);
  const [rows, setRows] = useState<ReportRow[]>(initialRows);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function loadDate(nextDate: string) {
    setDate(nextDate);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(nextDate)) return;
    setLoading(true);
    setError("");
    try {
      const response = await fetch(`/api/report?date=${encodeURIComponent(nextDate)}`, {
        cache: "no-store",
      });
      const payload = (await response.json().catch(() => null)) as
        | { error?: string; date?: string; rows?: ReportRow[] }
        | null;
      if (!response.ok || !payload?.rows) {
        setError(payload?.error || "โหลดรายงานไม่สำเร็จ");
        return;
      }
      setRows(payload.rows);
    } catch {
      setError("ไม่สามารถเชื่อมต่อเซิร์ฟเวอร์ได้");
    } finally {
      setLoading(false);
    }
  }

  return (
    <section>
      <div className="page-header">
        <div>
          <h1 className="page-title">รายงานรายวันแยกตามทีม</h1>
          <p className="page-desc">
            นับตามวันที่ส่งข้อความ (เวลาไทย Asia/Bangkok) · ใช้สถานะล่าสุดหลังการแก้ผล · อัตราปกติต่ำกว่า 60.0% แสดงแถบสีแดง
          </p>
        </div>

        <div className="toolbar" style={{ marginBottom: 0 }}>
          <input
            type="date"
            aria-label="เลือกวันที่รายงาน"
            data-testid="report-date"
            className="input"
            style={{ width: "auto" }}
            value={date}
            onChange={(e) => void loadDate(e.target.value)}
          />
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => void loadDate(date)}
            disabled={loading}
          >
            {loading ? "กำลังโหลด..." : "รีเฟรช"}
          </button>
          <a
            data-testid="report-export-csv"
            className="btn btn-primary btn-sm"
            href={`/api/report/csv?date=${encodeURIComponent(date)}`}
          >
            ดาวน์โหลด CSV
          </a>
        </div>
      </div>

      {error && (
        <div className="alert-box alert-error" role="alert">
          {error}
        </div>
      )}

      <div className="table-wrap">
        <table className="table">
          <thead>
            <tr>
              <th>หน่วยงาน</th>
              <th>ทั้งหมด (Total)</th>
              <th>OK</th>
              <th>WARN</th>
              <th>ALERT</th>
              <th>INVALID</th>
              <th>ERROR</th>
              <th>อัตราปกติ (ok_rate)</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => {
              const isRed = row.alert_flag === "red";
              return (
                <tr
                  key={row.unit}
                  className={isRed ? "row-alert-red" : undefined}
                  data-testid="report-row"
                  data-unit={row.unit}
                  data-ok-rate={row.ok_rate}
                  data-alert={row.alert_flag}
                  data-total={String(row.total)}
                  data-n-ok={String(row.ok)}
                  data-n-warn={String(row.warn)}
                  data-n-alert={String(row.alert)}
                  data-n-invalid={String(row.invalid)}
                  data-n-error={String(row.error)}
                >
                  <td style={{ fontWeight: 600 }}>{UNIT_NAMES[row.unit]}</td>
                  <td>{row.total}</td>
                  <td>{row.ok}</td>
                  <td>{row.warn}</td>
                  <td>{row.alert}</td>
                  <td>{row.invalid}</td>
                  <td>{row.error}</td>
                  <td>
                    <span className={isRed ? "rate-red" : row.ok_rate === "NA" ? "muted" : "rate-ok"}>
                      {row.ok_rate === "NA" ? "NA" : `${row.ok_rate}%`}
                    </span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
