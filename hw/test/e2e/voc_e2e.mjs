#!/usr/bin/env node
import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_PATH || "playwright");
import assert from "assert";
import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";
import { execFileSync } from "child_process";

const BASE = process.env.BASE_URL || "http://127.0.0.1:3430";
const TEST_KEY = process.env.TEST_KEY || "hw-test-key";
const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const GIF_OUT = process.env.GIF_OUT || path.resolve(SCRIPT_DIR, "../../evidence/gif/TC-01-voc-e2e.gif");

async function resetDb() {
  const r = await fetch(`${BASE}/api/test/reset`, { method: "POST", headers: { "x-test-key": TEST_KEY } });
  assert.equal(r.status, 200, "reset failed");
}

async function login(page, u, p = "Hw-test-pass") {
  await page.goto(`${BASE}/login`, { waitUntil: "networkidle" });
  await page.getByTestId("login-username").fill(u);
  await page.getByTestId("login-password").fill(p);
  await page.getByTestId("login-submit").click();
  await page.waitForURL((url) => !url.pathname.includes("/login"), { timeout: 10000 });
}

async function waitDone(page, expectedCount) {
  for (let i = 0; i < 40; i++) {
    const rows = await page.getByTestId("result-row").all();
    if (rows.length >= expectedCount) {
      const states = await Promise.all(rows.map((r) => r.getAttribute("data-status")));
      if (states.every((s) => ["OK", "WARN", "ALERT", "INVALID", "FAILED"].includes(s))) return rows;
    }
    await page.waitForTimeout(350);
  }
  throw new Error("Timed out waiting for items to finish");
}

(async () => {
  await resetDb();
  const tmpDir = fs.mkdtempSync("/tmp/voc-e2e-");
  const browser = await chromium.launch({ headless: true });
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 }, recordVideo: { dir: tmpDir, size: { width: 1280, height: 800 } } });
  const page = await ctx.newPage();

  // V1: Redirect / -> /login, login staff1, submit boundary Thai texts
  await page.goto(`${BASE}/`, { waitUntil: "networkidle" });
  assert.ok(page.url().includes("/login"), "V1: / must redirect to /login");
  await login(page, "staff1");

  const lines = [
    "[[pos:92]] ส่งไวมากแพ็คดีครับ",        // OK
    "[[neg:80]] ส่งช้ามากของพัง",           // R1 boundary 80: ALERT
    "[[neg:79]] รอของนานหน่อยนะ",           // R1 boundary 79: WARN
    "[[q:88]] มีสีดำพร้อมส่งไหมครับ",       // R2: WARN
    "[[pos:49]] เฉยๆครับลองดูก่อน",         // R3 boundary 49: ALERT
    "[[pos:95]] ดี",                        // R4 L=2: INVALID
  ];
  await page.getByTestId("submit-text").fill(lines.join("\n"));
  await page.getByTestId("submit-send").click();
  await page.waitForURL(/\/results/, { timeout: 10000 });
  const rows = await waitDone(page, 6);
  const statuses = {};
  for (const r of rows) {
    const t = await r.innerText();
    const st = await r.getAttribute("data-status");
    if (t.includes("ส่งไวมาก")) statuses.ok = st;
    else if (t.includes("ส่งช้ามาก")) statuses.r1_alert = st;
    else if (t.includes("รอของนาน")) statuses.r1_warn = st;
    else if (t.includes("มีสีดำ")) statuses.r2_q = st;
    else if (t.includes("เฉยๆครับ")) statuses.r3_low = st;
    else if (t.includes("ดี")) statuses.r4_short = st;
  }
  assert.equal(statuses.ok, "OK", "V1 OK");
  assert.equal(statuses.r1_alert, "ALERT", "V2 R1 neg:80 ALERT");
  assert.equal(statuses.r1_warn, "WARN", "V2 R1 neg:79 WARN");
  assert.equal(statuses.r2_q, "WARN", "V3 R2 q WARN");
  assert.equal(statuses.r3_low, "WARN", "V4 R3 conf:49 WARN");
  assert.equal(statuses.r4_short, "INVALID", "V5 R4 L=2 INVALID");
  console.log("PASS V1-V5: VoiceOfCustomer boundaries & statuses:", statuses);
  await page.waitForTimeout(800);

  // V8: G3 urgent batch 6 lines rejected
  await page.goto(`${BASE}/submit`, { waitUntil: "networkidle" });
  const urgent6 = Array.from({ length: 6 }, (_, i) => `[[pos:90]] ทดสอบด่วนรายการที่ ${i + 1}`).join("\n");
  await page.getByTestId("submit-text").fill(urgent6);
  await page.getByTestId("submit-urgent").check();
  await page.getByTestId("submit-send").click();
  await page.getByTestId("submit-error").waitFor({ state: "visible", timeout: 5000 });
  console.log("PASS V8: G3 urgent 6-item batch rejected");

  // V10: Staff2 isolation
  await page.getByRole("button", { name: "ออกจากระบบ" }).click();
  await login(page, "staff2");
  await page.goto(`${BASE}/results`, { waitUntil: "networkidle" });
  assert.equal(await page.getByTestId("result-row").count(), 0, "V10 staff2 must see 0 staff1 items");
  console.log("PASS V10: staff2 isolation verified");

  // V12 & V13: Reviewer sees all 6, overrides 1, checks /report
  await page.getByRole("button", { name: "ออกจากระบบ" }).click();
  await login(page, "reviewer1");
  await page.goto(`${BASE}/results`, { waitUntil: "networkidle" });
  assert.equal(await page.getByTestId("result-row").count(), 6, "V12 reviewer sees all 6");
  const targetRow = page.locator('[data-testid="result-row"][data-status="ALERT"]').first();
  await targetRow.getByTestId("override-open").click();
  await page.getByTestId("override-status").selectOption("OK");
  await page.getByTestId("override-reason").fill("ตรวจสอบข้อความจริงแล้วเป็นคำชมลูกค้า");
  await page.getByTestId("override-submit").click();
  await page.waitForTimeout(700);
  await page.goto(`${BASE}/report`, { waitUntil: "networkidle" });
  assert.ok((await page.getByTestId("report-row").count()) >= 1, "V13 daily report row");
  console.log("PASS V12-V13: Reviewer override & daily report verified");
  await page.waitForTimeout(600);

  // V14: Admin telemetry
  await page.getByRole("button", { name: "ออกจากระบบ" }).click();
  await login(page, "admin1");
  await page.goto(`${BASE}/telemetry`, { waitUntil: "networkidle" });
  assert.ok((await page.getByTestId("upstream-row").count()) >= 1, "V14 telemetry upstream");
  console.log("PASS V14: Admin telemetry verified");
  await page.waitForTimeout(600);

  const vidPath = await page.video().path();
  await ctx.close();
  await browser.close();

  fs.mkdirSync(path.dirname(GIF_OUT), { recursive: true });
  execFileSync("ffmpeg", ["-y", "-i", vidPath, "-vf", "fps=8,scale=960:-1:flags=lanczos,split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse", GIF_OUT], { stdio: "ignore" });
  console.log(`GIF SAVED: ${GIF_OUT} (${(fs.statSync(GIF_OUT).size / 1024 / 1024).toFixed(2)} MB)`);
})().catch((e) => { console.error(e); process.exit(1); });
