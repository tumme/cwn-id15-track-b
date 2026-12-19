# TEST-REPORT · D4 · VoiceOfCustomer

**Run:** 2026-12-19T13:23:00.858Z · **AI mode:** mock · **Base URL:** http://127.0.0.1:3430 (harness) · **Instructor URL:** http://127.0.0.1:3430 · **Build stamp:** STUDENT_TAG=hw-15b-msa8j5 · AI_MODE=mock · commit=unknown

**Summary:** 45 PASS · 0 FAIL · 4 BLOCKED · 49/49 TC executed. Minimum 17: 17/17 PASS. Every TC has an evidence GIF at evidence/gif/<TC-ID>.gif and a browser evidence page at test/evidence/<TC-ID>.html. GIFs were encoded at 10 fps, 960 px width and 1 second; script checks the 3 MB cap.

**GIF validation:** PASS · 52/52 checked (49/49 D4 · 3 D5), width 960 px, 10 fps, duration ≤20 s, size ≤3 MB. [Validation details](evidence/gif-validation.json).

**Failure classification:** every FAIL has category web / plan / script. BLOCKED cases are only those requiring unavailable M/C GPU files; these do not count as PASS.

| TC | Result | Expected | Observed | Failure class / block reason | Evidence |
|---|---|---|---|---|---|
| TC-R1-1 | **PASS** | one final row: WARN | WARN/neg/79/L33/seq1/a1 | — | [GIF](../evidence/gif/TC-R1-1.gif) · [HTML](evidence/TC-R1-1.html) |
| TC-R1-2 | **PASS** | one final row: ALERT | ALERT/neg/80/L33/seq1/a1 | — | [GIF](../evidence/gif/TC-R1-2.gif) · [HTML](evidence/TC-R1-2.html) |
| TC-R1-3 | **PASS** | one final row: ALERT | ALERT/neg/81/L28/seq1/a1 | — | [GIF](../evidence/gif/TC-R1-3.gif) · [HTML](evidence/TC-R1-3.html) |
| TC-R2-1 | **PASS** | one final row: WARN | WARN/q/10/L38/seq1/a1 | — | [GIF](../evidence/gif/TC-R2-1.gif) · [HTML](evidence/TC-R2-1.html) |
| TC-R2-2 | **PASS** | one final row: WARN | WARN/q/99/L38/seq1/a1 | — | [GIF](../evidence/gif/TC-R2-2.gif) · [HTML](evidence/TC-R2-2.html) |
| TC-R3-1 | **PASS** | one final row: WARN | WARN/pos/49/L12/seq1/a1 | — | [GIF](../evidence/gif/TC-R3-1.gif) · [HTML](evidence/TC-R3-1.html) |
| TC-R3-2 | **PASS** | one final row: OK | OK/pos/50/L27/seq1/a1 | — | [GIF](../evidence/gif/TC-R3-2.gif) · [HTML](evidence/TC-R3-2.html) |
| TC-R3-3 | **PASS** | one final row: OK | OK/pos/51/L27/seq1/a1 | — | [GIF](../evidence/gif/TC-R3-3.gif) · [HTML](evidence/TC-R3-3.html) |
| TC-R3-4 | **PASS** | one final row: WARN | WARN/neu/49/L28/seq1/a1 | — | [GIF](../evidence/gif/TC-R3-4.gif) · [HTML](evidence/TC-R3-4.html) |
| TC-R3-5 | **PASS** | one final row: OK | OK/neu/50/L28/seq1/a1 | — | [GIF](../evidence/gif/TC-R3-5.gif) · [HTML](evidence/TC-R3-5.html) |
| TC-R3-6 | **PASS** | one final row: OK | OK/neu/51/L28/seq1/a1 | — | [GIF](../evidence/gif/TC-R3-6.gif) · [HTML](evidence/TC-R3-6.html) |
| TC-R4-1 | **PASS** | one final row: INVALID | INVALID/pos/90/L2/seq1/a1 | — | [GIF](../evidence/gif/TC-R4-1.gif) · [HTML](evidence/TC-R4-1.html) |
| TC-R4-2 | **PASS** | one final row: OK | OK/pos/90/L3/seq1/a1 | — | [GIF](../evidence/gif/TC-R4-2.gif) · [HTML](evidence/TC-R4-2.html) |
| TC-R4-3 | **PASS** | one final row: OK | OK/pos/90/L4/seq1/a1 | — | [GIF](../evidence/gif/TC-R4-3.gif) · [HTML](evidence/TC-R4-3.html) |
| TC-R4-4 | **PASS** | one final row: INVALID | INVALID/xx/90/L33/seq1/a1 | — | [GIF](../evidence/gif/TC-R4-4.gif) · [HTML](evidence/TC-R4-4.html) |
| TC-PRI-1 | **PASS** | one final row: INVALID | INVALID/neg/95/L2/seq1/a1 | — | [GIF](../evidence/gif/TC-PRI-1.gif) · [HTML](evidence/TC-PRI-1.html) |
| TC-MOCK-1 | **PASS** | one final row: OK | OK/neu/90/L37/seq1/a1 | — | [GIF](../evidence/gif/TC-MOCK-1.gif) · [HTML](evidence/TC-MOCK-1.html) |
| TC-START-01 | **PASS** | vanilla compose exposes 200 {status:ok} at 3430/api/health | HTTP 200 {"status":"ok"} | — | [GIF](../evidence/gif/TC-START-01.gif) · [HTML](evidence/TC-START-01.html) |
| TC-AUTH-01 | **PASS** | wrong password rejected; all four valid users can login | wrong-password login-error shown; staff1=200//submit; staff2=200//submit; reviewer1=200//results; admin1=200//telemetry | — | [GIF](../evidence/gif/TC-AUTH-01.gif) · [HTML](evidence/TC-AUTH-01.html) |
| TC-AUTH-02 | **PASS** | protected pages redirect to login and protected API returns 401 | API=401; /submit->/login; /results->/login; /report->/login; /telemetry->/login | — | [GIF](../evidence/gif/TC-AUTH-02.gif) · [HTML](evidence/TC-AUTH-02.html) |
| TC-BATCH-01 | **PASS** | 0/31 reject atomically; 1/30 accept and finalize | empty=422, 1=201, 30=201, 31=422; final=31; baseline=0 | — | [GIF](../evidence/gif/TC-BATCH-01.gif) · [HTML](evidence/TC-BATCH-01.html) |
| TC-BATCH-02 | **PASS** | length, blank, newline, CRLF, emoji, prefix-only, and multipart boundaries | 499:201, 500:201, 501:422, E500:201, E501:422, blank-middle:422, space-middle:422, one-LF:201, two-LF:422, CRLF:201, prefix-only:422; multipart=400; file input absent | — | [GIF](../evidence/gif/TC-BATCH-02.gif) · [HTML](evidence/TC-BATCH-02.html) |
| TC-BATCH-03 | **PASS** | urgent 4/5 accepted; 6 rejected; normal 6 accepted | 4=201 5=201 6=422 normal6=201; 15 final rows | — | [GIF](../evidence/gif/TC-BATCH-03.gif) · [HTML](evidence/TC-BATCH-03.html) |
| TC-SCHED-01 | **PASS** | G4 pick order and seq values match TEST-PLAN TD-G4 | seq U01 U02 U03 U04 N01 U05 U06 U07 U08 N02 U09 U10 N03 N04 N05 N06 N07 N08 N09 N10; seqs=1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20 | — | [GIF](../evidence/gif/TC-SCHED-01.gif) · [HTML](evidence/TC-SCHED-01.html) |
| TC-SCHED-02 | **PASS** | G4 pick order and seq values match TEST-PLAN TD-G4 | seq U01 U02 U03 U04 U05 U06 U07 U08 U09 U10; seqs=1,2,3,4,5,6,7,8,9,10 | — | [GIF](../evidence/gif/TC-SCHED-02.gif) · [HTML](evidence/TC-SCHED-02.html) |
| TC-SCHED-03 | **PASS** | G4 pick order and seq values match TEST-PLAN TD-G4 | seq U01 U02 U03 N01 N02; seqs=1,2,3,4,5 | — | [GIF](../evidence/gif/TC-SCHED-03.gif) · [HTML](evidence/TC-SCHED-03.html) |
| TC-RETRY-01 | **PASS** | normal item attempts=1; fail2=3 ALERT; poison=3 ERROR; NGINX has 3 poison requests | ERROR/-/-/L16/seq3/a3; ALERT/neg/85/L15/seq2/a3; OK/pos/90/L13/seq1/a1; new NGINX access entries=7; statuses={"200":2,"500":5} (3 poison attempts included) | — | [GIF](../evidence/gif/TC-RETRY-01.gif) · [HTML](evidence/TC-RETRY-01.html) |
| TC-RETRY-02 | **PASS** | 59/60s response accepted; 61s timeout; null answer after 3 retries errors | npm test 13 subtests pass incl. ai-call.test.ts: 59s OK, 60s OK, 61s timeout, answer=null x3 -> QUEUED,QUEUED,ERROR; parser probes: PASS parseAnswer: valid/fenced/unknown labels, malformed/missing/non-string answer, missing logprobs, conf rounding 0.57 | — | [GIF](../evidence/gif/TC-RETRY-02.gif) · [HTML](evidence/TC-RETRY-02.html) |
| TC-CAP-01 | **PASS** | 199/200 accepted, 201 rejected with Retry-After=60, urgent five accepted | P=198 then 199=201 200=201 201=429 Retry-After=60; urgent5=201; P=200 | — | [GIF](../evidence/gif/TC-CAP-01.gif) · [HTML](evidence/TC-CAP-01.html) |
| TC-CAP-02 | **PASS** | G6 documented 199/200/201 and 170+30/171+30 boundaries | 199+8=429/60; 200+8=429/60; 200+9=429/120; 200+30=429/240; 170+30=201/0; 171+30=429/60 | — | [GIF](../evidence/gif/TC-CAP-02.gif) · [HTML](evidence/TC-CAP-02.html) |
| TC-OVERRIDE-01 | **PASS** | 9 trimmed chars rejected; 10/11 accepted; history preserves original status | ประชดนะคะ=400; ประชดนะคะ=400; แซวเล่นค่ะ=200; ชมแบบประชดๆ=200; final=WARN->OK | — | [GIF](../evidence/gif/TC-OVERRIDE-01.gif) · [HTML](evidence/TC-OVERRIDE-01.html) |
| TC-OVERRIDE-02 | **PASS** | only reviewer can open override dialog and override API | staff1:403, staff2:403, admin1:403; reviewer override button visible | — | [GIF](../evidence/gif/TC-OVERRIDE-02.gif) · [HTML](evidence/TC-OVERRIDE-02.html) |
| TC-REPORT-01 | **PASS** | D=0 returns NA; INVALID/ERROR excluded from denominator; daily counts are correct | empty D=0 {"unit":"U1","total":0,"ok":0,"warn":0,"alert":0,"invalid":0,"error":0,"ok_rate":"NA","alert_flag":"none"}; populated {"unit":"U1","total":8,"ok":3,"warn":1,"alert":1,"invalid":2,"error":1,"ok_rate":"60.0","alert_flag":"none"} | — | [GIF](../evidence/gif/TC-REPORT-01.gif) · [HTML](evidence/TC-REPORT-01.html) |
| TC-REPORT-02 | **PASS** | 59.9 red; 60.0/60.1 none; report recomputes after override | 82+55:59.9/red; 3+2:60.0/none; 83+55:60.1/none; override recompute 40.0/red->60.0/none | — | [GIF](../evidence/gif/TC-REPORT-02.gif) · [HTML](evidence/TC-REPORT-02.html) |
| TC-CSV-01 | **PASS** | CSV is UTF-8 no BOM, header and U1/U2 rows match report | date,unit,total,ok,warn,alert,invalid,error,ok_rate 2026-12-19,U1,2,2,0,0,0,0,100.0 2026-12-19,U2,1,1,0,0,0,0,100.0  | — | [GIF](../evidence/gif/TC-CSV-01.gif) · [HTML](evidence/TC-CSV-01.html) |
| TC-RBAC-01 | **PASS** | role matrix blocks disallowed access and scopes submitter results | reviewer=2; staff2=1/U2; admin telemetry=200, batch=403 | — | [GIF](../evidence/gif/TC-RBAC-01.gif) · [HTML](evidence/TC-RBAC-01.html) |
| TC-TELEM-01 | **PASS** | admin telemetry reports pending and upstream counts without customer text | {"pending":1,"upstreams":[{"upstream":"172.19.0.3:8001","state":"up","count":1}]} | — | [GIF](../evidence/gif/TC-TELEM-01.gif) · [HTML](evidence/TC-TELEM-01.html) |
| TC-NGINX-01 | **PASS** | NGINX returns 401 for absent/wrong key and 200 for correct key | no auth=401, wrong=401, valid=200, upstream=172.19.0.3:8001, request=ee2c32f8f8eaab798ea21035deaaa722; answer={"label": "pos"}; access log rows=3/9 fields | — | [GIF](../evidence/gif/TC-NGINX-01.gif) · [HTML](evidence/TC-NGINX-01.html) |
| TC-LB-01 | **PASS** | 30 items final within 60s and both upstream counts increase | 30 final; upstreams=[{"upstream":"172.19.0.3:8001","state":"up","count":15},{"upstream":"172.19.0.4:8002","state":"up","count":15}] | — | [GIF](../evidence/gif/TC-LB-01.gif) · [HTML](evidence/TC-LB-01.html) |
| TC-FAILOVER-01 | **PASS** | 20 requests complete without ERROR while mock-ai-1 is stopped | 20 final with no ERROR while mock-ai-1 stopped | — | [GIF](../evidence/gif/TC-FAILOVER-01.gif) · [HTML](evidence/TC-FAILOVER-01.html) |
| TC-DISPATCH-01 | **PASS** | pause/resume yields queued to final with seq/attempt/upstream/request ids | QUEUED -> OK/pos/90/L19/seq1/a1; received=2026-12-19T13:22:45.057Z; completed=2026-12-19T13:22:45.275Z | — | [GIF](../evidence/gif/TC-DISPATCH-01.gif) · [HTML](evidence/TC-DISPATCH-01.html) |
| TC-TESTAPI-01 | **PASS** | test reset/dispatcher reject bad keys and authorized reset clears data and seq | reset no-key=403, wrong-key=403, authorized=200, cleared=0, invalid dispatcher=400 | — | [GIF](../evidence/gif/TC-TESTAPI-01.gif) · [HTML](evidence/TC-TESTAPI-01.html) |
| TC-PARSER-01 | **PASS** | project tests pass and parseAnswer handles valid, malformed, missing, non-string and confidence boundaries | npm test exit=0 (13 subtests); PASS parseAnswer: valid/fenced/unknown labels, malformed/missing/non-string answer, missing logprobs, conf rounding 0.57 | — | [GIF](../evidence/gif/TC-PARSER-01.gif) · [HTML](evidence/TC-PARSER-01.html) |
| TC-BUILD-01 | **PASS** | health 200 and all accessible roles show build stamp | health={"status":"ok"}; pages=staff1:/submit, reviewer1:/results, admin1:/telemetry | — | [GIF](../evidence/gif/TC-BUILD-01.gif) · [HTML](evidence/TC-BUILD-01.html) |
| TC-FILTER-01 | **PASS** | results filter narrows rows to ALERT and clears back to all | ALERT filter=1; ALL=2 | — | [GIF](../evidence/gif/TC-FILTER-01.gif) · [HTML](evidence/TC-FILTER-01.html) |
| TC-DATA-01 | **BLOCKED** | training/eval artifact lineage | mock-mode D4 cannot substitute for required GPU artifacts; missing/unavailable: results/train/manifest.csv, results/train/prompt.md, results/train/config.json, results/quality/predictions.jsonl | M/C GPU artifacts absent | [GIF](../evidence/gif/TC-DATA-01.gif) · [HTML](evidence/TC-DATA-01.html) |
| TC-SLO-01 | **BLOCKED** | GPU serving loadgen evidence | mock-mode D4 cannot substitute for required GPU artifacts; missing/unavailable: results/serving/loadgen_raw.jsonl, results/serving/summary.json | M/C GPU artifacts absent | [GIF](../evidence/gif/TC-SLO-01.gif) · [HTML](evidence/TC-SLO-01.html) |
| TC-FAILOVER-02 | **BLOCKED** | GPU serving failover evidence | mock-mode D4 cannot substitute for required GPU artifacts; missing/unavailable: results/serving/loadgen_raw.jsonl, results/serving/failover_timeline.json | M/C GPU artifacts absent | [GIF](../evidence/gif/TC-FAILOVER-02.gif) · [HTML](evidence/TC-FAILOVER-02.html) |
| TC-QUALITY-01 | **BLOCKED** | GPU quality predictions | mock-mode D4 cannot substitute for required GPU artifacts; missing/unavailable: results/quality/baseline_predictions.jsonl, results/quality/predictions.jsonl, results/train/COMPARE.md | M/C GPU artifacts absent | [GIF](../evidence/gif/TC-QUALITY-01.gif) · [HTML](evidence/TC-QUALITY-01.html) |

