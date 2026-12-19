#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
RESULTS_ROOT="${VOC_RESULTS_ROOT:-${ROOT_DIR}/results}"
TRAIN_DIR="${VOC_TRAIN_DIR:-${RESULTS_ROOT}/train}"
SERVING_DIR="${VOC_SERVING_DIR:-${RESULTS_ROOT}/serving}"
TEMPLATE="${VOC_NGINX_TEMPLATE:-$(dirname "${BASH_SOURCE[0]}")/nginx.conf.template}"
BASE_MODEL="${BASE_MODEL:-Qwen/Qwen3-4B-Instruct-2507}"
STUDENT_TAG="${STUDENT_TAG:-hw-15b-msa8j5}"
UPSTREAM_0="${UPSTREAM_0:-127.0.0.1:8001}"
UPSTREAM_1="${UPSTREAM_1:-127.0.0.1:8002}"
NGINX_LOG_DIR="${NGINX_LOG_DIR:-${SERVING_DIR}}"
AI_API_KEY="${AI_API_KEY:-}"
ADAPTER_ARCHIVE="${ADAPTER_ARCHIVE:-${TRAIN_DIR}/weights/adapter.tar.gz}"
ADAPTER_DIR="${ADAPTER_DIR:-${TRAIN_DIR}/weights/adapter}"
NGINX_BIN="${NGINX_BIN:-nginx}"
VLLM_BIN="${VLLM_BIN:-vllm}"
MAX_NUM_SEQS="${MAX_NUM_SEQS:-64}"
GPU_MEMORY_UTILIZATION="${GPU_MEMORY_UTILIZATION:-0.88}"
VLLM_HTTP_TIMEOUT_KEEP_ALIVE="${VLLM_HTTP_TIMEOUT_KEEP_ALIVE:-75}"

die() { printf 'serve: %s\n' "$*" >&2; exit 1; }

if [[ "${1:-}" == "--smoke" ]]; then
    python3 - "$TEMPLATE" "$VLLM_HTTP_TIMEOUT_KEEP_ALIVE" <<'PY'
from pathlib import Path
import re
import sys

text = Path(sys.argv[1]).read_text(encoding="utf-8")
required = [
    'least_conn;', '"Bearer ${AI_API_KEY}" 1;', 'add_header X-Request-Id $request_id always;',
    'add_header X-Upstream $upstream_addr always;', 'proxy_buffering off;',
    'proxy_connect_timeout 2s;', 'proxy_next_upstream error timeout http_502 http_503 http_504 non_idempotent;',
    'server ${UPSTREAM_0} max_fails=1 fail_timeout=30s;',
    'server ${UPSTREAM_1} max_fails=1 fail_timeout=30s;',
    'keepalive_timeout 4s;',
]
missing = [part for part in required if part not in text]
if missing:
    raise SystemExit("NGINX template smoke failed; missing: " + ", ".join(missing))
if "http_500" in text:
    raise SystemExit("NGINX template must not retry HTTP 500")
match = re.search(r"^\s*keepalive_timeout\s+(\d+(?:\.\d+)?)([smh]?)\s*;", text, re.MULTILINE)
if not match:
    raise SystemExit("NGINX template must set upstream keepalive_timeout")
nginx_seconds = float(match.group(1)) * {"": 1, "s": 1, "m": 60, "h": 3600}[match.group(2)]
if nginx_seconds >= int(sys.argv[2]):
    raise SystemExit("NGINX keepalive_timeout must be shorter than vLLM HTTP keep-alive")
print("CPU smoke: PASS (NGINX API contract, auth, upstreams, failover, SSE buffering)")
PY
    exit 0
fi

[[ -n "$AI_API_KEY" ]] || die 'AI_API_KEY must be injected from a secret'
[[ "$AI_API_KEY" =~ ^[A-Za-z0-9._~-]+$ ]] || die 'AI_API_KEY contains characters unsafe for the NGINX map template'
[[ -f "$ADAPTER_ARCHIVE" ]] || die "adapter archive not found: $ADAPTER_ARCHIVE"
[[ -f "$TEMPLATE" ]] || die "NGINX template not found: $TEMPLATE"
[[ "$UPSTREAM_0" == 127.0.0.1:* && "$UPSTREAM_1" == 127.0.0.1:* ]] || die 'GPU upstreams must use loopback addresses'
mkdir -p "$SERVING_DIR" "$NGINX_LOG_DIR" "$ADAPTER_DIR"
export VLLM_HTTP_TIMEOUT_KEEP_ALIVE

if [[ ! -f "$ADAPTER_DIR/adapter_config.json" || ! -f "$ADAPTER_DIR/adapter_model.safetensors" ]]; then
    tar -xzf "$ADAPTER_ARCHIVE" -C "$ADAPTER_DIR"
