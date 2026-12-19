"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import type { FinalItemStatus, ItemStatus, Role } from "@/lib/types";

export type ResultItem = {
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
  received_at: string;
  completed_at: string | null;
};

const FINAL_STATUSES = new Set<ItemStatus>(["OK", "WARN", "ALERT", "INVALID", "ERROR"]);
const OVERRIDE_OPTIONS: FinalItemStatus[] = ["OK", "WARN", "ALERT", "INVALID"];
const STATUS_FILTER_OPTIONS: Array<{ value: string; label: string }> = [
  { value: "ALL", label: "ทุกสถานะ" },
  { value: "ALERT", label: "ALERT (จัดการทันที)" },
  { value: "WARN", label: "WARN (ต้องมีคนดู)" },
  { value: "OK", label: "OK (ปกติ)" },
  { value: "INVALID", label: "INVALID (ใช้ไม่ได้)" },
  { value: "ERROR", label: "ERROR (ผิดพลาด)" },
  { value: "QUEUED", label: "QUEUED (รอคิว)" },
  { value: "PROCESSING", label: "PROCESSING (กำลังประมวลผล)" },
];

const STATUS_THAI: Record<ItemStatus, string> = {
  QUEUED: "รอคิว",
  PROCESSING: "กำลังประมวลผล",
  OK: "ปกติ",
  WARN: "ต้องมีคนดู",
  ALERT: "จัดการทันที",
  INVALID: "ใช้ไม่ได้",
  ERROR: "ผิดพลาด",
};

const LABEL_THAI: Record<string, string> = {
  pos: "pos (ชม)",
  neu: "neu (กลาง)",
  neg: "neg (บ่น)",
  q: "q (คำถาม)",
};

