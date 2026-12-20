#!/usr/bin/env python3
"""Run the Track B GPU lifecycle in one Modal A10G:2 container.

Real run (from the app directory):
  VOC_HIDDEN_EVAL_ZIP=/path/to/hidden_eval_p02_voice_of_customer.zip \
    modal run app/ai/modal_pipeline.py

The local entrypoint keeps the Modal function alive while ``modal_driver.py``
switches the local web to the GPU tunnel and captures the three GPU scenes.
``--dry-run`` is entirely local, uses synthetic data, and does not invoke Modal.
"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

APP_ROOT = Path(__file__).resolve().parents[1]
AI_ROOT = Path(__file__).resolve().parent
TAG = "hw-15b-msa8j5"
NONCE = "msa8j5xlvo2p"
VLLM_HTTP_TIMEOUT_KEEP_ALIVE_SECONDS = 75
REPO = os.environ.get("EVIDENCE_REPO", "tumme/cwn-id15-track-b")
MODAL_HIDDEN_ZIP = os.environ.get("VOC_HIDDEN_EVAL_ZIP")
RECORDER_SOURCE = Path(os.environ.get(
    "RECORDER_PY",
    "/Users/admin/Documents/GitHub/05_Final_Homework_id15/team-workspace/inputs/shared/t0_kit/recorder.py",
))
REMOTE_HOME = Path.home() / "hw"
RESULTS_ROOT = Path("/vol/run15b/results")
PHASE_FILE = REMOTE_HOME / "PHASE"
REMOTE_CONTROL_DIR = Path("/vol/run15b/control")
REMOTE_STATUS_FILE = REMOTE_CONTROL_DIR / "status.json"
REMOTE_NGINX_TEMPLATE = Path("/root/hw/app/ai/serve/nginx.conf.template")
REMOTE_ADAPTER_ARCHIVE = RESULTS_ROOT / "train" / "weights" / "adapter.tar.gz"
REMOTE_ADAPTER_DIR = RESULTS_ROOT / "train" / "weights" / "adapter"


def utc_ms(epoch: float | None = None) -> str:
    value = time.time() if epoch is None else epoch
    return datetime.fromtimestamp(value, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def _run(command: list[str], *, env: dict[str, str] | None = None,
         cwd: Path | None = None, timeout: float | None = None) -> None:
    """Run a child process without echoing its environment or secret values."""
    print("RUN " + " ".join(command[:3]) + (" …" if len(command) > 3 else ""), flush=True)
    subprocess.run(command, check=True, env=env, cwd=cwd, timeout=timeout)


def local_dry_run() -> None:
    """Run CPU-only preflights; no GPU, hidden archive, or credentials needed."""
    checks = [
        [sys.executable, str(AI_ROOT / "train" / "train.py"), "--smoke"],
        [sys.executable, str(AI_ROOT / "eval" / "eval.py"), "--smoke"],
        ["bash", str(AI_ROOT / "serve" / "start_vllm.sh"), "--smoke"],
        [sys.executable, str(AI_ROOT / "loadgen" / "loadgen.py"), "--dry-run"],
        [sys.executable, str(AI_ROOT / "modal_driver.py"), "--dry-run"],
    ]
    for command in checks:
        _run(command, cwd=APP_ROOT, timeout=30)
    print("Modal pipeline dry-run: PASS (CPU preflight only; no hidden inputs or GPU)")


class ControlState:
    """Small HTTP control plane shared by the local driver and the GPU job."""
    def __init__(self, proxy_token: str):
        self.proxy_token = proxy_token
        self.lock = threading.Lock()
        self.value: dict[str, Any] = {"stage": "starting", "updated_at": utc_ms()}
        self.events = {name: threading.Event() for name in ("e2e_done", "begin_c3", "begin_failover", "abort")}

    def update(self, **values: Any) -> None:
        with self.lock:
            self.value.update(values)
            self.value["updated_at"] = utc_ms()
            snapshot = dict(self.value)
        REMOTE_CONTROL_DIR.mkdir(parents=True, exist_ok=True)
        temp = REMOTE_STATUS_FILE.with_suffix(".tmp")
        temp.write_text(json.dumps(snapshot, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(temp, REMOTE_STATUS_FILE)
        _commit_results_volume()

    def get(self) -> dict[str, Any]:
        with self.lock:
            return dict(self.value)


def _commit_results_volume() -> None:
    volume = globals().get("RESULTS_VOLUME")
    if volume is not None:
        volume.commit()


def _serve_control(state: ControlState, remote_api_key: str) -> ThreadingHTTPServer:
    import http.client

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _json(self, status: int, value: dict) -> None:
            raw = json.dumps(value, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _authorized(self) -> bool:
            return self.headers.get("Authorization", "") == f"Bearer {state.proxy_token}"

        def do_GET(self):  # noqa: N802
            path = urlsplit(self.path).path
            if path == "/status":
                self._json(200, state.get())
            elif path == "/health":
                self._json(200, {"status": "ok"})
            else:
                self._json(404, {"error": "not_found"})

        def do_POST(self):  # noqa: N802
            path = urlsplit(self.path).path
            if path.startswith("/control/"):
                if not self._authorized():
                    self._json(401, {"error": "unauthorized"})
                    return
                action = path.removeprefix("/control/")
                event = state.events.get(action)
                if event is None:
                    self._json(404, {"error": "unknown_action"})
                    return
                event.set()
                self._json(202, {"accepted": action})
                return
            if path.startswith("/proxy/v1/"):
                if not self._authorized():
                    self._json(401, {"error": "unauthorized"})
                    return
                self._proxy(path.removeprefix("/proxy"), remote_api_key)
                return
            self._json(404, {"error": "not_found"})

        def _proxy(self, target: str, upstream_key: str) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length) if length else None
            headers = {k: v for k, v in self.headers.items()
                       if k.lower() not in {"host", "connection", "content-length", "authorization"}}
            headers["Authorization"] = f"Bearer {upstream_key}"
            headers["Content-Length"] = str(len(body or b""))
            conn = http.client.HTTPConnection("127.0.0.1", 8080, timeout=66)
            try:
                conn.request("POST", target, body=body, headers=headers)
                response = conn.getresponse()
                self.send_response(response.status, response.reason)
                excluded = {"connection", "keep-alive", "transfer-encoding", "content-length", "date", "server"}
                for key, value in response.getheaders():
                    if key.lower() not in excluded:
                        self.send_header(key, value)
                content_length = response.getheader("Content-Length")
                if content_length:
                    self.send_header("Content-Length", content_length)
                else:
                    self.send_header("Transfer-Encoding", "chunked")
                self.send_header("Connection", "close")
                self.end_headers()
                while True:
                    chunk = response.read1(16_384)
                    if not chunk:
                        break
                    if not content_length:
                        self.wfile.write(f"{len(chunk):X}\r\n".encode("ascii"))
                        self.wfile.write(chunk + b"\r\n")
                    else:
                        self.wfile.write(chunk)
                    self.wfile.flush()
                if not content_length:
                    self.wfile.write(b"0\r\n\r\n")
                    self.wfile.flush()
            except (OSError, http.client.HTTPException):
                try:
                    self._json(502, {"error": "gpu_proxy_failed"})
                except OSError:
                    pass
            finally:
                conn.close()
                self.close_connection = True

        def log_message(self, fmt: str, *args: Any) -> None:
            # Do not write Authorization headers, request bodies, or customer text to logs.
            print(f"control {self.client_address[0]} {fmt % args}", flush=True)

    server = ThreadingHTTPServer(("0.0.0.0", 8090), Handler)
    threading.Thread(target=server.serve_forever, name="modal-control", daemon=True).start()
    return server


class GpuProcesses:
    def __init__(self, results: Path, api_key: str):
        self.results = results
        self.api_key = api_key
        self.servers: dict[int, subprocess.Popen] = {}
        self.nginx: subprocess.Popen | None = None
        self.runtime_conf = Path("/tmp/voc-nginx-runtime.conf")
        self.nginx_artifact = results / "serving" / "nginx.conf"

    def start_vllm(self, gpu: int, max_num_seqs: int) -> None:
        if gpu in self.servers and self.servers[gpu].poll() is None:
            self.stop_vllm(gpu)
        log_path = self.results / "serving" / f"vllm-gpu{gpu}.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_handle = log_path.open("a", encoding="utf-8")
        env = os.environ.copy()
        env["CUDA_VISIBLE_DEVICES"] = str(gpu)
        env["VLLM_HTTP_TIMEOUT_KEEP_ALIVE"] = str(VLLM_HTTP_TIMEOUT_KEEP_ALIVE_SECONDS)
        command = [
            "vllm", "serve", "Qwen/Qwen3-4B-Instruct-2507", "--host", "127.0.0.1",
            "--port", str(8001 + gpu), "--served-model-name", "Qwen/Qwen3-4B-Instruct-2507",
            "--dtype", "bfloat16", "--enable-lora", "--lora-modules",
            f"voc-lora={REMOTE_ADAPTER_DIR}", "--max-lora-rank", "16",
            "--max-model-len", "1024", "--max-num-seqs", str(max_num_seqs),
            "--gpu-memory-utilization", "0.88",
        ]
        process = subprocess.Popen(command, env=env, stdout=log_handle, stderr=subprocess.STDOUT,
                                   start_new_session=True)
        self.servers[gpu] = process

    def stop_vllm(self, gpu: int) -> None:
        process = self.servers.get(gpu)
        if not process or process.poll() is not None:
            return
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=1)

    def wait_ready(self, ports: list[int], timeout: float = 1200.0) -> None:
        import requests
        pending = set(ports)
        deadline = time.time() + timeout
        while pending and time.time() < deadline:
            for port in tuple(pending):
                process = self.servers.get(port - 8001)
                if process is not None and process.poll() is not None:
                    raise RuntimeError(f"vLLM on port {port} exited; see serving/vllm-gpu{port-8001}.log")
                try:
                    if requests.get(f"http://127.0.0.1:{port}/v1/models", timeout=2).ok:
                        pending.discard(port)
                except requests.RequestException:
                    pass
            if pending:
                time.sleep(2)
        if pending:
            raise TimeoutError(f"vLLM did not become ready on ports {sorted(pending)}")

    def _config_text(self, upstream1_down: bool) -> str:
        text = REMOTE_NGINX_TEMPLATE.read_text(encoding="utf-8")
        text = text.replace("${NGINX_LOG_DIR}", str(self.results / "serving"))
        text = text.replace("${STUDENT_TAG}", TAG)
        text = text.replace("${UPSTREAM_0}", "127.0.0.1:8001")
        text = text.replace("${UPSTREAM_1}", "127.0.0.1:8002")
        text = text.replace("${AI_API_KEY}", self.api_key)
        if upstream1_down:
            text = text.replace("server 127.0.0.1:8002 max_fails=1 fail_timeout=30s;",
                                "server 127.0.0.1:8002 down;")
        return text

    def configure_nginx(self, topology: str, *, write_artifact: bool = True) -> None:
        down = topology in {"c1", "c2"}
        text = self._config_text(upstream1_down=down)
        self.runtime_conf.write_text(text, encoding="utf-8")
        if write_artifact:
            target = self.results / "serving" / ("nginx.conf" if topology == "c3" else f"nginx_{topology}.conf")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text.replace(f'"Bearer {self.api_key}"', '"Bearer YOUR_API_KEY"'), encoding="utf-8")
        subprocess.run(["nginx", "-t", "-c", str(self.runtime_conf)], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        if self.nginx is None:
            self.nginx = subprocess.Popen(["nginx", "-g", "daemon off;", "-c", str(self.runtime_conf)],
                                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                          start_new_session=True)
            deadline = time.time() + 60
            while time.time() < deadline:
                if self.nginx.poll() is not None:
                    raise RuntimeError("NGINX exited before readiness")
                try:
                    import requests
                    if requests.get("http://127.0.0.1:8080/nginx-health", timeout=1).ok:
                        break
                except requests.RequestException:
                    time.sleep(0.5)
            else:
                raise TimeoutError("NGINX health check timed out")
        else:
            subprocess.run(["nginx", "-s", "reload", "-c", str(self.runtime_conf)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        time.sleep(0.25)

    def c1(self) -> None:
        self.stop_vllm(1)
        self.start_vllm(0, 1)
        self.configure_nginx("c1")
        self.wait_ready([8001])

    def c2(self) -> None:
        self.stop_vllm(0)
        self.start_vllm(0, 64)
        self.configure_nginx("c2")
        self.wait_ready([8001])

    def c3(self) -> None:
        self.stop_vllm(0)
        self.start_vllm(0, 64)
        self.start_vllm(1, 64)
        self.configure_nginx("c3")
        self.wait_ready([8001, 8002])

    def shutdown(self) -> None:
        for gpu in (0, 1):
            self.stop_vllm(gpu)
        if self.nginx and self.nginx.poll() is None:
            self.nginx.terminate()
            try:
                self.nginx.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.nginx.kill()
                self.nginx.wait(timeout=5)


def _wait_event(state: ControlState, event: threading.Event, *, timeout: float, name: str) -> None:
    deadline = time.time() + timeout
    while not event.wait(timeout=min(0.5, max(0.0, deadline - time.time()))):
        if state.events["abort"].is_set():
            raise RuntimeError("local driver requested a graceful pipeline abort")
        if time.time() >= deadline:
            raise TimeoutError(f"timed out waiting for local driver action: {name}")
    if state.events["abort"].is_set():
        raise RuntimeError("local driver requested a graceful pipeline abort")


def _clone_and_start_recorder(results: Path) -> subprocess.Popen:
    token = os.environ.get("GH_EVIDENCE_TOKEN", "")
    if not token:
        raise RuntimeError("Modal secret hw-gh-15b did not provide GH_EVIDENCE_TOKEN")
    repo_dir = Path.home() / "evidence"
    if repo_dir.exists():
        raise RuntimeError(f"evidence checkout already exists: {repo_dir}")
    askpass = Path("/tmp/voc-git-askpass.sh")
    askpass.write_text("#!/bin/sh\ncase \"$1\" in *sername*) echo x-access-token ;; *) echo \"$GH_EVIDENCE_TOKEN\" ;; esac\n", encoding="utf-8")
    askpass.chmod(0o700)
    env = os.environ.copy()
    env.update({"GIT_ASKPASS": str(askpass), "GIT_TERMINAL_PROMPT": "0"})
    _run(["git", "clone", "--branch", "evidence-live", "--single-branch",
          f"https://github.com/{REPO}.git", str(repo_dir)], env=env, timeout=300)
    # The recorder pushes from this checkout without our env, so pin the askpass in repo config.
    _run(["git", "-C", str(repo_dir), "config", "core.askPass", str(askpass)], env=env, timeout=30)
    hw_home = Path.home() / "hw"
    hw_home.mkdir(parents=True, exist_ok=True)
    results_link = hw_home / "results"
    if results_link.exists() or results_link.is_symlink():
        results_link.unlink()
    results_link.symlink_to(results, target_is_directory=True)
    PHASE_FILE.write_text("setup\n", encoding="utf-8")
    recorder_source = Path("/root/hw/t0_kit/recorder.py")
    if not recorder_source.is_file():
        raise RuntimeError("unmodified t0_kit/recorder.py was not staged in the Modal image")
    instance_id = os.environ.get("MODAL_TASK_ID") or os.environ.get("MODAL_TASK_ID", "modal-unknown")
    return subprocess.Popen([
        sys.executable, str(recorder_source), "--nonce", NONCE, "--examinee", "15b",
        "--repo", str(repo_dir), "--watch", str(hw_home / "results"),
        "--phase-file", str(PHASE_FILE), "--instance-id", instance_id,
    ], stdout=(Path.home() / "recorder.log").open("a", encoding="utf-8"),
       stderr=subprocess.STDOUT, start_new_session=True)


def _write_phase(name: str) -> None:
    PHASE_FILE.write_text(name + "\n", encoding="utf-8")


def _prepare_hidden(hidden_zip: Path) -> Path:
    """Extract the archive only in the GPU container; never print or return its text."""
    from eval.eval import safe_extract_hidden
    target = Path("/tmp/voc-hidden-load")
    if target.exists():
        import shutil
        shutil.rmtree(target)
    target.mkdir(parents=True)
    return safe_extract_hidden(hidden_zip, target)


def run_gpu_lifecycle(proxy_token: str) -> dict:
    import modal
    sys.path.insert(0, "/root/hw/app/ai")
    sys.path.insert(0, "/root/hw/app/ai/train")
    from loadgen.loadgen import read_items, run_failover
    # loadgen adds ai/train to sys.path, so `train` resolves to train.py, not a package.
    from voc_common import load_prompt

    api_key = os.environ.get("AI_API_KEY", "")
    github_token = os.environ.get("GH_EVIDENCE_TOKEN", "")
    if not api_key or not github_token:
        raise RuntimeError("Modal secrets hw-api-key and hw-gh-15b must provide their required keys")
    hidden_zip = Path("/tmp/hidden_eval_p02_voice_of_customer.zip")
    if not hidden_zip.is_file():
        raise RuntimeError("hidden-eval archive was not attached to the Modal image")

    RESULTS_ROOT.mkdir(parents=True, exist_ok=True)
    REMOTE_CONTROL_DIR.mkdir(parents=True, exist_ok=True)
    control = ControlState(proxy_token)
    recorder: subprocess.Popen | None = None
    processes: GpuProcesses | None = None
    server: ThreadingHTTPServer | None = None
    try:
        # Clone evidence and start the unmodified recorder before data or model work.
        recorder = _clone_and_start_recorder(RESULTS_ROOT)
        control.update(stage="boot", tag=TAG, instance_id=os.environ.get("MODAL_TASK_ID", "modal"))
        os.environ.update({
            "VOC_RESULTS_ROOT": str(RESULTS_ROOT), "VOC_CHECKPOINT_ROOT": "/vol/run15b/train",
            "VOC_PROMPT_FILE": str(RESULTS_ROOT / "train" / "prompt.md"),
            "VOC_DATA_ROOT": "/data/voc", "VOC_PHASE_FILE": str(PHASE_FILE),
            "HF_HOME": "/root/.cache/huggingface", "STUDENT_TAG": TAG,
        })
        prompt_path = RESULTS_ROOT / "train" / "prompt.md"
        if not prompt_path.is_file():
            staged_prompt = Path("/tmp/voc-prompt.md")
            if staged_prompt.is_file():
                prompt_path.parent.mkdir(parents=True, exist_ok=True)
                import shutil
                shutil.copyfile(staged_prompt, prompt_path)
            else:
                raise RuntimeError("missing app/results/train/prompt.md; finish the prompt block before Modal")

        _write_phase("setup")
        control.update(stage="setup")
        _run([sys.executable, "/root/hw/app/ai/train/train.py", "--prepare-only",
              "--data-root", "/data/voc", "--results-root", str(RESULTS_ROOT)])
        _run([sys.executable, "/root/hw/app/ai/train/train.py", "--smoke"])

        _write_phase("train")
        control.update(stage="train")
        _run(["torchrun", "--standalone", "--nproc_per_node", "2",
              "/root/hw/app/ai/train/train.py", "--data-root", "/data/voc",
              "--results-root", str(RESULTS_ROOT)])

        model_dir = RESULTS_ROOT / "train" / "weights"
        if not REMOTE_ADAPTER_ARCHIVE.is_file():
            raise RuntimeError("train.py did not produce weights/adapter.tar.gz")
        model_dir.mkdir(parents=True, exist_ok=True)
        import tarfile
        with tarfile.open(REMOTE_ADAPTER_ARCHIVE, "r:gz") as archive:
            for member in archive.getmembers():
                if Path(member.name).is_absolute() or ".." in Path(member.name).parts:
                    raise RuntimeError("adapter archive contains an unsafe member")
            archive.extractall(REMOTE_ADAPTER_DIR)

        _write_phase("eval")
        control.update(stage="eval")
        processes = GpuProcesses(RESULTS_ROOT, api_key)
        processes.c3()
        hidden_root = _prepare_hidden(hidden_zip)
        manifest = hidden_root / "manifest.csv"
        quality_manifest = RESULTS_ROOT / "quality" / "manifest.csv"
        quality_manifest.parent.mkdir(parents=True, exist_ok=True)
        if not quality_manifest.exists():
            import shutil
            shutil.copyfile(manifest, quality_manifest)
        _run([sys.executable, "/root/hw/app/ai/eval/eval.py", "--data-root", "/data/voc",
              "--results-root", str(RESULTS_ROOT), "--phase-file", str(PHASE_FILE),
              "--hidden-zip", str(hidden_zip), "--endpoint", "http://127.0.0.1:8080",
              "--timeout", "60"])
        items = read_items(quality_manifest, hidden_root)
        system_prompt, _prompt_hash = load_prompt(prompt_path)

        _write_phase("serve")
        server = _serve_control(control, api_key)
        with modal.forward(port=8090) as tunnel:
            control.update(stage="serve-ready", control_url=tunnel.url,
                           phase="serve", port=8080)
            _wait_event(control, control.events["e2e_done"], timeout=1800, name="gpu-e2e capture")

            _write_phase("load")
            control.update(stage="load", phase="load")
            capacity_results: dict[str, Any] = {}
            for config_name in ("c1", "c2", "c3"):
                if config_name == "c1":
                    processes.c1()
                elif config_name == "c2":
                    processes.c2()
                else:
                    processes.c3()
                    control.update(stage="gpu-load-ready", phase="load")
                    _wait_event(control, control.events["begin_c3"], timeout=900, name="gpu-load GIF capture")
                config_levels = []
                consecutive_failures = 0
                capacity = 0
                for n in (1, 2, 4, 8, 16, 32, 64, 128, 256, 512):
                    level = run_capacity_level(
                        config_name, n, items, RESULTS_ROOT, api_key, system_prompt,
                        phase_file=PHASE_FILE,
                    )
                    config_levels.append(level)
                    if level["pass"]:
                        capacity = n
                        consecutive_failures = 0
                    else:
                        consecutive_failures += 1
                    control.update(stage=("gpu-load-running" if config_name == "c3" else "load"),
                                   phase="load", config=config_name, n=n)
                    if control.events["abort"].is_set():
                        raise RuntimeError("local driver requested a graceful pipeline abort")
                    if consecutive_failures >= 2:
                        break
                capacity_results[config_name] = {"capacity": capacity, "levels": config_levels}
                write_capacity_summary(RESULTS_ROOT, capacity_results)
                if config_name == "c3":
                    control.update(stage="gpu-load-complete", phase="load")

            _write_phase("failover")
            summary = json.loads((RESULTS_ROOT / "serving" / "summary.json").read_text(encoding="utf-8"))
            n_users = max(1, int(summary.get("c3", {}).get("capacity", 0) * 0.5))
            processes.c3()
            control.update(stage="failover-ready", phase="failover", n_users=n_users)
            _wait_event(control, control.events["begin_failover"], timeout=900, name="gpu-failover GIF capture")

            def start_failover(t0: float) -> None:
                control.update(stage="failover-running", phase="failover", t0_utc=utc_ms(t0), n_users=n_users)

            failover_result = run_failover(
                items=items, results_root=RESULTS_ROOT, api_key=api_key,
                system_prompt=system_prompt, n_users=n_users,
                stop_gpu1=lambda: (processes.stop_vllm(1) or ["127.0.0.1:8002"]),
                restart_gpu1=lambda: (processes.start_vllm(1, 64), processes.wait_ready([8002])),
                phase_file=PHASE_FILE, on_start=start_failover,
            )
            control.update(stage="teardown", phase="teardown", failover=failover_result)
            _write_phase("teardown")
            return {"status": "complete", "failover": failover_result}
    except Exception as exc:
        control.update(stage="error", error=f"{type(exc).__name__}: {exc}")
        raise
    finally:
        if recorder is not None:
            _write_phase("teardown")
        if processes is not None:
            processes.shutdown()
        if server is not None:
            server.shutdown()
            server.server_close()
        if recorder is not None and recorder.poll() is None:
            recorder.terminate()
            try:
                recorder.wait(timeout=45)
            except subprocess.TimeoutExpired:
                recorder.kill()
                recorder.wait(timeout=5)
        _commit_results_volume()
        if "control" in locals() and control.get().get("stage") != "error":
            control.update(stage="complete", phase="teardown")


def run_capacity_level(config: str, n: int, items: list[dict], results: Path,
                       api_key: str, system_prompt: str, phase_file: Path, *,
                       warmup: float = 10.0, measure: float = 60.0,
                       endpoint: str = "http://127.0.0.1:8080", timeout: float = 60.0) -> dict:
    from loadgen.loadgen import JsonlWriter, run_level
    writer = JsonlWriter(results / "serving" / "loadgen_raw.jsonl")
    try:
        level = run_level(config=config, n=n, run=1, items=items, writer=writer,
                          system_prompt=system_prompt, api_key=api_key, model="voc-lora",
                          endpoint=endpoint, timeout=timeout,
                          warmup=warmup, measure=measure, phase_file=phase_file)
        return level
    finally:
        writer.close()


def write_capacity_summary(results: Path, values: dict[str, Any]) -> None:
    from loadgen.loadgen import atomic_json
    atomic_json(results / "serving" / "summary.json", {
        "slo": {"ttft_p95_ms": 2000, "speed_p5_tps": 15.0, "error_rate_pct_lt": 1.0},
        **values,
    })


try:
    import modal
except ImportError:  # local CPU dry-run remains usable without Modal installed
    modal = None


RESULTS_VOLUME = None
if modal is not None:
    app = modal.App("p02-voc-hw-15b")
    DATA_VOLUME = modal.Volume.from_name("hw-data")
    CACHE_VOLUME = modal.Volume.from_name("hf-cache")
    RESULTS_VOLUME = modal.Volume.from_name("hw-results")
    image = (
        modal.Image.debian_slim(python_version="3.11")
        .apt_install("git", "nginx", "curl", "libgl1", "libgomp1")
        .pip_install(
            "torch==2.8.0", "transformers==4.57.1", "peft==0.18.0", "vllm==0.11.0",
            "datasets==3.3.2", "pyarrow==20.0.0", "numpy<2.3", "matplotlib",
            "requests", "accelerate", "huggingface-hub", "safetensors", "sentencepiece",
            "tokenizers<0.23",
        )
        .add_local_dir(str(AI_ROOT), remote_path="/root/hw/app/ai")
    )
    if RECORDER_SOURCE.is_file():
        image = image.add_local_file(str(RECORDER_SOURCE), remote_path="/root/hw/t0_kit/recorder.py")
    if MODAL_HIDDEN_ZIP:
        # Pass the path to Modal; local code never opens or inspects the archive.
        image = image.add_local_file(MODAL_HIDDEN_ZIP, remote_path="/tmp/hidden_eval_p02_voice_of_customer.zip")
    prompt_path = APP_ROOT / "results" / "train" / "prompt.md"
    if prompt_path.is_file():
        image = image.add_local_file(str(prompt_path), remote_path="/tmp/voc-prompt.md")

    @app.function(
        image=image,
        gpu="A10G:2",
        timeout=4 * 60 * 60,
        volumes={"/data": DATA_VOLUME, "/root/.cache/huggingface": CACHE_VOLUME,
                 "/vol": RESULTS_VOLUME},
        secrets=[modal.Secret.from_name("hw-api-key"), modal.Secret.from_name("hw-gh-15b")],
        retries=0,
    )
    def gpu_pipeline(proxy_token: str) -> dict:
        return run_gpu_lifecycle(proxy_token)

    @app.local_entrypoint()
    def main(dry_run: bool = False) -> None:
        if dry_run:
            local_dry_run()
            return
        if not MODAL_HIDDEN_ZIP:
            raise SystemExit("set VOC_HIDDEN_EVAL_ZIP to the hidden zip path; the local runner will pass it with Image.add_local_file")
        if not RECORDER_SOURCE.is_file():
            raise SystemExit(f"recorder.py not found; set RECORDER_PY (selected path: {RECORDER_SOURCE})")
        sys.path.insert(0, str(AI_ROOT))
        from modal_driver import drive
        import secrets
        drive(gpu_pipeline, RESULTS_VOLUME, secrets.token_urlsafe(32), Path(MODAL_HIDDEN_ZIP))
else:
    app = None

    def main(dry_run: bool = False) -> None:
        if dry_run:
            local_dry_run()
            return
        raise SystemExit("Modal SDK is unavailable; use --dry-run here or run this file with `modal run`")


if __name__ == "__main__":
    if "--dry-run" in sys.argv:
        local_dry_run()
    elif modal is None:
        main()
    else:
        # `modal run app/ai/modal_pipeline.py` uses the module-level local entrypoint.
        raise SystemExit("use `modal run app/ai/modal_pipeline.py` for a real GPU run")
