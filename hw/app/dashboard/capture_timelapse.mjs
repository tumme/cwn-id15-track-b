#!/usr/bin/env node
/**
 * Timelapse Capture Script (every 20s) — reusable for ALL 10 problems (Track A & B).
 *
 * 1. Captures Vast.ai Instances page using saved storageState, injecting CSS to blur
 *    email, balance, and API keys -> writes latest_vast.jpg for Dashboard Panel 1.
 * 2. Captures Live Training Dashboard (1280x720) as JPEG quality 70 (<= 150 KB).
 * 3. Immediately scp's the frame to Vast.ai ~/evidence/evidence/live/timelapse/frames/<phase>_XXXX.jpg
 *    so recorder.py hashes it into heartbeat.jsonl within 60s (K15).
 *
 * Usage:
 *   PHASE=train SSH_HOST=root@<ip> SSH_PORT=<port> \
 *     node hw/app/dashboard/capture_timelapse.mjs
 */
import { chromium } from "playwright";
import { execFile } from "child_process";
import { promisify } from "util";
import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const PREP_DIR = process.env.PREP_DIR || path.resolve(SCRIPT_DIR, "../../../../_prep_id15");

const execFileAsync = promisify(execFile);

const PHASE = process.env.PHASE || "train"; // train or eval
const DASHBOARD_URL = process.env.DASHBOARD_URL || "http://127.0.0.1:3499";
const STORAGE_STATE =
  process.env.VAST_STATE ||
  path.join(PREP_DIR, "secrets", "vast_state.json");
const VAST_SHOT_PATH =
  process.env.VAST_SHOT_PATH ||
  path.join(PREP_DIR, "evidence_tools", "latest_vast.jpg");
const LOCAL_FRAMES_DIR =
  process.env.LOCAL_FRAMES_DIR ||
  path.join(PREP_DIR, "evidence_tools", `frames_${PHASE}`);
const SSH_HOST = process.env.SSH_HOST || "";
const SSH_PORT = process.env.SSH_PORT || "22";
const MAX_FRAMES = Number(process.env.MAX_FRAMES || 180); // <= 60 min at 20s interval

fs.mkdirSync(LOCAL_FRAMES_DIR, { recursive: true });

// CSS blur to hide email, credit balance, and API keys on Vast.ai UI
const BLUR_CSS = `
  a[href*="account"], [class*="balance"], [class*="credit"], [class*="email"],
  [data-testid*="balance"], [data-testid*="email"], header span, nav span {
    /* Soft blur on user/credit elements; also blur any element containing @ or $ credit via JS */
  }
  .hw-blur-pii { filter: blur(10px) !important; user-select: none !important; }
`;

async function blurSensitiveText(page) {
  await page.addStyleTag({ content: BLUR_CSS });
  await page.evaluate(() => {
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    const toBlur = new Set();
    while (walker.nextNode()) {
      const t = walker.currentNode.nodeValue || "";
      if (/@/.test(t) || /credit|balance|api.?key/i.test(t) || /\$\d+\.\d{2}/.test(t)) {
        if (walker.currentNode.parentElement) toBlur.add(walker.currentNode.parentElement);
      }
    }
    for (const el of toBlur) el.classList.add("hw-blur-pii");
  });
}

const browser = await chromium.launch({ headless: true });
const vastCtx = await browser.newContext({
  storageState: fs.existsSync(STORAGE_STATE) ? STORAGE_STATE : undefined,
  viewport: { width: 1280, height: 720 },
});
const vastPage = await vastCtx.newPage();
const dashPage = await browser.newPage({ viewport: { width: 1280, height: 720 } });

console.log(`[timelapse] phase=${PHASE} max_frames=${MAX_FRAMES} interval=20s`);
await vastPage.goto("https://cloud.vast.ai/instances/", { waitUntil: "domcontentloaded", timeout: 30_000 }).catch(() => {});
await dashPage.goto(DASHBOARD_URL, { waitUntil: "domcontentloaded", timeout: 15_000 });

for (let i = 1; i <= MAX_FRAMES; i++) {
  const t0 = Date.now();
  try {
    await vastPage.reload({ waitUntil: "domcontentloaded", timeout: 15_000 }).catch(() => {});
    await blurSensitiveText(vastPage);
    await vastPage.screenshot({ path: VAST_SHOT_PATH, type: "jpeg", quality: 65 });
  } catch (err) {
    console.warn("[timelapse] vast screenshot warn:", err.message);
  }

  await new Promise((r) => setTimeout(r, 1500));
  const fname = `${PHASE}_${String(i).padStart(4, "0")}.jpg`;
  const localPath = path.join(LOCAL_FRAMES_DIR, fname);
  await dashPage.screenshot({ path: localPath, type: "jpeg", quality: 70 });

  const kb = (fs.statSync(localPath).size / 1024).toFixed(1);
  console.log(`[timelapse] captured ${fname} (${kb} KB)`);

  if (SSH_HOST) {
    try {
      await execFileAsync(
        "scp",
        [
          "-P",
          SSH_PORT,
          "-o",
          "ConnectTimeout=5",
          "-o",
          "StrictHostKeyChecking=no",
          localPath,
          `${SSH_HOST}:~/evidence/evidence/live/timelapse/frames/${fname}`,
        ],
        { timeout: 15_000 }
      );
    } catch (err) {
      console.error(`[timelapse] scp failed for ${fname}:`, err.message);
    }
  }

  const elapsed = Date.now() - t0;
  const sleepMs = Math.max(1000, 20_000 - elapsed);
  await new Promise((r) => setTimeout(r, sleepMs));
}

await browser.close();
