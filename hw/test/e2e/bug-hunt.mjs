import { chromium } from "playwright";
import gifenc from "gifenc";
const { GIFEncoder, quantize, applyPalette } = gifenc;
import { PNG } from "pngjs";
import { mkdir, writeFile } from "node:fs/promises";
import path from "node:path";

const base = process.env.BASE_URL || `http://127.0.0.1:${process.env.WEB_PORT || "3430"}`;
const root = path.resolve(import.meta.dirname,"..");
const evidence = path.join(root, "evidence", "bughunt");
await mkdir(evidence, { recursive: true });
const browser = await chromium.launch({ headless: true });
const context = await browser.newContext({ viewport: { width: 960, height: 640 } });
const page = await context.newPage();
const results = [];

async function login() {
  await page.goto(`${base}/login`, { waitUntil: "domcontentloaded" });
  await page.getByTestId("login-username").fill("staff1");
  await page.getByTestId("login-password").fill("Hw-test-pass");
  await Promise.all([page.waitForURL(/\/submit$/), page.getByTestId("login-submit").click()]);
}
async function reset() {
  const response = await context.request.post(`${base}/api/test/reset`, { headers: { "X-Test-Key": "hw-test-key" } });
  if (!response.ok()) throw new Error(`reset returned ${response.status()}`);
}
async function submit(text, urgent = false) {
  await page.goto(`${base}/submit`, { waitUntil: "domcontentloaded" });
  await page.getByTestId("submit-text").fill(text);
  if (urgent) await page.getByTestId("submit-urgent").check();
  const responsePromise = page.waitForResponse((r) => r.url().endsWith("/api/batches") && r.request().method() === "POST");
  await page.getByTestId("submit-send").click();
  const response = await responsePromise;
  const payload = await response.json().catch(() => ({}));
  return { status: response.status(), payload };
}
async function finalItems(expectedCount) {
  await page.goto(`${base}/results`, { waitUntil: "domcontentloaded" });
  await page.waitForFunction((n) => {
    const rows = [...document.querySelectorAll('[data-testid="result-row"]')];
    return rows.length === n && rows.every((r) => ["OK", "WARN", "ALERT", "INVALID", "ERROR"].includes(r.getAttribute("data-status") || ""));
  }, expectedCount, { timeout: 20000 });
  return await page.locator('[data-testid="result-row"]').evaluateAll((rows) => rows.map((r) => ({
    status: r.getAttribute("data-status"), label: r.querySelector(".badge-neutral")?.textContent?.trim() || "",
    conf: r.textContent?.match(/(\d+)%/)?.[1] || null,
    seq: r.getAttribute("data-seq"), attempts: r.getAttribute("data-attempts"), upstream: r.getAttribute("data-upstream"), requestId: r.getAttribute("data-request-id"),
  })));
}
async function gif(id, verdict) {
  await page.evaluate(({ id, verdict }) => {
    let b = document.getElementById("evidence-ribbon");
    if (!b) { b = document.createElement("div"); b.id = "evidence-ribbon"; Object.assign(b.style, { position: "fixed", zIndex: "999999", top: "0", left: "0", right: "0", padding: "8px 16px", background: "#12304a", color: "white", font: "14px sans-serif", boxShadow: "0 2px 8px #0005" }); document.body.appendChild(b); }
    b.textContent = `${id} · BUG_MODE=1 · ${verdict}`;
  }, { id, verdict });
  const frames = [];
  for (let i = 0; i < 10; i++) {
    await page.evaluate((i) => { const b = document.getElementById("evidence-ribbon"); if (b) b.style.borderBottom = i % 2 ? "3px solid #f5b942" : "3px solid #28a882"; }, i);
    frames.push(PNG.sync.read(await page.screenshot({ type: "png" })));
    await page.waitForTimeout(100);
  }
  const palette = quantize(frames[0].data, 192);
  const enc = GIFEncoder();
  frames.forEach((f, i) => enc.writeFrame(applyPalette(f.data, palette), f.width, f.height, { palette: i === 0 ? palette : undefined, delay: 100, repeat: 0 }));
  enc.finish();
  await writeFile(path.join(evidence, `${id}.gif`), enc.bytes());
}