## Run details

- Ran against the standard Compose stack (`cd app && docker compose up -d --build`, no override file) at http://127.0.0.1:3430; TC-START-01 probed http://127.0.0.1:3430/api/health. Port comes from BASE_URL, else WEB_PORT (default 3430, same as docker-compose.yml).
- All customer messages were synthetic Thai text. Mock-controlled classifier messages use a leading `[[label:conf]]` token, for example `[[neg:80]] สั่งซื้อแล้วแต่ของยังไม่ถึงค่ะ`; generated batch lengths retained the target Unicode code-point length.
- G4/G6 dispatcher state was paused for queue-order and pending-cap steps; reset ran between independent scenarios.
- TC-RETRY-02 is a unit-level case: it runs `app/web/lib/ai-call.test.ts` (injectable fetch + mocked timers for 59/60/61 s and three `answer=null` attempts) via `npm test`.
- V17 / BUG_MODE=1 is reported in [BUG-HUNT.md](BUG-HUNT.md), with three GIFs in `test/evidence/bughunt/`.

**D4 exit snapshot:** Must PASS=45; Must BLOCKED=4; failure cases=none. See test/PLAN-REVIEW.md §3 for the rubric. No FAIL remains; BLOCKED cases need GPU artifacts from phases M/C and are not counted as PASS.

