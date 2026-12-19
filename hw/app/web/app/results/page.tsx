import { redirect } from "next/navigation";
import { getSession } from "@/lib/auth";
import { query } from "@/lib/db";
import type { ItemStatus } from "@/lib/types";
import { ResultsClient, type ResultItem } from "./ResultsClient";

export const dynamic = "force-dynamic";

type DbItemRow = {
  id: string;
  item_no: number;
  unit: "U1" | "U2";
  urgent: boolean;
  text: string;
  char_len: number;
  status: ItemStatus;
  original_status: string | null;
  seq: string | null;
  attempts: number;
  label: string | null;
  conf_pct: number | null;
  x_upstream: string | null;
  request_id: string | null;
  received_at: Date | string;
  completed_at: Date | string | null;
};

export default async function ResultsPage() {
  const session = await getSession();
  if (!session) {
    redirect("/login");
  }
  if (session.role !== "submitter" && session.role !== "reviewer") {
    return (
      <section className="card">
        <h1 className="page-title">ไม่มีสิทธิ์เข้าถึง</h1>
        <p className="page-desc">หน้านี้สำหรับผู้ส่งงานและผู้ตรวจทานเท่านั้น</p>
      </section>
    );
  }

  const result = await query<DbItemRow>(
    `SELECT id::text, item_no, unit, urgent, text, char_len, status, original_status, seq::text,
       attempts, label, conf_pct, x_upstream, request_id, received_at, completed_at
     FROM items
     WHERE ($1::text IS NULL OR unit = $1)
     ORDER BY received_at DESC, id DESC`,
    [session.role === "submitter" ? session.unit : null],
  );

  const initialItems: ResultItem[] = result.rows.map((row) => ({
    ...row,
    received_at: new Date(row.received_at).toISOString(),
    completed_at: row.completed_at ? new Date(row.completed_at).toISOString() : null,
  }));

  return <ResultsClient initialItems={initialItems} role={session.role} unit={session.unit} />;
}
