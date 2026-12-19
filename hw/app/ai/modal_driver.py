#!/usr/bin/env python3
"""Local half of the Modal run: GPU web switch, E2E flow, and scene GIFs.

For C1, the driver reads the first ten ordered messages through the shared safe
archive reader, holds them only in memory, and removes its temporary extraction.
It writes item IDs and result metadata, never message text, to local evidence.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

APP_ROOT = Path(__file__).resolve().parents[1]
GPU_WEB_PORT = os.environ.get("GPU_WEB_PORT", "3442")
WEB_URL = os.environ.get("VOC_LOCAL_WEB_URL", f"http://127.0.0.1:{GPU_WEB_PORT}")
COMPOSE_FILE = APP_ROOT / "docker-compose.yml"
GPU_OVERRIDE = APP_ROOT / "ai" / "docker-compose.gpu.yml"
HW_ROOT = APP_ROOT.parent
GIF_ROOT = HW_ROOT / "evidence" / "gif"
SERVING_ROOT = HW_ROOT / "results" / "serving"
E2E_RAW = HW_ROOT / "results" / "deploy" / "gpu-e2e-web.json"
E2E_REPORT = HW_ROOT / "results" / "deploy" / "E2E.md"
NGINX_ACCESS_LOG = SERVING_ROOT / "nginx_access.log"
NONCE = "msa8j5xlvo2p"
TAG = "hw-15b-msa8j5"
FINAL_STATUSES = {"OK", "WARN", "ALERT", "INVALID", "ERROR"}


class PipelineReportedError(RuntimeError):
    """The Modal lifecycle itself reported a terminal error state."""


def _add_warning(warnings: list[str], stage: str, exc: Exception) -> None:
    # Do not include arbitrary browser exception text: it can contain hidden C1 input.
    warning = f"{stage}: {type(exc).__name__}"
    safe_prefixes = (
        "gpu-e2e", "gpu-load", "gpu-failover", "the ten C1 ORDER",
        "could not set the C1 dispatcher", "web dispatcher probe failed",
        "NGINX access log", "C1 E2E capture",
    )
    if isinstance(exc, RuntimeError) and str(exc).startswith(safe_prefixes):
        warning += f" ({exc})"
    warnings.append(warning)


def _send_required_event(control_url: str, token: str, action: str, results_volume: Any,
                         warnings: list[str]) -> None:
    """Retry idempotent control events until accepted, pipeline error, or Ctrl-C."""
    reported = False
    while True:
        state = read_volume_json(results_volume, "run15b/control/status.json")
        if state and state.get("stage") == "error":
            raise PipelineReportedError(f"Modal pipeline failed: {state.get('error', 'unknown error')}")
        try:
            call_control(control_url, token, action)
            return
        except Exception as exc:
            if not reported:
                _add_warning(warnings, f"control event {action} will be retried", exc)
                reported = True
            time.sleep(2)


def _run_scene_with_event(label: str, action: Callable[[], None], event: str, *,
                          signal_before: bool, signal: Callable[[str], None],
                          warnings: list[str]) -> None:
    """Keep evidence failures local while always advancing the awaited lifecycle event."""
    if signal_before:
        signal(event)
    try:
        action()
    except PipelineReportedError:
        raise
    except Exception as exc:
        _add_warning(warnings, label, exc)
    finally:
        if not signal_before:
            signal(event)


def _make_gif_or_keep_video(video_path: Path, destination: Path, warnings: list[str], *,
                            stage: str, minimum_seconds: float = 0,
                            duration_limit: int | None = 20) -> None:
    try:
        _make_gif(video_path, destination, minimum_seconds=minimum_seconds,
                  duration_limit=duration_limit)
    except Exception as exc:
        raw_video = destination.with_suffix(".webm")
        try:
            raw_video.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(video_path, raw_video)
            retained = f"; raw recording retained at {raw_video}"
        except Exception:
            retained = ""
        warning = f"{stage}: GIF creation failed ({type(exc).__name__}){retained}"
        if isinstance(exc, RuntimeError) and str(exc).startswith(destination.name):
            warning += f" ({exc})"
        warnings.append(warning)


def load_c1_order(hidden_zip: Path, count: int = 10) -> list[dict[str, str]]:
    """Read the first ORDER items with the same safe extraction and hash checks as eval/loadgen."""
    if not hidden_zip.is_file():
        raise FileNotFoundError(f"hidden-eval archive not found: {hidden_zip}")
    sys.path.insert(0, str(APP_ROOT / "ai"))
    from eval.eval import safe_extract_hidden
    from loadgen.loadgen import read_items

    with tempfile.TemporaryDirectory(prefix="voc-c1-order-") as temporary:
        extracted = safe_extract_hidden(hidden_zip, Path(temporary) / "extract")
        ordered = read_items(extracted / "manifest.csv", extracted, nonce=NONCE)
        order_files = sorted(
            path for path in extracted.rglob("*")
            if path.is_file() and path.name.lower() in {"order", "order.txt"}
        )
        if order_files:
            recorded = re.split(r"[\s,]+", order_files[0].read_text(encoding="utf-8-sig").strip())
            expected = [row["id"] for row in ordered]
            if recorded and recorded[0].lower() == "id":
                recorded = recorded[1:]
            if not recorded or recorded != expected[:len(recorded)]:
                raise RuntimeError("archive ORDER file does not match voc_common.hidden_order")
        if len(ordered) < count:
            raise RuntimeError(f"hidden-eval manifest has fewer than {count} items")
        return [{"id": row["id"], "text": row["text"]} for row in ordered[:count]]


def read_volume_json(volume: Any, name: str) -> dict | None:
    try:
        raw = b"".join(volume.read_file(name))
        value = json.loads(raw.decode("utf-8"))
        return value if isinstance(value, dict) else None
    except (FileNotFoundError, OSError, ValueError, RuntimeError):
        return None


def call_control(url: str, token: str, action: str | None = None) -> dict:
    import requests
    endpoint = url.rstrip("/") + (f"/control/{action}" if action else "/status")
    response = requests.post(endpoint, headers={"Authorization": f"Bearer {token}"}, timeout=20) if action else requests.get(endpoint, timeout=20)
    response.raise_for_status()
    return response.json()


def wait_status(volume: Any, wanted: set[str], *, timeout: float, token: str | None = None) -> dict:
    deadline = time.time() + timeout
    last_state = None
    while time.time() < deadline:
        state = read_volume_json(volume, "run15b/control/status.json")
        if state:
            stage = state.get("stage")
            if stage != last_state:
                print(f"Modal stage: {stage}", flush=True)
                last_state = stage
            if stage == "error":
                raise PipelineReportedError(f"Modal pipeline failed: {state.get('error', 'unknown error')}")
            if stage in wanted:
                return state
            if stage == "serve-ready" and token:
                call_control(state["control_url"], token)
        time.sleep(3)
    raise TimeoutError(f"Modal pipeline did not reach {sorted(wanted)}")


def _wait_pipeline_stage(volume: Any, wanted: set[str], warnings: list[str], *,
                        token: str | None = None) -> dict:
    warned = False
    while True:
        try:
            return wait_status(volume, wanted, timeout=600, token=token)
        except TimeoutError:
            if not warned:
                _add_warning(warnings, f"still waiting for Modal stage {','.join(sorted(wanted))}",
                             TimeoutError())
                warned = True


def compose(*, gpu: bool, env: dict[str, str] | None = None) -> None:
    command = ["docker", "compose", "-f", str(COMPOSE_FILE)]
    if gpu:
        command += ["-f", str(GPU_OVERRIDE)]
    command += ["up", "-d", "--build", "web"]
    subprocess.run(command, cwd=APP_ROOT, env=env, check=True)


def login(page: Any, username: str) -> None:
    page.goto(WEB_URL + "/login", wait_until="domcontentloaded")
    page.get_by_test_id("login-username").fill(username)
    page.get_by_test_id("login-password").fill("Hw-test-pass")
    page.get_by_test_id("login-submit").click()
    page.wait_for_url("**/submit" if username.startswith("staff") else "**/telemetry", timeout=30_000)


def _recorded_page(browser: Any, temp_dir: Path) -> tuple[Any, Any, Any]:
    context = browser.new_context(
        viewport={"width": 1280, "height": 900},
        record_video_dir=str(temp_dir),
        record_video_size={"width": 1280, "height": 900},
    )
    page = context.new_page()
    return context, page, page.video


def _media_duration(path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        check=True, capture_output=True, text=True,
    )
    return float(result.stdout.strip())


def _make_gif(video_path: Path, destination: Path, *, minimum_seconds: float = 0,
              duration_limit: int | None = 20) -> None:
    if _media_duration(video_path) < minimum_seconds:
        raise RuntimeError(f"{video_path.name} is shorter than {minimum_seconds:g} seconds")
    destination.parent.mkdir(parents=True, exist_ok=True)
    palette = destination.with_suffix(".palette.png")
    duration_args = ["-t", str(duration_limit)] if duration_limit is not None else []
    encodings = ((10, 960, 128), (8, 840, 96), (6, 720, 64))
    for fps, width, colors in encodings:
        video_filter = f"fps={fps},scale={width}:-1:flags=lanczos"
        subprocess.run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(video_path),
            *duration_args, "-vf", f"{video_filter},palettegen=max_colors={colors}", str(palette),
        ], check=True)
        subprocess.run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(video_path),
            "-i", str(palette), *duration_args, "-lavfi",
            f"{video_filter}[x];[x][1:v]paletteuse=dither=bayer", "-loop", "0", str(destination),
        ], check=True)
        palette.unlink(missing_ok=True)
        if destination.stat().st_size <= 3 * 1024 * 1024:
            break
    if destination.stat().st_size > 3 * 1024 * 1024:
        raise RuntimeError(f"{destination.name} is larger than the 3 MB evidence limit after compression")
    if _media_duration(destination) < minimum_seconds:
        raise RuntimeError(f"{destination.name} is shorter than {minimum_seconds:g} seconds")


def _set_dispatcher_paused(context: Any, paused: bool) -> None:
    key = os.environ.get("GPU_TEST_KEY", "hw-test-key")
    response = context.request.post(
        WEB_URL + "/api/test/dispatcher", data={"paused": paused},
        headers={"x-test-key": key}, timeout=15_000,
    )
    if not response.ok:
        raise RuntimeError(f"could not set the C1 dispatcher pause state (HTTP {response.status})")


def _find_item_row(page: Any, item_no: int, text: str):
    rows = page.get_by_test_id("result-row")
    for index in range(rows.count()):
        row = rows.nth(index)
        if row.get_attribute("data-item") != str(item_no):
            continue
        displayed = row.locator(".result-text").inner_text().strip()
        if displayed == text:
            return row
    return None


def _wait_for_items(page: Any, ordered_items: list[dict[str, str]], *, final: bool) -> list[Any]:
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        found = [_find_item_row(page, index, item["text"])
                 for index, item in enumerate(ordered_items, start=1)]
        if all(found):
            statuses = [row.get_attribute("data-status") for row in found]
            if (all(status in FINAL_STATUSES for status in statuses) if final
                    else all(status in {"QUEUED", "PROCESSING"} for status in statuses)):
                return found
        page.wait_for_timeout(400)
    target = "final" if final else "pending"
    raise TimeoutError(f"the ten C1 ORDER items did not all reach {target} status")


def record_e2e(browser: Any, ordered_items: list[dict[str, str]],
               warnings: list[str] | None = None) -> dict[str, Any]:
    warnings = warnings if warnings is not None else []
    capture: dict[str, Any] = {"items": []}
    with tempfile.TemporaryDirectory(prefix="voc-gpu-e2e-") as temp:
        context, page, video = _recorded_page(browser, Path(temp))
        recording_started = time.monotonic()
        paused = False
        try:
            login(page, "staff1")
            _set_dispatcher_paused(context, True)
            paused = True
            page.get_by_test_id("submit-text").fill("\n".join(item["text"] for item in ordered_items))
            page.get_by_test_id("submit-send").click()
            page.get_by_role("status").wait_for(timeout=30_000)
            page.goto(WEB_URL + "/results", wait_until="domcontentloaded")
            pending_rows = _wait_for_items(page, ordered_items, final=False)
            initial_statuses = [row.get_attribute("data-status") for row in pending_rows]
            # Keep the queued state visible in the recording before releasing the worker.
            page.wait_for_timeout(1200)
            _set_dispatcher_paused(context, False)
            paused = False
            _wait_for_items(page, ordered_items, final=True)
            for item_no, item in enumerate(ordered_items, start=1):
                row = _find_item_row(page, item_no, item["text"])
                assert row is not None
                capture["items"].append({
                    "order": item_no,
                    "id": item["id"],
                    "item_no": item_no,
                    "status": row.get_attribute("data-status"),
                    "status_history": [initial_statuses[item_no - 1], row.get_attribute("data-status")],
                    "request_id": row.get_attribute("data-request-id") or "",
                    "x_upstream": row.get_attribute("data-upstream") or "",
                })
            page.get_by_test_id("build-stamp").wait_for()
            capture["statuses_captured_at"] = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
            # Leave enough recorded footage for the required full browser story.
            minimum_ms = 10_500
            remaining_ms = minimum_ms - int((time.monotonic() - recording_started) * 1000)
            if remaining_ms > 0:
                page.wait_for_timeout(remaining_ms)
        finally:
            if paused:
                try:
                    _set_dispatcher_paused(context, False)
                except Exception as exc:
                    _add_warning(warnings, "resuming C1 dispatcher", exc)
            try:
                context.close()
            except Exception as exc:
                _add_warning(warnings, "closing gpu-e2e browser context", exc)
            try:
                _make_gif_or_keep_video(Path(video.path()), GIF_ROOT / "gpu-e2e.gif", warnings,
                                        stage="gpu-e2e", minimum_seconds=10, duration_limit=None)
            except Exception as exc:
                _add_warning(warnings, "saving gpu-e2e recording", exc)
    return capture


def _login_telemetry(browser: Any, *, video_dir: Path | None = None):
    if video_dir is None:
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        page = context.new_page()
        login(page, "admin1")
        page.goto(WEB_URL + "/telemetry", wait_until="domcontentloaded")
        page.get_by_test_id("build-stamp").wait_for()
        return context, page, None
    context, page, video = _recorded_page(browser, video_dir)
    login(page, "admin1")
    page.goto(WEB_URL + "/telemetry", wait_until="domcontentloaded")
    page.get_by_test_id("build-stamp").wait_for()
    return context, page, video


def prepare_submitter(browser: Any):
    import json as json_module
    context = browser.new_context(viewport={"width": 1000, "height": 800})
    page = context.new_page()
    login(page, "staff1")
    return context, page


def nudge_dispatcher(context: Any, index: int) -> None:
    body = json.dumps({"text": f"GPU telemetry probe {index:03d}: ส่งสินค้าแล้ว คุณภาพดีค่ะ", "urgent": False})
    response = context.request.post(WEB_URL + "/api/batches", data=body,
                                    headers={"Content-Type": "application/json"}, timeout=15_000)
    if response.status not in (200, 201):
        raise RuntimeError(f"web dispatcher probe failed with HTTP {response.status}")


def record_load(browser: Any, state: dict, token: str,
                warnings: list[str] | None = None) -> None:
    warnings = warnings if warnings is not None else []
    with tempfile.TemporaryDirectory(prefix="voc-gpu-load-") as temp:
        context, page, video = _login_telemetry(browser, video_dir=Path(temp))
        staff_context = None
        try:
            staff_context, _staff_page = prepare_submitter(browser)
            deadline = time.time() + 18
            index = 1
            while time.time() < deadline:
                try:
                    nudge_dispatcher(staff_context, index)
                except Exception as exc:
                    _add_warning(warnings, f"gpu-load nudge {index}", exc)
                index += 1
                page.wait_for_timeout(3000)
        finally:
            if staff_context is not None:
                try:
                    staff_context.close()
                except Exception as exc:
                    _add_warning(warnings, "closing gpu-load submitter context", exc)
            try:
                context.close()
            except Exception as exc:
                _add_warning(warnings, "closing gpu-load browser context", exc)
            try:
                _make_gif_or_keep_video(Path(video.path()), GIF_ROOT / "gpu-load.gif", warnings,
                                        stage="gpu-load")
            except Exception as exc:
                _add_warning(warnings, "saving gpu-load recording", exc)


def record_failover(browser: Any, state: dict, token: str,
                    warnings: list[str] | None = None) -> None:
    warnings = warnings if warnings is not None else []
    control_url = state["control_url"]
    started: float | None = None
    deadline = time.time() + 30
    while time.time() < deadline:
        current = call_control(control_url, token)
        if current.get("stage") == "failover-running" and current.get("t0_utc"):
            raw = current["t0_utc"]
            started = datetime.fromisoformat(raw.replace("Z", "+00:00")).timestamp()
            break
        time.sleep(0.2)
    if started is None:
        raise TimeoutError("Modal failover did not start")
    target = started + 25.0
    if time.time() < target:
        time.sleep(target - time.time())
    with tempfile.TemporaryDirectory(prefix="voc-gpu-failover-") as temp:
        context, page, video = _login_telemetry(browser, video_dir=Path(temp))
        staff_context = None
        try:
            staff_context, _staff_page = prepare_submitter(browser)
            page.wait_for_timeout(max(0, int((started + 31.0 - time.time()) * 1000)))
            try:
                nudge_dispatcher(staff_context, 901)
            except Exception as exc:
                _add_warning(warnings, "gpu-failover nudge", exc)
            page.wait_for_timeout(max(0, int((started + 45.0 - time.time()) * 1000)))
        finally:
            if staff_context is not None:
                try:
                    staff_context.close()
                except Exception as exc:
                    _add_warning(warnings, "closing gpu-failover submitter context", exc)
            try:
                context.close()
            except Exception as exc:
                _add_warning(warnings, "closing gpu-failover browser context", exc)
            try:
                _make_gif_or_keep_video(Path(video.path()), GIF_ROOT / "gpu-failover.gif", warnings,
                                        stage="gpu-failover")
            except Exception as exc:
                _add_warning(warnings, "saving gpu-failover recording", exc)


def copy_serving_results() -> None:
    destination = SERVING_ROOT
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="voc-serving-results-", dir=APP_ROOT) as temporary:
        downloaded = Path(temporary) / "download"
        subprocess.run(["modal", "volume", "get", "hw-results", "run15b/results/serving", str(downloaded)],
                       cwd=APP_ROOT, check=True)
        summaries = list(downloaded.rglob("summary.json"))
        if len(summaries) != 1:
            raise RuntimeError("Modal serving volume download did not contain exactly one summary.json")
        source = summaries[0].parent
        for item in source.iterdir():
            target = destination / item.name
            if item.is_dir():
                if target.exists():
                    shutil.rmtree(target)
                shutil.copytree(item, target)
            else:
                shutil.copy2(item, target)


def drive(gpu_pipeline: Any, results_volume: Any, token: str, hidden_zip: Path) -> None:
    """Spawn the single remote container and keep evidence failures out of its lifecycle."""
    import modal  # noqa: F401
    from playwright.sync_api import sync_playwright

    missing_media_tools = [name for name in ("ffmpeg", "ffprobe") if shutil.which(name) is None]
    if missing_media_tools:
        raise SystemExit("install ffmpeg (including ffprobe) before starting the GPU run; missing: "
                         + ", ".join(missing_media_tools))
    if not hidden_zip.is_file():
        raise FileNotFoundError(f"VOC_HIDDEN_EVAL_ZIP not found: {hidden_zip}")

    warnings: list[str] = []
    token_env = dict(os.environ)
    token_env["GPU_PROXY_KEY"] = token
    call = gpu_pipeline.spawn(token)
    compose_attempted = False
    control_url: str | None = None
    pipeline_terminal = False
    pipeline_failed = False
    interrupted = False
    browser = None
    playwright_manager = None
    gpu_web_ready = False
    try:
        state = _wait_pipeline_stage(results_volume, {"serve-ready"}, warnings)
        control_url = state["control_url"].rstrip("/")
        token_env["GPU_AI_BASE_URL"] = control_url + "/proxy"
        token_env["GPU_INSTANCE_ID"] = state.get("instance_id", "modal")
        token_env["GPU_WEB_PORT"] = GPU_WEB_PORT
        compose_attempted = True
        try:
            compose(gpu=True, env=token_env)
        except Exception as exc:
            _add_warning(warnings, "switching local web to GPU mode", exc)
        else:
            import requests
            deadline = time.time() + 600
            healthy = False
            while time.time() < deadline:
                try:
                    if requests.get(WEB_URL + "/api/health", timeout=3).ok:
                        healthy = True
                        break
                except requests.RequestException:
                    pass
                time.sleep(3)
            if not healthy:
                _add_warning(warnings, "local GPU-mode web health check", TimeoutError())
            gpu_web_ready = healthy

        try:
            GIF_ROOT.mkdir(parents=True, exist_ok=True)
        except Exception as exc:
            _add_warning(warnings, "creating GPU evidence directory", exc)
        try:
            ordered_items = load_c1_order(hidden_zip)
        except Exception as exc:
            ordered_items = None
            _add_warning(warnings, "loading C1 ORDER items", exc)

        try:
            playwright_manager = sync_playwright()
            playwright = playwright_manager.start()
            browser = playwright.chromium.launch(headless=True)
        except Exception as exc:
            _add_warning(warnings, "starting evidence browser", exc)

        def signal(action: str) -> None:
            assert control_url is not None
            _send_required_event(control_url, token, action, results_volume, warnings)

        def capture_e2e() -> None:
            if browser is None or ordered_items is None or not gpu_web_ready:
                raise RuntimeError("gpu-e2e capture prerequisites are unavailable")
            capture = record_e2e(browser, ordered_items, warnings)
            capture.update({"tag": TAG, "instance_id": state.get("instance_id", "modal")})
            atomic_json(E2E_RAW, capture)
            upstream_ports = {
                entry["x_upstream"].split(":")[-1]
                for entry in capture["items"] if entry["x_upstream"]
            }
            if not {"8001", "8002"}.issubset(upstream_ports):
                raise RuntimeError("gpu-e2e browser scene did not reach both GPU upstreams")

        _run_scene_with_event("gpu-e2e evidence", capture_e2e, "e2e_done",
                              signal_before=False, signal=signal, warnings=warnings)

        state = _wait_pipeline_stage(results_volume, {"gpu-load-ready"}, warnings, token=token)

        def capture_load() -> None:
            if browser is None or not gpu_web_ready:
                raise RuntimeError("gpu-load browser is unavailable")
            record_load(browser, state, token, warnings)

        _run_scene_with_event("gpu-load evidence", capture_load, "begin_c3",
                              signal_before=True, signal=signal, warnings=warnings)

        state = _wait_pipeline_stage(results_volume, {"failover-ready"}, warnings, token=token)

        def capture_failover() -> None:
            if browser is None or not gpu_web_ready:
                raise RuntimeError("gpu-failover browser is unavailable")
            record_failover(browser, state, token, warnings)

        _run_scene_with_event("gpu-failover evidence", capture_failover, "begin_failover",
                              signal_before=True, signal=signal, warnings=warnings)

        _wait_pipeline_stage(results_volume, {"complete"}, warnings)
        try:
            call.get()
        except Exception as exc:
            pipeline_terminal = True
            pipeline_failed = True
            raise PipelineReportedError(f"Modal run ended with an error ({type(exc).__name__})") from exc
        pipeline_terminal = True
    except KeyboardInterrupt:
        interrupted = True
        raise
    except PipelineReportedError:
        pipeline_failed = True
        try:
            call.get()
        except KeyboardInterrupt:
            interrupted = True
            raise
        except Exception:
            # The terminal status is authoritative; get() waits for remote teardown.
            pass
        pipeline_terminal = True
        raise
    finally:
        if browser is not None:
            try:
                browser.close()
            except Exception as exc:
                _add_warning(warnings, "closing evidence browser", exc)
        if playwright_manager is not None:
            try:
                playwright_manager.stop()
            except Exception as exc:
                _add_warning(warnings, "stopping Playwright", exc)

        if pipeline_terminal:
            try:
                copy_serving_results()
            except Exception as exc:
                _add_warning(warnings, "copying serving results", exc)
            try:
                write_e2e_report(E2E_RAW, NGINX_ACCESS_LOG, E2E_REPORT)
            except Exception as exc:
                warning = ("creating E2E.md failed; after fixing the evidence inputs, rerun "
                           "`python3 app/ai/modal_driver.py --build-e2e-report` from the app directory")
                _add_warning(warnings, warning, exc)

        if interrupted and control_url:
            try:
                call_control(control_url, token, "abort")
            except Exception as exc:
                _add_warning(warnings, "sending Ctrl-C abort to Modal", exc)
        if interrupted or pipeline_failed:
            try:
                call.cancel()
            except Exception as exc:
                _add_warning(warnings, "cancelling Modal call", exc)

        if compose_attempted:
            try:
                compose(gpu=False)
            except Exception as exc:
                _add_warning(warnings, "restoring local mock web mode", exc)

        if warnings:
            print("GPU run warnings:", flush=True)
            for warning in warnings:
                print(f"- {warning}", flush=True)
        elif pipeline_terminal and not pipeline_failed:
            print(f"Modal pipeline complete; serving outputs: {SERVING_ROOT}; GPU GIFs: {GIF_ROOT}; E2E report: {E2E_REPORT}")


def parse_nginx_access_log(path: Path, wanted_ids: set[str]) -> dict[str, dict[str, str]]:
    found: dict[str, dict[str, str]] = {}
    with path.open(encoding="utf-8", errors="replace") as handle:
        for line in handle:
            fields = line.rstrip("\n").split("|")
            if len(fields) != 9 or fields[0] not in wanted_ids:
                continue
            request_id, msec, upstream, _upstream_time, request_time, status, method, uri, tag = fields
            if not msec.replace(".", "", 1).isdigit():
                continue
            completed = datetime.fromtimestamp(float(msec), timezone.utc)
            found[request_id] = {
                "request_id": request_id,
                "x_upstream": upstream.strip(),
                "http": status,
                "msec_utc": completed.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                "request_time": request_time,
                "method": method,
                "uri": uri,
                "tag": tag,
            }
    return found


def build_e2e_markdown(capture: dict[str, Any], access_log: Path) -> str:
    items = capture.get("items", [])
    if len(items) != 10:
        raise RuntimeError("C1 E2E capture must contain exactly ten ordered items")
    request_ids = {str(item.get("request_id", "")) for item in items}
    if "" in request_ids:
        raise RuntimeError("one or more C1 items have no NGINX request_id")
    requests = parse_nginx_access_log(access_log, request_ids)
    missing = request_ids - requests.keys()
    if missing:
        raise RuntimeError(f"NGINX access log is missing {len(missing)} C1 request(s)")

    lines = [
        "# GPU end-to-end browser evidence", "",
        f"- Instance: `{capture.get('instance_id', 'unknown')}`",
        f"- Tag: `{capture.get('tag', TAG)}`",
        f"- Captured: `{capture.get('statuses_captured_at', 'unknown')}`",
        "- NGINX source: `results/serving/nginx_access.log`", "",
        "## ORDER items and displayed final status", "",
        "| ORDER | ID | Item | Status shown | Status changes |",
        "|---:|---|---:|---|---|",
    ]
    for item in items:
        history = " → ".join(str(status) for status in item.get("status_history", []))
        lines.append(f"| {item['order']} | `{item['id']}` | {item['item_no']} | {item['status']} | {history} |")
    lines += [
        "", "## Requests received by NGINX from the web", "",
        "| request_id | x_upstream | HTTP | `$msec` (UTC) | request_time (s) |",
        "|---|---|---:|---|---:|",
    ]
    for item in items:
        request = requests[item["request_id"]]
        lines.append(
            f"| `{request['request_id']}` | `{request['x_upstream']}` | {request['http']} "
            f"| {request['msec_utc']} | {request['request_time']} |"
        )
    return "\n".join(lines) + "\n"


def write_e2e_report(capture_path: Path = E2E_RAW,
                     access_log: Path = NGINX_ACCESS_LOG,
                     output_path: Path = E2E_REPORT) -> None:
    capture = json.loads(capture_path.read_text(encoding="utf-8"))
    report = build_e2e_markdown(capture, access_log)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(report, encoding="utf-8")


def atomic_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def local_dry_run() -> None:
    """Check local-only driver assets without Modal, Docker, Playwright, or GPU."""
    required = (COMPOSE_FILE, GPU_OVERRIDE, APP_ROOT / "ai" / "loadgen" / "loadgen.py")
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise SystemExit("driver dry-run missing: " + ", ".join(missing))
    override = GPU_OVERRIDE.read_text(encoding="utf-8")
    for required_text in ("AI_MODE: gpu", "AI_BASE_URL:", "AI_API_KEY:", "GPU_WEB_PORT:-3442}:3430"):
        if required_text not in override:
            raise SystemExit(f"GPU compose override missing {required_text!r}")
    if "${WEB_PORT" in override:
        raise SystemExit("GPU compose override must not reuse the NGINX WEB_PORT")
    if "TEST_KEY: ${GPU_TEST_KEY:-hw-test-key}" not in override:
        raise SystemExit("GPU compose override must expose the configurable local test key")
    if GPU_WEB_PORT == os.environ.get("WEB_PORT", "3430"):
        raise SystemExit("GPU_WEB_PORT must stay separate from the NGINX WEB_PORT")
    print(f"Modal local-driver dry-run: PASS (GPU web port {GPU_WEB_PORT}, C1 archive reader, hw evidence paths)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--build-e2e-report", action="store_true",
                        help="rebuild results/deploy/E2E.md from captured browser metadata and serving log")
    args = parser.parse_args()
    if args.dry_run:
        local_dry_run()
        return
    if args.build_e2e_report:
        write_e2e_report()
        print(f"Wrote {E2E_REPORT}")
        return
    parser.error("the Modal app local entrypoint calls drive(); run `modal run app/ai/modal_pipeline.py`")


if __name__ == "__main__":
    main()
