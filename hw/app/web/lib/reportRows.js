import { pool } from "./db.js";
import { computeOkRate, isReportRed } from "./rules.js";

export async function buildReportRows(dateStr) {
  const res = await pool.query(
    `SELECT unit, status, COUNT(*)::int AS cnt
     FROM items
     WHERE (created_at AT TIME ZONE 'Asia/Bangkok')::date = $1::date
       AND status IN ('OK', 'WARN', 'ALERT', 'INVALID', 'ERROR')
     GROUP BY unit, status`,
    [dateStr]
  );

  const units = ["U1", "U2"];
  const map = Object.fromEntries(
    units.map((u) => [u, { unit: u, total: 0, ok: 0, warn: 0, alert: 0, invalid: 0, error: 0 }])
  );
  for (const r of res.rows) {
    if (!map[r.unit]) {
      map[r.unit] = { unit: r.unit, total: 0, ok: 0, warn: 0, alert: 0, invalid: 0, error: 0 };
    }
    const key = r.status.toLowerCase();
    map[r.unit][key] = (map[r.unit][key] || 0) + r.cnt;
    map[r.unit].total += r.cnt;
  }

  return Object.values(map).map((row) => {
    const ok_rate = computeOkRate(row.ok, row.warn, row.alert);
    const alert_color = isReportRed(ok_rate) ? "red" : "none";
    return { date: dateStr, ...row, ok_rate, alert_color };
  });
}
