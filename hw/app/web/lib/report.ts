import { query } from "./db";

export type ReportRow = {
  unit: "U1" | "U2";
  total: number;
  ok: number;
  warn: number;
  alert: number;
  invalid: number;
  error: number;
  ok_rate: string;
  alert_flag: "red" | "none";
};

export function bangkokDate(now = new Date()): string {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Bangkok", year: "numeric", month: "2-digit", day: "2-digit",
  }).formatToParts(now);
  const values = Object.fromEntries(parts.map((part) => [part.type, part.value]));
  return `${values.year}-${values.month}-${values.day}`;
}

export function validDate(value: string | null): string | null {
  if (!value) return bangkokDate();
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return null;
  const parsed = new Date(`${value}T00:00:00Z`);
  return Number.isFinite(parsed.getTime()) && parsed.toISOString().slice(0, 10) === value ? value : null;
}

export async function getReport(date: string): Promise<{ date: string; rows: ReportRow[] }> {
  const result = await query<{
    unit: "U1" | "U2"; total: string; ok: string; warn: string; alert: string;
    invalid: string; error: string; ok_rate: string;
  }>(
    `WITH teams(unit) AS (VALUES ('U1'::text), ('U2'::text)), counts AS (
       SELECT i.unit,
         count(*) FILTER (WHERE i.status IN ('OK','WARN','ALERT','INVALID','ERROR')) AS total,
         count(*) FILTER (WHERE i.status = 'OK') AS ok,
         count(*) FILTER (WHERE i.status = 'WARN') AS warn,
         count(*) FILTER (WHERE i.status = 'ALERT') AS alert,
         count(*) FILTER (WHERE i.status = 'INVALID') AS invalid,
         count(*) FILTER (WHERE i.status = 'ERROR') AS error
       FROM items i
       WHERE i.received_at >= (($1::date::timestamp) AT TIME ZONE 'Asia/Bangkok')
         AND i.received_at < ((($1::date + 1)::timestamp) AT TIME ZONE 'Asia/Bangkok')
       GROUP BY i.unit
     ), combined AS (
       SELECT teams.unit,
         COALESCE(counts.total, 0)::bigint AS total,
         COALESCE(counts.ok, 0)::bigint AS ok,
         COALESCE(counts.warn, 0)::bigint AS warn,
         COALESCE(counts.alert, 0)::bigint AS alert,
         COALESCE(counts.invalid, 0)::bigint AS invalid,
         COALESCE(counts.error, 0)::bigint AS error
       FROM teams LEFT JOIN counts USING (unit)
     )
     SELECT *, CASE WHEN ok + warn + alert = 0 THEN 'NA'
       ELSE to_char(((2000 * ok + (ok + warn + alert)) / (2 * (ok + warn + alert)))::numeric / 10, 'FM999999990.0')
       END AS ok_rate
     FROM combined ORDER BY unit`,
    [date],
  );
  const rows: ReportRow[] = result.rows.map((row) => {
    const okRate = row.ok_rate;
    return {
      unit: row.unit,
      total: Number(row.total),
      ok: Number(row.ok),
      warn: Number(row.warn),
      alert: Number(row.alert),
      invalid: Number(row.invalid),
      error: Number(row.error),
      ok_rate: okRate,
      alert_flag: okRate !== "NA" && Number(okRate) < 60 ? "red" : "none",
    };
  });
  return { date, rows };
}

export function reportCsv(report: { date: string; rows: ReportRow[] }): string {
  const lines = ["date,unit,total,ok,warn,alert,invalid,error,ok_rate"];
  for (const row of report.rows) {
    lines.push([report.date, row.unit, row.total, row.ok, row.warn, row.alert, row.invalid, row.error, row.ok_rate].join(","));
  }
  return `${lines.join("\n")}\n`;
}
