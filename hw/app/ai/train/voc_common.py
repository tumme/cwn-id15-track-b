"""Shared pieces for train / eval / serve (B09) · VoiceOfCustomer · track B · examinee 15.

Everything that must be *identical* between training, Baseline, trained-model eval and serving
lives here, so the three stages cannot drift apart:

* constants from the nonce (SEED, TAG) and from PROBLEM.md (labels, 500 code points, max_tokens 16)
* row selection of the train / validation split (PROBLEM.md §2) and the split.json hashes
* text pre-processing ``raw[:500].strip()`` (RECIPE §1, ASM-04)
* the system prompt, read from ``results/train/prompt.md`` (the one file PROBLEM.md §10 asks for)
* the answer parser (DESIGN.md §2.4: JSON -> label, value tokens -> conf_pct)
* the metrics of PROBLEM.md §6 (macro_f1, recall_neg, accuracy_pct)

Standard library only, so the eval script and the CPU tests can import it without torch.
"""
from __future__ import annotations

import csv
import datetime as _dt
import glob
import hashlib
import json
import math
import os
import random
import re
from pathlib import Path
from typing import Iterable, Sequence

# --------------------------------------------------------------------------- constants
NONCE = "msa8j5xlvo2p"
TAG = "hw-15b-msa8j5"
SEED = int(hashlib.sha256(NONCE.encode()).hexdigest()[:8], 16)  # 2700152016
BASE_MODEL = "Qwen/Qwen3-4B-Instruct-2507"
ADAPTER_NAME = "voc-lora"  # served name of the trained adapter (DESIGN.md · AI_MODEL)

LABELS = ("pos", "neu", "neg", "q")
CATEGORY_TO_LABEL = {0: "pos", 1: "neu", 2: "neg", 3: "q"}
MAX_CHARS = 500
MAX_TOKENS = 16

TRAIN_SPLIT_SIZE = 21628
VAL_SPLIT_SIZE = 2404
N_TRAIN = 8000
N_VAL = 800
# measured by B08 on the HF parquet with this SEED (board 15:00:04) · used as a sanity check only
EXPECTED_TRAIN_COUNTS = {"pos": 1435, "neu": 4369, "neg": 2004, "q": 192}
EXPECTED_VAL_COUNTS = {"pos": 140, "neu": 414, "neg": 228, "q": 18}

HW_DIR = Path(__file__).resolve().parents[3]          # .../hw  (this file: hw/app/ai/train/)
DEFAULT_PROMPT_FILE = HW_DIR / "results" / "train" / "prompt.md"
FORBIDDEN_SPLIT = "test"