fi
[[ -f "$ADAPTER_DIR/adapter_config.json" && -f "$ADAPTER_DIR/adapter_model.safetensors" ]] || die 'adapter archive is incomplete'

export STUDENT_TAG UPSTREAM_0 UPSTREAM_1 NGINX_LOG_DIR AI_API_KEY
CONFIG_OUT="${SERVING_DIR}/nginx.conf"
RUNTIME_CONFIG="/tmp/voc-nginx-runtime.conf"
python3 - "$TEMPLATE" "$RUNTIME_CONFIG" "$CONFIG_OUT" <<'PY'
from pathlib import Path
import os
import sys

template, runtime, artifact = map(Path, sys.argv[1:])
text = template.read_text(encoding="utf-8")
values = {name: os.environ[name] for name in
          ("STUDENT_TAG", "UPSTREAM_0", "UPSTREAM_1", "NGINX_LOG_DIR", "AI_API_KEY")}
for name, value in values.items():
    text = text.replace("${" + name + "}", value)
runtime.write_text(text, encoding="utf-8")
artifact.write_text(text.replace('"Bearer ' + values["AI_API_KEY"] + '"',
                                 '"Bearer YOUR_API_KEY"'), encoding="utf-8")
PY
unset AI_API_KEY
"$NGINX_BIN" -t -c "$RUNTIME_CONFIG"

if [[ -z "${SKIP_VLLM_START:-}" ]]; then
    command -v "$VLLM_BIN" >/dev/null 2>&1 || die 'vllm executable not found'
    CUDA_VISIBLE_DEVICES=0 "$VLLM_BIN" serve "$BASE_MODEL" --host 127.0.0.1 --port 8001 \
        --served-model-name "$BASE_MODEL" --dtype bfloat16 \
        --enable-lora --lora-modules "voc-lora=${ADAPTER_DIR}" --max-lora-rank 16 \
        --max-model-len 1024 --max-num-seqs "$MAX_NUM_SEQS" \
        --gpu-memory-utilization "$GPU_MEMORY_UTILIZATION" \
        >"${SERVING_DIR}/vllm-gpu0.log" 2>&1 &
    VLLM0_PID=$!
    CUDA_VISIBLE_DEVICES=1 "$VLLM_BIN" serve "$BASE_MODEL" --host 127.0.0.1 --port 8002 \
        --served-model-name "$BASE_MODEL" --dtype bfloat16 \
        --enable-lora --lora-modules "voc-lora=${ADAPTER_DIR}" --max-lora-rank 16 \
        --max-model-len 1024 --max-num-seqs "$MAX_NUM_SEQS" \
        --gpu-memory-utilization "$GPU_MEMORY_UTILIZATION" \
        >"${SERVING_DIR}/vllm-gpu1.log" 2>&1 &
    VLLM1_PID=$!
else
    VLLM0_PID=""
    VLLM1_PID=""
fi

cleanup() {
    [[ -z "${VLLM0_PID:-}" ]] || kill "$VLLM0_PID" 2>/dev/null || true
    [[ -z "${VLLM1_PID:-}" ]] || kill "$VLLM1_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

if [[ -z "${SKIP_VLLM_START:-}" ]]; then
    ready=0
    for _ in $(seq 1 240); do
        ok0=0; ok1=0
        curl -fsS http://127.0.0.1:8001/v1/models >/dev/null 2>&1 && ok0=1 || true
        curl -fsS http://127.0.0.1:8002/v1/models >/dev/null 2>&1 && ok1=1 || true
        if [[ $ok0 == 1 && $ok1 == 1 ]]; then ready=1; break; fi
        kill -0 "$VLLM0_PID" 2>/dev/null || die 'vLLM GPU 0 exited before becoming ready'
        kill -0 "$VLLM1_PID" 2>/dev/null || die 'vLLM GPU 1 exited before becoming ready'
        sleep 5
    done
    [[ $ready == 1 ]] || die 'vLLM replicas were not ready within 20 minutes'
fi

"$NGINX_BIN" -g 'daemon off;' -c "$RUNTIME_CONFIG" &
NGINX_PID=$!
nginx_ready=0
for _ in $(seq 1 60); do
    if curl -fsS http://127.0.0.1:8080/nginx-health >/dev/null 2>&1; then nginx_ready=1; break; fi
    kill -0 "$NGINX_PID" 2>/dev/null || die 'NGINX exited before becoming ready'
    sleep 1
done
[[ $nginx_ready == 1 ]] || die 'NGINX health check failed'
printf 'NGINX ready on :8080; upstreams 127.0.0.1:8001,127.0.0.1:8002\n'
wait "$NGINX_PID"