export function ResultsClient({
  initialItems,
  role,
  unit,
}: {
  initialItems: ResultItem[];
  role: Role;
  unit: "U1" | "U2" | null;
}) {
  const [items, setItems] = useState<ResultItem[]>(initialItems);
  const [statusFilter, setStatusFilter] = useState<string>("ALL");
  const [loading, setLoading] = useState(false);
  const [fetchError, setFetchError] = useState("");

  const [editingItem, setEditingItem] = useState<ResultItem | null>(null);
  const [overrideStatus, setOverrideStatus] = useState<FinalItemStatus>("OK");
  const [overrideReason, setOverrideReason] = useState("");
  const [overrideError, setOverrideError] = useState("");
  const [overrideSaving, setOverrideSaving] = useState(false);

  const isReviewer = role === "reviewer";
  const hasPending = items.some((item) => item.status === "QUEUED" || item.status === "PROCESSING");

  const fetchItems = useCallback(async (filter: string, silent = false) => {
    if (!silent) setLoading(true);
    try {
      const qs = filter !== "ALL" ? `?status=${encodeURIComponent(filter)}` : "";
      const response = await fetch(`/api/items${qs}`, { cache: "no-store" });
      if (!response.ok) {
        const payload = (await response.json().catch(() => null)) as { error?: string } | null;
        if (!silent) setFetchError(payload?.error || "โหลดข้อมูลไม่สำเร็จ");
        return;
      }
      const payload = (await response.json()) as { items: ResultItem[] };
      setItems(payload.items);
      setFetchError("");
    } catch {
      if (!silent) setFetchError("ไม่สามารถเชื่อมต่อเซิร์ฟเวอร์ได้");
    } finally {
      if (!silent) setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!hasPending) return;
    const timer = setInterval(() => {
      void fetchItems(statusFilter, true);
    }, 1000);
    return () => clearInterval(timer);
  }, [hasPending, statusFilter, fetchItems]);

  function handleFilterChange(nextFilter: string) {
    setStatusFilter(nextFilter);
    void fetchItems(nextFilter);
  }

  function openOverrideModal(item: ResultItem) {
    setEditingItem(item);
    setOverrideStatus(
      OVERRIDE_OPTIONS.includes(item.status as FinalItemStatus)
        ? (item.status as FinalItemStatus)
        : "INVALID",
    );
    setOverrideReason("");
    setOverrideError("");
  }

  async function handleOverrideSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!editingItem) return;
    setOverrideError("");
    setOverrideSaving(true);

    try {
      const response = await fetch(`/api/items/${editingItem.id}/override`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: overrideStatus, reason: overrideReason }),
      });
      const payload = (await response.json().catch(() => null)) as
        | { error?: string; item?: { id: string; status: ItemStatus; original_status: string | null } }
        | null;

      if (!response.ok) {
        setOverrideError(payload?.error || "ไม่สามารถบันทึกการแก้ผลได้");
        return;
      }

      setEditingItem(null);
      await fetchItems(statusFilter, true);
    } catch {
      setOverrideError("ไม่สามารถเชื่อมต่อเซิร์ฟเวอร์ได้ กรุณาลองใหม่");
    } finally {
      setOverrideSaving(false);
    }
  }

  return (
    <section>
      <div className="page-header">
        <div>
          <h1 className="page-title">ผลลัพธ์การแยกข้อความ</h1>
          <p className="page-desc">
            {isReviewer
              ? "แสดงข้อความทุกทีม (U1 และ U2) เรียงรายการใหม่ล่าสุดอยู่บน"
              : `แสดงข้อความของหน่วยงาน ${unit || ""} เรียงรายการใหม่ล่าสุดอยู่บน`}
          </p>
        </div>

        <div className="toolbar" style={{ marginBottom: 0 }}>
          <select
            aria-label="กรองตามสถานะ"
            className="select"
            style={{ width: "auto", minWidth: 200 }}
            value={statusFilter}
            onChange={(e) => handleFilterChange(e.target.value)}
          >
            {STATUS_FILTER_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => void fetchItems(statusFilter)}
            disabled={loading}
          >
            {loading ? "กำลังโหลด..." : "รีเฟรช"}
          </button>
        </div>
      </div>

      {hasPending && (
        <div className="alert-box" style={{ background: "#eff6ff", border: "1px solid #bfdbfe", color: "#1e40af" }}>
          ยังมีรายการที่รอหรือกำลังประมวลผล ระบบกำลังอัปเดตอัตโนมัติทุก 1 วินาที...
        </div>
      )}

      {fetchError && (
        <div className="alert-box alert-error" role="alert">
          {fetchError}
        </div>
      )}

      <div className="muted" style={{ marginBottom: 12 }}>
        ทั้งหมด {items.length} รายการ (แสดงทั้งหมดในหน้าเดียว)
      </div>

      {items.length === 0 ? (
        <div className="card muted">ยังไม่มีรายการข้อความในระบบ</div>
      ) : (
        <div className="results-list">
          {items.map((item) => {
            const canOverride = isReviewer && FINAL_STATUSES.has(item.status);
            const labelDisplay = item.label ? LABEL_THAI[item.label] ?? item.label : "-";
            const confDisplay = item.conf_pct !== null && item.conf_pct !== undefined ? `${item.conf_pct}%` : "-";

            return (
              <article
                key={item.id}
                className="result-card"
                data-testid="result-row"
                data-item={String(item.item_no)}
                data-unit={item.unit}
                data-urgent={item.urgent ? "true" : "false"}
                data-status={item.status}
                data-original-status={item.original_status ?? ""}
                data-seq={item.seq ?? ""}
                data-attempts={String(item.attempts ?? 0)}
                data-upstream={item.x_upstream ?? ""}
                data-request-id={item.request_id ?? ""}
              >
                <div className="result-card-top">
                  <div className="result-badges">
                    <span className={`badge badge-${item.status}`}>
                      {item.status} · {STATUS_THAI[item.status]}
                    </span>
                    <span className="badge badge-neutral">
                      ประเภท: {labelDisplay}
                    </span>
                    <span className="badge badge-neutral">
                      ความมั่นใจ (conf_pct): {confDisplay}
                    </span>
                    <span className="badge badge-neutral">
                      ทีม {item.unit}
                    </span>
                    {item.urgent && (
                      <span className="badge badge-urgent">ด่วน</span>
                    )}
                    {item.original_status && item.original_status !== item.status && (
                      <span className="badge badge-neutral">
                        เดิม: {item.original_status} → ปัจจุบัน: {item.status}
                      </span>
                    )}
                  </div>

                  {canOverride && (
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      data-testid="override-open"
                      onClick={() => openOverrideModal(item)}
                    >
                      แก้ผล
                    </button>
                  )}
                </div>

                <div className="result-text">{item.text}</div>

                <div className="result-meta">
                  <span>ลำดับชุด #{item.item_no}</span>
                  <span>L = {item.char_len}</span>
                  <span className="mono">seq: {item.seq ?? "-"}</span>
                  <span className="mono">attempts: {item.attempts}</span>
                  <span className="mono">upstream: {item.x_upstream ?? "-"}</span>
                  <span className="mono">request_id: {item.request_id ?? "-"}</span>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {editingItem && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="override-modal-title">
          <div className="modal">
            <h2 id="override-modal-title" className="modal-title">
              แก้ผลสถานะรายการ
            </h2>

            <div className="field" style={{ marginBottom: 12 }}>
              <div className="muted">ข้อความลูกค้า</div>
              <div className="result-text" style={{ marginTop: 4 }}>
                {editingItem.text}
              </div>
            </div>

            <div className="result-badges" style={{ marginBottom: 14 }}>
              <span className="badge badge-neutral">
                สถานะเดิมที่ระบบคิด: {editingItem.original_status ?? editingItem.status}
              </span>
              <span className={`badge badge-${editingItem.status}`}>
                สถานะปัจจุบัน: {editingItem.status}
              </span>
              <span className="badge badge-neutral">
                โมเดล: {editingItem.label ?? "-"} ({editingItem.conf_pct ?? "-"}%)
              </span>
            </div>

            <form onSubmit={handleOverrideSubmit}>
              <div className="field">
                <label className="field-label" htmlFor="override-status">
                  เลือกสถานะใหม่
                </label>
                <select
                  id="override-status"
                  data-testid="override-status"
                  className="select"
                  value={overrideStatus}
                  onChange={(e) => setOverrideStatus(e.target.value as FinalItemStatus)}
                >
                  {OVERRIDE_OPTIONS.map((option) => (
                    <option key={option} value={option}>
                      {option} · {STATUS_THAI[option]}
                    </option>
                  ))}
                </select>
              </div>

              <div className="field">
                <label className="field-label" htmlFor="override-reason">
                  เหตุผลในการแก้ผล (อย่างน้อย 10 ตัวอักษร)
                </label>
                <textarea
                  id="override-reason"
                  data-testid="override-reason"
                  className="textarea"
                  style={{ minHeight: 96 }}
                  value={overrideReason}
                  onChange={(e) => setOverrideReason(e.target.value)}
                  placeholder="ระบุเหตุผลที่แก้สถานะ อย่างน้อย 10 ตัวอักษร"
                />
              </div>

              {overrideError && (
                <div className="alert-box alert-error" data-testid="override-error" role="alert">
                  {overrideError}
                </div>
              )}

              <div className="modal-actions">
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setEditingItem(null)}
                  disabled={overrideSaving}
                >
                  ยกเลิก
                </button>
                <button
                  type="submit"
                  data-testid="override-submit"
                  className="btn btn-primary"
                  disabled={overrideSaving}
                >
                  {overrideSaving ? "กำลังบันทึก..." : "บันทึกการแก้ผล"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </section>
  );
}
