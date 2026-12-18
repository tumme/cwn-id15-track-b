"""Track B GPU serving on Modal (2x NVIDIA L4): NGINX :8080 -> 2 vLLM replicas (8001 GPU0, 8002 GPU1).

Reuses launch_vllm_2gpu.sh + nginx.conf; writes serving logs to hw-results/voc_serving
so it does not overwrite Track A's hw-results/serving directory.

Setup (once):
    modal secret create hw-api-key AI_API_KEY=<real key>
Deploy:
    modal deploy hw/app/ai/serve/modal_app.py
    # env overrides: MODEL_NAME=voc_t0 SERVE_MODE=c3 MAX_SEQS=256 MAX_MODEL_LEN=2048 modal deploy ...
Then in hw/app/.env:
    AI_MODE=gpu
    AI_BASE_URL=https://<workspace>--cwn-id15-track-b-serve-serve.modal.run
    AI_API_KEY=<same real key>
    MODAL_TASK_ID=<container id from `modal container list`>
Fetch logs:
    modal volume get hw-results voc_serving ./hw/results/
Stop (billing!):
    modal app stop cwn-id15-track-b-serve
"""
import os

import modal

SERVE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_NAME = os.environ.get("MODEL_NAME", "voc_t0")
BASE_MODEL = os.environ.get("BASE_MODEL", "Qwen/Qwen3-4B-Instruct-2507")
SERVE_MODE = os.environ.get("SERVE_MODE", "c3")  # c1 / c2 / c3
MAX_SEQS = os.environ.get("MAX_SEQS", "256")
MAX_MODEL_LEN = os.environ.get("MAX_MODEL_LEN", "2048")
GPU_UTIL = os.environ.get("GPU_UTIL", "0.88")
WORKER_PORTS = {"c1": [8001], "c2": [8001]}.get(SERVE_MODE, [8001, 8002])

image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("nginx", "procps")
    .pip_install("vllm", "huggingface_hub")
    .env(
        {
            "MODEL_NAME": MODEL_NAME,
            "BASE_MODEL": BASE_MODEL,
            "SERVE_MODE": SERVE_MODE,
            "MAX_SEQS": MAX_SEQS,
            "MAX_MODEL_LEN": MAX_MODEL_LEN,
            "GPU_UTIL": GPU_UTIL,
        }
    )
    .add_local_dir(SERVE_DIR, "/root/serve")
)

results_vol = modal.Volume.from_name("hw-results", create_if_missing=True)
hf_cache = modal.Volume.from_name("hf-cache", create_if_missing=True)
app = modal.App("cwn-id15-track-b-serve", image=image)


@app.function(
    gpu="L4:2",
    volumes={"/results": results_vol, "/root/.cache/huggingface": hf_cache},
    secrets=[modal.Secret.from_name("hw-api-key")],
    min_containers=1,
    max_containers=1,
    timeout=24 * 60 * 60,
)
@modal.concurrent(max_inputs=1000)
@modal.web_server(8080, startup_timeout=900)
def serve():
    import subprocess
    import time
    import urllib.request

    # Isolate Track B serving logs from Track A's /results/serving
    os.makedirs("/results/voc_serving", exist_ok=True)
    os.makedirs("/root/hw/results", exist_ok=True)
    link_path = "/root/hw/results/serving"
    if os.path.islink(link_path) or os.path.exists(link_path):
        os.unlink(link_path)
    os.symlink("/results/voc_serving", link_path)

    adapter_dir = f"/results/{MODEL_NAME}/weights/adapter"
    if not os.path.isdir(adapter_dir):
        raise RuntimeError(f"adapter not found: {adapter_dir} (run modal_train.py first or set MODEL_NAME)")

    subprocess.run(
        ["bash", "/root/serve/launch_vllm_2gpu.sh", SERVE_MODE],
        check=True,
        env={
            **os.environ,
            "BASE_MODEL": BASE_MODEL,
            "ADAPTER_DIR": adapter_dir,
            "MAX_SEQS": MAX_SEQS,
            "MAX_MODEL_LEN": MAX_MODEL_LEN,
            "GPU_UTIL": GPU_UTIL,
        },
    )

    deadline = time.time() + 840
    pending = set(WORKER_PORTS)
    while pending:
        if time.time() > deadline:
            raise RuntimeError(f"vLLM workers not healthy: {sorted(pending)} (see /tmp/vllm_<port>.log)")
        for p in list(pending):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{p}/health", timeout=2)
                pending.discard(p)
            except OSError:
                pass
        time.sleep(3)

    with open("/root/serve/nginx.conf") as f:
        conf = f.read().replace("YOUR_API_KEY", os.environ["AI_API_KEY"])
    if SERVE_MODE != "c3":
        conf = "\n".join(l for l in conf.splitlines() if "server 127.0.0.1:800" not in l or ":8001 " in l)
    with open("/tmp/nginx.conf", "w") as f:
        f.write(conf)
    subprocess.run(["nginx", "-t", "-c", "/tmp/nginx.conf"], check=True)
    subprocess.run(["nginx", "-c", "/tmp/nginx.conf"], check=True)
    print(f"[serve] ready mode={SERVE_MODE} adapter={adapter_dir} MODAL_TASK_ID={os.environ.get('MODAL_TASK_ID')}", flush=True)
