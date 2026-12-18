#!/usr/bin/env node
// GPU scenes for evidence/gif (web in AI_MODE=gpu, pointed at NGINX on the Modal GPU box).
//   SCENE=e2e       gpu-e2e.gif      : staff1 sends the first 10 hidden-eval texts of ORDER through the web,
//                                      waits for every status, then admin1 shows /telemetry (both GPU groups up)
//   SCENE=load      gpu-load.gif     : /telemetry while the web keeps sending texts during load (c3)
//   SCENE=failover  gpu-failover.gif : /telemetry for seconds 25-45 after FAILOVER_T0 (GPU 1 goes down)
// Env: PLAYWRIGHT_PATH BASE_URL GIF_OUT SCENE [NONCE HIDDEN_DIR] [TRAFFIC_FILE] [FAILOVER_T0 (unix s)]
import { createRequire } from "module";
import crypto from "crypto";
import fs from "fs";
import path from "path";
import { execFileSync } from "child_process";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_PATH || "playwright");

const BASE = process.env.BASE_URL || "http://127.0.0.1:3430";
const SCENE = process.env.SCENE;
const GIF_OUT = process.env.GIF_OUT;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function apiLogin(u) {
  const r = await fetch(`${BASE}/api/auth/login`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ username: u, password: "Hw-test-pass" }) });
  return r.headers.get("set-cookie").split(";")[0];
}

// keep the web busy so /telemetry counters move (validation texts, never the hidden set)
async function traffic(untilMs) {
  const cookie = await apiLogin("staff1");
  const lines = fs.readFileSync(process.env.TRAFFIC_FILE, "utf8").split("\n").filter((l) => l.trim());
  let i = 0;
  while (Date.now() < untilMs) {
    const texts = Array.from({ length: 5 }, () => lines[i++ % lines.length]);
    await fetch(`${BASE}/api/batches`, { method: "POST", headers: { cookie, "content-type": "application/json" }, body: JSON.stringify({ texts }) }).catch(() => {});
    await sleep(1500);
  }
}

async function login(page, u) {
  await page.goto(`${BASE}/login`, { waitUntil: "networkidle" });
  await page.getByTestId("login-username").fill(u);
  await page.getByTestId("login-password").fill("Hw-test-pass");
  await page.getByTestId("login-submit").click();
  await page.waitForURL((url) => !url.pathname.includes("/login"));
}

function toGif(vid, startS, lenS, speed = 1) {
  execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-ss", String(startS), "-t", String(lenS), "-i", vid, "-vf",
    `setpts=PTS/${speed},fps=10,scale=960:-1:flags=lanczos,split[s0][s1];[s0]palettegen=max_colors=64:stats_mode=diff[p];[s1][p]paletteuse=dither=none:diff_mode=rectangle`, GIF_OUT]);
  console.log(`GIF ${GIF_OUT} ${(fs.statSync(GIF_OUT).size / 1048576).toFixed(2)} MB`);
}

const tmp = fs.mkdtempSync("/tmp/gpu-scene-");
const browser = await chromium.launch({ headless: true });
const ctx = await browser.newContext({ viewport: { width: 1280, height: 1320 }, recordVideo: { dir: tmp, size: { width: 1280, height: 1320 } } });
const page = await ctx.newPage();
const tRec = Date.now();
let gifStart = 0, gifLen = 20, speed = 1;

if (SCENE === "e2e") {
  const dir = process.env.HIDDEN_DIR, nonce = process.env.NONCE;
  const ids = fs.readFileSync(path.join(dir, "manifest.csv"), "utf8").trim().split("\n").slice(1).map((l) => l.split(",")[0]);
  const order = ids.sort((a, b) => crypto.createHash("sha256").update(`${nonce}:${a}`).digest("hex").localeCompare(crypto.createHash("sha256").update(`${nonce}:${b}`).digest("hex")));
  // one text per line in the textarea, so newlines inside a comment become spaces
  const texts = order.slice(0, 10).map((id) => fs.readFileSync(path.join(dir, `${id}.txt`), "utf8").replace(/\s+/g, " ").trim());
  console.log("C1 first 10 of ORDER:", order.slice(0, 10).join(","));
  await login(page, "staff1");
  await page.goto(`${BASE}/submit`, { waitUntil: "networkidle" });
  await page.getByTestId("submit-text").fill(texts.join("\n"));
  await page.getByTestId("submit-send").click();
  await page.waitForURL(/\/results/);
  for (let i = 0; i < 240; i++) {
    const st = await page.getByTestId("result-row").evaluateAll((els) => els.map((e) => e.getAttribute("data-status")));
    if (st.length >= 10 && st.every((s) => ["OK", "WARN", "ALERT", "INVALID", "FAILED", "ERROR"].includes(s))) { console.log("statuses:", st.join(",")); break; }
    await sleep(500);
  }
  await sleep(2500);
  // telemetry calls an upstream "down" once it is 10 s staler than the others, so keep light traffic going
  const busyE = traffic(Date.now() + 12000);
  await page.context().clearCookies();
  await login(page, "admin1");
  await page.goto(`${BASE}/telemetry`, { waitUntil: "networkidle" });
  await sleep(4000);
  const rows = await page.getByTestId("upstream-row").allInnerTexts();
  console.log("telemetry rows:", rows.map((r) => r.replace(/\s+/g, " ")).join(" | "));
  await busyE;
  gifLen = (Date.now() - tRec) / 1000;
  speed = Math.max(1, gifLen / 19); // course limit: GIF <= 20 s
} else {
  const t0 = SCENE === "failover" ? Number(process.env.FAILOVER_T0) * 1000 : Date.now();
  const recFrom = SCENE === "failover" ? t0 + 25000 : Date.now() + 6000;
  const recTo = recFrom + 20000;
  const busy = traffic(recTo + 2000);
  await login(page, "admin1");
  await page.goto(`${BASE}/telemetry`, { waitUntil: "networkidle" });
  if (Date.now() > recFrom) console.log(`warning: page ready ${((Date.now() - recFrom) / 1000).toFixed(1)} s late`);
  while (Date.now() < recTo) await sleep(250);
  gifStart = Math.max(0, (recFrom - tRec) / 1000);
  const rows = await page.getByTestId("upstream-row").allInnerTexts();
  console.log("telemetry rows:", rows.map((r) => r.replace(/\s+/g, " ")).join(" | "));
  await busy;
}
// course rule: the build stamp must be on screen in every GIF
const stampBox = await page.getByTestId("build-stamp").boundingBox();
if (!stampBox || stampBox.y + stampBox.height > page.viewportSize().height) {
  console.error(`build stamp off screen: ${JSON.stringify(stampBox)}`);
  process.exitCode = 3;
}
const vid = await page.video().path();
await ctx.close();
await browser.close();
toGif(vid, gifStart, gifLen, speed);
