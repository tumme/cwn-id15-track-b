# Integration and final verification (B14)

Round 2, 2026-12-19. Every result below comes from a real run in this round. No GPU or Modal run was started.

## Fixes applied

### Round 1
- Added `app/web/Dockerfile`, which a clean Compose build needs. The runtime image includes `.next`, the app/lib sources and `db/schema.sql`.
- NGINX routes `/` and `/api/` to `web:3430` and `/v1/` to the mock AI upstreams. It publishes `${WEB_PORT:-3430}:8080`. NGINX waits for a healthy `web` service, so there is no dependency cycle.

### Round 2
1. **E2E port.** `test/e2e/run.mjs`, `test/e2e/bug-hunt.mjs` and `test/e2e/run-bughunt.sh` read `BASE_URL`, else `http://127.0.0.1:${WEB_PORT:-3430}`, which is the same default as `docker-compose.yml`. `STANDARD_URL` defaults to `BASE_URL`. The scripts no longer use the B11 override (UI on 3433). I updated `test/e2e/README.md` to match.
2. **Multipart bug (TC-BATCH-02), fixed at the root cause.** `app/web/app/api/batches/route.ts` used to parse any body as JSON. When that failed, `undefined` text went into G1/G2 and came back as 422. The route now returns 400 (`UNSUPPORTED_BODY`) when the Content-Type is not `application/json`, for example multipart with a file. It returns 400 (`VALIDATION`) for malformed JSON. Both checks run before admission. The UI already sends JSON.
3. **G4 order across batches (TC-SCHED-01/02).** My round-1 change `ORDER BY item_no, id` interleaved items from different urgent batches. `app/web/lib/dispatcher.ts` now uses `ORDER BY batch_id, item_no, id`, which matches DESIGN's FIFO-by-admission order.
4. **NGINX AI log polluted by web traffic (TC-RETRY-01).** In `app/nginx/nginx.conf.template`, `location /` now logs to `logs/web_access.log`. `nginx_access.log` keeps only the AI `/v1/` calls, as DESIGN §2 specifies.
5. **TC-RETRY-02 test seam (was BLOCKED).** I moved the AI call into `app/web/lib/ai-call.ts`, with an injectable fetch, `AI_TIMEOUT_MS = 60_500` and `failureOutcome()`. The dispatcher's behaviour is unchanged. The new test `app/web/lib/ai-call.test.ts` checks 59 s and 60 s (accepted), 61 s (timeout), and `answer=null` three times (QUEUED, QUEUED, ERROR). The E2E case now asserts on those subtests.
6. While editing (5) I accidentally deleted TC-CAP-01 from `run.mjs`. I caught it when a run reported 48/49, restored the original block, and diffed against the original file. The final run executes all 49 cases.

I did not change the BUG_MODE seeded-bug sites (`lib/config.ts`, `lib/rules.ts`, `lib/admission.ts`).

## Verification (real runs, this round)

| Criterion | Command | Result |
|---|---|---|
| Clean Compose start | `cd app && docker compose down -v && docker compose up -d --build` (no `.env`, defaults only) | **PASS**: all 5 services healthy; `curl :3430/api/health` returns 200 `{"status":"ok"}`; `/login` returns 200 |
| Compose config | `docker compose config -q` | **PASS** |
| Unit tests | `cd app/web && npm test` + `npx tsc --noEmit` | **PASS**: 13/13 subtests, 0 fail; tsc clean |
| Full E2E | `npm --prefix test run e2e` (base `http://127.0.0.1:3430`) | **45 PASS / 0 FAIL / 4 BLOCKED, 49/49 executed**; minimum set 17/17 PASS |
| GIF validation | `node test/e2e/validate-gifs.mjs` | **PASS**: 52/52 (49 D4 + 3 D5) |
| Modal dry-run | `python3 app/ai/modal_pipeline.py --dry-run` | **PASS** (exit 0): train/eval/serve/loadgen/driver CPU smoke checks; no GPU |

The 4 BLOCKED cases are TC-DATA-01, TC-SLO-01, TC-FAILOVER-02 and TC-QUALITY-01. They need `results/train`, `results/serving` and `results/quality` artifacts that only exist after the phase M/C GPU run, which this block is not allowed to start. They are not counted as PASS.

History: B13 had 40 PASS / 4 FAIL / 5 BLOCKED. B14 round 1 had 0 PASS / 49 FAIL because it used the wrong port. Round 2 has 45 PASS / 0 FAIL / 4 BLOCKED.

