"""Live Training Dashboard for the Modal run: renders one 1280x720 JPEG (quality 70) per call.

Panels: top-left GPU box (Modal app / task id, 2x A10G, uptime, $/h) · top-right nvidia-smi of both GPUs ·
bottom-left train/val loss + mAP50 from results.csv · bottom-right eval progress of the prediction files.
Corner: UTC clock, nonce, short sha of ~/evidence HEAD, current phase.
Runs inside the GPU container (Modal has no SSH tunnel to a local browser), called every 20 s.
"""
import csv
import json
import os
import subprocess
import time
from collections import Counter
from datetime import datetime, timezone

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

BG, FG, DIM, BLUE, GREEN, RED, YEL = "#0f1115", "#e8eaed", "#9aa0a6", "#8ab4f8", "#81c995", "#f28b82", "#fdd663"


def _smi():
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=index,name,utilization.gpu,memory.used,memory.total,power.draw",
             "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5).stdout
        return [[c.strip() for c in l.split(",")] for l in out.strip().splitlines()]
    except Exception:  # noqa: BLE001
        return []


def _results_csv(path):
    if not path or not os.path.exists(path):
        return []
    with open(path) as f:
        return [{k.strip(): v for k, v in r.items()} for r in csv.DictReader(f)]


def _jsonl(path):
    rows = []
    if os.path.exists(path):
        with open(path) as f:
            for l in f:
                try:
                    rows.append(json.loads(l))
                except ValueError:
                    pass
    return rows


