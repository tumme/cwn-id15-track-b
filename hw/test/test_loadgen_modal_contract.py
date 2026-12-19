"""CPU contract coverage for the kwargs used by the Modal controller."""
from __future__ import annotations

import csv
import ast
import hashlib
import json
import re
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
AI_ROOT = ROOT / "app" / "ai"
sys.path.insert(0, str(AI_ROOT))
sys.path.insert(0, str(AI_ROOT / "train"))

from loadgen import loadgen as lg  # noqa: E402
import modal_pipeline  # noqa: E402
import train  # noqa: E402


class FakeClock:
    def __init__(self, start: float):
        self.current = start

    def time(self) -> float:
        return self.current

    def sleep(self, seconds: float) -> None:
        self.current += seconds


class LoadgenModalContractTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="voc-b10-contract-")
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_prompt_follows_voc_common_loader_and_web_prompt(self):
        prompt_file = ROOT / "app" / "results" / "train" / "prompt.md"
        system_prompt, _digest = train.load_prompt(prompt_file)
        web_source = (ROOT / "app" / "web" / "lib" / "prompt.ts").read_text(encoding="utf-8")
        self.assertIn(system_prompt, web_source)
        self.assertEqual(
            system_prompt,
            "Classify the customer's Thai message into exactly one label: pos, neu, neg, or q. "
            'Return only a JSON object with one string field named label, for example {"label":"neu"}. Do not explain.',
        )

    def test_modal_functions_are_global_and_resources_match_platform(self):
        source = (ROOT / "app" / "ai" / "modal_pipeline.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        decorated = {}

        def walk(node, inside_function=False):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if not inside_function:
                    for decorator in node.decorator_list:
                        if isinstance(decorator, ast.Call) and isinstance(decorator.func, ast.Attribute):
                            decorated.setdefault(decorator.func.attr, []).append(node.name)
                inside_function = True
            for child in ast.iter_child_nodes(node):
                walk(child, inside_function)

        walk(tree)
        self.assertIn("gpu_pipeline", decorated.get("function", []))
        self.assertIn("main", decorated.get("local_entrypoint", []))
        self.assertIn('"torch==2.8.0"', source)
        self.assertNotIn('"torch==2.9.0"', source)
        self.assertIn('volumes={"/data": DATA_VOLUME', source)
        self.assertIn('"/vol": RESULTS_VOLUME', source)
        self.assertIn('"RECORDER_PY"', source)
        self.assertIn('from voc_common import load_prompt', source)
        train_source = (ROOT / "app" / "ai" / "train" / "train.py").read_text(encoding="utf-8")
        self.assertLess(train_source.index("model.train()"),
                        train_source.index("model.gradient_checkpointing_enable("))

    def test_all_modal_nginx_topologies_retire_idle_upstreams_before_vllm(self):
        template = ROOT / "app" / "ai" / "serve" / "nginx.conf.template"
        with patch.object(modal_pipeline, "REMOTE_NGINX_TEMPLATE", template):
            gpu = modal_pipeline.GpuProcesses(self.root, "cpu-key")
            rendered = {
                topology: gpu._config_text(upstream1_down=topology in {"c1", "c2"})
                for topology in ("c1", "c2", "c3")
            }

        for topology, config in rendered.items():
            with self.subTest(topology=topology):
                match = re.search(r"^\s*keepalive_timeout\s+(\d+(?:\.\d+)?)([smh]?)\s*;",
                                  config, re.MULTILINE)
                self.assertIsNotNone(match, f"{topology} config omits upstream keepalive_timeout")
                nginx_seconds = float(match.group(1)) * {
                    "": 1, "s": 1, "m": 60, "h": 3600,
                }[match.group(2)]
                self.assertLess(nginx_seconds, modal_pipeline.VLLM_HTTP_TIMEOUT_KEEP_ALIVE_SECONDS)
                self.assertIn("least_conn;", config)
                self.assertIn("keepalive 64;", config)
                self.assertIn("max_fails=1 fail_timeout=30s", config)
        self.assertIn("server 127.0.0.1:8002 down;", rendered["c1"])
        self.assertIn("server 127.0.0.1:8002 down;", rendered["c2"])
        self.assertIn("server 127.0.0.1:8002 max_fails=1 fail_timeout=30s;", rendered["c3"])

    def test_modal_vllm_process_gets_longer_keepalive_than_nginx(self):
        captured = {}

        class FakeProcess:
            pid = 1

        def fake_popen(command, *, env, **kwargs):
            captured["env"] = env
            captured["command"] = command
            captured["log_handle"] = kwargs["stdout"]
            return FakeProcess()

        gpu = modal_pipeline.GpuProcesses(self.root, "cpu-key")
        with patch.object(modal_pipeline.subprocess, "Popen", fake_popen):
            gpu.start_vllm(0, 64)
        captured["log_handle"].close()
        self.assertEqual(captured["env"]["VLLM_HTTP_TIMEOUT_KEEP_ALIVE"], "75")

    def test_read_items_and_capacity_levels_use_modal_contract_kwargs(self):
        class FakeHandler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_POST(self):  # noqa: N802
                length = int(self.headers.get("Content-Length", "0"))
                self.rfile.read(length)
                body = (
                    b'data: {"choices":[{"delta":{"content":"{"}}]}\n\n'
                    b'data: {"choices":[{"delta":{"content":"\\\"label\\\": \\\"neu\\\"}"}}],"usage":{"completion_tokens":8}}\n\n'
                    b"data: [DONE]\n\n"
                )
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("X-Request-Id", "b" * 32)
                self.send_header("X-Upstream", "127.0.0.1:8001")
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args):
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), FakeHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            inputs = self.root / "inputs"
            inputs.mkdir()
            ids = ["cpu-a", "cpu-b", "cpu-c"]
            contents = {item_id: f"synthetic public fixture {item_id}" for item_id in ids}
            for item_id, value in contents.items():
                (inputs / f"{item_id}.txt").write_text(value, encoding="utf-8")
            manifest = self.root / "manifest.csv"
            with manifest.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=("id", "sha256"))
                writer.writeheader()
                for item_id, value in contents.items():
                    writer.writerow({"id": item_id, "sha256": hashlib.sha256(value.encode()).hexdigest()})
            items = lg.read_items(manifest, inputs, nonce="cpu-contract-test")
            self.assertEqual(len(items), 3)

            phase_file = self.root / "PHASE"
            phase_file.write_text("load\n", encoding="utf-8")
            prompt, _ = train.load_prompt(ROOT / "app" / "results" / "train" / "prompt.md")
            endpoint = f"http://127.0.0.1:{server.server_port}"
            # These are the capacity-level kwargs passed by modal_pipeline.run_capacity_level.
            for config in ("c1", "c2", "c3"):
                level = modal_pipeline.run_capacity_level(
                    config, 2, items, self.root, "cpu-key", prompt,
                    phase_file=phase_file, warmup=0.03, measure=0.12,
                    endpoint=endpoint, timeout=2,
                )
                self.assertEqual(level["n"], 2)
                self.assertEqual(level["run"], 1)
                self.assertGreater(level["requests"], 0)

            raw_rows = [json.loads(line) for line in
                        (self.root / "serving" / "loadgen_raw.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual({row["config"] for row in raw_rows}, {"c1", "c2", "c3"})
            modal_pipeline.write_capacity_summary(
                self.root,
                {"c1": {"capacity": 2, "levels": []}, "c2": {"capacity": 2, "levels": []},
                 "c3": {"capacity": 2, "levels": []}},
            )
            summary = json.loads((self.root / "serving" / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["c3"]["capacity"], 2)
        finally:
            server.shutdown()
            server.server_close()

    def test_failover_uses_modal_kwargs_and_counts_timing_buckets(self):
        phase_file = self.root / "PHASE"
        phase_file.write_text("failover\n", encoding="utf-8")
        results_root = self.root
        clock = FakeClock(1_000.0)
        calls = []

        def fake_user(user, *, n, items, t0, writer, system_prompt, api_key, model, timeout, endpoint):
            for offset, error, broken in ((5.0, "upstream reset", True), (35.0, None, False), (50.0, None, False)):
                writer.write({
                    "config": "failover", "n": n, "run": 1, "user": user,
                    "level_start": lg.utc_ms(t0), "t_start": lg.utc_ms(t0 + offset),
                    "error": error, "stream_broken": broken,
                })

        def stop_gpu1():
            calls.append(("stop", clock.time()))
            return ["127.0.0.1:8002"]

        def restart_gpu1():
            calls.append(("restart", clock.time()))

        with patch.object(lg, "time", clock), patch.object(lg, "_failover_user", fake_user):
            result = lg.run_failover(
                items=[{"id": "cpu", "text": "synthetic"}], results_root=results_root,
                api_key="cpu-key", system_prompt="cpu prompt", n_users=1,
                stop_gpu1=stop_gpu1, restart_gpu1=restart_gpu1,
                phase_file=phase_file, on_start=lambda t0: calls.append(("start", t0)),
            )
        self.assertEqual(result["errors_0_30"], 1)
        self.assertEqual(result["stream_broken_0_30"], 1)
        self.assertEqual(result["errors_40_90"], 0)
        self.assertTrue(result["pass"])
        self.assertEqual([name for name, _ in calls], ["start", "stop", "restart"])
        self.assertAlmostEqual(calls[1][1] - calls[0][1], 30.0, places=1)
        self.assertAlmostEqual(calls[2][1] - calls[0][1], 90.0, places=1)

    def test_train_only_oversampling_preserves_validation_and_split_sizes(self):
        train_rows = ([{"id": "p", "truth": "pos"}] * 1435 +
                      [{"id": "n", "truth": "neu"}] * 4369 +
                      [{"id": "x", "truth": "neg"}] * 2004 +
                      [{"id": "q", "truth": "q"}] * 192)
        val_rows = [{"truth": label} for label in ("pos", "neu", "neg", "q")]
        train_before, val_before = list(train_rows), list(val_rows)
        effective = train.oversample_train_only(train_rows)
        counts = train.class_counts(row["truth"] for row in effective)
        self.assertEqual(len(train_rows), 8000)
        self.assertEqual(len(val_rows), 4)
        self.assertEqual(train_rows, train_before)
        self.assertEqual(val_rows, val_before)
        self.assertEqual(len(effective), 10208)
        self.assertEqual(counts, {"pos": 2871, "neu": 4370, "neg": 2007, "q": 960})
        self.assertEqual(len(effective) % train.GLOBAL_BATCH, 0)


if __name__ == "__main__":
    unittest.main()
