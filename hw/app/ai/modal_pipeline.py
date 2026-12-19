"""Track B (VoiceOfCustomer) end-to-end GPU run on Modal, in ONE 2x A10G container, with the course recorder.

Phases written to ~/hw/PHASE (recorder.py logs every change and pushes evidence-live):
  setup -> train (LoRA, torchrun 2 GPU) -> eval (vLLM + NGINX) -> serve -> load -> failover -> teardown
Results are written to ~/hw/results while running (symlinked onto the hw-results volume under run15b/).
The local driver (run_modal_pipeline.py) follows the phases through the modal.Dict hw15b-ctl.
Usage (detached):  modal run --detach hw/app/ai/modal_pipeline.py [--epochs 1] [--max-samples 0] [--dry-run] [--resume]
--resume: keep train/ + quality/ of the last run on the volume (split, LoRA adapter, val + hidden predictions) and
          redo only serve -> load -> failover -> teardown; serving/ is cleared so every load result is from this run.
"""
import os

import modal

AI_DIR = os.path.dirname(os.path.abspath(__file__))
HW_APP = os.path.dirname(AI_DIR)
KIT = os.environ.get("T0_KIT", "/Users/admin/Labs/05_Final_Homework/t0_kit")
NONCE = "msa8j5xlvo2p"
EXAMINEE = "15b"
TAG = "hw-15b-msa8j5"
REPO = "tumme/cwn-id15-track-b"
RUN = "run15b"
BASE_MODEL = "Qwen/Qwen3-4B-Instruct-2507"
SYS_PROMPT = ('คุณคือระบบจัดประเภทความเห็นลูกค้าภาษาไทย ตอบเป็น JSON รูปแบบเดียวเท่านั้น: '
              '{"label":"pos|neu|neg|q"} โดย pos=ชม/พอใจ, neu=กลางๆ/ข่าว, neg=ตำหนิ/ไม่พอใจ, q=คำถาม')

image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("nginx", "procps", "psmisc", "lsof", "git", "ffmpeg", "unzip", "fonts-dejavu-core")
    .pip_install("vllm", "peft", "accelerate", "datasets", "scikit-learn", "matplotlib", "huggingface_hub")
    .add_local_dir(AI_DIR, "/root/ai", ignore=["__pycache__"])
    .add_local_dir(os.path.join(HW_APP, "dashboard"), "/root/dashboard", ignore=["__pycache__"])
    .add_local_file(os.path.join(KIT, "recorder.py"), "/root/recorder.py")
    .add_local_file(os.path.join(KIT, "hidden_eval", "hidden_eval_p02_voice_of_customer.zip"), "/root/hidden_eval.zip")
)
data_vol = modal.Volume.from_name("hw-data")
hf_cache = modal.Volume.from_name("hf-cache", create_if_missing=True)
results_vol = modal.Volume.from_name("hw-results", create_if_missing=True)
CTL = modal.Dict.from_name("hw15b-ctl", create_if_missing=True)
app = modal.App("cwn-id15-track-b-pipeline", image=image)

WORKERS = {"c1": [8001], "c2": [8001], "c3": [8001, 8002]}


@app.function(gpu="A10G:2", cpu=16, memory=65536, timeout=6 * 60 * 60,
              volumes={"/data": data_vol, "/vol": results_vol, "/root/.cache/huggingface": hf_cache},
              secrets=[modal.Secret.from_name("hw-api-key"), modal.Secret.from_name("hw-gh-15b")])
