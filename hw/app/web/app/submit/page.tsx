import { redirect } from "next/navigation";
import { getSession } from "@/lib/auth";
import { SubmitClient } from "./SubmitClient";

export const dynamic = "force-dynamic";

export default async function SubmitPage() {
  const session = await getSession();
  if (!session) {
    redirect("/login");
  }
  if (session.role !== "submitter") {
    return (
      <section className="card">
        <h1 className="page-title">ไม่มีสิทธิ์เข้าถึง</h1>
        <p className="page-desc">หน้านี้สำหรับผู้ส่งงานเท่านั้น</p>
      </section>
    );
  }
  return <SubmitClient unit={session.unit} />;
}