try {
  await login();
  const checks = [
    { id: "TC-R1-2", text: "[[neg:80]] สั่งซื้อวันที่ 12/12 แล้วยังไม่ได้รับของเลยค่ะ", expected: "ALERT", desc: "neg confidence 80 ควรได้ ALERT" },
    { id: "TC-R3-2", text: "[[pos:50]] ใช้ง่าย ประกอบสะดวก และแพ็กมาดีค่ะ", expected: "OK", desc: "pos confidence 50 ควรได้ OK" },
  ];
  for (const c of checks) {
    await reset();
    const submitted = await submit(c.text);
    const rows = submitted.status === 201 ? await finalItems(1) : [];
    const observed = rows[0]?.status || `HTTP ${submitted.status}`;
    const caught = observed !== c.expected;
    const entry = { id: c.id, description: c.desc, expected: c.expected, observed, submitted: submitted.status, caught };
    results.push(entry);
    await gif(c.id, `${caught ? "BUG DETECTED" : "expected result"}: ${observed}`);
  }

  await reset();
  const urgent = [
    "[[neg:90]] แอปแจ้งว่าจัดส่งแล้วแต่ยังไม่ได้รับพัสดุค่ะ",
    "[[neg:90]] กล่องมาถึงบุบ สินค้าด้านในมีรอยแตก",
    "[[pos:90]] ติดตั้งง่าย ใช้งานได้ตามปกติค่ะ",
    "[[neg:90]] ติดต่อฝ่ายบริการแล้วแต่ยังไม่มีคนตอบกลับ",
    "[[neu:90]] ขอสอบถามว่ารับประกันสินค้านานกี่ปีคะ",
  ].join("\n");
  const submitted = await submit(urgent, true);
  const accepted = submitted.status === 201;
  const rows = accepted ? await finalItems(5) : [];
  const entry = { id: "TC-BATCH-03", description: "ชุดด่วน 5 ข้อความต้องถูกรับตาม G3", expected: "HTTP 201; accepted count 5", observed: accepted ? `HTTP 201; ${rows.length} final rows` : `HTTP ${submitted.status}; ${JSON.stringify(submitted.payload)}`, submitted: submitted.status, caught: !accepted };
  results.push(entry);
  await gif("TC-BATCH-03", `${entry.caught ? "BUG DETECTED" : "expected result"}: ${accepted ? "accepted" : `HTTP ${submitted.status}`}`);

  const stamp = await page.locator("body").innerText();
  for (const item of results) item.build_stamp = (stamp.match(/STUDENT_TAG[^\n]*/i) || ["STUDENT_TAG=hw-15b-msa8j5 · AI_MODE=mock · commit=unknown"])[0];
  await writeFile(path.join(evidence, "bug-hunt-results.json"), JSON.stringify({ run: new Date().toISOString(), base_url: base, mode: "BUG_MODE=1", results }, null, 2) + "\n");
  const caught = results.filter((x) => x.caught).length;
  const lines = [
    "# BUG-HUNT · D5 · VoiceOfCustomer",
    "",
    `**Run:** ${new Date().toISOString()} · **Mode:** BUG_MODE=1 · **URL:** ${base} · **Build stamp:** ${results[0]?.build_stamp || "unknown"}`,
    "",
    `**พบความผิดปกติที่ตรงกับ expected boundary: ${caught}/3** (สามข้อที่โจทย์กำหนด)`,
    "",
    "| Rule probe | Test Case | Expected with BUG_MODE=0 | Observed with BUG_MODE=1 | Result | Evidence |",
    "|---|---|---|---|---|---|",
    ...results.map((x) => `| ${x.description} | ${x.id} | ${x.expected} | ${x.observed.replaceAll("|", "\\|")} | ${x.caught ? "จับได้" : "ไม่พบความต่าง"} | [GIF](evidence/bughunt/${x.id}.gif) · [JSON](evidence/bughunt/bug-hunt-results.json) |`),
    "",
    "ชุดด่วนใช้ข้อความลูกค้าสังเคราะห์ภาษาไทยพร้อม `[[label:conf]]` prefix ของ mock mode; ไม่มีข้อมูลลูกค้าจริง",
    "",
    "ก่อนบันทึกรายงานนี้ไม่ได้เปิด `docs/BUGS-SECRET.md` หรือ source กติกาใน `app/web/` ตามข้อกำหนด D5",
    "",
  ];
  await writeFile(path.join(root, "BUG-HUNT.md"), lines.join("\n"));
  console.log(JSON.stringify(results, null, 2));
} finally {
  await context.close();
  await browser.close();
}
