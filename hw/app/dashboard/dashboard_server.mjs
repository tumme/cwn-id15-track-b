#!/usr/bin/env node
/**
 * Live Training Dashboard (1280x720, 4 panels) — reusable for ALL 10 problems (Track A & Track B).
 *
 * Panels per README.md:
 *   1 (Top-Left)     : Latest screenshot of Vast.ai Instances (with CSS blur applied by capture script)
 *   2 (Top-Right)    : Live nvidia-smi of GPU 0 & GPU 1 (util %, VRAM used/total, temp, power) <= 5s
 *   3 (Bottom-Left)  : Live SVG charts of train_loss, val_loss, val_metric from train-log.csv & val-log.csv
 *   4 (Bottom-Right) : Eval progress (completed / total, errors, per-upstream counts) from baseline & trained predictions
 *   Header/Corner    : Live UTC clock (seconds), NONCE, short git SHA of ~/evidence, current PHASE
 *
 * Usage:
 *   NONCE=k7m2qx9d4tza TAG=hw-15a-k7m2qx SSH_HOST=root@<vast-ip> SSH_PORT=<port> \
 *     node hw/app/dashboard/dashboard_server.mjs
 */
import http from "http";
import { execFile } from "child_process";
import { promisify } from "util";
import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const PREP_DIR = process.env.PREP_DIR || path.resolve(SCRIPT_DIR, "../../../../_prep_id15");

const execFileAsync = promisify(execFile);

const PORT = Number(process.env.DASHBOARD_PORT || 3499);
const NONCE = process.env.NONCE || "000000000000";
const TAG = process.env.TAG || "hw-15a-000000";
const SSH_HOST = process.env.SSH_HOST || ""; // e.g. root@1.2.3.4
const SSH_PORT = process.env.SSH_PORT || "22";
const VAST_SHOT_PATH =
  process.env.VAST_SHOT_PATH ||
  path.join(PREP_DIR, "evidence_tools", "latest_vast.jpg");
const EXPECTED_EVAL_TOTAL = Number(process.env.EVAL_TOTAL || 200);

let cachedMetrics = {
  utc: new Date().toISOString(),
  nonce: NONCE,
  tag: TAG,
  phase: "idle",
  evidence_sha: "—",
  gpus: [],
  train_log: [],
  val_log: [],
  eval_progress: { baseline: { done: 0, errors: 0, upstreams: {} }, trained: { done: 0, errors: 0, upstreams: {} }, total: EXPECTED_EVAL_TOTAL },
  last_poll_error: null,
};

async function pollRemote() {
  cachedMetrics.utc = new Date().toISOString();
  if (!SSH_HOST) {
    cachedMetrics.last_poll_error = "SSH_HOST not set (preview mode)";
    return;
  }
  const remoteScript = `
python3 - << 'PY'
import csv, json, os, subprocess
out = {"phase": "unknown", "evidence_sha": "-", "gpus": [], "train_log": [], "val_log": [], "eval_progress": {}}
try:
    out["phase"] = open(os.path.expanduser("~/hw/PHASE")).read().strip()
except Exception:
    pass
try:
    out["evidence_sha"] = subprocess.check_output(
        ["git", "-C", os.path.expanduser("~/evidence"), "rev-parse", "--short", "HEAD"],
        text=True, stderr=subprocess.DEVNULL
    ).strip()
except Exception:
    pass
try:
    smi = subprocess.check_output(
        ["/usr/bin/nvidia-smi", "--query-gpu=index,name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw", "--format=csv,noheader,nounits"],
        text=True
    )
    for line in smi.strip().splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 7:
            out["gpus"].append({
                "index": parts[0], "name": parts[1],
                "util": float(parts[2]), "mem_used": float(parts[3]), "mem_total": float(parts[4]),
                "temp": float(parts[5]), "power": parts[6]
            })
except Exception:
    pass

def read_csv_tail(p, limit=120):
    rows = []
    if os.path.isfile(p):
        with open(p) as f:
            for r in csv.DictReader(f):
                rows.append(r)
    return rows[-limit:]

out["train_log"] = read_csv_tail(os.path.expanduser("~/hw/results/train/train-log.csv"), 120)
out["val_log"] = read_csv_tail(os.path.expanduser("~/hw/results/train/val-log.csv"), 60)

def scan_preds(p):
    res = {"done": 0, "errors": 0, "upstreams": {}}
    if os.path.isfile(p):
        with open(p) as f:
            for line in f:
                line = line.strip()
                if not line: continue
                try:
                    d = json.loads(line)
                    res["done"] += 1
                    if d.get("error"): res["errors"] += 1
                    u = d.get("x_upstream") or "none"
                    res["upstreams"][u] = res["upstreams"].get(u, 0) + 1
                except Exception:
                    pass
    return res

out["eval_progress"] = {
    "baseline": scan_preds(os.path.expanduser("~/hw/results/quality/baseline_predictions.jsonl")),
    "trained": scan_preds(os.path.expanduser("~/hw/results/quality/predictions.jsonl")),
}
print(json.dumps(out))
PY
`;
  try {
    const { stdout } = await execFileAsync(
      "ssh",
      ["-p", SSH_PORT, "-o", "ConnectTimeout=4", "-o", "StrictHostKeyChecking=no", SSH_HOST, remoteScript],
      { timeout: 10_000, maxBuffer: 4 * 1024 * 1024 }
    );
    const parsed = JSON.parse(stdout.trim());
    cachedMetrics = {
      ...cachedMetrics,
      ...parsed,
      utc: new Date().toISOString(),
      nonce: NONCE,
      tag: TAG,
      eval_progress: { ...parsed.eval_progress, total: EXPECTED_EVAL_TOTAL },
      last_poll_error: null,
    };
  } catch (err) {
    cachedMetrics.last_poll_error = String(err.message || err).slice(0, 160);
  }
}

