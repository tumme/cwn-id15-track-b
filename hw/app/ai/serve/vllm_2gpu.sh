#!/usr/bin/env bash
# Production 2-GPU vLLM Serving for VoiceOfCustomer (Qwen3-4B-Instruct-2507 + LoRA + Structured JSON)
set -euo pipefail
MODEL="${MODEL:-Qwen/Qwen3-4B-Instruct-2507}"
ADAPTER_DIR="${ADAPTER_DIR:-/results/voc_t0/weights/adapter}"

CUDA_VISIBLE_DEVICES=0 vllm serve "$MODEL" \
  --port 8001 --dtype bfloat16 --max-model-len 2048 \
  --enable-lora --lora-modules voc-lora="$ADAPTER_DIR" \
  --gpu-memory-utilization 0.88 &

CUDA_VISIBLE_DEVICES=1 vllm serve "$MODEL" \
  --port 8002 --dtype bfloat16 --max-model-len 2048 \
  --enable-lora --lora-modules voc-lora="$ADAPTER_DIR" \
  --gpu-memory-utilization 0.88 &

echo "[vLLM] Launched 2 GPU replicas (:8001, :8002) with LoRA adapter: $ADAPTER_DIR"
wait
