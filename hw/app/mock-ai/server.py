#!/usr/bin/env python3
"""Small OpenAI-compatible deterministic mock for the VoiceOfCustomer app."""
import json
import math
import os
import re
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PREFIX = re.compile(r"^\[\[([^:\]]*):(\d{1,3})\]\]")
LABELS = {"pos", "neu", "neg", "q"}


def make_completion(content):
    text = content.strip()
    label, confidence = "neu", 90
    match = PREFIX.match(text)
    if match:
        label, confidence = match.group(1), min(100, int(match.group(2)))
    answer = json.dumps({"label": label}, ensure_ascii=False)
    lp = 0.0 if confidence >= 100 else math.log((confidence + 0.5) / 100.0)
    # Keep the token stream aligned with the JSON content so the web can locate
    # the label value's token and derive confidence from that token alone.
    token_logprobs = [
        {"token": "{\"", "logprob": 0.0},
        {"token": "label", "logprob": 0.0},
        {"token": "\": \"", "logprob": 0.0},
        {"token": label, "logprob": lp},
        {"token": "\"}", "logprob": 0.0},
    ]
    for token_entry in token_logprobs:
        token_entry["top_logprobs"] = [{"token": token_entry["token"], "logprob": token_entry["logprob"]}]
    return {
        "id": "chatcmpl-" + uuid.uuid4().hex[:12],
        "object": "chat.completion", "model": "voc-lora",
        "choices": [{"index": 0, "message": {"role": "assistant", "content": answer},
                     "logprobs": {"content": token_logprobs},
                     "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
    }


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args), flush=True)

    def send_json(self, status, value):
        data = json.dumps(value, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/health", "/v1/models"):
            self.send_json(200, {"object": "list", "data": []} if self.path == "/v1/models" else {"status": "ok"})
        else:
            self.send_json(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            return self.send_json(404, {"error": "not found"})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
            messages = body.get("messages", [])
            content = str(messages[-1].get("content", "")).strip() if messages else ""
        except Exception:
            return self.send_json(400, {"error": "invalid request"})
        if "poison" in content:
            time.sleep(max(0, int(os.getenv("MOCK_DELAY_MS", "200"))) / 1000)
            return self.send_json(500, {"error": "poison"})
        if "fail2" in content and int(self.headers.get("X-Item-Attempt", "1")) <= 2:
            time.sleep(max(0, int(os.getenv("MOCK_DELAY_MS", "200"))) / 1000)
            return self.send_json(500, {"error": "fail2"})
        time.sleep(max(0, int(os.getenv("MOCK_DELAY_MS", "200"))) / 1000)
        result = make_completion(content)
        if not body.get("stream"):
            return self.send_json(200, result)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        choice = result["choices"][0]
        chunks = [
            {"id": result["id"], "object": "chat.completion.chunk", "model": result["model"], "choices": [{"index": 0, "delta": {"role": "assistant"}, "finish_reason": None}]},
            {"id": result["id"], "object": "chat.completion.chunk", "model": result["model"], "choices": [{"index": 0, "delta": {"content": choice["message"]["content"]}, "finish_reason": None}]},
            {"id": result["id"], "object": "chat.completion.chunk", "model": result["model"], "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}], "usage": result["usage"]},
        ]
        try:
            for chunk in chunks:
                self.wfile.write(("data: " + json.dumps(chunk, ensure_ascii=False) + "\n\n").encode())
                self.wfile.flush()
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass


if __name__ == "__main__":
    port = int(os.getenv("MOCK_PORT", "8001"))
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