## Defects found in D4 and fixed during integration (B14 round 2)

Before this run, the suite stood at 40 PASS / 4 FAIL / 5 BLOCKED (B13). Round 1 of B14 ran against port 3433, so all 49 cases failed to connect. The run above (45 PASS / 0 FAIL / 4 BLOCKED, 49/49) was done after these fixes, against a fresh `docker compose down -v && up -d --build` stack on 3430:

| TC | Defect | Root cause | Fix |
|---|---|---|---|
| (all) | Harness used 3433 | `run.mjs`/`bug-hunt.mjs`/`run-bughunt.sh` hard-coded the B11 override port | Port now comes from `BASE_URL` or `WEB_PORT`, with 3430 (the Compose default) as the fallback. The scripts no longer use the override file. |
| TC-BATCH-02 | `multipart/form-data` returned 422, but 400 was expected | `POST /api/batches` parsed any body as JSON. When that failed it passed `undefined` text on to G1/G2 validation, which answered 422. | `app/web/app/api/batches/route.ts` now returns 400 `UNSUPPORTED_BODY` for any non-`application/json` body and 400 `VALIDATION` for malformed JSON. Both checks run before admission. |
| TC-SCHED-01/02 | Two urgent batches were interleaved (U01 U06 U02 U07 …) | Fresh picks ran `ORDER BY item_no, id` across all batches | Picks now run `ORDER BY batch_id, item_no, id`: batch FIFO first, then the order inside each batch (`app/web/lib/dispatcher.ts`). |
| TC-RETRY-01 | 19 rows appeared in `nginx_access.log`, but only 7 were expected | Web `/` and `/api` traffic went through NGINX and was logged to the AI log | The `location /` block now logs to `logs/web_access.log`, so `nginx_access.log` holds only `/v1/` AI calls. |
| TC-RETRY-02 | BLOCKED because no test seam existed | The AI call was inlined in the dispatcher and used the global `fetch` with a fixed timeout | Moved to `app/web/lib/ai-call.ts`, which takes an injectable fetch and a timeout and adds `failureOutcome()`. New unit test `lib/ai-call.test.ts` uses mocked timers to check 59 s and 60 s (accepted), 61 s (timeout), and `answer=null` three times (QUEUED, QUEUED, ERROR). |

The BUG_MODE=1 D5 run (`BUG-HUNT.md`) was not rerun in this round, and the seeded bug sites were not changed.
