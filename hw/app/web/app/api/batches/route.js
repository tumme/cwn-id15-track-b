import crypto from "crypto";
import { NextResponse } from "next/server";
import { pool, ensureDb } from "../../../lib/db.js";
import { getSession } from "../../../lib/auth.js";
import { startDispatcher } from "../../../lib/dispatcher.js";
import { MAX_NORMAL_PENDING, unicodeLength, validateBatchMeta } from "../../../lib/rules.js";

export async function POST(req) {
  await ensureDb();
  startDispatcher();
  const user = await getSession();
  if (!user) return NextResponse.json({ error: "กรุณาเข้าสู่ระบบ" }, { status: 401 });
  if (user.role !== "staff") {
    return NextResponse.json({ error: "เฉพาะผู้ส่งงานเท่านั้นที่ส่งชุดข้อความได้ (G12)" }, { status: 403 });
  }

  const ct = req.headers.get("content-type") || "";
  let texts = [];
  let urgent = false;
  if (ct.includes("application/json")) {
    const body = await req.json().catch(() => ({}));
    texts = Array.isArray(body.texts) ? body.texts.map(String) : String(body.text || "").split(/\r?\n/);
    urgent = Boolean(body.urgent);
  } else {
    const fd = await req.formData();
    urgent = fd.get("urgent") === "true" || fd.get("urgent") === "on";
    texts = String(fd.get("text") || "").split(/\r?\n/);
  }

  const metaErr = validateBatchMeta(texts.length, urgent);
  if (metaErr) return NextResponse.json({ error: metaErr }, { status: 400 });

  for (let i = 0; i < texts.length; i++) {
    const len = unicodeLength(texts[i]);
    if (len < 1 || len > 500) {
      return NextResponse.json({ error: `ข้อความบรรทัดที่ ${i + 1} ต้องยาว 1–500 ตัวอักษร (G2)` }, { status: 400 });
    }
  }

  const client = await pool.connect();
  try {
    await client.query("BEGIN");
    if (!urgent) {
      const pRes = await client.query(
        "SELECT COUNT(*)::int AS p FROM items WHERE urgent = FALSE AND status IN ('QUEUED', 'PROCESSING')"
      );
      const P = pRes.rows[0].p;
      const n = texts.length;
      if (P + n > MAX_NORMAL_PENDING) {
        await client.query("ROLLBACK");
        const retryAfter = Math.max(60, Math.ceil((P + n - MAX_NORMAL_PENDING) / 8) * 60);
        return new NextResponse(
          JSON.stringify({ error: `คิวงานปกติเต็ม (${P}+${n}>200) ลองใหม่ใน ${retryAfter}s (G6)` }),
          { status: 429, headers: { "Content-Type": "application/json", "Retry-After": String(retryAfter) } }
        );
      }
    }
    if (process.env.AUTO_LOGIN_USER) { // AUTO_CLEAR_ON_SUBMIT (same tx client, non-blocking DELETE)
      await client.query("DELETE FROM overrides");
      await client.query("DELETE FROM items");
      await client.query("UPDATE dispatcher_state SET paused = FALSE, consecutive_urgent = 0, next_seq = 1 WHERE id = 1");
    }
  const batchId = crypto.randomBytes(6).toString("hex");
    const inserted = [];
    for (let i = 0; i < texts.length; i++) {
      const r = await client.query(
        `INSERT INTO items (batch_id, item_name, unit, urgent, status, error_text, input_text, submitted_by)
         VALUES ($1, $2, $3, $4, 'QUEUED', $5, $5, $6)
         RETURNING id, item_name, status`,
        [batchId, String(i + 1), user.unit, urgent, texts[i], user.username]
      );
      inserted.push(r.rows[0]);
    }
    await client.query("COMMIT");
    return NextResponse.json({ batch_id: batchId, count: inserted.length, items: inserted }, { status: 201 });
  } catch (err) {
    await client.query("ROLLBACK").catch(() => {});
    return NextResponse.json({ error: String(err.message || err) }, { status: 500 });
  } finally {
    client.release();
  }
}
