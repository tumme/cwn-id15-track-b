#!/usr/bin/env python3
"""Track B serving benchmark: closed-loop capacity steps and failover counts.

The benchmark deliberately sends every request through the local NGINX endpoint.
It reads the hidden-eval inputs only when run inside the GPU container; --dry-run
uses synthetic text and never opens an evaluation archive.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import csv
import hashlib
import json
import math
import os
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable

import requests

import sys
import tempfile
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "train"))
from voc_common import NONCE, TAG, chat_request, hidden_order, load_prompt, preprocess  # noqa: E402

CAPACITY_LEVELS = (1, 2, 4, 8, 16, 32, 64, 128, 256, 512)
WARMUP_SECONDS = 10.0
MEASURE_SECONDS = 60.0
FAILOVER_SECONDS = 90.0
TIMEOUT_SECONDS = 60.0
ENDPOINT = "http://127.0.0.1:8080"
REQUEST_ID_RE = __import__("re").compile(r"^[0-9a-f]{32}$")


def utc_ms(epoch: float | None = None) -> str:
    value = time.time() if epoch is None else epoch
    return datetime.fromtimestamp(value, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def parse_utc(value: str | None) -> float | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.timestamp()
    except ValueError:
        return None


def atomic_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, path)


def read_items(manifest: Path, inputs_root: Path, nonce: str = NONCE) -> list[dict[str, str]]:
    """Read ORDER on-device and reject missing, duplicate, or hash-mismatched inputs."""
    with manifest.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if not rows or not {"id", "sha256"}.issubset(rows[0]):
        raise SystemExit(f"{manifest} must have id,sha256 columns")
    ids = [str(row["id"]) for row in rows]
    if len(ids) != len(set(ids)):
        raise SystemExit("manifest.csv contains duplicate ids")
    by_id = {str(row["id"]): str(row["sha256"]).strip().lower() for row in rows}
    ordered_ids = hidden_order(ids, nonce=nonce)
    items = []
    for item_id in ordered_ids:
        if not item_id or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in item_id):
            raise SystemExit("manifest.csv contains an unsafe id")
        path = inputs_root / f"{item_id}.txt"
        if not path.is_file():
            raise SystemExit(f"hidden-eval input missing for manifest id {item_id}")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != by_id[item_id]:
            raise SystemExit(f"hidden-eval input hash mismatch for id {item_id}")
        items.append({"id": item_id, "text": preprocess(path.read_text(encoding="utf-8"))})
    return items


class JsonlWriter:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._file = path.open("a", encoding="utf-8", newline="\n", buffering=1)
        self._lock = threading.Lock()
        self._rows: list[dict] = []

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.close()

    def write(self, row: dict) -> None:
        line = json.dumps(row, ensure_ascii=False, separators=(",", ":"))
        with self._lock:
            self._file.write(line + "\n")
            self._file.flush()
            self._rows.append(row)

    def count(self) -> int:
        with self._lock:
            return len(self._rows)

    def since(self, index: int) -> list[dict]:
        with self._lock:
            return list(self._rows[index:])

    def close(self) -> None:
        self._file.close()


def _stream_request(*, config: str, n: int, run: int, user: int, item: dict,
                    level_start: float, system_prompt: str, api_key: str,
                    model: str, timeout: float, endpoint: str) -> dict:
    started = time.time()
    t_start = utc_ms(started)
    t_first: str | None = None
    t_end: str | None = None
    request_id = upstream = None
    status = 0
    error: str | None = None
    completion_tokens: int | None = None
    saw_done = False
    response: requests.Response | None = None
    try:
        response = requests.post(
            endpoint.rstrip("/") + "/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=chat_request(model, item["text"], system_prompt, stream=True),
            stream=True,
            timeout=(5.0, timeout),
        )
        status = response.status_code
        request_id = response.headers.get("X-Request-Id")
        upstream = response.headers.get("X-Upstream")
        if status != 200:
            error = f"HTTP {status}"
            # Consume a bounded error body so the connection can be returned to the pool.
            next(response.iter_content(chunk_size=4096), b"")
        else:
            for raw_line in response.iter_lines(chunk_size=1, decode_unicode=True):
                if time.time() - started >= timeout:
                    error = f"timeout after {timeout:g}s"
                    break
                if raw_line is None:
                    continue
                line = raw_line.decode("utf-8", errors="replace") if isinstance(raw_line, bytes) else raw_line
                if not line.startswith("data:"):
                    continue
                payload_text = line[5:].strip()
                if payload_text == "[DONE]":
                    saw_done = True
                    break
                if not payload_text:
                    continue
                try:
                    payload = json.loads(payload_text)
                except json.JSONDecodeError:
                    continue
                usage = payload.get("usage") or {}
                if usage.get("completion_tokens") is not None:
                    completion_tokens = int(usage["completion_tokens"])
                choices = payload.get("choices") or []
                if choices:
                    delta = (choices[0].get("delta") or {}).get("content")
                    if isinstance(delta, str) and delta and t_first is None:
                        t_first = utc_ms()
            if not error and not saw_done:
                error = "stream ended before [DONE]"
            elif not error and completion_tokens is None:
                error = "missing completion_tokens usage"
            elif not error and completion_tokens < 2:
                error = "completion_tokens < 2"
    except requests.Timeout:
        error = f"timeout after {timeout:g}s"
    except requests.RequestException as exc:
        error = f"request failed: {type(exc).__name__}"
    except (ValueError, TypeError, KeyError) as exc:
        error = f"invalid streaming response: {type(exc).__name__}"
    finally:
        t_end = utc_ms()
        if response is not None:
            response.close()
    if request_id and not REQUEST_ID_RE.fullmatch(request_id):
        error = error or "NGINX returned an invalid X-Request-Id"
    if status == 200 and not request_id:
        error = error or "NGINX response omitted X-Request-Id"
    if status == 200 and not upstream:
        error = error or "NGINX response omitted X-Upstream"
    return {
        "tag": TAG, "request_id": request_id, "x_upstream": upstream,
        "status": status, "error": error, "config": config, "n": n, "run": run,
        "user": user, "item_id": item["id"], "level_start": utc_ms(level_start),
        "t_start": t_start, "t_first": t_first, "t_end": t_end,
        "completion_tokens": completion_tokens,
        "stream_broken": status == 200 and not saw_done,
    }


def _closed_loop_user(user: int, *, config: str, n: int, run: int, items: list[dict],
                      level_start: float, stop_at: float, writer: JsonlWriter,
                      system_prompt: str, api_key: str, model: str, timeout: float,
                      endpoint: str) -> None:
    j = 0
    while time.time() < stop_at:
        item = items[(user + j) % len(items)]
        row = _stream_request(config=config, n=n, run=run, user=user, item=item,
                              level_start=level_start, system_prompt=system_prompt,
                              api_key=api_key, model=model, timeout=timeout, endpoint=endpoint)
        writer.write(row)
        j += 1


def _in_window(row: dict, start: float, end: float) -> bool:
    value = parse_utc(row.get("t_start"))
    return value is not None and start <= value < end


def nearest_rank(values: Iterable[float], q: float) -> float | None:
    ordered = sorted(values)
    if not ordered:
        return None
    rank = max(1, math.ceil(q * len(ordered)))
    return ordered[rank - 1]


def summarize_capacity(rows: list[dict], *, level_start: float, n: int,
                       warmup: float = WARMUP_SECONDS,
                       measure: float = MEASURE_SECONDS) -> dict:
    window_start, window_end = level_start + warmup, level_start + warmup + measure
    counted = [r for r in rows if _in_window(r, window_start, window_end)]
    succeeded = [r for r in counted if not r["error"] and r["t_first"] and r["t_end"]]
    ttft = []
    speed = []
    token_total = 0
    for row in succeeded:
        start, first, end = map(parse_utc, (row["t_start"], row["t_first"], row["t_end"]))
        if start is None or first is None or end is None:
            continue
        ttft.append((first - start) * 1000.0)
        tokens = int(row["completion_tokens"])
        speed.append((tokens - 1) / max(end - first, 0.001))
        token_total += tokens
    error_rate = 100.0 * sum(bool(r["error"]) for r in counted) / len(counted) if counted else 100.0
    p95 = nearest_rank(ttft, 0.95)
    p5 = nearest_rank(speed, 0.05)
    passed = bool(counted) and error_rate < 1.0 and p95 is not None and p95 <= 2000.0 and p5 is not None and p5 >= 15.0
    return {
        "n": n, "run": 1, "requests": len(counted),
        "error_rate_pct": round(error_rate, 6),
        "throughput_rps": round(len(succeeded) / measure, 6),
        "ttft_p95_ms": None if p95 is None else round(p95, 3),
        "speed_p5_tps": None if p5 is None else round(p5, 3),
        "tokens_per_s": round(token_total / measure, 6), "pass": passed,
    }


def run_level(*, config: str, n: int, run: int, items: list[dict], writer: JsonlWriter,
              system_prompt: str, api_key: str, model: str, timeout: float,
              endpoint: str, warmup: float = WARMUP_SECONDS,
              measure: float = MEASURE_SECONDS,
              phase_file: Path | None = None) -> dict:
    level_start = time.time()
    if phase_file and (not phase_file.is_file() or phase_file.read_text(encoding="utf-8").strip() != "load"):
        raise SystemExit("capacity level requires PHASE to contain exactly 'load'")
    stop_at = level_start + warmup + measure
    rows_before = writer_rows_count(writer)
    # Each worker is one closed-loop user. There is no think time between responses.
    with concurrent.futures.ThreadPoolExecutor(max_workers=n, thread_name_prefix="voc-load") as pool:
        futures = [pool.submit(_closed_loop_user, user, config=config, n=n, run=run,
                               items=items, level_start=level_start, stop_at=stop_at,
                               writer=writer, system_prompt=system_prompt, api_key=api_key,
                               model=model, timeout=timeout, endpoint=endpoint)
                   for user in range(n)]
        for future in futures:
            future.result()
    rows = writer_rows_since(writer, rows_before)
    result = summarize_capacity(rows, level_start=level_start, n=n, warmup=warmup, measure=measure)
    result["level_start"] = utc_ms(level_start)
    return result


def writer_rows_count(writer: JsonlWriter) -> int:
    return writer.count()


def writer_rows_since(writer: JsonlWriter, index: int) -> list[dict]:
    return writer.since(index)


def run_capacity(*, items: list[dict], results_root: Path, api_key: str,
                 system_prompt: str, model: str = "voc-lora", endpoint: str = ENDPOINT,
                 timeout: float = TIMEOUT_SECONDS, warmup: float = WARMUP_SECONDS,
                 measure: float = MEASURE_SECONDS, levels: tuple[int, ...] = CAPACITY_LEVELS,
                 phase_file: Path | None = None) -> dict:
    if endpoint != ENDPOINT:
        raise SystemExit(f"loadgen must use {ENDPOINT}; got {endpoint}")
    if phase_file and (not phase_file.is_file() or phase_file.read_text(encoding="utf-8").strip() != "load"):
        raise SystemExit("capacity benchmark requires PHASE to contain exactly 'load'")
    serving = results_root / "serving"
    serving.mkdir(parents=True, exist_ok=True)
    out: dict[str, dict] = {}
    raw_path = serving / "loadgen_raw.jsonl"
    with JsonlWriter(raw_path) as writer:
        for config_name in ("c1", "c2", "c3"):
            config_levels = []
            consecutive_failures = 0
            capacity = 0
            for n in levels:
                level = run_level(config=config_name, n=n, run=1, items=items, writer=writer,
                                  system_prompt=system_prompt, api_key=api_key, model=model,
                                  timeout=timeout, endpoint=endpoint, warmup=warmup, measure=measure)
                config_levels.append(level)
                if level["pass"]:
                    capacity = n
                    consecutive_failures = 0
                else:
                    consecutive_failures += 1
                print(json.dumps({"config": config_name, "level": level}, ensure_ascii=False), flush=True)
                if consecutive_failures >= 2:
                    break
            out[config_name] = {"capacity": capacity, "levels": config_levels}
    summary_path = serving / "summary.json"
    existing = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.is_file() else {}
    existing.update({"slo": {"ttft_p95_ms": 2000, "speed_p5_tps": 15.0, "error_rate_pct_lt": 1.0}, **out})
    atomic_json(summary_path, existing)
    return out


def _failover_user(user: int, *, n: int, items: list[dict], t0: float, writer: JsonlWriter,
                   system_prompt: str, api_key: str, model: str, timeout: float,
                   endpoint: str) -> None:
    j = 0
    end_at = t0 + FAILOVER_SECONDS
    while time.time() < end_at:
        item = items[(user + j) % len(items)]
        writer.write(_stream_request(config="failover", n=n, run=1, user=user, item=item,
                                     level_start=t0, system_prompt=system_prompt,
                                     api_key=api_key, model=model, timeout=timeout,
                                     endpoint=endpoint))
        j += 1


def run_failover(*, items: list[dict], results_root: Path, api_key: str,
                 system_prompt: str, n_users: int, stop_gpu1: Callable[[], str | None],
                 restart_gpu1: Callable[[], None], model: str = "voc-lora",
                 endpoint: str = ENDPOINT, timeout: float = TIMEOUT_SECONDS,
                 phase_file: Path | None = None,
                 on_start: Callable[[float], None] | None = None) -> dict:
    if endpoint != ENDPOINT:
        raise SystemExit(f"loadgen must use {ENDPOINT}; got {endpoint}")
    if phase_file and (not phase_file.is_file() or phase_file.read_text(encoding="utf-8").strip() != "failover"):
        raise SystemExit("failover benchmark requires PHASE to contain exactly 'failover'")
    if n_users < 1:
        raise ValueError("n_users must be at least 1")
    serving = results_root / "serving"
    serving.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    if on_start:
        on_start(t0)
    raw_path = serving / "loadgen_raw.jsonl"
    writer = JsonlWriter(raw_path)
    stopped_upstreams: list[str] = []
    stop_time: float | None = None
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=n_users + 1, thread_name_prefix="voc-failover") as pool:
            requests_futures = [pool.submit(_failover_user, user, n=n_users, items=items,
                                            t0=t0, writer=writer, system_prompt=system_prompt,
                                            api_key=api_key, model=model, timeout=timeout,
                                            endpoint=endpoint)
                                for user in range(n_users)]
            deadline = t0 + 30.0
            while time.time() < deadline:
                time.sleep(min(0.1, max(0.0, deadline - time.time())))
            stopped_upstreams = stop_gpu1() or ["127.0.0.1:8002"]
            # Record the completed stop time, so the timeline proves when GPU 1 was down.
            stop_time = time.time()
            if abs(stop_time - deadline) > 2.0:
                print(json.dumps({"warning": "GPU 1 stop drift exceeds ±2s", "drift_seconds": round(stop_time-deadline, 3)}), flush=True)
            end_at = t0 + FAILOVER_SECONDS
            while time.time() < end_at:
                time.sleep(min(0.1, max(0.0, end_at - time.time())))
            for future in requests_futures:
                future.result()
    finally:
        writer.close()
        # Teardown must restore the second replica even if a load worker fails.
        restart_gpu1()
    restart_time = time.time()
    rows = [json.loads(line) for line in raw_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    current = [row for row in rows if row.get("config") == "failover" and row.get("level_start") == utc_ms(t0)]
    buckets = ((0.0, 30.0), (30.0, 40.0), (40.0, 90.0))
    errors, broken = [], []
    for start, end in buckets:
        window = [row for row in current if (parse_utc(row["t_start"]) or t0) - t0 >= start and
                  (parse_utc(row["t_start"]) or t0) - t0 < end]
        errors.append(sum(bool(row["error"]) for row in window))
        broken.append(sum(bool(row["stream_broken"]) for row in window))
    result = {
        "n_users": n_users, "errors_0_30": errors[0], "errors_30_40": errors[1],
        "errors_40_90": errors[2], "stream_broken_0_30": broken[0],
        "stream_broken_30_40": broken[1], "stream_broken_40_90": broken[2],
        "pass": errors[2] == 0,
    }
    atomic_json(serving / "failover_timeline.json", {
        "tag": TAG, "t0_utc": utc_ms(t0), "stop_utc": utc_ms(stop_time or t0 + 30.0),
        "restart_utc": utc_ms(restart_time), "stopped_upstreams": stopped_upstreams,
        "n_users": n_users,
    })
    summary_path = serving / "summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.is_file() else {}
    summary["failover"] = result
    atomic_json(summary_path, summary)
    return result


def synthetic_items() -> list[dict[str, str]]:
    """Small public test fixtures used only by the CPU dry-run."""
    return [{"id": f"dry-{i:03d}", "text": text} for i, text in enumerate((
        "สินค้าส่งเร็วมาก", "ได้รับของแล้วค่ะ", "ใช้งานไม่ได้เลย", "ขอทราบเวลาเปิดร้าน",
    ))]


def dry_run() -> None:
    """Exercise the stream parser and SLO arithmetic using only localhost synthetic data."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class FakeHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_POST(self):  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            self.rfile.read(length)
            body = b'data: {"choices":[{"delta":{"content":"{"}}]}\n\ndata: {"choices":[{"delta":{"content":"\\\"label\\\": \\\"neu\\\"}"}}],"usage":{"completion_tokens":8}}\n\ndata: [DONE]\n\n'
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Request-Id", "a" * 32)
            self.send_header("X-Upstream", "127.0.0.1:8001")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        endpoint = f"http://127.0.0.1:{server.server_port}"
        row = _stream_request(config="c1", n=1, run=1, user=0, item=synthetic_items()[0],
                              level_start=time.time(), system_prompt="label text", api_key="dry-run",
                              model="voc-lora", timeout=2, endpoint=endpoint)
        assert row["error"] is None and row["stream_broken"] is False
        assert row["completion_tokens"] == 8 and row["request_id"] == "a" * 32
        with tempfile.TemporaryDirectory(prefix="voc-loadgen-dry-") as temp:
            writer = JsonlWriter(Path(temp) / "loadgen_raw.jsonl")
            level = run_level(config="c1", n=2, run=1, items=synthetic_items(), writer=writer,
                              system_prompt="label text", api_key="dry-run", model="voc-lora",
                              timeout=2, endpoint=endpoint, warmup=0.03, measure=0.12)
            all_rows = writer.since(0)
            writer.close()
        assert len(all_rows) >= 2 and all(r["n"] == 2 and r["run"] == 1 for r in all_rows)
        assert level["requests"] > 0 and level["pass"]
        print("loadgen dry-run: PASS (SSE, request headers, token usage, nearest-rank metrics; no hidden inputs)")
    finally:
        server.shutdown()
        server.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("capacity", "failover"), default="capacity")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--results-root", type=Path, default=Path(os.environ.get("VOC_RESULTS_ROOT", str(Path.home() / "hw" / "results"))))
    parser.add_argument("--manifest", type=Path, default=None)
    parser.add_argument("--inputs-root", type=Path, default=None)
    parser.add_argument("--phase-file", type=Path, default=Path(os.environ.get("VOC_PHASE_FILE", str(Path.home() / "hw" / "PHASE"))))
    parser.add_argument("--endpoint", default=ENDPOINT)
    parser.add_argument("--api-key", default=os.environ.get("AI_API_KEY", ""))
    parser.add_argument("--model", default="voc-lora")
    parser.add_argument("--n-users", type=int, default=None)
    parser.add_argument("--timeout", type=float, default=TIMEOUT_SECONDS)
    parser.add_argument("--warmup", type=float, default=WARMUP_SECONDS)
    parser.add_argument("--measure", type=float, default=MEASURE_SECONDS)
    args = parser.parse_args()
    if args.dry_run:
        dry_run()
        return
    if not args.manifest or not args.inputs_root:
        parser.error("--manifest and --inputs-root are required outside --dry-run")
    if not args.api_key:
        parser.error("AI_API_KEY is required")
    items = read_items(args.manifest, args.inputs_root)
    system_prompt, _ = load_prompt(args.results_root / "train" / "prompt.md")
    if args.mode == "capacity":
        run_capacity(items=items, results_root=args.results_root, api_key=args.api_key,
                     system_prompt=system_prompt, endpoint=args.endpoint, timeout=args.timeout,
                     warmup=args.warmup, measure=args.measure, phase_file=args.phase_file)
        return
    if args.n_users is None:
        parser.error("--n-users is required for --mode failover; Modal controller supplies GPU stop/restart hooks")
    parser.error("standalone failover requires the Modal controller's GPU 1 stop/restart callback")


if __name__ == "__main__":
    main()
