"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";

function previewLineStats(text: string): { count: number; maxLen: number } {
  if (!text) return { count: 0, maxLen: 0 };
  const normalized = text.replace(/\r\n?/g, "\n");
  const trimmedEnd = normalized.endsWith("\n") ? normalized.slice(0, -1) : normalized;
  const lines = trimmedEnd.split("\n");
  let maxLen = 0;
  for (const line of lines) {
    const cleaned = line
      .trim()
      .replace(/^\[\[([^:\]]*):(\d{1,3})\]\] ?/, "")
      .trim();
    const len = [...cleaned].length;
    if (len > maxLen) maxLen = len;
  }
  return { count: lines.length, maxLen };
}

export function SubmitClient({ unit }: { unit: "U1" | "U2" | null }) {
  const [text, setText] = useState("");
  const [urgent, setUrgent] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState<{ batchId: string; count: number } | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const stats = previewLineStats(text);
  const unitLabel = unit === "U1" ? "ทีม Facebook (U1)" : unit === "U2" ? "ทีม LINE (U2)" : unit || "";

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSuccess(null);
    setSubmitting(true);

    try {
      const response = await fetch("/api/batches", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, urgent }),
      });
      const payload = (await response.json().catch(() => null)) as
        | { error?: string; batch_id?: string; count?: number }
        | null;

      if (!response.ok) {
        setError(payload?.error || "ไม่สามารถส่งชุดข้อความได้ กรุณาตรวจสอบข้อมูลอีกครั้ง");
        return;
      }

      setText("");
      setUrgent(false);
      setSuccess({
        batchId: payload?.batch_id || "",
        count: payload?.count ?? 0,
      });
    } catch {
      setError("ไม่สามารถเชื่อมต่อเซิร์ฟเวอร์ได้ กรุณาลองใหม่");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section>
      <div className="page-header">
        <div>
          <h1 className="page-title">ส่งชุดข้อความลูกค้า</h1>
          <p className="page-desc">
            วางข้อความบรรทัดละ 1 ข้อความ (ปกติ 1–30 ข้อความ · ด่วนไม่เกิน 5 ข้อความ · ข้อความละ 1–500 ตัวอักษร)
            {unitLabel ? ` · หน่วยงาน: ${unitLabel}` : ""}
          </p>
        </div>
        <Link href="/results" className="btn btn-secondary btn-sm">
          ดูผลลัพธ์ของทีม
        </Link>
      </div>

      <form className="card" onSubmit={handleSubmit}>
        <div className="field">
          <div className="toolbar" style={{ marginBottom: 4 }}>
            <label className="field-label" htmlFor="submit-text">
              ข้อความลูกค้า (1 บรรทัดต่อ 1 ข้อความ)
            </label>
            <span className="muted">
              จำนวนบรรทัด: {stats.count} / {urgent ? 5 : 30} · ยาวสุด {stats.maxLen} / 500 ตัวอักษร
            </span>
          </div>
          <textarea
            id="submit-text"
            data-testid="submit-text"
            className="textarea"
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder={"วางข้อความลูกค้าที่นี่ บรรทัดละ 1 ข้อความ\nเช่น สินค้าถึงแล้วสภาพเรียบร้อยดี"}
          />
        </div>

        <div className="toolbar" style={{ marginBottom: 16 }}>
          <label className="checkbox-row">
            <input
              type="checkbox"
              data-testid="submit-urgent"
              checked={urgent}
              onChange={(e) => setUrgent(e.target.checked)}
            />
            <span>งานด่วน (โพสต์ที่เป็นกระแส · ไม่เกิน 5 ข้อความต่อชุด)</span>
          </label>
        </div>

        {error && (
          <div className="alert-box alert-error" data-testid="submit-error" role="alert">
            {error}
          </div>
        )}

        {success && (
          <div className="alert-box alert-success" role="status">
            รับชุดข้อความ #{success.batchId} เรียบร้อยแล้ว ({success.count} ข้อความ){" "}
            <Link href="/results" style={{ fontWeight: 700, marginLeft: 8 }}>
              ไปหน้าผลลัพธ์ →
            </Link>
          </div>
        )}

        <button
          type="submit"
          data-testid="submit-send"
          className="btn btn-primary"
          disabled={submitting}
        >
          {submitting ? "กำลังส่ง..." : "ส่งชุดข้อความ"}
        </button>
      </form>
    </section>
  );
}
