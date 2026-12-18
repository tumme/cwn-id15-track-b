import { pool, ensureDb } from "./db";
import { evaluateRoadCount } from "./rules";

const AI_BASE_URL = (process.env.AI_BASE_URL || "http://nginx:8080").replace(/\/$/, "");
const AI_API_KEY = process.env.AI_API_KEY || "mock-dev-key";
const GPU = process.env.AI_MODE === "gpu";
// GPU mode: NGINX -> vLLM (OpenAI API, LoRA "trained"); same system prompt as training (results/train/prompt.md)
const SYS_PROMPT =
  'คุณคือระบบจัดประเภทความเห็นลูกค้าภาษาไทย ตอบเป็น JSON รูปแบบเดียวเท่านั้น: {"label":"pos|neu|neg|q"} โดย pos=ชม/พอใจ, neu=กลางๆ/ข่าว, neg=ตำหนิ/ไม่พอใจ, q=คำถาม';

// vLLM reply -> {raw, answer}; conf_pct = floor(exp(sum of logprobs of the tokens that spell the label value) * 100)
export function fromChat(j, text) {
  const choice = j?.choices?.[0] || {};
  const content = String(choice.message?.content || "");
  const logprobs = (choice.logprobs?.content || []).map((t) => ({ token: t.token, logprob: t.logprob }));
  const raw = { text: content, logprobs, completion_tokens: j?.usage?.completion_tokens ?? logprobs.length };
  let label;
  try {
    label = JSON.parse(content.trim()).label;
  } catch {
    return { raw, answer: null };
  }
  if (typeof label !== "string") return { raw, answer: null };
  const m = /"label"\s*:\s*"([^"]*)"/.exec(content);
  let sum = 0;
  if (m) {
    const start = m.index + m[0].length - 1 - m[1].length, end = start + m[1].length;
    let pos = 0;
    for (const t of logprobs) {
      const next = pos + t.token.length;
      if (next > start && pos < end) sum += t.logprob;
      pos = next;
    }
  }
  return { raw, answer: { label: label.trim().toLowerCase(), conf_pct: Math.floor(Math.exp(sum) * 100), text_len: Array.from(text).length } };
}
const CONCURRENCY = 4;

async function claimNextItem() {
  const client = await pool.connect();
  try {
    await client.query("BEGIN");
    const stRes = await client.query(
      "SELECT paused, consecutive_urgent, next_seq FROM dispatcher_state WHERE id = 1 FOR UPDATE"
    );
    const st = stRes.rows[0];
    if (!st || st.paused) {
      await client.query("COMMIT");
      return null;
    }

    const normalWaitingRes = await client.query(
      "SELECT COUNT(*)::int AS c FROM items WHERE status = 'QUEUED' AND urgent = FALSE"
    );
    const hasNormal = normalWaitingRes.rows[0].c > 0;

    let item = null;
    let pickedUrgent = false;

    // G4: 4:1 ratio (at most 4 consecutive urgent items when normal items are waiting)
    if (st.consecutive_urgent >= 4 && hasNormal) {
      const r = await client.query(
        `SELECT * FROM items
         WHERE status = 'QUEUED' AND urgent = FALSE
         ORDER BY created_at ASC, id ASC
         LIMIT 1
         FOR UPDATE SKIP LOCKED`
      );
      item = r.rows[0] || null;
      pickedUrgent = false;
    } else {
      // Try urgent first
      const ru = await client.query(
        `SELECT * FROM items
         WHERE status = 'QUEUED' AND urgent = TRUE
         ORDER BY created_at ASC, id ASC
         LIMIT 1
         FOR UPDATE SKIP LOCKED`
      );
      if (ru.rows[0]) {
        item = ru.rows[0];
        pickedUrgent = true;
      } else {
        const rn = await client.query(
          `SELECT * FROM items
           WHERE status = 'QUEUED' AND urgent = FALSE
           ORDER BY created_at ASC, id ASC
           LIMIT 1
           FOR UPDATE SKIP LOCKED`
        );
        item = rn.rows[0] || null;
        pickedUrgent = false;
      }
    }

    if (!item) {
      await client.query("COMMIT");
      return null;
    }

    const assignedSeq = item.seq ?? st.next_seq;
    const nextSeq = item.seq == null ? st.next_seq + 1 : st.next_seq;
    const nextConsecutive = pickedUrgent ? (hasNormal ? st.consecutive_urgent + 1 : 0) : 0;

    await client.query(
      "UPDATE dispatcher_state SET consecutive_urgent = $1, next_seq = $2 WHERE id = 1",
      [nextConsecutive, nextSeq]
    );

    const upd = await client.query(
      `UPDATE items
       SET status = 'PROCESSING', seq = $1, updated_at = NOW()
       WHERE id = $2
       RETURNING *`,
      [assignedSeq, item.id]
    );

    await client.query("COMMIT");
    return upd.rows[0];
  } catch (err) {
    await client.query("ROLLBACK").catch(() => {});
    console.error("[dispatcher] claimNextItem error:", err);
    return null;
  } finally {
    client.release();
  }
}

