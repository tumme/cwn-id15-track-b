#!/usr/bin/env python3
"""
Track B: Hidden Eval Evaluator (hw_checker K7, K8, K9 compliant).
- Sends 1 request per item in ORDER (concurrency=4) to http://127.0.0.1:8080/v1/chat/completions.
- Requests logprobs=True, top_logprobs=1, temperature=0.
- Computes conf_pct = floor(exp(sum(logprob)) * 100) from real token logprobs.
"""
import argparse
import base64
import csv
import hashlib
import json
import math
import re
import os
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def compute_order(nonce: str, ids: list[str]) -> list[str]:
    return sorted(ids, key=lambda i: hashlib.sha256(f"{nonce}:{i}".encode()).hexdigest())


def label_tokens(lps):
    """the tokens that spell the value of "label" (README: raw.logprobs holds only these, in order)"""
    text, spans = "", []
    for t in lps:
        spans.append((len(text), len(text) + len(t["token"]), t))
        text += t["token"]
    m = re.search(r'"label"\s*:\s*"([^"]*)"', text)
    if not m:
        return []
    a, b = m.span(1)
    return [t for (x, y, t) in spans if x < b and y > a]


def label_conf_pct(lps):
    """floor(exp(sum logprob of the label-value tokens) * 100); same rule as web/lib/dispatcher.ts"""
    if not lps:
        return 0
    return max(0, min(100, int(math.floor(math.exp(sum(t["logprob"] for t in lps)) * 100))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nonce", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--model", required=True, choices=["baseline", "trained"])
    ap.add_argument("--vllm-model", required=True, help="vLLM model name (base model or 'trained')")
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--input-type", choices=["text", "image"], default="text")
    ap.add_argument("--system-prompt", default="Answer strictly in valid JSON.")
    ap.add_argument("--max-tokens", type=int, default=128)
    ap.add_argument("--out", required=True)
    ap.add_argument("--url", default="http://127.0.0.1:8080/v1/chat/completions")
    ap.add_argument("--api-key", default=os.environ.get("AI_API_KEY", "mock-dev-key"))
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--append", action="store_true", help="append (val_predictions holds baseline + trained)")
    args = ap.parse_args()

    with open(args.manifest) as f:
        rows = list(csv.DictReader(f))
    ids = [r["id"] for r in rows]
    truth = {r["id"]: r["truth"] for r in rows if r.get("truth")}  # validation manifests carry the gold label
    ordered = compute_order(args.nonce, ids)

    def build_messages(item_id: str) -> list[dict]:
        for ext in ["", ".txt", ".jpg", ".jpeg", ".png"]:
            p = os.path.join(args.input_dir, item_id + ext)
            if os.path.isfile(p):
                if args.input_type == "text":
                    txt = open(p, encoding="utf-8").read().strip()
                    return [
                        {"role": "system", "content": args.system_prompt},
                        {"role": "user", "content": txt},
                    ]
                b64 = base64.b64encode(open(p, "rb").read()).decode()
                mime = "image/png" if p.lower().endswith(".png") else "image/jpeg"
                return [
                    {"role": "system", "content": args.system_prompt},
                    {
                        "role": "user",
                        "content": [
                            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
                            {"type": "text", "text": "Extract and respond in strict JSON."},
                        ],
                    },
                ]
        raise FileNotFoundError(f"Input not found for id={item_id}")

    def eval_one(item_id: str) -> dict:
        t_send = utc_now()
        try:
            payload = json.dumps({
                "model": args.vllm_model,
                "messages": build_messages(item_id),
                "temperature": 0,
                "max_tokens": args.max_tokens,
                "logprobs": True,
                "top_logprobs": 1,
            }).encode()
            req = urllib.request.Request(
                args.url, data=payload,
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {args.api_key}"},
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                t_recv = utc_now()
                data = json.loads(resp.read().decode())
                ch = data["choices"][0]
                text = ch["message"]["content"]
                lp_content = (ch.get("logprobs") or {}).get("content") or []
                lps = label_tokens([{"token": t["token"], "logprob": float(t["logprob"])} for t in lp_content])
                comp_toks = (data.get("usage") or {}).get("completion_tokens", len(lps))
                try:
                    answer = json.loads(text)
                    err = None
                except Exception as pe:
                    answer = None
                    err = f"json parse error: {pe}"
                if isinstance(answer, dict) and lps:
                    answer["conf_pct"] = label_conf_pct(lps)
                return {
                    "tag": args.tag, "id": item_id, "model": args.model,
                    "request_id": resp.headers.get("X-Request-Id"),
                    "x_upstream": resp.headers.get("X-Upstream"),
                    "t_send": t_send, "t_recv": t_recv, "status": resp.status,
                    "raw": {"text": text, "logprobs": lps, "completion_tokens": comp_toks},
                    "answer": answer, "error": err,
                }
        except urllib.error.HTTPError as e:
            return {
                "tag": args.tag, "id": item_id, "model": args.model,
                "request_id": e.headers.get("X-Request-Id") if e.headers else None,
                "x_upstream": e.headers.get("X-Upstream") if e.headers else None,
                "t_send": t_send, "t_recv": utc_now(), "status": e.code,
                "raw": None, "answer": None, "error": f"HTTP {e.code}",
            }
        except Exception as e:
            return {
                "tag": args.tag, "id": item_id, "model": args.model,
                "request_id": None, "x_upstream": None,
                "t_send": t_send, "t_recv": utc_now(), "status": 0,
                "raw": None, "answer": None, "error": str(e),
            }

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with ThreadPoolExecutor(max_workers=args.concurrency) as ex, open(args.out, "a" if args.append else "w") as out_f:
        for rec in ex.map(eval_one, ordered):
            if truth:
                rec["truth"] = truth[rec["id"]]
            out_f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            out_f.flush()
    print(f"Wrote {len(ordered)} Track B predictions to {args.out}")


if __name__ == "__main__":
    main()
