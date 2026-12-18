#!/usr/bin/env python3
"""
Track B: Closed-loop Streaming Load Generator & Failover Tester (hw_checker K7, K8, K10, K11 compliant).
- Levels: [1, 2, 4, 8, 16, 32, 64, 128, 256, 512]
- stream=True, temperature=0, stream_options={"include_usage": True}
- Measures ttft_ms (p95), speed_tps (p5), tokens_per_s, error_rate, stream_broken.
- Failover: 90s, stops GPU 1 (port 8002 listener only, NGINX untouched) at t=30s.
"""
import argparse
import base64
import csv
import hashlib
import json
import math
import os
import subprocess
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

LEVELS_B = [1, 2, 4, 8, 16, 32, 64, 128, 256, 512]


KILL_TREE = "kt(){ for c in $(pgrep -P $1); do kt $c; done; kill -9 $1 2>/dev/null; }; "


def utc_from_ts(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def nearest_rank(xs: list[float], q: float) -> float:
    if not xs:
        return 0.0
    s = sorted(xs)
    idx = max(0, min(len(s) - 1, math.ceil(q * len(s)) - 1))
    return s[idx]


def compute_order(nonce: str, ids: list[str]) -> list[str]:
    return sorted(ids, key=lambda i: hashlib.sha256(f"{nonce}:{i}".encode()).hexdigest())


def load_payloads(manifest: str, input_dir: str, input_type: str, nonce: str, vllm_model: str, max_tokens: int) -> list[tuple[str, bytes]]:
    with open(manifest) as f:
        ids = [r["id"] for r in csv.DictReader(f)]
    ordered = compute_order(nonce, ids)
    out = []
    for item_id in ordered:
        for ext in ["", ".txt", ".jpg", ".jpeg", ".png"]:
            p = os.path.join(input_dir, item_id + ext)
            if os.path.isfile(p):
                if input_type == "text":
                    msgs = [{"role": "user", "content": open(p, encoding="utf-8").read().strip()}]
                else:
                    b64 = base64.b64encode(open(p, "rb").read()).decode()
                    mime = "image/png" if p.lower().endswith(".png") else "image/jpeg"
                    msgs = [{"role": "user", "content": [
                        {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
                        {"type": "text", "text": "Respond in JSON."},
                    ]}]
                payload = json.dumps({
                    "model": vllm_model, "messages": msgs,
                    "temperature": 0, "max_tokens": max_tokens,
                    "stream": True, "stream_options": {"include_usage": True},
                }).encode()
                out.append((item_id, payload))
                break
    return out


def run_level(config: str, n: int, run_idx: int, duration_s: float, warmup_s: float,
              items: list[tuple[str, bytes]], url: str, api_key: str, tag: str, out_path: str) -> list[dict]:
    level_start_ts = time.time()
    level_start_iso = utc_from_ts(level_start_ts)
    end_ts = level_start_ts + warmup_s + duration_s
    lock = threading.Lock()
    records = []

    def worker(u: int):
        j = 0
        while time.time() < end_ts:
            item_id, payload = items[(u + j) % len(items)]
            j += 1
            t0 = time.time()
            t_first = None
            req_id = up = err = None
            status = 0
            comp_toks = 0
            saw_done = False
            try:
                req = urllib.request.Request(
                    url, data=payload,
                    headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
                )
                with urllib.request.urlopen(req, timeout=60) as resp:
                    status = resp.status
                    req_id = resp.headers.get("X-Request-Id")
                    up = resp.headers.get("X-Upstream")
                    for raw_line in resp:
                        line = raw_line.decode("utf-8", errors="ignore").strip()
                        if not line.startswith("data:"):
                            continue
                        data_str = line[5:].strip()
                        if data_str == "[DONE]":
                            saw_done = True
                            break
                        if t_first is None:
                            t_first = time.time()
                        try:
                            chunk = json.loads(data_str)
                            if chunk.get("usage") and chunk["usage"].get("completion_tokens"):
                                comp_toks = int(chunk["usage"]["completion_tokens"])
                            elif chunk.get("choices") and chunk["choices"][0].get("delta", {}).get("content"):
                                comp_toks += 1
                        except Exception:
                            pass
            except urllib.error.HTTPError as e:
                status = e.code
                err = f"HTTP {e.code}"
                if e.headers:
                    req_id = e.headers.get("X-Request-Id")
                    up = e.headers.get("X-Upstream")
            except Exception as e:
                err = str(e)
            t1 = time.time()
            stream_broken = (t_first is not None) and (not saw_done)
            if not err and (not saw_done or comp_toks < 2):
                err = "stream_broken" if stream_broken else f"completion_tokens={comp_toks}<2"
            rec = {
                "tag": tag, "config": config, "n": n, "run": run_idx,
                "user": u, "item_id": item_id, "level_start": level_start_iso,
                "t_start": utc_from_ts(t0), "t_first": utc_from_ts(t_first) if t_first else None,
                "t_end": utc_from_ts(t1), "status": status,
                "request_id": req_id, "x_upstream": up, "error": err,
                "completion_tokens": comp_toks, "stream_broken": stream_broken,
                "_t0": t0, "_tf": t_first, "_t1": t1,
            }
            with lock:
                records.append(rec)

    threads = [threading.Thread(target=worker, args=(u,), daemon=True) for u in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    with open(out_path, "a") as f:
        for r in records:
            f.write(json.dumps({k: v for k, v in r.items() if not k.startswith("_")}) + "\n")
    return records


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", required=True, choices=["c1", "c2", "c3", "failover"])
    ap.add_argument("--nonce", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--vllm-model", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--input-type", choices=["text", "image"], default="text")
    ap.add_argument("--max-tokens", type=int, default=128)
    ap.add_argument("--out-dir", default=os.path.expanduser("~/hw/results/serving"))
    ap.add_argument("--url", default="http://127.0.0.1:8080/v1/chat/completions")
    ap.add_argument("--api-key", default=os.environ.get("AI_API_KEY", "mock-dev-key"))
    ap.add_argument("--slo-ttft-ms", type=float, default=2000.0)
    ap.add_argument("--slo-speed-tps", type=float, default=15.0)
    ap.add_argument("--failover-n", type=int, default=8)
    args = ap.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    raw_path = os.path.join(args.out_dir, "loadgen_raw.jsonl")
    sum_path = os.path.join(args.out_dir, "summary.json")
    summary = json.load(open(sum_path)) if os.path.isfile(sum_path) else {
        "slo": {"ttft_p95_ms": args.slo_ttft_ms, "speed_p5_tps": args.slo_speed_tps, "error_rate_pct": 1.0}
    }

    items = load_payloads(args.manifest, args.input_dir, args.input_type, args.nonce, args.vllm_model, args.max_tokens)

    if args.mode in ("c1", "c2", "c3"):
        levels_out = []
        consec_fail = 0
        cap = 0
        for n in LEVELS_B:
            t_lvl = time.time()
            recs = run_level(args.mode, n, 1, 60.0, 10.0, items, args.url, args.api_key, args.tag, raw_path)
            w0, w1 = t_lvl + 10.0, t_lvl + 70.0
            counted = [r for r in recs if w0 <= r["_t0"] < w1]
            ok = [r for r in counted if r["status"] == 200 and not r["error"] and r["_tf"] is not None]
            errs = len(counted) - len(ok)
            err_pct = (errs / len(counted) * 100.0) if counted else 100.0
            ttfts = [(r["_tf"] - r["_t0"]) * 1000.0 for r in ok]
            speeds = [(r["completion_tokens"] - 1) / max(r["_t1"] - r["_tf"], 0.001) for r in ok]
            ttft_p95 = nearest_rank(ttfts, 0.95)
            speed_p5 = nearest_rank(speeds, 0.05)
            toks_s = sum(r["completion_tokens"] for r in ok) / 60.0
            passed = (len(ok) > 0) and (ttft_p95 <= args.slo_ttft_ms) and (speed_p5 >= args.slo_speed_tps) and (err_pct < 1.0)
            st = {
                "n": n, "run": 1, "requests": len(counted),
                "error_rate_pct": round(err_pct, 4),
                "ttft_p95_ms": round(ttft_p95, 2),
                "speed_p5_tps": round(speed_p5, 2),
                "throughput_rps": round(len(ok) / 60.0, 3),
                "tokens_per_s": round(toks_s, 2),
                "pass": passed,
            }
            levels_out.append(st)
            print(f"[{args.mode}] N={n} -> ttft_p95={st['ttft_p95_ms']}ms speed_p5={st['speed_p5_tps']}tps err={st['error_rate_pct']}% pass={passed}", flush=True)
            if passed:
                cap = n
                consec_fail = 0
            else:
                consec_fail += 1
                if consec_fail >= 2:
                    break
        summary[args.mode] = {"capacity": cap, "levels": levels_out}
    else:
        t0 = time.time()
        stop_holder = {}

        def killer():
            time.sleep(30.0)
            stop_holder["stop"] = time.time()
            # SIGKILL the 8002 server and its engine children: SIGTERM lets uvicorn drain the open streams, which then
            # hang to the 60 s timeout, and least_conn keeps NGINX off 8002 until they end (no connect error logged)
            subprocess.run(["bash", "-c", KILL_TREE + "for p in $(lsof -t -iTCP:8002 -sTCP:LISTEN); do kt $p; done; true"])

        threading.Thread(target=killer, daemon=True).start()
        recs = run_level("failover", args.failover_n, 1, 90.0, 0.0, items, args.url, args.api_key, args.tag, raw_path)
        stop_ts = stop_holder.get("stop", t0 + 30.0)
        def cnt_win(a, b):
            w = [r for r in recs if t0 + a <= r["_t0"] < t0 + b]
            e = sum(1 for r in w if r["status"] != 200 or r["error"])
            sb = sum(1 for r in w if r["stream_broken"])
            return e, sb
        e0, sb0 = cnt_win(0, 30)
        e1, sb1 = cnt_win(30, 40)
        e2, sb2 = cnt_win(40, 90)
        summary["failover"] = {
            "n_users": args.failover_n,
            "errors_0_30": e0, "errors_30_40": e1, "errors_40_90": e2,
            "stream_broken_0_30": sb0, "stream_broken_30_40": sb1, "stream_broken_40_90": sb2,
            "pass": e2 == 0,
        }
        timeline = {
            "tag": args.tag, "t0_utc": utc_from_ts(t0), "stop_utc": utc_from_ts(stop_ts),
            "restart_utc": utc_from_ts(time.time()),
            "stopped_upstreams": ["127.0.0.1:8002"], "n_users": args.failover_n,
        }
        json.dump(timeline, open(os.path.join(args.out_dir, "failover_timeline.json"), "w"), indent=2)

    json.dump(summary, open(sum_path, "w"), indent=2)
    print(f"Updated {sum_path}")


if __name__ == "__main__":
    main()