setInterval(pollRemote, 4000);
pollRemote();

const HTML = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Live Training Dashboard · 1280x720</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1280px; height: 720px; overflow: hidden;
    background: #0b1120; color: #e2e8f0;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    display: flex; flex-direction: column;
  }
  header {
    height: 44px; padding: 0 16px;
    background: #111827; border-bottom: 1px solid #334155;
    display: flex; align-items: center; justify-content: space-between; font-size: 13px;
  }
  .pill { background: #1e293b; border: 1px solid #38bdf8; color: #7dd3fc; padding: 3px 10px; border-radius: 999px; font-weight: 700; }
  .grid {
    flex: 1; display: grid;
    grid-template-columns: 1fr 1fr;
    grid-template-rows: 1fr 1fr;
    gap: 8px; padding: 8px;
  }
  .panel {
    background: #111827; border: 1px solid #334155; border-radius: 8px;
    padding: 10px 12px; display: flex; flex-direction: column; overflow: hidden;
  }
  .panel h3 { font-size: 13px; color: #94a3b8; margin-bottom: 8px; display: flex; justify-content: space-between; }
  .bar-bg { background: #1e293b; height: 14px; border-radius: 4px; overflow: hidden; margin-top: 3px; }
  .bar-fill { height: 100%; background: #22c55e; }
  .bar-mem { background: #38bdf8; }
  .gpu-card { background: #0f172a; border: 1px solid #1e293b; border-radius: 6px; padding: 8px; margin-bottom: 8px; font-size: 12px; }
  .vast-img { width: 100%; height: 270px; object-fit: contain; background: #020617; border-radius: 4px; }
</style>
</head>
<body>
  <header>
    <div><strong>LIVE TRAINING DASHBOARD</strong> · tag=<span id="tag"></span> · nonce=<span id="nonce"></span> · sha=<span id="sha"></span></div>
    <div style="display:flex;gap:12px;align-items:center;">
      <span class="pill" id="phase">phase</span>
      <span id="utc" style="font-weight:700;color:#fde047;"></span>
    </div>
  </header>
  <div class="grid">
    <div class="panel">
      <h3><span>1 · Vast.ai Instances (Private Info Blurred)</span><span id="vast-ts"></span></h3>
      <img id="vast-img" class="vast-img" src="/vast.jpg" alt="Vast.ai Instances" />
    </div>
    <div class="panel">
      <h3><span>2 · nvidia-smi (2× GPU Live ≤ 5s)</span><span id="poll-err" style="color:#f87171;"></span></h3>
      <div id="gpus"></div>
    </div>
    <div class="panel">
      <h3><span>3 · Train Loss / Val Loss / Val Metric</span><span id="loss-latest"></span></h3>
      <svg id="chart" viewBox="0 0 600 260" style="width:100%;height:260px;background:#0f172a;border-radius:4px;"></svg>
    </div>
    <div class="panel">
      <h3><span>4 · Eval Progress (Baseline vs Trained)</span><span id="eval-tot"></span></h3>
      <div id="eval-box" style="font-size:13px;line-height:1.7;"></div>
    </div>
  </div>
<script>
function polyline(vals, color, maxV) {
  if (!vals.length) return "";
  const pts = vals.map((v, i) => {
    const x = 30 + (i / Math.max(1, vals.length - 1)) * 550;
    const y = 240 - (Math.min(v, maxV) / Math.max(0.0001, maxV)) * 210;
    return x.toFixed(1) + "," + y.toFixed(1);
  }).join(" ");
  return '<polyline fill="none" stroke="' + color + '" stroke-width="2" points="' + pts + '" />';
}
async function refresh() {
  const m = await fetch("/api/metrics", { cache: "no-store" }).then(r => r.json());
  document.getElementById("tag").textContent = m.tag;
  document.getElementById("nonce").textContent = m.nonce;
  document.getElementById("sha").textContent = m.evidence_sha;
  document.getElementById("phase").textContent = "PHASE: " + m.phase;
  document.getElementById("utc").textContent = new Date().toISOString().slice(0, 19) + "Z";
  document.getElementById("poll-err").textContent = m.last_poll_error ? m.last_poll_error.slice(0, 40) : "";
  document.getElementById("vast-img").src = "/vast.jpg?t=" + Date.now();

  const gHtml = (m.gpus || []).map(g => {
    const mp = g.mem_total ? Math.round((g.mem_used / g.mem_total) * 100) : 0;
    return '<div class="gpu-card">' +
      '<div><strong>GPU ' + g.index + '</strong> · ' + g.name + ' · ' + g.temp + '°C · ' + g.power + 'W</div>' +
      '<div style="margin-top:4px;">Util: ' + g.util + '%<div class="bar-bg"><div class="bar-fill" style="width:' + g.util + '%"></div></div></div>' +
      '<div style="margin-top:4px;">VRAM: ' + g.mem_used + ' / ' + g.mem_total + ' MB (' + mp + '%)<div class="bar-bg"><div class="bar-fill bar-mem" style="width:' + mp + '%"></div></div></div>' +
      '</div>';
  }).join("") || '<div style="color:#64748b;">Waiting for nvidia-smi...</div>';
  document.getElementById("gpus").innerHTML = gHtml;

  const tLoss = (m.train_log || []).map(r => Number(r.train_loss)).filter(v => !isNaN(v));
  const vLoss = (m.val_log || []).map(r => Number(r.val_loss)).filter(v => !isNaN(v));
  const vMet = (m.val_log || []).map(r => Number(r.val_metric)).filter(v => !isNaN(v));
  const maxL = Math.max(1, ...tLoss, ...vLoss);
  document.getElementById("loss-latest").textContent =
    "train_loss=" + (tLoss.at(-1)?.toFixed(4) ?? "—") +
    " · val_loss=" + (vLoss.at(-1)?.toFixed(4) ?? "—") +
    " · val_metric=" + (vMet.at(-1)?.toFixed(3) ?? "—");
  document.getElementById("chart").innerHTML =
    '<text x="10" y="16" fill="#38bdf8" font-size="11">■ train_loss</text>' +
    '<text x="110" y="16" fill="#f97316" font-size="11">■ val_loss</text>' +
    '<text x="200" y="16" fill="#22c55e" font-size="11">■ val_metric (0–1/100)</text>' +
    polyline(tLoss, "#38bdf8", maxL) +
    polyline(vLoss, "#f97316", maxL);

  const ep = m.eval_progress || {};
  const b = ep.baseline || { done: 0, errors: 0, upstreams: {} };
  const t = ep.trained || { done: 0, errors: 0, upstreams: {} };
  const tot = ep.total || 200;
  document.getElementById("eval-tot").textContent = "Target: " + tot + " items";
  document.getElementById("eval-box").innerHTML =
    '<div><strong>Baseline:</strong> ' + b.done + ' / ' + tot + ' · errors=' + b.errors + '</div>' +
    '<div style="font-size:11px;color:#94a3b8;margin-bottom:10px;">upstreams: ' + JSON.stringify(b.upstreams) + '</div>' +
    '<div><strong>Trained:</strong> ' + t.done + ' / ' + tot + ' · errors=' + t.errors + '</div>' +
    '<div style="font-size:11px;color:#94a3b8;">upstreams: ' + JSON.stringify(t.upstreams) + '</div>';
}
setInterval(refresh, 2000);
refresh();
</script>
</body>
</html>`;

http
  .createServer((req, res) => {
    if (req.url?.startsWith("/api/metrics")) {
      res.writeHead(200, { "Content-Type": "application/json" });
      res.end(JSON.stringify(cachedMetrics));
      return;
    }
    if (req.url?.startsWith("/vast.jpg")) {
      if (fs.existsSync(VAST_SHOT_PATH)) {
        res.writeHead(200, { "Content-Type": "image/jpeg", "Cache-Control": "no-store" });
        fs.createReadStream(VAST_SHOT_PATH).pipe(res);
      } else {
        res.writeHead(404);
        res.end();
      }
      return;
    }
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
    res.end(HTML);
  })
  .listen(PORT, "127.0.0.1", () => {
    console.log(`[dashboard] Listening on http://127.0.0.1:${PORT} (1280x720)`);
  });
