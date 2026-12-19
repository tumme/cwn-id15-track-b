"use client";
import { useState, useRef } from "react";
import { useRouter } from "next/navigation";
import AppShell from "../../components/AppShell";

const MAX = 30;
const MAX_URG = 5;

export default function SubmitPage() {
  const router = useRouter();
  const [text, setText] = useState("");
  const [urgent, setUrgent] = useState(false);
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);
  const [drag, setDrag] = useState(false);
  const [loadedFiles, setLoadedFiles] = useState([]);
  const fileRef = useRef(null);

  async function onTxtFiles(fileList) {
    const arr = Array.from<File>(fileList || []).filter((f) => /\.(txt|csv|log|md)$/i.test(f.name) || f.type.startsWith("text/"));
    if (!arr.length) {
      setError("กรุณาเลือกไฟล์ข้อความ (.txt / .csv)");
      return;
    }
    setError("");
    const extracted = [];
    for (const f of arr) {
      const content = await f.text();
      const flines = content.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
      extracted.push(...flines);
    }
    if (extracted.length) {
      setText((prev) => (prev.trim() ? prev.trimEnd() + "\n" + extracted.join("\n") : extracted.join("\n")));
      setLoadedFiles((prev) => [...prev, ...arr.map((f) => f.name)]);
    }
  }

  const lines = text.split(/\r?\n/).filter((l) => l.length > 0);
  const lim = urgent ? MAX_URG : MAX;
  const n = lines.length;
  // count code points like the server (messageLength): the "[[label:conf]] " lead-in is not counted
  const longLines = lines.map((l, i) => (Array.from(l.trim().replace(/^\[\[[^:\]]+:\d+\]\]\s?/, "")).length > 500 ? i + 1 : 0)).filter(Boolean);
  const overLen = longLines.length;
  let clientErr = "";
  if (n > lim) clientErr = urgent ? `งานด่วนส่งได้ไม่เกิน ${MAX_URG} ข้อความ · ลบออก ${n - lim} บรรทัด หรือยกเลิกงานด่วน` : `ส่งได้ไม่เกิน ${MAX} ข้อความต่อชุด · ลบออก ${n - lim} บรรทัด`;
  else if (overLen) clientErr = `บรรทัดที่ ${longLines.slice(0, 5).join(", ")}${overLen > 5 ? " …" : ""} ยาวเกิน 500 ตัวอักษร`;

  async function onSubmit(e) {
    e.preventDefault();
    setError("");
    if (lines.length === 0) {
      setError("กรุณากรอกข้อความอย่างน้อย 1 บรรทัด (G1)");
      return;
    }
    setSending(true);
    try {
      const res = await fetch("/api/batches", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ texts: lines, urgent }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setError(data.error || `ส่งไม่สำเร็จ (HTTP ${res.status})`);
        return;
      }
      setText("");
      router.push("/results");
    } catch {
      setError("เชื่อมต่อเซิร์ฟเวอร์ไม่ได้ · ลองอีกครั้ง");
    } finally {
      setSending(false);
    }
  }

  return (
    <AppShell requiredRoles={["staff"]} narrow>
      <div className="page-head">
        <div>
          <small>ข้อ 2 · Track B · ข้อความ</small>
          <h1>ส่งชุดข้อความลูกค้าภาษาไทย</h1>
        </div>
      </div>

      <form onSubmit={onSubmit} className="layout">
        <section className="tile">
          <div className="t-head">
            <div className="ico">
              <svg viewBox="0 0 24 24" fill="none" stroke="#1967d2" strokeWidth="2.4">
                <path d="M4 6h16M4 12h16M4 18h10" />
              </svg>
            </div>
            <h3>1. ใส่ข้อความ</h3>
            <span className="r">1 บรรทัด / รายการ</span>
          </div>
          <div className="t-sub">1 บรรทัดต่อ 1 ข้อความ · ระบบจะแยกอารมณ์ (เชิงบวก / กลางๆ / เชิงลบ / คำถาม) และความมั่นใจอัตโนมัติ</div>
          <label
            className={`drop ${drag ? "drag" : ""}`}
            style={{ minHeight: 112, marginTop: 14 }}
            onDragEnter={(e) => { e.preventDefault(); setDrag(true); }}
            onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
            onDragLeave={(e) => { e.preventDefault(); setDrag(false); }}
            onDrop={(e) => { e.preventDefault(); setDrag(false); onTxtFiles(e.dataTransfer.files); }}
          >
            <input
              ref={fileRef}
              type="file"
              accept=".txt,.csv,text/plain"
              multiple
              style={{ position: "absolute", opacity: 0, width: 1, height: 1, pointerEvents: "none" }}
              onChange={(e) => { onTxtFiles(e.target.files); e.target.value = ""; }}
            />
            <div className="drop-in" style={{ gap: 6, padding: 12 }}>
              <div className="plus" style={{ width: 34, height: 34, fontSize: 20 }}>+</div>
              <b style={{ fontSize: 14 }}>ลากไฟล์ .txt มาวาง หรือคลิกเพื่ออัปโหลด</b>
              <span>รองรับหลายไฟล์ .txt พร้อมกัน (1 บรรทัดต่อ 1 ข้อความ)</span>
            </div>
          </label>
          {(loadedFiles.length > 0 || n > 0) && (
            <div className="thumbs-head">
              <span>
                {n} บรรทัด
                {loadedFiles.length > 0 && <> · จากไฟล์ {loadedFiles.map((fn, i) => <span key={i} className="tag-pill">{fn}</span>)}</>}
              </span>
              <button type="button" className="link-btn" onClick={() => { setText(""); setLoadedFiles([]); setError(""); }}>
                ล้างทั้งหมด
              </button>
            </div>
          )}
          <textarea
            data-testid="submit-text"
            className="text-area-swiss"
            value={text}
            onChange={(e) => { setError(""); setText(e.target.value); }}
            placeholder="พิมพ์หรือวางข้อความ 1 บรรทัดต่อ 1 รายการ (สูงสุด 30 บรรทัด)…"
          />
        </section>

        <section className="tile">
          <div className="t-head">
            <div className="ico">
              <svg viewBox="0 0 24 24" fill="#1967d2">
                <rect x="4" y="4" width="7" height="7" />
                <rect x="13" y="4" width="7" height="7" />
                <rect x="4" y="13" width="7" height="7" />
                <rect x="13" y="13" width="7" height="7" fill="#d93025" />
              </svg>
            </div>
            <h3>2. ตรวจแล้วส่ง</h3>
            <span className="r">สูงสุด {lim}</span>
          </div>

          <div className="counter">
            <b style={{ color: n > lim ? "var(--red)" : undefined }}>{n}</b>
            <span>/ {lim} ข้อความ</span>
          </div>

          <div className="cbar">
            {Array.from({ length: lim }, (_, i) => (
              <i key={i} className={i < n ? (n > lim ? "over" : "on") : ""} />
            ))}
          </div>

          <div className="rules">
            <div>ความยาวสูงสุดต่อข้อความ<b>500 ตัวอักษร</b></div>
            <div>บรรทัดที่ยาวเกิน<b style={{ color: overLen ? "var(--red)" : undefined }}>{overLen}</b></div>
          </div>

          <label className={`urgent ${urgent ? "on" : ""}`}>
              <input
                data-testid="submit-urgent"
                type="checkbox"
                checked={urgent}
                onChange={(e) => setUrgent(e.target.checked)}
                style={{ width: 18, height: 18, accentColor: "var(--red)", cursor: "pointer", flex: "none" }}
              />
              <div>
                <strong>งานด่วน · ลัดคิวก่อนงานปกติ</strong>
                <small>ข้อความร้องเรียนเร่งด่วน · ไม่เกิน {MAX_URG} ข้อความ (G3 · 4:1)</small>
              </div>
            </label>

          <div className="err" data-testid="submit-error" role="alert">{error || clientErr}</div>

          <button data-testid="submit-send" type="submit" className="go" disabled={sending || n === 0}>
            <span>{sending ? "กำลังส่ง…" : n > 0 ? `ส่งชุดข้อความ ${n} รายการ${urgent ? " · ด่วน" : ""}` : "กรอกข้อความก่อนส่ง"}</span>
            <span className="arr">→</span>
          </button>
          <div className="go-hint">ส่งแล้วจะพาไปหน้าผลการตรวจ ดูความคืบหน้าได้ทันที</div>
        </section>
      </form>
    </AppShell>
  );
}
