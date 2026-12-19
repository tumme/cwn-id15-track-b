#!/usr/bin/env python3
"""Evaluate Baseline and LoRA through the local NGINX API.

The hidden archive is not inspected until PHASE is exactly ``eval`` and a trained
checkpoint has been selected. No retries are made; failed requests remain in JSONL.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "train"))
from voc_common import (  # noqa: E402
    ADAPTER_NAME, BASE_MODEL, MAX_TOKENS, N_VAL, SEED, TAG, TRAIN_SPLIT_SIZE,
    VAL_SPLIT_SIZE, chat_request, hidden_order, load_prompt, load_split, metrics,
    parse_chat_response, preprocess, row_id, select_rows, sha256_file, utc_now_iso_ms,
)

REQUEST_ID_RE = re.compile(r"^[0-9a-f]{32}$")
MANIFEST_ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")
MODELS = (("baseline", BASE_MODEL), ("trained", ADAPTER_NAME))


def results_root() -> Path:
    return Path(os.environ.get("VOC_RESULTS_ROOT", str(Path.home() / "hw" / "results")))


def check_eval_gate(phase_file: Path, train_dir: Path) -> dict:
    phase = phase_file.read_text(encoding="utf-8").strip() if phase_file.is_file() else ""
    if phase != "eval":
        raise SystemExit(f"refusing evaluation: {phase_file} must contain exactly 'eval'")
    config_path = train_dir / "train-config.json"
    if not config_path.is_file():
        raise SystemExit(f"missing training config: {config_path}")
    config = json.loads(config_path.read_text(encoding="utf-8"))
    selected = config.get("selected_checkpoint")
    if not isinstance(selected, str) or not selected.startswith("checkpoint-"):
        raise SystemExit("refusing evaluation: train-config.json has no selected validation checkpoint")
    weights = train_dir / "weights" / "adapter.tar.gz"
    if not weights.is_file():
        raise SystemExit("refusing evaluation: selected adapter archive is missing")
    return config


def safe_extract_hidden(zip_path: Path, target: Path) -> Path:
    """Extract only safe archive members into a temporary directory; return the data root."""
    with zipfile.ZipFile(zip_path) as archive:
        for info in archive.infolist():
            path = PurePosixPath(info.filename)
            if path.is_absolute() or ".." in path.parts:
                raise SystemExit("hidden-eval archive has an unsafe member path")
            mode = info.external_attr >> 16
            if mode and (mode & 0o170000) == 0o120000:
                raise SystemExit("hidden-eval archive contains a symbolic link")
        archive.extractall(target)
    manifests = list(target.rglob("manifest.csv"))
    if manifests:
        return manifests[0].parent
    raise SystemExit("hidden-eval archive does not contain manifest.csv")


def read_manifest(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows or not {"id", "sha256"}.issubset(rows[0]):
        raise SystemExit(f"{path} must have id,sha256 columns")
    ids = [r["id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise SystemExit("manifest.csv has duplicate ids")
    if any(not MANIFEST_ID_RE.fullmatch(item_id) for item_id in ids):
        raise SystemExit("manifest.csv contains an unsafe id")
    if any(not re.fullmatch(r"[0-9a-fA-F]{64}", r["sha256"].strip()) for r in rows):
        raise SystemExit("manifest.csv contains an invalid sha256")
    return rows


def _utc_ms(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def call_model(item_id: str, text: str, model_type: str, model_name: str,
               system: str, endpoint: str, api_key: str, timeout: float) -> dict:
    import requests

    start_epoch = time.time()
    t_send = _utc_ms(start_epoch)
    status, raw, answer, error = 0, {"text": "", "logprobs": [], "completion_tokens": None}, None, None
    request_id = upstream = None
    try:
        response = requests.post(
            endpoint.rstrip("/") + "/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=chat_request(model_name, preprocess(text), system, stream=False),
            timeout=timeout,
        )
        status = response.status_code
        request_id = response.headers.get("X-Request-Id")
        upstream = response.headers.get("X-Upstream")
        if status != 200:
            error = f"HTTP {status}"
        else:
            try:
                payload = response.json()
            except ValueError:
                payload = {}
                error = "response is not JSON"
            if not error:
                raw, answer, error = parse_chat_response(payload)
    except requests.Timeout:
        error = f"timeout after {timeout:g}s"
    except requests.RequestException as exc:
        # Keep the reason useful without dumping request headers or credentials.
        error = f"request failed: {type(exc).__name__}"
    t_recv = _utc_ms(time.time())
    if request_id and not REQUEST_ID_RE.fullmatch(request_id):
        error = error or "NGINX returned an invalid X-Request-Id"
    elif status == 200 and not request_id:
        error = error or "NGINX response omitted X-Request-Id"
    if status == 200 and not upstream:
        error = error or "NGINX response omitted X-Upstream"
    if status != 200:
        answer = None
    return {
        "tag": TAG, "id": item_id, "model": model_type,
        "request_id": request_id, "x_upstream": upstream,
        "t_send": t_send, "t_recv": t_recv, "status": status,
        "raw": raw, "answer": answer, "error": error,
    }


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    os.replace(tmp, path)


def evaluate_batch(items: list[dict], model_type: str, model_name: str,
                   system: str, endpoint: str, api_key: str, timeout: float,
                   concurrency: int = 4) -> list[dict]:
    # executor.map preserves input order while maintaining the required four in-flight calls.
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        return list(pool.map(
            lambda item: call_model(item["id"], item["text"], model_type, model_name,
                                    system, endpoint, api_key, timeout),
            items,
        ))


def validation_items(data_root: Path) -> list[dict]:
    raw = load_split(data_root / "validation")
    if len(raw) != VAL_SPLIT_SIZE:
        raise SystemExit(f"validation split size must be {VAL_SPLIT_SIZE}; got {len(raw)}")
    items = []
    for i in select_rows(VAL_SPLIT_SIZE, N_VAL):
        row = raw[i]
        label = {0: "pos", 1: "neu", 2: "neg", 3: "q"}.get(int(row["category"]))
        if label is None:
            raise SystemExit(f"unexpected validation category at row {i}")
        items.append({"id": row_id("val", i), "text": preprocess(str(row["texts"] or "")),
                      "truth": {"label": label}})
    return items


def hidden_items(data_root: Path, manifest_path: Path) -> list[dict]:
    manifest = read_manifest(manifest_path)
    if len(manifest) != 200:
        raise SystemExit(f"hidden-eval manifest must contain 200 rows; got {len(manifest)}")
    ids = [str(row["id"]) for row in manifest]
    ordered = hidden_order(ids)
    by_id = {str(row["id"]): row for row in manifest}
    items = []
    for item_id in ordered:
        path = data_root / f"{item_id}.txt"
        if not path.is_file():
            raise SystemExit(f"hidden-eval input missing for manifest id {item_id}")
        if sha256_file(path) != by_id[item_id]["sha256"].strip().lower():
            raise SystemExit(f"hidden-eval input hash mismatch for id {item_id}")
        # Input text remains in memory only for the required on-device request.
        items.append({"id": item_id, "text": path.read_text(encoding="utf-8")})
    return items


def evaluate(results: Path, data_root: Path, phase_file: Path, hidden_zip: Path | None,
             validation_only: bool, quality_only: bool, endpoint: str, timeout: float,
             prompt_file: Path | None = None) -> None:
    train_dir = results / "train"
    check_eval_gate(phase_file, train_dir)
    if endpoint.rstrip("/") != "http://127.0.0.1:8080":
        raise SystemExit("evaluation must use the local NGINX endpoint http://127.0.0.1:8080")
    api_key = os.environ.get("AI_API_KEY", "")
    if not api_key:
        raise SystemExit("AI_API_KEY is required in the environment")
    system, _prompt_hash = load_prompt(prompt_file or (train_dir / "prompt.md"))

    if not quality_only:
        items = validation_items(data_root)
        all_rows = []
        truth = [r["truth"]["label"] for r in items]
        for model_type, model_name in MODELS:
            rows = evaluate_batch(items, model_type, model_name, system, endpoint,
                                  api_key, timeout)
            for result, item in zip(rows, items):
                result["truth"] = item["truth"]
            all_rows.extend(rows)
            preds = [(r.get("answer") or {}).get("label") for r in rows]
            print(json.dumps({"split": "validation", "model": model_type,
                              "metrics": metrics(truth, preds)}, ensure_ascii=False))
        _write_jsonl(train_dir / "val_predictions.jsonl", all_rows)

    if validation_only:
        return
    if hidden_zip is None:
        raise SystemExit("--hidden-zip is required unless --validation-only is set")
    # Hidden files are opened only after the phase/config/adapter checks above.
    with tempfile.TemporaryDirectory(prefix="voc-hidden-eval-") as tmp:
        hidden_root = safe_extract_hidden(hidden_zip, Path(tmp))
        items = hidden_items(hidden_root, hidden_root / "manifest.csv")
        quality_dir = results / "quality"
        manifest_dest = quality_dir / "manifest.csv"
        if manifest_dest.exists():
            if read_manifest(manifest_dest) != read_manifest(hidden_root / "manifest.csv"):
                raise SystemExit("committed results/quality/manifest.csv differs from the eval archive")
        else:
            manifest_dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(hidden_root / "manifest.csv", manifest_dest)
        for model_type, model_name in MODELS:
            rows = evaluate_batch(items, model_type, model_name, system, endpoint,
                                  api_key, timeout)
            name = "baseline_predictions.jsonl" if model_type == "baseline" else "predictions.jsonl"
            _write_jsonl(quality_dir / name, rows)
            print(json.dumps({"split": "hidden_eval", "model": model_type,
                              "count": len(rows), "errors": sum(r["error"] is not None for r in rows)},
                             ensure_ascii=False))


def cpu_smoke() -> None:
    from voc_common import parse_chat_response
    sample = {
        "choices": [{"message": {"content": '{"label": "neu"}'},
                     "logprobs": {"content": [{"token": '{"label": "', "logprob": 0.0},
                                                   {"token": "neu", "logprob": -0.1},
                                                   {"token": '"}', "logprob": 0.0}]}}],
        "usage": {"completion_tokens": 6},
    }
    raw, answer, error = parse_chat_response(sample)
    assert error is None and answer == {"label": "neu", "conf_pct": 90}
    assert raw["completion_tokens"] == 6 and raw["logprobs"][0]["token"] == "neu"
    assert [name for name, _ in MODELS] == ["baseline", "trained"]
    assert MAX_TOKENS == 16 and REQUEST_ID_RE.fullmatch("a" * 32)
    print("CPU smoke: PASS (prediction schema parser, confidence, model names, request-id format)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-root", type=Path, default=results_root())
    parser.add_argument("--data-root", type=Path, default=Path(os.environ.get("VOC_DATA_ROOT", "/data/voc")))
    parser.add_argument("--phase-file", type=Path, default=Path(os.environ.get("VOC_PHASE_FILE", str(Path.home() / "hw" / "PHASE"))))
    parser.add_argument("--hidden-zip", type=Path, default=None)
    parser.add_argument("--endpoint", default=os.environ.get("AI_BASE_URL", "http://127.0.0.1:8080"))
    parser.add_argument("--timeout", type=float, default=60.0)
    parser.add_argument("--prompt", type=Path, default=None)
    parser.add_argument("--validation-only", action="store_true")
    parser.add_argument("--quality-only", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    if args.smoke:
        cpu_smoke()
        return
    if args.validation_only and args.quality_only:
        parser.error("--validation-only and --quality-only cannot be combined")
    evaluate(args.results_root, args.data_root, args.phase_file, args.hidden_zip,
             args.validation_only, args.quality_only, args.endpoint, args.timeout,
             args.prompt)


if __name__ == "__main__":
    main()
