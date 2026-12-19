"""Local driver for modal_pipeline.py: starts the GPU run, follows its phases through the hw15b-ctl Dict,
switches the local web to AI_MODE=gpu for the serve/load/failover phases and records the three GPU GIFs.

  python run_modal_pipeline.py --out-gif-dir <dir> [--epochs 1] [--max-samples 0] [--dry-run]
Needs: modal CLI login, docker compose project "id15-track-b" (web on :3432), node + playwright, the unzipped hidden eval.
The local web DB is backed up first and restored at the end; the web goes back to its previous compose config.
"""
import argparse, json, os, re, subprocess, sys, time, urllib.error, urllib.request

import modal

HERE = os.path.dirname(os.path.abspath(__file__))
HW_APP = os.path.dirname(HERE)
HW = os.path.dirname(HW_APP)
CTL = modal.Dict.from_name("hw15b-ctl", create_if_missing=True)


def sh(cmd, **kw):
    print("+", cmd if isinstance(cmd, str) else " ".join(cmd), flush=True)
    return subprocess.run(cmd, shell=isinstance(cmd, str), check=True, **kw)


def env_file(path):
    out = {}
    for l in open(path):
        if "=" in l and not l.lstrip().startswith("#"):
            k, v = l.rstrip("\n").split("=", 1)
            out[k.strip()] = v
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=1)
    ap.add_argument("--max-samples", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--out-gif-dir", required=True)
    ap.add_argument("--compose", nargs="+", required=True, help="compose -f files for the web (in order)")
    ap.add_argument("--work", required=True, help="scratch dir: hidden eval, overrides, db backup, logs")
    ap.add_argument("--traffic-dir", required=True, help="file with validation texts (one per line) used as web traffic")
    ap.add_argument("--playwright", required=True)
    ap.add_argument("--attach", action="store_true", help="re-attach to the running app (log in --work) after the driver died")
    ap.add_argument("--resume", action="store_true", help="reuse train/eval outputs on the volume; redo serve/load/failover only")
    a = ap.parse_args()
    os.makedirs(a.out_gif_dir, exist_ok=True)
    os.makedirs(a.work, exist_ok=True)
    env = env_file(os.path.join(HW_APP, ".env"))
    key, nonce = env["AI_API_KEY"], env["NONCE"]
    hidden = os.path.join(a.work, "hidden_eval")
    if not os.path.isdir(hidden):
        sh(["unzip", "-q", "-o", "/Users/admin/Labs/05_Final_Homework/t0_kit/hidden_eval/hidden_eval_p02_voice_of_customer.zip", "-d", a.work])
    compose = ["docker", "compose", "-p", "id15-track-b"] + sum((["-f", f] for f in a.compose), [])
    backup = os.path.join(a.work, "web-db.dump")
    sh(f"docker exec id15-track-b-db-1 pg_dump -U postgres -Fc hw > {backup}")

    modal_bin = os.path.join(os.path.dirname(sys.executable), "modal")
    cmd = [modal_bin, "run", "--detach", os.path.join(HERE, "modal_pipeline.py"), "--epochs", str(a.epochs), "--max-samples", str(a.max_samples)]
    if a.dry_run:
        cmd.append("--dry-run")
    if a.resume:
        cmd.append("--resume")
    if a.attach:  # the app keeps running remotely; only the driver loop restarts
        log = open(os.path.join(a.work, "modal_run.log"), "a")
        proc = None
        print(f"attached to the running app (log {log.name})", flush=True)
    else:
        CTL.clear()
        log = open(os.path.join(a.work, "modal_run.log"), "w")
        proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, cwd=HW, env={**os.environ, "HW_AI_API_KEY": key})
        print(f"modal run started (log {log.name})", flush=True)

    log_start = len(open(log.name).read()) if a.attach else 0  # tracebacks written before attaching are old news
    seen, web_gpu, scenes = None, False, {}

    def scene(name, extra):
        e = {**os.environ, "PLAYWRIGHT_PATH": a.playwright, "BASE_URL": "http://127.0.0.1:3432", "SCENE": name,
             "GIF_OUT": os.path.join(a.out_gif_dir, f"gpu-{name}.gif"), "TRAFFIC_FILE": a.traffic_dir, **extra}
        r = subprocess.run(["node", os.path.join(HW, "test/e2e/gpu_scenes.mjs")], env=e, capture_output=True, text=True)
        scenes[name] = (r.returncode, r.stdout[-1500:], r.stderr[-1500:])
        print(f"[scene {name}] rc={r.returncode}\n{r.stdout[-1500:]}{r.stderr[-800:]}", flush=True)

    try:
        while True:
            try:
                st = CTL.get("status")
            except modal.exception.ConnectionError as e:  # a brief network drop must not kill the run
                print(f"CTL read failed, retrying: {e}", flush=True)
                time.sleep(10)
                continue
            if st != seen:
                print(f"{time.strftime('%H:%M:%S')} status={st} phase={CTL.get('phase')}", flush=True)
                seen = st
            if "Traceback (most recent call last)" in open(log.name).read()[log_start:]:
                raise SystemExit(f"GPU run raised an exception, see {log.name}")
            if proc is not None and proc.poll() is not None and st not in ("done",):
                time.sleep(5)
                if CTL.get("status") != "done":
                    raise SystemExit(f"modal run exited rc={proc.returncode}, see {log.name}")
            if st == "serve_ready" and not web_gpu:
                url = CTL["url"]
                req = urllib.request.Request(url + "/health")
                print("tunnel health:", urllib.request.urlopen(req, timeout=30).read()[:200], flush=True)
                body = json.dumps({"model": "trained", "max_tokens": 4, "messages": [{"role": "user", "content": "ok"}]}).encode()
                probe = urllib.request.Request(url + "/v1/chat/completions", data=body, method="POST",
                                               headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
                try:
                    urllib.request.urlopen(probe, timeout=30)
                except urllib.error.HTTPError as e:  # only 401 matters here, 401 means the key in .env is wrong
                    if e.code == 401:
                        raise SystemExit("AI_API_KEY in hw/app/.env does not match the hw-api-key Modal secret")
                ov = os.path.join(a.work, "override-gpu.yml")
                open(ov, "w").write(json.dumps({"services": {"web": {"environment": {
                    "AI_MODE": "gpu", "AI_BASE_URL": url, "AI_API_KEY": key, "MODAL_TASK_ID": CTL.get("task_id") or "",
                    "GIT_COMMIT_SHORT": subprocess.run(["git", "-C", HW, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()}}}}))
                sh(compose + ["-f", ov, "up", "-d", "web"], cwd=HW_APP)
                time.sleep(8)
                sh(["curl", "-s", "-X", "POST", "-H", "X-Test-Key: " + env.get("TEST_KEY", "hw-test-key"), "http://127.0.0.1:3432/api/test/reset"])
                web_gpu = True
                scene("e2e", {"NONCE": nonce, "HIDDEN_DIR": hidden})
                CTL["go_load"] = 1
            if st == "c3" and "load" not in scenes:
                time.sleep(20)  # let c3 ramp up
                scene("load", {})
            if st == "failover" and "failover" not in scenes:
                scene("failover", {"FAILOVER_T0": str(CTL["failover_t0"])})
            if st == "failover_done":
                CTL["go_teardown"] = 1
            if st == "done":
                print("final_push_ok:", CTL.get("final_push_ok"), flush=True)
                break
            time.sleep(3)
    finally:
        if CTL.get("status") != "done":  # never leave a GPU container billing after a failure
            m = re.search(r"(ap-[A-Za-z0-9]+)", open(log.name).read())
            if m:
                subprocess.run([modal_bin, "app", "stop", "-y", m.group(1)])
        if web_gpu:
            sh(compose + ["up", "-d", "web"], cwd=HW_APP)
            time.sleep(8)
            sh(f"docker exec -i id15-track-b-db-1 pg_restore -U postgres -d hw --clean --if-exists --no-owner < {backup}")
        json.dump({k: v[0] for k, v in scenes.items()}, open(os.path.join(a.work, "scenes.json"), "w"))
    print("scenes:", {k: v[0] for k, v in scenes.items()})


if __name__ == "__main__":
    main()
