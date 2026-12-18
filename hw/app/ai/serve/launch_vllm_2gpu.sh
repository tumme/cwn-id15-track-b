#!/usr/bin/env bash
# Launch Track B vLLM replicas on 2 GPUs (GPU 0: 8001, GPU 1: 8002)
# Usage:
#   BASE_MODEL=Qwen/Qwen3-4B-Instruct-2507 ADAPTER_DIR=~/hw/results/train/adapter_out ./launch_vllm_2gpu.sh c3
set -euo pipefail
MODE="${1:-c3}"
BASE_MODEL="${BASE_MODEL:-Qwen/Qwen3-4B-Instruct-2507}"
ADAPTER_DIR="${ADAPTER_DIR:-}"
GPU_UTIL="${GPU_UTIL:-0.88}"
MAX_SEQS="${MAX_SEQS:-256}"
MAX_MODEL_LEN="${MAX_MODEL_LEN:-2048}"

pkill -f "vllm.entrypoints.openai.api_server" || true
sleep 2

LORA_ARGS=""
if [ -n "$ADAPTER_DIR" ] && [ -d "$ADAPTER_DIR" ]; then
  LORA_ARGS="--enable-lora --lora-modules trained=${ADAPTER_DIR}"
fi

if [ "$MODE" = "c1" ]; then
  CUDA_VISIBLE_DEVICES=0 nohup python3 -m vllm.entrypoints.openai.api_server \
    --model "$BASE_MODEL" --host 127.0.0.1 --port 8001 --dtype bfloat16 \
    --max-model-len "$MAX_MODEL_LEN" --max-num-seqs 1 --gpu-memory-utilization "$GPU_UTIL" $LORA_ARGS \
    > /tmp/vllm_8001.log 2>&1 &
elif [ "$MODE" = "c2" ]; then
  CUDA_VISIBLE_DEVICES=0 nohup python3 -m vllm.entrypoints.openai.api_server \
    --model "$BASE_MODEL" --host 127.0.0.1 --port 8001 --dtype bfloat16 \
    --max-model-len "$MAX_MODEL_LEN" --max-num-seqs "$MAX_SEQS" --gpu-memory-utilization "$GPU_UTIL" $LORA_ARGS \
    > /tmp/vllm_8001.log 2>&1 &
else
  CUDA_VISIBLE_DEVICES=0 nohup python3 -m vllm.entrypoints.openai.api_server \
    --model "$BASE_MODEL" --host 127.0.0.1 --port 8001 --dtype bfloat16 \
    --max-model-len "$MAX_MODEL_LEN" --max-num-seqs "$MAX_SEQS" --gpu-memory-utilization "$GPU_UTIL" $LORA_ARGS \
    > /tmp/vllm_8001.log 2>&1 &
  CUDA_VISIBLE_DEVICES=1 nohup python3 -m vllm.entrypoints.openai.api_server \
    --model "$BASE_MODEL" --host 127.0.0.1 --port 8002 --dtype bfloat16 \
    --max-model-len "$MAX_MODEL_LEN" --max-num-seqs "$MAX_SEQS" --gpu-memory-utilization "$GPU_UTIL" $LORA_ARGS \
    > /tmp/vllm_8002.log 2>&1 &
fi

echo "Started Track B vLLM in mode=$MODE (BASE_MODEL=$BASE_MODEL)"