def render(out_path, *, phase, nonce, tag, app_id, task_id, started, results_csv, pred_files, total_items, evidence_repo):
    fig = plt.figure(figsize=(12.8, 7.2), dpi=100, facecolor=BG)
    now = datetime.now(timezone.utc)
    sha = subprocess.run(["git", "-C", evidence_repo, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    fig.text(0.015, 0.965, f"Live Training Dashboard · {tag}", color=FG, fontsize=15, weight="bold")
    fig.text(0.985, 0.965, f"{now:%Y-%m-%d %H:%M:%S} UTC  ·  nonce {nonce}  ·  evidence {sha or '-'}  ·  phase {phase}",
             color=YEL, fontsize=10.5, ha="right", family="monospace")

    # 1 · GPU box
    ax = fig.add_axes([0.02, 0.52, 0.46, 0.4], facecolor="#171a21"); ax.axis("off")
    up = int(time.time() - started)
    lines = [("Platform", "Modal · gpu=A10G:2 (1 container)"), ("App id", app_id or "-"), ("Task id", task_id or "-"),
             ("Label", tag), ("GPUs", "2x NVIDIA A10G 24 GB"), ("Uptime", f"{up // 3600:d}h {up % 3600 // 60:02d}m {up % 60:02d}s"),
             ("Billing", "Modal usage page (per-second GPU billing)")]
    ax.text(0.03, 0.9, "1 · Instance", color=BLUE, fontsize=12, weight="bold", transform=ax.transAxes)
    for i, (k, v) in enumerate(lines):
        ax.text(0.03, 0.76 - i * 0.11, k, color=DIM, fontsize=10, transform=ax.transAxes)
        ax.text(0.25, 0.76 - i * 0.11, v, color=FG, fontsize=10, family="monospace", transform=ax.transAxes)

    # 2 · nvidia-smi
    ax = fig.add_axes([0.52, 0.52, 0.46, 0.4], facecolor="#171a21"); ax.axis("off")
    ax.text(0.03, 0.9, "2 · nvidia-smi", color=BLUE, fontsize=12, weight="bold", transform=ax.transAxes)
    for i, g in enumerate(_smi()[:2]):
        idx, name, util, mu, mt, pw = (g + ["?"] * 6)[:6]
        y = 0.62 - i * 0.36
        ax.text(0.03, y + 0.1, f"GPU {idx} · {name} · {pw} W", color=FG, fontsize=10, transform=ax.transAxes)
        for j, (lab, frac, col) in enumerate([("util", float(util) / 100 if util.replace('.', '').isdigit() else 0, GREEN),
                                              ("mem", float(mu) / float(mt) if mt.replace('.', '').isdigit() and float(mt) else 0, BLUE)]):
            yy = y - j * 0.1
            ax.add_patch(plt.Rectangle((0.15, yy - 0.03), 0.6, 0.06, color="#2a2f3a", transform=ax.transAxes))
            ax.add_patch(plt.Rectangle((0.15, yy - 0.03), 0.6 * min(frac, 1), 0.06, color=col, transform=ax.transAxes))
            ax.text(0.03, yy - 0.02, lab, color=DIM, fontsize=9, transform=ax.transAxes)
            ax.text(0.78, yy - 0.02, f"{util}%" if lab == "util" else f"{mu}/{mt} MiB", color=FG, fontsize=9, family="monospace", transform=ax.transAxes)

    # 3 · loss chart: README log files (train-log.csv per optimizer step, val-log.csv per epoch)
    ax = fig.add_axes([0.06, 0.08, 0.40, 0.36], facecolor="#171a21")
    tr = _results_csv(results_csv)
    va = _results_csv(os.path.join(os.path.dirname(results_csv or "."), "val-log.csv"))
    ax.set_title("3 · train loss · val loss · val metric", color=BLUE, fontsize=11, loc="left")
    ax.tick_params(colors=DIM, labelsize=8)
    for s_ in ax.spines.values():
        s_.set_color("#2a2f3a")
    if tr:
        ax.plot([int(r["step"]) for r in tr], [float(r["train_loss"]) for r in tr], color=RED, lw=0.8, label="train_loss")
        if va:
            ax.plot([int(r["step"]) for r in va], [float(r["val_loss"]) for r in va], "o-", color=YEL, ms=3, label="val_loss")
            ax2 = ax.twinx(); ax2.tick_params(colors=DIM, labelsize=8); ax2.set_ylim(0, 1)
            ax2.plot([int(r["step"]) for r in va], [float(r["val_metric"]) for r in va], "s-", color=GREEN, ms=3, label="val_metric")
            ax2.legend(loc="upper right", fontsize=8, facecolor=BG, labelcolor=FG, edgecolor=BG)
        ax.legend(loc="upper left", fontsize=8, facecolor=BG, labelcolor=FG, edgecolor=BG)
        ax.set_xlabel("optimizer step", color=DIM, fontsize=8)
        last = tr[-1]
        txt = f"step {last['step']} · epoch {last['epoch']} · train_loss {float(last['train_loss']):.4f}"
        if va:
            txt += f"  |  val_loss {float(va[-1]['val_loss']):.4f} · val_metric {float(va[-1]['val_metric']):.4f}"
        fig.text(0.06, 0.015, txt, color=FG, fontsize=8.5, family="monospace")
    else:
        ax.text(0.5, 0.5, "waiting for the first optimizer step …", color=DIM, ha="center", transform=ax.transAxes)

    # 4 · eval progress
    ax = fig.add_axes([0.52, 0.06, 0.46, 0.4], facecolor="#171a21"); ax.axis("off")
    ax.text(0.03, 0.9, "4 · eval progress (hidden eval)", color=BLUE, fontsize=12, weight="bold", transform=ax.transAxes)
    for i, (lab, p) in enumerate(pred_files):
        rs = _jsonl(p)
        err = sum(1 for r in rs if r.get("error") or r.get("status") != 200)
        ups = Counter((r.get("x_upstream") or "-").split(",")[-1].strip() for r in rs)
        g0 = sum(v for k, v in ups.items() if ":81" in k or k.endswith(":8001")); g1 = sum(v for k, v in ups.items() if ":82" in k or k.endswith(":8002"))
        y = 0.68 - i * 0.36
        ax.text(0.03, y + 0.08, f"{lab}  {len(rs)} / {total_items}   errors {err}", color=FG, fontsize=11, family="monospace", transform=ax.transAxes)
        ax.add_patch(plt.Rectangle((0.03, y - 0.03), 0.9, 0.06, color="#2a2f3a", transform=ax.transAxes))
        ax.add_patch(plt.Rectangle((0.03, y - 0.03), 0.9 * min(len(rs) / max(total_items, 1), 1), 0.06, color=GREEN, transform=ax.transAxes))
        ax.text(0.03, y - 0.13, f"upstream GPU0 {g0} · GPU1 {g1}", color=DIM, fontsize=9.5, transform=ax.transAxes)

    tmp = out_path + ".tmp.jpg"
    fig.savefig(tmp, format="jpg", facecolor=BG, pil_kwargs={"quality": 70, "optimize": True})
    plt.close(fig)
    os.replace(tmp, out_path)
