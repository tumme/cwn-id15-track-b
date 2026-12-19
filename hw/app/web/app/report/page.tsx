import { redirect } from "next/navigation";
import { getSession } from "@/lib/auth";
import { bangkokDate, getReport } from "@/lib/report";
import { ReportClient } from "./ReportClient";

export const dynamic = "force-dynamic";

export default async function ReportPage() {
  const session = await getSession();
  if (!session) {
    redirect("/login");
  }
  if (session.role !== "reviewer") {
    return (
      <section className="card">
        <h1 className="page-title">ไม่มีสิทธิ์เข้าถึง</h1>
        <p className="page-desc">หน้านี้สำหรับผู้ตรวจทานเท่านั้น</p>
      </section>
    );
  }

  const today = bangkokDate();
  const report = await getReport(today);
  return <ReportClient initialDate={report.date} initialRows={report.rows} />;
}