async function processItem(item) {
  let lastError = null;
  let lastUpstream = null;
  let lastReqId = null;

  for (let attempt = 1; attempt <= 3; attempt++) {
    await pool.query("UPDATE items SET attempts = $1, updated_at = NOW() WHERE id = $2", [
      attempt,
      item.id,
    ]);

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 60_000);
    try {
      const text = item.input_text || item.error_text || "";
      const resp = await fetch(GPU ? `${AI_BASE_URL}/v1/chat/completions` : `${AI_BASE_URL}/v1/detect`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${AI_API_KEY}`,
        },
        body: GPU ? JSON.stringify({
          model: "trained",
          messages: [{ role: "system", content: SYS_PROMPT }, { role: "user", content: Array.from(text).slice(0, 500).join("") }],
          temperature: 0, max_tokens: 16, logprobs: true,
        }) : JSON.stringify({
          item_id: item.id,
          filename: item.item_name,
          text: item.error_text || "",
          attempt,
          image_b64: item.image_data ? Buffer.from(item.image_data).toString("base64") : undefined,
        }),
        signal: controller.signal,
      });
      clearTimeout(timer);

      lastUpstream = resp.headers.get("x-upstream") || lastUpstream;
      lastReqId = resp.headers.get("x-request-id") || lastReqId;

      if (resp.ok) {
        const data = GPU ? fromChat(await resp.json(), item.input_text || item.error_text || "") : await resp.json();
        if (GPU && !data.answer) { // G5: reply is not the JSON we asked for
          lastError = `model output is not JSON: ${String(data.raw.text).slice(0, 80)}`;
          continue;
        }
        const shortSide = Math.min(item.width || 640, item.height || 640);
        const finalStatus = evaluateRoadCount(data.answer, shortSide);

        if (lastUpstream) {
          // NGINX lists every upstream it tried ("a, b"): the earlier ones failed, only the last answered
          const tried = lastUpstream.split(",").map((s) => s.trim()).filter(Boolean);
          lastUpstream = tried[tried.length - 1];
          for (const failed of tried.slice(0, -1)) {
            await pool.query(
              `INSERT INTO upstream_stats (upstream, success_count, last_ok, last_seen)
               VALUES ($1, 0, FALSE, NOW())
               ON CONFLICT (upstream) DO UPDATE SET last_ok = FALSE, last_seen = NOW()`,
              [failed]
            );
          }
          await pool.query(
            `INSERT INTO upstream_stats (upstream, success_count, last_ok, last_seen)
             VALUES ($1, 1, TRUE, NOW())
             ON CONFLICT (upstream) DO UPDATE
             SET success_count = upstream_stats.success_count + 1,
                 last_ok = TRUE,
                 last_seen = NOW()`,
            [lastUpstream]
          );
        }

        await pool.query(
          `UPDATE items
           SET status = $1, original_status = $1, upstream = $2, request_id = $3,
               raw_json = $4, answer_json = $5, error_text = NULL, updated_at = NOW()
           WHERE id = $6`,
          [
            finalStatus,
            lastUpstream,
            lastReqId,
            JSON.stringify(data.raw || {}),
            JSON.stringify(data.answer || {}),
            item.id,
          ]
        );
        return;
      }

      lastError = `HTTP ${resp.status}`;
      // every upstream NGINX tried for this request failed
      for (const failed of (lastUpstream || "").split(",").map((s) => s.trim()).filter(Boolean)) {
        await pool.query(
          `INSERT INTO upstream_stats (upstream, success_count, last_ok, last_seen)
           VALUES ($1, 0, FALSE, NOW())
           ON CONFLICT (upstream) DO UPDATE
           SET last_ok = FALSE, last_seen = NOW()`,
          [failed]
        );
      }
    } catch (err) {
      clearTimeout(timer);
      lastError = err.name === "AbortError" ? "timeout 60s" : String(err.message || err);
    }
  }

  // Failed all 3 attempts (G5) -> ERROR
  await pool.query(
    `UPDATE items
     SET status = 'ERROR', original_status = 'ERROR', upstream = $1, request_id = $2,
         error_text = $3, updated_at = NOW()
     WHERE id = $4`,
    [lastUpstream, lastReqId, lastError, item.id]
  );
}

export function startDispatcher() {
  if (globalThis.__rcDispatcherStarted) return;
  globalThis.__rcDispatcherStarted = true;

  let active = 0;

  async function tick() {
    try {
      await ensureDb();
      while (active < CONCURRENCY) {
        const item = await claimNextItem();
        if (!item) break;
        active++;
        processItem(item).finally(() => {
          active--;
        });
      }
    } catch (err) {
      console.error("[dispatcher] tick error:", err);
    }
  }

  setInterval(tick, 100);
}