# --------------------------------------------------------------------------- small helpers
def utc_now_iso_ms() -> str:
    """UTC ISO 8601 with milliseconds and a Z, e.g. 2026-12-20T08:15:30.123Z."""
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def iso_ms(ts: float) -> str:
    return _dt.datetime.fromtimestamp(ts, _dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def parse_utc(s: str) -> float:
    """Parse an ISO 8601 UTC string (with or without Z / fraction) or epoch seconds."""
    s = s.strip()
    try:
        return float(s)
    except ValueError:
        pass
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    d = _dt.datetime.fromisoformat(s)
    if d.tzinfo is None:
        d = d.replace(tzinfo=_dt.timezone.utc)
    return d.timestamp()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: str | os.PathLike, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def preprocess(raw: str) -> str:
    """RECIPE §1: keep the first 500 code points (PROBLEM §2) then trim (ASM-04).

    The same function is used for training rows, validation rows, hidden-eval files and serving.
    """
    return (raw or "")[:MAX_CHARS].strip()


# --------------------------------------------------------------------------- data selection
def select_rows(split_size: int, n: int, seed: int = SEED) -> list[int]:
    """PROBLEM §2: sorted(random.Random(SEED).sample(range(split_size), n)) (0-based rows)."""
    return sorted(random.Random(seed).sample(range(split_size), n))


def row_id(split: str, row: int) -> str:
    """id used in split.json / val_predictions.jsonl: the source row number is part of the id."""
    return f"train-{row:05d}" if split == "train" else f"val-{row:04d}"


def load_split(path: str | os.PathLike) -> list[dict]:
    """Load one split of pythainlp/wisesight_sentiment in source order -> [{texts, category}].

    Accepts what a Modal volume may hold: a ``datasets.save_to_disk`` folder, a folder (or file) of
    parquet / arrow / jsonl / json / csv. Row order is kept exactly (row numbers start at 0).
    Refuses anything whose path names the forbidden ``test`` split.
    """
    p = Path(path)
    parts = [x.lower() for x in p.parts]
    if FORBIDDEN_SPLIT in parts or p.name.lower().startswith(FORBIDDEN_SPLIT):
        raise SystemExit(f"refusing to read the forbidden '{FORBIDDEN_SPLIT}' split: {p}")
    if p.is_dir() and ((p / "dataset_info.json").exists() or (p / "state.json").exists()):
        import datasets  # lazy: only needed for save_to_disk folders
        ds = datasets.load_from_disk(str(p))
        if isinstance(ds, datasets.DatasetDict):
            raise SystemExit(f"{p} is a DatasetDict; point at one split folder")
        return [{"texts": r["texts"], "category": int(r["category"])} for r in ds]
    files = [p] if p.is_file() else []
    if p.is_dir():
        for ext in ("parquet", "arrow", "jsonl", "json", "csv"):
            files = sorted(glob.glob(str(p / f"*.{ext}")))
            if files:
                break
    if not files:
        raise SystemExit(f"no dataset files found in {p}")
    rows: list[dict] = []
    for f in files:
        ext = f.rsplit(".", 1)[-1].lower()
        if ext == "parquet":
            import pyarrow.parquet as pq
            t = pq.read_table(f, columns=["texts", "category"])
            rows += [{"texts": a, "category": int(b)} for a, b in
                     zip(t.column("texts").to_pylist(), t.column("category").to_pylist())]
        elif ext == "arrow":
            import pyarrow as pa
            with pa.memory_map(f) as src:
                try:
                    t = pa.ipc.open_stream(src).read_all()
                except pa.ArrowInvalid:
                    t = pa.ipc.open_file(src).read_all()
            rows += [{"texts": a, "category": int(b)} for a, b in
                     zip(t.column("texts").to_pylist(), t.column("category").to_pylist())]
        elif ext == "jsonl":
            with open(f, encoding="utf-8") as fh:
                for line in fh:
                    if line.strip():
                        r = json.loads(line)
                        rows.append({"texts": r["texts"], "category": int(r["category"])})
        elif ext == "json":
            data = json.load(open(f, encoding="utf-8"))
            if isinstance(data, dict):  # column-oriented
                data = [{"texts": a, "category": b} for a, b in zip(data["texts"], data["category"])]
            rows += [{"texts": r["texts"], "category": int(r["category"])} for r in data]
        else:  # csv
            with open(f, encoding="utf-8", newline="") as fh:
                rows += [{"texts": r["texts"], "category": int(r["category"])} for r in csv.DictReader(fh)]
    return rows


def class_counts(labels: Iterable[str]) -> dict[str, int]:
    out = {lab: 0 for lab in LABELS}
    for lab in labels:
        out[lab] = out.get(lab, 0) + 1
    return out


# --------------------------------------------------------------------------- prompt
_FENCE_RE = re.compile(r"^## System prompt\s*$.*?^```text\n(.*?)\n```", re.S | re.M)


def load_prompt(prompt_file: str | os.PathLike | None = None) -> tuple[str, str]:
    """Return (system_prompt, sha256 of the system prompt) from results/train/prompt.md.

    The system prompt is the ```text block under the heading "## System prompt".
    """
    path = Path(prompt_file or os.environ.get("VOC_PROMPT_FILE") or DEFAULT_PROMPT_FILE)
    md = path.read_text(encoding="utf-8")
    m = _FENCE_RE.search(md)
    if not m:
        raise SystemExit(f"{path}: no ```text block under '## System prompt'")
    system = m.group(1)
    if not system.strip() or system != system.strip():
        raise SystemExit(f"{path}: system prompt is empty or has leading/trailing whitespace")
    return system, sha256_text(system)


def build_messages(text: str, system_prompt: str) -> list[dict]:
    """Chat messages sent by training, eval, loadgen and the web Dispatcher (DESIGN §2.2)."""
    return [{"role": "system", "content": system_prompt},
            {"role": "user", "content": text}]


def target_text(label: str) -> str:
    """Exact assistant answer the model is trained to produce (PROBLEM §4)."""
    assert label in LABELS, label
    return json.dumps({"label": label}, ensure_ascii=False)  # {"label": "neg"}


def chat_request(model: str, text: str, system_prompt: str, stream: bool = False) -> dict:
    """OpenAI chat body (DESIGN §2.2) · temperature 0 · max_tokens 16 · logprobs top-1."""
    body = {
        "model": model,
        "messages": build_messages(text, system_prompt),
        "temperature": 0,
        "max_tokens": MAX_TOKENS,
        "logprobs": True,
        "top_logprobs": 1,
        "stream": stream,
    }
    if stream:
        body["stream_options"] = {"include_usage": True}
    return body


# --------------------------------------------------------------------------- answer parsing (DESIGN §2.4)
_VALUE_RE = re.compile(r'"label"\s*:\s*"([^"]*)"')


def first_json_object(text: str) -> str | None:
    """The first balanced {...} in text (quotes and escapes respected)."""
    start = text.find("{")
    while start != -1:
        depth, in_str, esc = 0, False, False
        for i in range(start, len(text)):
            ch = text[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
            elif ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return text[start:i + 1]
        start = text.find("{", start + 1)
    return None


def parse_label(text: str) -> tuple[str | None, str | None]:
    """Steps 1-3 of DESIGN §2.4 -> (label or None, error or None). Label is trimmed + lower-cased."""
    t = (text or "").strip()
    try:
        obj = json.loads(t)
    except (json.JSONDecodeError, ValueError):
        frag = first_json_object(t)
        if frag is None:
            return None, "parse: no JSON object in model output"
        try:
            obj = json.loads(frag)
        except (json.JSONDecodeError, ValueError):
            return None, "parse: invalid JSON in model output"
    if not isinstance(obj, dict) or not isinstance(obj.get("label"), str):
        return None, "parse: JSON has no string 'label'"
    return obj["label"].strip().lower(), None


def conf_pct_from_logprobs(logprobs: Sequence[float]) -> int:
    """Rule of the common spec: floor(exp(sum logprob) * 100) · +1e-9 as in ASM-05 · clamp 0..100."""
    return max(0, min(100, math.floor(math.exp(sum(logprobs)) * 100 + 1e-9)))


def label_value_tokens(content: Sequence[dict]) -> list[dict]:
    """Step 4 of DESIGN §2.4: the tokens whose character span overlaps the value of "label"."""
    spans, pos = [], 0
    for tok in content:
        s = tok.get("token") or ""
        spans.append((pos, pos + len(s)))
        pos += len(s)
    joined = "".join((tok.get("token") or "") for tok in content)
    m = _VALUE_RE.search(joined)
    if not m:
        return []
    a, b = m.span(1)
    if a == b:  # empty value: take the token right after the opening quote
        b = a + 1
    return [{"token": tok.get("token"), "logprob": float(tok.get("logprob"))}
            for tok, (s, e) in zip(content, spans) if s < b and e > a]


def parse_chat_response(body: dict) -> tuple[dict, dict | None, str | None]:
    """OpenAI chat.completion body -> (raw, answer, error) per HOMEWORK schema (track B) + DESIGN §2.4.

    raw    = {"text", "logprobs": [{token, logprob}] of the label value, "completion_tokens"}
    answer = {"label", "conf_pct"} or None
    """
    choice = (body.get("choices") or [{}])[0]
    text = ((choice.get("message") or {}).get("content")) or ""
    content = ((choice.get("logprobs") or {}).get("content")) or []
    usage = body.get("usage") or {}
    value_tokens = label_value_tokens(content)
    raw = {"text": text, "logprobs": value_tokens, "completion_tokens": usage.get("completion_tokens")}
    label, err = parse_label(text)
    if err:
        return raw, None, err
    if not content:
        return raw, None, "logprobs: response has no logprobs"
    if not value_tokens:
        return raw, None, "logprobs: no token covers the label value"
    return raw, {"label": label, "conf_pct": conf_pct_from_logprobs([t["logprob"] for t in value_tokens])}, None


def recompute_answer(raw: dict) -> dict | None:
    """What a checker recomputes from raw only (K9): label from raw.text, conf from raw.logprobs."""
    label, err = parse_label(raw.get("text") or "")
    lps = raw.get("logprobs") or []
    if err or not lps:
        return None
    return {"label": label, "conf_pct": conf_pct_from_logprobs([t["logprob"] for t in lps])}


# --------------------------------------------------------------------------- metrics (PROBLEM §6)
def round_half_up(x: float, nd: int) -> float:
    from decimal import Decimal, ROUND_HALF_UP
    return float(Decimal(repr(x)).quantize(Decimal(1).scaleb(-nd), rounding=ROUND_HALF_UP))


def metrics(truth: Sequence[str], pred: Sequence[str | None]) -> dict:
    """macro_f1 over the classes present in the truth · recall_neg · accuracy_pct.

    A prediction that is None or not one of the 4 labels is wrong: FN of its true class, FP of none.
    Returns unrounded values plus the rounded ones of PROBLEM §6 (3 · 3 · 1 decimals).
    """
    assert len(truth) == len(pred)
    present = [c for c in LABELS if c in set(truth)]
    per = {}
    for c in present:
        tp = sum(1 for t, p in zip(truth, pred) if t == c and p == c)
        fp = sum(1 for t, p in zip(truth, pred) if t != c and p == c)
        fn = sum(1 for t, p in zip(truth, pred) if t == c and p != c)
        f1 = (2 * tp) / (2 * tp + fp + fn) if (2 * tp + fp + fn) else 0.0
        per[c] = {"tp": tp, "fp": fp, "fn": fn, "support": tp + fn, "f1": f1}
    macro = sum(v["f1"] for v in per.values()) / len(per) if per else 0.0
    n_neg = sum(1 for t in truth if t == "neg")
    rec_neg = per["neg"]["tp"] / n_neg if n_neg else 0.0
    correct = sum(1 for t, p in zip(truth, pred) if t == p)
    acc = 100.0 * correct / len(truth) if truth else 0.0
    invalid = sum(1 for p in pred if p not in LABELS)
    return {
        "n": len(truth), "correct": correct, "invalid": invalid,
        "macro_f1_raw": macro, "recall_neg_raw": rec_neg, "accuracy_pct_raw": acc,
        "macro_f1": round_half_up(macro, 3), "recall_neg": round_half_up(rec_neg, 3),
        "accuracy_pct": round_half_up(acc, 1), "per_class": per,
    }


def hidden_order(ids: Iterable[str], nonce: str = NONCE) -> list[str]:
    """ORDER of the common spec: ids sorted by sha256(f"{NONCE}:{id}")."""
    return sorted(ids, key=lambda i: hashlib.sha256(f"{nonce}:{i}".encode()).hexdigest())