Not rerun: the D5 bug hunt (`test/e2e/run-bughunt.sh`, BUG_MODE=1). It regenerates `test/BUG-HUNT.md`. Its port wiring passes `bash -n` and now uses the same `WEB_PORT`/`BASE_URL` logic.

## Completion status

All checks that can run without a GPU pass: clean Compose up, unit tests, the full E2E suite with 0 FAIL, and the Modal dry-run. What remains is the 4 GPU-artifact E2E cases, which can only run after a real Modal A10G run in phases M/C.

## B10 round 2 (smoke-test fixes)

No GPU or Modal run was started in this round; the hidden-evaluation archive was not opened or read.

### Fixes
- Added `app/results/train/prompt.md` in the format accepted by `voc_common.load_prompt`. Its system prompt is byte-for-byte the same sentence as `app/web/lib/prompt.ts` and the shared prompt documented by DESIGN/RECIPE.
- Moved the Modal app, `@app.function` and `@app.local_entrypoint` declarations to module scope. The default local entrypoint is `main`, so the real command is `modal run app/ai/modal_pipeline.py`.
- Pinned `torch==2.8.0` with `vllm==0.11.0`; mounted `hw-data` at `/data` and `hw-results` at `/vol`, preserving the required `/data/voc/...` and `/vol/run15b/...` paths. Recorder source is selected with `RECORDER_PY` and defaults to the specified Mac path.
- Changed the remote prompt import to `voc_common`, avoiding the `train.py` module/package collision after loadgen adds `ai/train` to `sys.path`.
- `run_level` now accepts and validates `phase_file="load"`, matching the Modal caller. Added a CPU contract test for the actual `run_capacity_level` kwargs (c1/c2/c3), `read_items`, writer/summary output, and `run_failover` kwargs and timing buckets.
- Training now explicitly calls `model.train()` after loading the base model. It oversamples selected train rows only (`pos ×2`, `q ×5`), pads the effective set to a full DDP batch, and trains 10,208 effective examples for one epoch (319 optimizer steps). The original 8,000-row `split.json` and 800-row validation set remain unchanged. RECIPE records the earlier validation smoke numbers: macro-F1 0.444 vs baseline 0.490, q TP 0/18, and neu FP 208. New-formula quality has not been measured without GPU.
- Failover stop time is now recorded after GPU 1 exits; vLLM gets one second to stop cleanly before SIGKILL, keeping the measured stop within the ±2 s requirement. Errors and `stream_broken` are bucketed by request start time, so requests started in [0,30) can be recorded there even when their streams break as GPU 1 is stopped.

### Verification

| Check | Result |
|---|---|
| `python3 app/ai/modal_pipeline.py --dry-run` | **PASS**, all train/eval/serve/loadgen/driver CPU preflights |
| `python3 -m unittest discover -s test -p 'test_*.py' -v` | **PASS**, 5/5 B10 CPU contract tests |
| `npm test` in `app/web` | **PASS**, 13/13 |
| `npx tsc --noEmit` in `app/web` | **PASS** |
| `python3 -m py_compile ...` for changed Python files | **PASS** |

The earlier c2 n=32 error rate of 4.4% followed by 0% at n=64 cannot be attributed to a code defect from the source alone; the corresponding raw Modal load log was not present for analysis, and this round intentionally did not rerun GPU load. The failover accounting now has deterministic CPU coverage, but its real upstream behavior still requires the authorized Modal run.

## B10 round 3 (local driver fixes + C1 real ORDER items + E2E.md)

No GPU/Modal run was started in this round, and the real hidden-evaluation archive was not opened or read. Tests create their own synthetic zip.

### Fixes
- GPU web publishing now uses `GPU_WEB_PORT` (default `3442`) in the override and driver URL; the main NGINX `WEB_PORT` mapping is untouched. The test key can be set with `GPU_TEST_KEY` so the driver can pause and resume dispatch while filming visible queued-to-final status changes.
- The C1 browser scene reads the first ten IDs and texts in `voc_common.hidden_order` order using the existing `safe_extract_hidden` and `loadgen.read_items` checks; if the archive contains an `ORDER`/`ORDER.txt`, the driver validates its order too. It extracts `VOC_HIDDEN_EVAL_ZIP` into a temporary directory, deletes that directory on return, and writes no message text to evidence JSON or Markdown.
- GPU evidence now lands under the homework root: `evidence/gif/gpu-*.gif`, `results/serving/`, and `results/deploy/E2E.md` (with intermediate `results/deploy/gpu-e2e-web.json`). The C1 GIF records login, submission, queued and final statuses, and results for at least 10 seconds; duration and 3 MB size are checked.
- After `copy_serving_results()` downloads `results/serving/nginx_access.log`, the driver matches C1 item request IDs to NGINX request IDs and writes the ORDER/status table and request/upstream/HTTP/UTC `$msec`/`request_time` table. Rebuild the Markdown later with `python3 app/ai/modal_driver.py --build-e2e-report` from the `hw/` root.