def run_all(epochs: int = 1, max_samples: int = 0, dry_run: bool = False, serve_wait_s: int = 1800, api_key: str = "",
            resume: bool = False):
    import csv, glob, hashlib, json, shutil, signal, subprocess, sys, threading, time, urllib.request
    from datetime import datetime, timezone

    def utc():
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"

    def say(msg):
        print(f"{utc()} [pipeline] {msg}", flush=True)

    def status(s, **kw):
        CTL["status"] = s
        for k, v in kw.items():
            CTL[k] = v
        say(f"status={s} {kw if kw else ''}")

    HOME = "/root"
    HW = f"{HOME}/hw"
    RES = f"{HW}/results"
    PHASE = f"{HW}/PHASE"
    EVI = f"{HOME}/evidence"
    LIVE = f"{EVI}/evidence/live"
    FRAMES = f"{LIVE}/timelapse/frames"
    task_id = os.environ.get("MODAL_TASK_ID", "")
    t_start = time.time()
    CTL.clear()
    status("setup", task_id=task_id)

    def phase(p):
        with open(PHASE, "w") as f:
            f.write(p + "\n")
        CTL["phase"] = p
        say(f"PHASE={p}")

    vol_res = f"/vol/{RUN}/results"
    if resume:
        # fail fast (before any GPU work) unless the earlier run left complete train + eval outputs
        need = {"train/split.json": 0, "train/train-log.csv": 0, "train/val-log.csv": 0, "train/train-config.json": 0,
                "train/prompt.md": 0, "train/curves.png": 0, "train/comparison_report.json": 0, "train/model-card.json": 0,
                "train/weights/adapter.tar.gz": 0, "train/weights/adapter/adapter_model.safetensors": 0,
                "train/val_predictions.jsonl": 1600, "quality/baseline_predictions.jsonl": 200,
                "quality/predictions.jsonl": 200, "quality/manifest.csv": 0}
        for f, n in need.items():
            fp = f"{vol_res}/{f}"
            assert os.path.isfile(fp) and os.path.getsize(fp) > 0, f"resume: missing {f}"
            if n:
                assert sum(1 for _ in open(fp)) == n, f"resume: {f} is not {n} lines"
        tar_ = f"{vol_res}/train/weights/adapter.tar.gz"
        assert json.load(open(f"{vol_res}/train/model-card.json"))["files"][0]["sha256"] == \
            hashlib.sha256(open(tar_, "rb").read()).hexdigest(), "resume: adapter.tar.gz does not match model-card.json"
        shutil.rmtree(f"{vol_res}/serving", ignore_errors=True)
        shutil.rmtree(f"/vol/{RUN}/evidence_live", ignore_errors=True)
    elif os.path.exists(f"/vol/{RUN}"):
        shutil.rmtree(f"/vol/{RUN}")
    for d in ("train/weights", "quality", "serving", "deploy"):
        os.makedirs(f"{vol_res}/{d}", exist_ok=True)
    os.makedirs(HW, exist_ok=True)
    os.symlink(vol_res, RES)
    phase("setup")

    # ---- evidence repo + recorder (first job on the machine) ----
    tok = os.environ["GH_EVIDENCE_TOKEN"]
    for attempt in range(6):  # container networking can be briefly down at start; never echo the token-bearing URL
        if subprocess.run(["git", "clone", "-q", "--branch", "evidence-live", "--single-branch",
                           f"https://x-access-token:{tok}@github.com/{REPO}.git", EVI]).returncode == 0:
            break
        shutil.rmtree(EVI, ignore_errors=True)
        time.sleep(10)
    else:
        raise RuntimeError("git clone of evidence-live failed 6 times")
    os.makedirs(FRAMES, exist_ok=True)
    inst = {"platform": "modal", "task_id": task_id, "label": TAG, "gpu": "A10G:2", "gpu_count": 2, "cpu": 16,
            "memory_mb": 65536, "image": "debian_slim py3.11 + vllm", "start_utc": utc()}
    json.dump(inst, open(f"{LIVE}/modal_instance_start.json", "w"), indent=2)
    rec_cmd = [sys.executable, f"{HOME}/recorder.py", "--nonce", NONCE, "--examinee", EXAMINEE, "--repo", EVI,
               "--watch", RES, "--phase-file", PHASE, "--instance-id", task_id]
    if dry_run:
        rec_cmd.append("--no-push")
    rec = subprocess.Popen(rec_cmd, stdout=open(f"{HOME}/recorder.log", "w"), stderr=subprocess.STDOUT)
    time.sleep(5)
    say("recorder: " + open(f"{HOME}/recorder.log").read().strip().splitlines()[0])

    if not resume:
        # setup outputs: split.json = the problem's row selection (8,000 train / 800 validation), id = row number,
        # sha256 of the UTF-8 text after stripping; plus the validation texts (first 500 chars) for val_predictions
        import random
        from datasets import load_from_disk
        seed = int(hashlib.sha256(NONCE.encode()).hexdigest()[:8], 16)  # problem formula, no modulo
        tr_ds, va_ds = load_from_disk("/data/voc/train"), load_from_disk("/data/voc/validation")
        assert (len(tr_ds), len(va_ds)) == (21628, 2404)
        sel = {"train": (tr_ds, sorted(random.Random(seed).sample(range(21628), 8000))),
               "val": (va_ds, sorted(random.Random(seed).sample(range(2404), 800)))}
        split = {k: [{"id": i, "sha256": hashlib.sha256(str(ds[i]["texts"]).strip().encode()).hexdigest()} for i in idx]
                 for k, (ds, idx) in sel.items()}
        json.dump(split, open(f"{RES}/train/split.json", "w"), indent=1)
        vdir = f"{HOME}/val_texts"
        os.makedirs(vdir, exist_ok=True)
        with open(f"{HOME}/val_manifest.csv", "w") as f:
            f.write("id,truth\n")
            for i in sel["val"][1]:
                open(f"{vdir}/{i}.txt", "w", encoding="utf-8").write(str(va_ds[i]["texts"]).strip()[:500])
                f.write(f"{i},{['pos', 'neu', 'neg', 'q'][int(va_ds[i]['category'])]}\n")
        say(f"split.json seed={seed} train={len(split['train'])} val={len(split['val'])}")

    # ---- dashboard frames every 20 s during train + eval ----
    sys.path.insert(0, f"{HOME}/dashboard")
    import render_frame
    dash = {"on": False, "prefix": "train"}
    counters = {"train": 0, "eval": 0}

    def dash_loop():
        while True:
            if dash["on"]:
                pfx = dash["prefix"]
                counters[pfx] += 1
                try:
                    render_frame.render(f"{FRAMES}/{pfx}_{counters[pfx]:04d}.jpg", phase=pfx, nonce=NONCE, tag=TAG,
                                        app_id="", task_id=task_id, started=t_start, results_csv=f"{RES}/train/train-log.csv",
                                        pred_files=[("baseline", f"{RES}/quality/baseline_predictions.jsonl"),
                                                    ("trained ", f"{RES}/quality/predictions.jsonl")],
                                        total_items=200, evidence_repo=EVI)
                except Exception as e:  # noqa: BLE001
                    say(f"dashboard error: {e}")
            time.sleep(20)

    threading.Thread(target=dash_loop, daemon=True).start()

    if not resume:
        # ---- TRAIN (LoRA, torchrun on both GPUs; worker code shared with train/modal_train.py) ----
        phase("train")
        status("train")
        dash.update(on=True, prefix="train")
        # take the worker code as text: importing modal_train would also define its own modal App
        src = open(f"{HOME}/ai/train/modal_train.py").read()
        worker = f"{HOME}/voc_ddp_worker.py"
        open(worker, "w").write(src.split("TRAIN_WORKER_CODE = r\'\'\'", 1)[1].split("\'\'\'", 1)[0])
        cfg = {"tag": TAG, "base_model": BASE_MODEL, "method": "lora", "seed": seed, "epochs": epochs, "batch_size": 32,
               "learning_rate": 0.0002, "image_size": None, "lora_rank": 16, "gpus": 2, "conf_threshold": None,
               "selected_checkpoint": "weights/adapter.tar.gz", "platform": "modal A10G:2",
               "note": "effective batch = 4 per GPU * 4 grad_accum * 2 GPUs = 32; the 8,000 rows of split.json only, "
                       "'q' rows of that set repeated 5x (upsample_q=5); val-log val_metric = validation macro-F1 (800 rows)"}
        json.dump(cfg, open(f"{RES}/train/train-config.json", "w"), indent=2)
        open(f"{RES}/train/prompt.md", "w").write(
            "# Prompt (baseline · trained · serving benchmark · web GPU mode)\n\n"
            f"- system: `{SYS_PROMPT}`\n- user: the customer text, first 500 characters\n"
            "- temperature 0 · max_tokens 16 · logprobs on · model `trained` (LoRA) or the base model for baseline\n")
        t_tr = time.time()
        subprocess.run(["torchrun", "--nproc_per_node=2", worker, "--nonce", NONCE, "--tag", TAG, "--out-dir", f"{RES}/train",
                        "--max-samples", str(max_samples), "--epochs", str(epochs), "--eval-n", "200", "--upsample-q", "5",
                        "--split", f"{RES}/train/split.json"],
                       check=True, cwd=HOME)
        train_s = round(time.time() - t_tr, 1)
        shutil.rmtree(f"{RES}/train/ckpt", ignore_errors=True)  # resumable checkpoints are not results
        rep = json.load(open(f"{RES}/train/comparison_report.json"))
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        tr_ = list(csv.DictReader(open(f"{RES}/train/train-log.csv")))
        va_ = list(csv.DictReader(open(f"{RES}/train/val-log.csv")))
        fig, ax = plt.subplots(figsize=(10, 5), dpi=110)
        ax.plot([int(r["step"]) for r in tr_], [float(r["train_loss"]) for r in tr_], lw=0.7, label="train_loss (per step)")
        ax.plot([int(r["step"]) for r in va_], [float(r["val_loss"]) for r in va_], "o-", ms=4, label="val_loss (per epoch)")
        ax.set_xlabel("optimizer step"); ax.set_ylabel("loss"); ax.grid(alpha=0.3)
        ax2 = ax.twinx()
        ax2.plot([int(r["step"]) for r in va_], [float(r["val_metric"]) for r in va_], "s-", ms=4, color="green", label="val macro-F1")
        ax2.set_ylabel("val macro-F1"); ax2.set_ylim(0, 1)
        ax.legend(loc="upper left"); ax2.legend(loc="upper right")
        ax.set_title(f"{TAG} · train/val loss and validation macro-F1")
        fig.tight_layout(); fig.savefig(f"{RES}/train/curves.png"); plt.close(fig)
        results_vol.commit(); hf_cache.commit()
    else:
        train_s = json.load(open(f"{RES}/train/model-card.json"))["train_seconds"]
        rep = json.load(open(f"{RES}/train/comparison_report.json"))
        say(f"resume: reusing train/ and quality/ of the earlier run (train {train_s}s, adapter sha256 checked)")

    # ---- EVAL (vLLM with the adapter, through NGINX) ----
    if not resume:
        phase("eval")
        status("eval")
        dash.update(prefix="eval")
    adapter = f"{RES}/train/weights/adapter"
    subprocess.run(["unzip", "-q", "-o", f"{HOME}/hidden_eval.zip", "-d", HOME], check=True)
    he = HOME + "/hidden_eval"
    shutil.copy2(f"{he}/manifest.csv", f"{RES}/quality/manifest.csv")
    key = api_key or os.environ["AI_API_KEY"]

    def start_stack(mode):
        env = {**os.environ, "BASE_MODEL": BASE_MODEL, "ADAPTER_DIR": adapter, "MAX_SEQS": "256", "MAX_MODEL_LEN": "2048",
               "GPU_UTIL": "0.88"}
        subprocess.run(["bash", f"{HOME}/ai/serve/launch_vllm_2gpu.sh", mode], check=True, env=env)
        pending, deadline = set(WORKERS[mode]), time.time() + 900
        while pending:
            if time.time() > deadline:
                raise RuntimeError(f"vLLM not healthy: {pending}: " + open(f"/tmp/vllm_{min(pending)}.log").read()[-2000:])
            for p in list(pending):
                try:
                    urllib.request.urlopen(f"http://127.0.0.1:{p}/health", timeout=2); pending.discard(p)
                except OSError:
                    pass
            time.sleep(3)
        conf = open(f"{HOME}/ai/serve/nginx.conf").read().replace("YOUR_API_KEY", key)
        if mode != "c3":
            conf = "\n".join(l for l in conf.splitlines() if "server 127.0.0.1:800" not in l or ":8001 " in l)
        open("/tmp/nginx.conf", "w").write(conf)
        # the committed copies never hold the real key
        name = {"c1": "nginx_c1.conf", "c2": "nginx_c2.conf", "c3": "nginx.conf"}[mode]
        open(f"{RES}/serving/{name}", "w").write(conf.replace(key, "YOUR_API_KEY"))
        subprocess.run(["nginx", "-t", "-q", "-c", "/tmp/nginx.conf"], check=True)
        running = subprocess.run(["pgrep", "-f", "nginx: master"], capture_output=True).returncode == 0
        subprocess.run(["nginx", "-c", "/tmp/nginx.conf"] + (["-s", "reload"] if running else []), check=True)
        time.sleep(1)
        say(f"stack up mode={mode}")

    def run_eval(model, vllm_model, out, val=False):
        src = (["--manifest", f"{HOME}/val_manifest.csv", "--input-dir", vdir, "--append"] if val
               else ["--manifest", f"{he}/manifest.csv", "--input-dir", he])
        subprocess.run([sys.executable, f"{HOME}/ai/eval/run_eval.py", "--nonce", NONCE, "--tag", TAG, "--model", model,
                        "--vllm-model", vllm_model, "--system-prompt", SYS_PROMPT, "--max-tokens", "16", "--out", out,
                        "--api-key", key, "--concurrency", "16" if val else "4"] + src, check=True)

    if resume:
        vdir = None  # validation inputs are only needed by run_eval(val=True), which resume skips
    start_stack("c3")
    if not resume:
        # validation (800 rows of split.json) through the same NGINX: baseline = base model, trained = LoRA adapter
        vp = f"{RES}/train/val_predictions.jsonl"
        run_eval("baseline", BASE_MODEL, vp, val=True)
        run_eval("trained", "trained", vp, val=True)
        run_eval("baseline", BASE_MODEL, f"{RES}/quality/baseline_predictions.jsonl")
        run_eval("trained", "trained", f"{RES}/quality/predictions.jsonl")
        dash["on"] = False
        tar = f"{RES}/train/weights/adapter.tar.gz"
        json.dump({"tag": TAG, "base_model": BASE_MODEL, "train_seconds": train_s, "epochs": epochs,
                   "files": [{"name": "adapter.tar.gz", "sha256": hashlib.sha256(open(tar, "rb").read()).hexdigest(),
                              "bytes": os.path.getsize(tar)}]}, open(f"{RES}/train/model-card.json", "w"), indent=2)
        results_vol.commit()

    def loadgen(mode, extra=()):
        subprocess.run([sys.executable, f"{HOME}/ai/loadgen/run_loadgen.py", "--mode", mode, "--nonce", NONCE, "--tag", TAG,
                        "--vllm-model", "trained", "--manifest", f"{he}/manifest.csv", "--input-dir", he,
                        "--max-tokens", "16", "--out-dir", f"{RES}/serving", "--api-key", key, *extra], check=True)

    # ---- SERVE / LOAD / FAILOVER ----
    phase("serve")
    with modal.forward(8080) as tunnel:
        status("serve_ready", url=tunnel.url)
        t_wait = time.time()
        while not CTL.get("go_load") and time.time() - t_wait < serve_wait_s:
            time.sleep(3)
        phase("load")
        for mode in (("c1",) if dry_run else ("c1", "c2", "c3")):
            start_stack(mode)
            status(mode, mode_t0=time.time())
            loadgen(mode)
            results_vol.commit()
        start_stack("c3")
        phase("failover")
        cap3 = json.load(open(f"{RES}/serving/summary.json")).get("c3", {}).get("capacity", 16)
        n_f = max(1, int(cap3 * 0.5))  # README: N_f = max(1, floor(capacity of c3 x 0.5))
        status("failover", failover_t0=time.time(), failover_n=n_f)
        loadgen("failover", ("--failover-n", str(n_f)))
        status("failover_done")
        t_wait = time.time()
        while not CTL.get("go_teardown") and time.time() - t_wait < 600:
            time.sleep(3)

    # ---- TEARDOWN ----
    phase("teardown")
    status("teardown")
    subprocess.run(["bash", "-c", "pkill -f vllm.entrypoints || true; nginx -s quit -c /tmp/nginx.conf || true"])
    time.sleep(3)
    for pfx in ("train", "eval"):
        if glob.glob(f"{FRAMES}/{pfx}_*.jpg"):
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "1", "-i", f"{FRAMES}/{pfx}_%04d.jpg",
                            "-vf", "scale=1280:-2", "-c:v", "libx264", "-crf", "28", "-preset", "slow", "-pix_fmt", "yuv420p",
                            f"{LIVE}/timelapse/{pfx}.mp4"], check=True)
    inst["end_utc"] = utc()
    json.dump(inst, open(f"{LIVE}/modal_instance_end.json", "w"), indent=2)
    time.sleep(6)
    rec.send_signal(signal.SIGTERM)
    rec.wait(timeout=180)
    log = open(f"{HOME}/recorder.log").read()
    say("recorder tail: " + " | ".join(log.strip().splitlines()[-3:]))
    shutil.copytree(LIVE, f"/vol/{RUN}/evidence_live", dirs_exist_ok=True)
    shutil.copy2(f"{HOME}/recorder.log", f"/vol/{RUN}/recorder.log")
    results_vol.commit()
    status("done", final_push_ok="final_push=ok" in log)
    return {"train_s": train_s, "before": rep["before"], "after": rep["after"], "final_push_ok": "final_push=ok" in log}


@app.local_entrypoint()
def main(epochs: int = 1, max_samples: int = 0, dry_run: bool = False, resume: bool = False):
    # NGINX must accept the same key the local web sends; read it locally, never print it
    print(run_all.remote(epochs=epochs, max_samples=max_samples, dry_run=dry_run, resume=resume,
                         api_key=os.environ.get("HW_AI_API_KEY", "")))
