"""CPU-only coverage for B10 round 3; the hidden-eval archive is always synthetic here."""
from __future__ import annotations

import csv
import contextlib
import hashlib
import io
import sys
import tempfile
import types
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app" / "ai"))
sys.path.insert(0, str(ROOT / "app" / "ai" / "train"))

import modal_driver  # noqa: E402
from voc_common import NONCE, hidden_order  # noqa: E402


class ModalDriverRound3Test(unittest.TestCase):
    def test_gpu_dry_run_checks_separate_host_port_and_evidence_wiring(self):
        modal_driver.local_dry_run()
        self.assertEqual(modal_driver.GIF_ROOT, ROOT / "evidence" / "gif")
        self.assertEqual(modal_driver.SERVING_ROOT, ROOT / "results" / "serving")

    def test_c1_reads_first_ten_order_from_a_fake_archive_and_cleans_extraction(self):
        with tempfile.TemporaryDirectory(prefix="voc-fake-hidden-") as temporary:
            root = Path(temporary)
            archive_path = root / "synthetic-hidden.zip"
            messages = {f"fake-{index:03d}": f"synthetic C1 message {index}" for index in range(14)}
            ordered_ids = hidden_order(messages, nonce=NONCE)
            with zipfile.ZipFile(archive_path, "w") as archive:
                manifest_path = root / "manifest.csv"
                with manifest_path.open("w", encoding="utf-8", newline="") as handle:
                    writer = csv.DictWriter(handle, fieldnames=("id", "sha256"))
                    writer.writeheader()
                    for item_id, message in messages.items():
                        writer.writerow({"id": item_id, "sha256": hashlib.sha256(message.encode()).hexdigest()})
                archive.write(manifest_path, "fake-eval/manifest.csv")
                order_path = root / "ORDER"
                order_path.write_text("\n".join(ordered_ids) + "\n", encoding="utf-8")
                archive.write(order_path, "fake-eval/ORDER")
                for item_id, message in messages.items():
                    message_path = root / f"{item_id}.txt"
                    message_path.write_text(message, encoding="utf-8")
                    archive.write(message_path, f"fake-eval/{item_id}.txt")

            before = set(root.iterdir())
            actual = modal_driver.load_c1_order(archive_path)
            expected_ids = hidden_order(messages, nonce=NONCE)[:10]
            self.assertEqual([row["id"] for row in actual], expected_ids)
            self.assertEqual([row["text"] for row in actual], [messages[item_id] for item_id in expected_ids])
            self.assertEqual(set(root.iterdir()), before)

    def test_report_matches_capture_to_nginx_fields_and_converts_msec_to_utc(self):
        with tempfile.TemporaryDirectory(prefix="voc-e2e-report-") as temporary:
            root = Path(temporary)
            rows = []
            lines = []
            for order in range(1, 11):
                request_id = f"{order:032x}"
                rows.append({
                    "order": order, "id": f"fake-{order:03d}", "item_no": order,
                    "status": "OK", "status_history": ["QUEUED", "OK"],
                    "request_id": request_id, "x_upstream": "127.0.0.1:8001",
                })
                lines.append(
                    f"{request_id}|1797753600.125|127.0.0.1:8001|0.050|0.051|200|"
                    "POST|/v1/chat/completions|hw-15b-msa8j5"
                )
            access_log = root / "nginx_access.log"
            access_log.write_text("\n".join(lines) + "\n", encoding="utf-8")
            report = modal_driver.build_e2e_markdown(
                {"instance_id": "modal-test-instance", "tag": "hw-15b-msa8j5", "items": rows},
                access_log,
            )
            self.assertIn("modal-test-instance", report)
            self.assertIn("| 1 | `fake-001` | 1 | OK | QUEUED → OK |", report)
            self.assertIn("`00000000000000000000000000000001`", report)
            self.assertIn("| 2026-12-20T08:00:00.125Z |", report)
            self.assertEqual(report.count("| `000000000000000000000000000000"), 10)

    def test_gif_failure_is_warning_and_pipeline_events_and_outputs_still_advance(self):
        with tempfile.TemporaryDirectory(prefix="voc-driver-nonfatal-") as temporary:
            root = Path(temporary)
            hidden_zip = root / "synthetic-hidden.zip"
            hidden_zip.write_bytes(b"synthetic fixture only")
            volume_state = {"stage": "serve-ready", "control_url": "http://control",
                            "instance_id": "fake-modal"}
            events: list[str] = []
            cancel_calls: list[str] = []
            compose_calls: list[bool] = []
            output_calls: list[str] = []

            class FakeCall:
                def get(self):
                    output_calls.append("pipeline-end")
                    return None

                def cancel(self):
                    cancel_calls.append("cancel")

            class FakePipeline:
                def spawn(self, _token):
                    return FakeCall()

            class FakeBrowser:
                def close(self):
                    return None

            class FakePlaywright:
                chromium = types.SimpleNamespace(launch=lambda **_kwargs: FakeBrowser())

            class FakePlaywrightManager:
                def start(self):
                    return FakePlaywright()

                def stop(self):
                    return None

            def fake_control(_url, _token, action=None):
                if action is None:
                    return dict(volume_state)
                events.append(action)
                volume_state["stage"] = {
                    "e2e_done": "gpu-load-ready",
                    "begin_c3": "failover-ready",
                    "begin_failover": "complete",
                }[action]
                return {"accepted": action}

            def fake_record_e2e(_browser, _items, warnings):
                video = root / "gpu-e2e-source.webm"
                video.write_bytes(b"synthetic recording")
                modal_driver._make_gif_or_keep_video(
                    video, modal_driver.GIF_ROOT / "gpu-e2e.gif", warnings,
                    stage="gpu-e2e", minimum_seconds=10, duration_limit=None,
                )
                return {"items": [
                    {"order": i, "id": f"fake-{i:03d}", "item_no": i,
                     "status": "OK", "request_id": f"{i:032x}",
                     "x_upstream": f"127.0.0.1:{8001 if i % 2 else 8002}"}
                    for i in range(1, 11)
                ]}

            def fake_requests_get(_url, **_kwargs):
                return types.SimpleNamespace(ok=True)

            def fake_report(*_args):
                output_calls.append("report")
                raise RuntimeError("synthetic missing access log")

            requests_module = types.ModuleType("requests")
            requests_module.get = fake_requests_get
            modal_module = types.ModuleType("modal")
            playwright_module = types.ModuleType("playwright")
            sync_api_module = types.ModuleType("playwright.sync_api")
            sync_api_module.sync_playwright = lambda: FakePlaywrightManager()
            playwright_module.sync_api = sync_api_module

            with (
                patch.dict(sys.modules, {
                    "modal": modal_module,
                    "playwright": playwright_module,
                    "playwright.sync_api": sync_api_module,
                    "requests": requests_module,
                }),
                patch.object(modal_driver.shutil, "which", side_effect=lambda name: f"/bin/{name}"),
                patch.object(modal_driver, "read_volume_json", side_effect=lambda *_args: dict(volume_state)),
                patch.object(modal_driver, "call_control", side_effect=fake_control),
                patch.object(modal_driver, "compose", side_effect=lambda *, gpu, env=None: compose_calls.append(gpu)),
                patch.object(modal_driver, "load_c1_order", return_value=[{"id": str(i), "text": "synthetic"} for i in range(10)]),
                patch.object(modal_driver, "record_e2e", side_effect=fake_record_e2e),
                patch.object(modal_driver, "_make_gif", side_effect=RuntimeError(
                    "gpu-e2e.gif is shorter than 10 seconds")),
                patch.object(modal_driver, "record_load"),
                patch.object(modal_driver, "record_failover"),
                patch.object(modal_driver, "copy_serving_results", side_effect=lambda: output_calls.append("copy")),
                patch.object(modal_driver, "write_e2e_report", side_effect=fake_report),
                patch.object(modal_driver, "E2E_RAW", root / "gpu-e2e-web.json"),
                patch.object(modal_driver, "GIF_ROOT", root / "gif"),
            ):
                captured_stdout = io.StringIO()
                with contextlib.redirect_stdout(captured_stdout):
                    modal_driver.drive(FakePipeline(), object(), "cpu-token", hidden_zip)

            self.assertEqual(events, ["e2e_done", "begin_c3", "begin_failover"])
            self.assertNotIn("abort", events)
            self.assertEqual(cancel_calls, [])
            self.assertEqual(compose_calls, [True, False])
            self.assertEqual(output_calls, ["pipeline-end", "copy", "report"])
            self.assertTrue((root / "gif" / "gpu-e2e.webm").is_file())
            self.assertIn("python3 app/ai/modal_driver.py --build-e2e-report", captured_stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