### Verification
- `python3 app/ai/modal_driver.py --dry-run`: PASS (port separation and evidence wiring).
- `python3 -m unittest discover -s test -p 'test_*.py' -v`: PASS, including synthetic-zip ORDER extraction/cleanup and E2E report parsing.
- `python3 -m py_compile app/ai/modal_driver.py app/ai/modal_pipeline.py test/test_modal_driver_round3.py`: PASS.
- `python3 app/ai/modal_pipeline.py --dry-run` and GPU Compose config validation: PASS. No real GPU run or hidden archive read was done. GIF conversion was not exercised in this container because `ffmpeg`/`ffprobe` are unavailable; the driver checks for both before spawning Modal.

## B10 round 4 (nginx keep-alive RST fix)

No GPU/Modal run was started, and no hidden-evaluation archive was opened or read.

### Fix
- The GPU NGINX template now uses `keepalive_timeout 4s` in its upstream pool, so idle NGINX connections are retired before vLLM closes them. `GpuProcesses.start_vllm()` sets `VLLM_HTTP_TIMEOUT_KEEP_ALIVE=75` for both GPU processes; `start_vllm.sh` uses the same 75-second default. This fixes stale pooled connections causing upstream resets and temporary removal after `max_fails=1`.
- The shared GPU template renders `nginx.conf`, `nginx_c1.conf`, and `nginx_c2.conf`; CPU coverage renders each topology and checks 4 seconds is below vLLM's 75-second timeout. It also confirms the tested `max_fails=1 fail_timeout=30s` and `least_conn` settings remain present and the c1/c2 down-server behavior is unchanged.
- Loadgen still records NGINX 502 responses as request errors; no counting or retry behavior was changed.

### Verification
- `python3 -m unittest discover -s test -p 'test_*.py' -v`: PASS, 10/10 tests, including each rendered topology and the vLLM process environment.
- `python3 app/ai/modal_pipeline.py --dry-run`: PASS (CPU preflight; no GPU or hidden inputs).
- `bash app/ai/serve/start_vllm.sh --smoke`: PASS (NGINX contract and keepalive setting).
- `python3 -m py_compile app/ai/modal_pipeline.py test/test_loadgen_modal_contract.py`: PASS.
- NGINX binary validation was unavailable in this container (`nginx` is not installed); the runtime image installs NGINX, and its directive is in the `upstream` context.

## B10 round 5 (non-fatal evidence errors)

No GPU/Modal run was started and no hidden-evaluation archive was opened.

### Fixes
- Local evidence failures (browser setup, GIF conversion/size/duration, upstream coverage, and dispatcher nudges) are warnings. The driver preserves a raw `.webm` when GIF conversion fails and continues to the next required pipeline event in order: `e2e_done`, `begin_c3`, then `begin_failover`.
- Control events retry until accepted or the pipeline reports its own error. Evidence failure no longer reaches the `abort` or `cancel` path; cancellation is limited to a pipeline-reported failure or Ctrl-C. If GPU web startup/health fails, the driver skips browser traffic so hidden items are not submitted to a mock web stack.
- After a terminal pipeline state, `copy_serving_results()` and E2E report generation are attempted independently even when earlier evidence produced warnings. A failed E2E report warns with `python3 app/ai/modal_driver.py --build-e2e-report` as the rerun command. All warnings are printed together at exit.
- Added a CPU regression test that makes `_make_gif` fail, verifies the raw recording is retained, checks the three events are sent in order without abort/cancel, and confirms serving/report steps run after pipeline completion.

### Verification

| Check | Result |
|---|---|
| `python3 -m unittest discover -s test -p 'test_*.py' -v` | **PASS**, 11/11 tests |
| `python3 app/ai/modal_pipeline.py --dry-run` | **PASS**, CPU preflight only |
| `python3 -m py_compile app/ai/modal_driver.py app/ai/modal_pipeline.py test/test_modal_driver_round3.py test/test_loadgen_modal_contract.py` | **PASS** |
