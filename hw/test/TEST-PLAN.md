# Test Plan · Track B Problem 02 VoiceOfCustomer

**รุ่นเอกสาร:** 1.1 · **วันที่:** 2026-12-19 · **เจ้าของ:** B11 (D1/D2) · **ตรวจไขว้ D3:** B12 (ข้อที่แก้มีป้าย `[D3-Hn]`/`[D3-Mn]` ดู `test/PLAN-REVIEW.md`)  
**SUT:** เว็บ VoiceOfCustomer สำหรับ examinee 15, Track B; Next.js + PostgreSQL + NGINX 1.27 + mock-ai-0/1 และเมื่อพร้อมใช้ GPU ผ่าน NGINX  
**เอกสารอ้างอิง:** `docs/REQUIREMENTS.md`, `docs/TEST-DATA.md`, `docs/USER-STORIES.md`, `/workspace/inputs/b/PROBLEM.md` §4–9, `/workspace/inputs/shared/HOMEWORK-README.md` §ข้อกำหนดเว็บและหลักฐาน

## 1. วัตถุประสงค์และขอบเขต

ยืนยันเส้นทางผู้ใช้หลักและข้อกำหนด FR-01–FR-20, BR-G1–G12, BR-R1–R4 รวมถึง 17 test case ขั้นต่ำในโจทย์ข้อ 02. ทดสอบผ่าน UI ด้วย Playwright เมื่อเป็นพฤติกรรมผู้ใช้; ใช้ API/unit test สำหรับเวลา timeout, JSON/logprob parser, arithmetic, auth API และสถานการณ์ที่สร้างผ่าน UI ไม่ปลอดภัยหรือไม่เหมาะสม. Mock ใช้ตรวจ web workflow และ deterministic boundary; GPU/serving benchmark เป็นการตรวจแยกเมื่อ endpoint โมเดลพร้อม.

ไม่ใช้ชุดวัดผลลับในแผนนี้. ค่า mock prefix เป็นข้อมูลทดสอบที่กำหนดไว้ ไม่ใช่การประเมินคุณภาพโมเดล.

## 2. สภาพแวดล้อมและข้อมูลทดสอบ

| รายการ | ค่า/การตั้งต้น |
|---|---|
| Compose project | `id15-track-b`; DB PostgreSQL 16; mock AI 2 replicas; NGINX 1.27 |
| โหมดหลัก | `AI_MODE=mock`, `MOCK_DELAY_MS=200`, `ENABLE_TEST_API=1`, `TEST_KEY=hw-test-key`, `BUG_MODE=0` |
| พอร์ต | **การตรวจรับ (TC-START-01):** เปิดด้วย 3 คำสั่งมาตรฐาน `cd hw/app; cp .env.example .env; docker compose up -d --build` **ไม่ใช้ override** แล้วเว็บต้องตอบที่ `http://127.0.0.1:3430` ตามที่ชุดทดสอบของผู้สอนใช้ · **harness สำรวจ (ใช้ได้เฉพาะเมื่อ TC-START-01 ยังไม่ผ่าน):** UI `3433` ผ่าน `test/docker-compose.override.yml` · ผลที่ได้จาก harness นับเป็น PASS ของ TC อื่นได้ แต่ไม่ทำให้ TC-START-01 ผ่าน [D3-H3] |
| Base URL ของชุด e2e | อ่านจาก `BASE_URL` (ค่าตั้งต้น `http://127.0.0.1:3430`) · รอบส่ง D4 ต้องรันกับ `3430` |
| บัญชี | `staff1`, `staff2`, `reviewer1`, `admin1`; รหัสจำลอง `Hw-test-pass`; รหัสผิด `Wrong-pass-1` |
| Reset | ก่อนแต่ละกรณีอิสระ เรียก `POST /api/test/reset` พร้อม `X-Test-Key: hw-test-key`; เปิด Dispatcher แล้ว เว้นแต่ test ระบุให้หยุด |
| Test data | `docs/test-data/batches.json`, `docs/test-data/cases.json` และขั้นตอนใน `docs/TEST-DATA.md`; สร้าง string 499/500/501 code points และ batches ตามเอกสาร ไม่คัดลอก payload ยาวซ้ำในแผน |
| รอผล | รอ final status; timeout ทั่วไป 60 วินาที; retry/timeout cases ใช้เวลาที่ระบุ |

## 3. วิธีทดสอบและลำดับ

1. ตรวจ build/start, `/api/health`, login และสิทธิ์; เก็บ screenshot/GIF ต่อกรณี UI ตาม D4.
2. รัน R1–R4, G7 และ mock prefix บนเว็บจำลอง; ตรวจ `data-status`, `data-original-status`, `label`, `conf_pct`, `char_len`, `attempts`, `seq`, `data-upstream`, `data-request-id`.
3. รัน validations/batch atomicity, urgent scheduler, retries, pending cap, overrides, reports/CSV, telemetry, NGINX auth/failover และ role matrix ด้วยข้อมูล test-data.
4. รัน FR-07 parser/confidence, timeout boundary, G4/G9 arithmetic ที่ระบุ unit test ด้วย clock/fixtures; รัน FR-19 artifact/data lineage checks.
5. กรณี GPU/serving/quality (TC-SLO-01, TC-FAILOVER-02, TC-QUALITY-01, TC-DATA-01) ตรวจจาก **ไฟล์หลักฐานที่ระยะ M/C commit แล้ว** (`results/serving/*`, `results/quality/*`, `results/train/*`) ด้วยสคริปต์คำนวณซ้ำตามนิยามของ `hw_checker` ไม่ยิงโหลดเองในระยะ D และไม่เปิดเนื้อหาชุดวัดผลลับ [D3-H4][D3-H5].
6. **หลักฐาน GIF ของกรณีที่ไม่ใช่ UI** (API · unit · artifact): spec Playwright ของกรณีนั้นเขียนผล (คำขอ/คำตอบ หรือผลคำนวณเทียบค่าคาดหวัง พร้อมคำว่า PASS/FAIL) เป็น `test/evidence/<TC-ID>.html` แล้วเปิดหน้านั้นใน browser ขณะอัด เพื่อให้ทุก TC มี `evidence/gif/<TC-ID>.gif` ตาม D4a [D3-H7].

กรณีที่ต้องรักษาสถานะคิว (G4/G6) ห้าม reset ระหว่างขั้นตอนย่อย. รันทีละกรณีหรือใช้ namespace/test DB แยกเพื่อไม่ให้ข้อมูลหรือ seq จากกรณีก่อนรบกวนผล.

## 4. Test Cases

ผลในคอลัมน์ “คาดหวัง” เป็น pass condition. 17 กรณีแรกที่มีรหัส TC-R*/TC-PRI-1/TC-MOCK-1 เป็นรายการขั้นต่ำจาก PROBLEM.md §9; ใช้รหัสเดียวกับโจทย์.

**เงื่อนไขร่วมของทุกแถวที่ได้ `OK`/`WARN`/`ALERT`/`INVALID` จาก mock (ยังไม่แก้ผล):** `data-attempts="1"` · `data-original-status` = `data-status` · `data-upstream` และ `data-request-id` ไม่ว่าง · `data-seq` ≥ 1 (ตาม TEST-DATA §1) [D3-M7]

ข้อของชุดทดสอบผู้สอน V1–V17 (HOMEWORK-README §ข้อกำหนดของเว็บ ข้อ 5) จับคู่กับ TC ไว้ใน §6.1 และใช้ใน Exit Criteria ข้อ 3 [D3-H7]

| ID | ระดับ/วิธี | ขั้นตอน/ข้อมูล | คาดหวัง |
|---|---|---|---|
| TC-R1-1 | Must · UI | ส่ง `[[neg:79]] ส่งช้า` | WARN; conf_pct 79 |
| TC-R1-2 | Must · UI | ส่ง `[[neg:80]] ส่งช้า` | ALERT; conf_pct 80 |
| TC-R1-3 | Must · UI | ส่ง `[[neg:81]] ส่งช้า` | ALERT; conf_pct 81 |
| TC-R2-1 | Must · UI | ส่ง `[[q:10]] มีสีดำไหม` | WARN; conf_pct 10 |
| TC-R2-2 | Must · UI | ส่ง `[[q:99]] มีสีดำไหม` | WARN; conf_pct 99 |
| TC-R3-1 | Must · UI | ส่ง `[[pos:49]] ใช้ได้` | WARN |
| TC-R3-2 | Must · UI | ส่ง `[[pos:50]] ใช้ได้` | OK |
| TC-R3-3 | Must · UI | ส่ง `[[pos:51]] ใช้ได้` | OK |
| TC-R3-4 | Must · UI | ส่ง `[[neu:49]] ใช้ได้` | WARN |
| TC-R3-5 | Must · UI | ส่ง `[[neu:50]] ใช้ได้` | OK |
| TC-R3-6 | Must · UI | ส่ง `[[neu:51]] ใช้ได้` | OK |
| TC-R4-1 | Must · UI | ส่ง `ดี` (L=2) | INVALID |
| TC-R4-2 | Must · UI | ส่ง `ดีๆ` (L=3) | OK |
| TC-R4-3 | Must · UI | ส่ง `ดีนะ` (L=4) | OK |
| TC-R4-4 | Must · UI | ส่ง `[[xx:90]] ส่งช้า` | INVALID; label นอกชุดยังเก็บตามจริง |
| TC-PRI-1 | Must · UI | ส่ง `[[neg:95]] แย` (L=2) | INVALID ชนะ ALERT ตาม G7 |
| TC-MOCK-1 | Must · UI | ส่ง `สินค้าถึงแล้ว` ไม่มี prefix | neu 90, OK |
| TC-START-01 | Must · smoke (ไม่ใช้ override) | บนสำเนาสะอาด: `cd app; cp .env.example .env; docker compose up -d --build` (ไม่มี `WEB_PORT` และไม่ใช้ `test/docker-compose.override.yml`) แล้ว poll `GET http://127.0.0.1:3430/api/health` ทุก 5 วินาที [D3-H3] | build สำเร็จ · service ชื่อ `web` `db` `nginx` `mock-ai-0` `mock-ai-1` · `3430/api/health` ตอบ 200 `{"status":"ok"}` ภายใน ≤600 วินาทีนับจากคำสั่งที่ 3 · `3430/login` แสดง `login-username` |
| TC-AUTH-01 | Must · UI | `staff1` เข้าด้วย `Wrong-pass-1`; แล้วล็อกอินด้วย `Hw-test-pass` ทั้ง 4 บัญชี `staff1` `staff2` `reviewer1` `admin1` [D3-M8] | รหัสผิด: ยังอยู่หน้า login; แสดง `login-error`; ไม่มี session · รหัสถูก: เข้าได้ครบ 4/4 และไปหน้าแรกของบทบาท |
| TC-AUTH-02 | Must · UI/API | เปิด protected pages โดยไม่ login และเรียก protected APIs | หน้า redirect `/login` หรือ API 401; ไม่มีข้อมูลหลุด |
| TC-BATCH-01 | Must · UI/API | ส่ง 0, 1, 30 และ 31 บรรทัด (G1) | 0/31 ปฏิเสธทั้งหมด; 1/30 รับครบ; batch ปฏิเสธไม่มีแถวบางส่วน |
| TC-BATCH-02 | Must · UI/API | ส่ง 499/500/501 code points, บรรทัดว่าง/space-only, 1 trailing LF, 2 trailing LF, CRLF, prefix-only และ emoji E500/E501 (G2/ASM) | รับเฉพาะ L 1–500; ตัด trailing LF เดียวและแปลง CRLF; blank/501/prefix-only/two trailing LF ปฏิเสธทั้งชุด; Unicode นับ code point · TD-G2-3 (`ข้อความแรก` + `S501`): บรรทัดแรกที่ถูกต้องก็ **ไม่** ถูกบันทึก (จำนวน `result-row` เท่าเดิม) · `POST /api/batches` แบบ multipart ที่แนบไฟล์ → 400 และหน้า `/submit` ไม่มี input type=file [D3-M6] |
| TC-BATCH-03 | Must · UI/API | ติ๊ก urgent ส่ง 4/5/6 รายการ และไม่ติ๊กส่ง 6 (G3) | urgent 4/5 รับ; 6 ปฏิเสธ; non-urgent 6 รับ; ไม่มีบางส่วน |
| TC-SCHED-01 | Must · UI/API | reset → `POST /api/test/dispatcher {"paused":true}` → `staff1` ส่ง `g4_normal_10` (ปกติ `งานปกติ N01`…`N10` ชุดเดียว) → ส่ง **ด่วน 2 ชุด ชุดละ 5** `g4_urgent_a` (`U01`…`U05`) แล้ว `g4_urgent_b` (`U06`…`U10`) → `{"paused":false}` → รอสถานะสุดท้ายครบ 20 แถว (G4 · TD-G4-1) [D3-H1] | ทั้ง 3 ชุดได้ 201 · เรียงตาม `data-seq` 1…20 = `U01 U02 U03 U04 N01 U05 U06 U07 U08 N02 U09 U10 N03 N04 N05 N06 N07 N08 N09 N10` · ไม่มีด่วนติดกันเกิน 4 ขณะมีปกติรอ · ด่วนทั้ง 10 มี `data-seq` น้อยกว่า `N03` · ในกลุ่มเดียวกันเรียงตามเวลารับแล้ว `item_no` (N02 ต้องมาก่อน N10) · seq เริ่ม 1 ต่อเนื่องไม่ซ้ำ |
| TC-SCHED-02 | Must · UI/API | หยุด → ส่งด่วน 5 + ด่วน 5 (ไม่มีปกติรอ) → เปิด (TD-G4-2) [D3-H1] | seq 1–10 เป็นด่วนทั้งหมดเรียงตามเวลารับ (ไม่มีปกติรอ → ด่วนติดกันได้เกิน 4) |
| TC-SCHED-03 | Must · UI/API | หยุด → ส่งปกติ 2 → ส่งด่วน 3 → เปิด (TD-G4-3 ค่าขอบ "ด่วนติดกัน 3") [D3-H1] | `U01 U02 U03 N01 N02` · unit test เสริม TD-G4-4 (ตัวนับด่วนติดกัน ≥4 แล้วมีปกติเข้ามา → ถัดไปเป็นปกติ) |
| TC-RETRY-01 | Must · UI/API | ส่ง `g5_retry` ชุดเดียว 3 บรรทัด: `[[pos:90]] ของดีมาก good` · `[[neg:85]] ส่งช้ามาก fail2` · `[[neg:85]] ส่งช้ามาก poison`; ตรวจ `hw/app/logs/nginx_access.log`; แล้วส่ง `[[neg:85]] ส่งช้ามาก` เป็นชุดใหม่ (TD-G5-1…4) [D3-H6] | รายการปกติในชุดเดียวกัน `OK` `data-attempts="1"` · fail2 `ALERT` `data-attempts="3"` · poison `ERROR` `data-attempts="3"` · ล็อก NGINX ของ poison มี 3 คำขอ ไม่มีครั้งที่ 4 · ทุกรายการได้สถานะสุดท้าย · ชุดใหม่ถูกรับเป็นรายการใหม่ `ALERT` และรายการเดิมยังเป็น `ERROR` · `data-seq` ของ fail2/poison ไม่เปลี่ยนระหว่างลองซ้ำ |
| TC-RETRY-02 | Must · unit | จำลอง response ที่ 59, 60, 61 วินาทีและ `answer=null` 3 ครั้ง | 59/60 สำเร็จ; 61 timeout; null ครบ 3 ครั้งเป็น ERROR |
| TC-CAP-01 | Must · UI/API | reset → **`POST /api/test/dispatcher {"paused":true}`** (ห้ามข้าม: ถ้าไม่หยุด P ลดจาก 90 เหลือ 0 ใน ~8 วินาที) → `staff1` ส่ง `g6_fill_30` ×6 + `g6_fill_18` ×1 → `admin1` ตรวจ `telemetry-pending` = 198 → ส่ง `g6_one` 3 ครั้ง (P+n = 199 · 200 · 201) → ส่งด่วน `g6_urgent_5` (G6 · TD-G6-1…4) [D3-H2] | 199 และ 200 ได้ 201 · ครั้งที่ 3 ได้ HTTP 429 + `Retry-After: 60` · `submit-error` บอก "ลองใหม่อีก 1 นาที" · `telemetry-pending` ยังเป็น 200 และจำนวน `result-row` ไม่เพิ่ม · ด่วน 5 รับ (201) และ `telemetry-pending` ยังเป็น 200 |
| TC-CAP-02 | Must · API | หยุด Dispatcher ทุกครั้ง แล้วเติมคิวแบบ TC-CAP-01 ให้ได้ P ก่อนส่งตาม TD-G6-5…10 (199+8 · 200+8 · 200+9 · 200+30 · 170+30 · 171+30) โดย reset ระหว่างกรณีย่อย [D3-H2] | Retry-After 60 / 60 / 120 / 240 วินาที · 170+30 = 200 รับ · 171+30 = 201 ได้ 429 + `Retry-After: 60` และไม่มีรายการใดในชุดถูกบันทึก |
| TC-OVERRIDE-01 | Must · UI/API | `reviewer1` แก้แถว `WARN` จาก `[[neg:79]] ส่งช้า` เป็น `OK` ด้วยเหตุผล `ประชดนะคะ` (9) · `   ประชดนะคะ   ` (9 หลังตัดช่องว่าง) · `แซวเล่นค่ะ` (10) · `ชมแบบประชดๆ` (11); แก้ซ้ำครั้งที่ 2; ลองแก้ QUEUED/PROCESSING (TD-G8-1…5,7) [D3-M4] | 9 และ 9-หลัง-trim ปฏิเสธพร้อม `override-error` และ `data-status` ไม่เปลี่ยน · 10/11 รับ · สถานะเดิม/ใหม่/เหตุผล/ผู้แก้/UTC ต่อท้ายประวัติ ไม่ลบรายการเก่า · หลังแก้ 2 ครั้ง `data-original-status` ยังเป็น `WARN` · non-final ปฏิเสธ |
| TC-OVERRIDE-02 | Must · UI/API | staff1, staff2, admin1 เรียก override; reviewer เปิด dialog | เฉพาะ reviewer แก้ได้; role อื่น 403 และไม่มีปุ่ม; `data-original-status` คงผลแรก |
| TC-REPORT-01 | Must · UI/unit | e2e TD-G9-1…5 (D=0, D=1, D=2, ตัวอย่างมี INVALID 2 + ERROR 1) · unit TD-G9-6…10 (59.94, 59.95, 59.96, 60.05 จาก 1201/2000, 59.65) · unit ขอบวัน Asia/Bangkok TD-G9-11…13 (`received_at` 16:59:59Z / 17:00:00Z / 17:00:01Z) (G9) [D3-M1] | NA เมื่อ D=0 · ปัดครึ่งขึ้นด้วยจำนวนเต็ม: 59.9 / 60.0 / 60.0 / **60.1** / 59.7 · INVALID/ERROR ไม่เข้าตัวหารแต่นับใน `data-total` · 16:59:59Z นับวัน 2026-12-19 และ 17:00:00Z/17:00:01Z นับวัน 2026-12-20 |
| TC-REPORT-02 | Must · UI/unit | e2e TD-G10-1…3 (82·55 → 59.9 · 3·2 → 60.0 · 83·55 → 60.1) และ TD-G10-4 (2·3 แล้ว `reviewer1` แก้ WARN 1 แถวเป็น OK) · NA (G10) [D3-M2] | 59.9 `red` · 60.0 และ 60.1 `none` · NA `none` · TD-G10-4: `data-ok-rate` 40.0 `red` → 60.0 `none` หลังแก้ผล (รายงานใช้สถานะหลังแก้) |
| TC-CSV-01 | Must · UI/API | ดาวน์โหลด CSV วันที่มีข้อมูลและวันที่ว่าง (G11) | UTF-8 ไม่มี BOM; header ตรงตามกำหนด; มี 2 rows U1/U2 เรียงนี้; ค่าและ ok_rate ตรง UI |
| TC-RBAC-01 | Must · UI/API | ตรวจ role matrix: staff1/2, reviewer1, admin1 เปิดหน้า/เรียก API ที่อนุญาตและห้าม (G12) | submitter ส่ง/ดูเฉพาะ unit ตน; reviewer เห็นทั้งทีม/รายงาน/CSV/override; admin เห็น telemetry อย่างเดียว; denied เป็น redirect หรือ 403 ตามสัญญา |
| TC-TELEM-01 | Must · UI/API | admin เปิด telemetry ขณะมี pending และ upstream ทั้ง up/down | pending = normal QUEUED+PROCESSING; หนึ่ง row ต่อ upstream ที่พบ พร้อม state/count; ไม่มีข้อความลูกค้า; reset เคลียร์ count |
| TC-NGINX-01 | Must · API | เรียก NGINX `/v1/chat/completions` ไม่มี `Authorization` · `Bearer wrong-key` · key ถูก (TD-SEC-1/2) [D3-M5] | ไม่มี/ผิด → 401 · key ถูก → 200 พร้อม `X-Upstream` และ `X-Request-Id` · บรรทัดใน `nginx_access.log` ตามรูปแบบกลาง |
| TC-LB-01 | Must · UI/API | `staff1` ส่ง `v15_lb_30` (30 บรรทัด `[[pos:90]] กระจายโหลด NN`) แล้ว `admin1` เปิด `/telemetry` (TD-V15) [D3-M5] | 30 แถวได้ `OK` ครบภายใน ≤60 วินาที · `upstream-row` 2 แถว `data-count` > 0 ทั้งคู่ · `nginx_access.log` มี upstream 2 ที่อยู่ |
| TC-FAILOVER-01 | Must · UI/API | `docker compose stop mock-ai-1` → รอ 10 วินาที → ส่ง `v16_failover_20` → หลังจบ `docker compose start mock-ai-1` (TD-V16) [D3-M5] | สถานะสุดท้ายครบ 20/20 ไม่มี `ERROR` · `upstream-row` ของ mock-ai-1 เป็น `data-state="down"` · หลัง start กลับ health ปกติก่อนกรณีถัดไป |
| TC-DISPATCH-01 | Must · API/UI | pause/resume dispatcher; ส่งหนึ่ง item; ตรวจ lifecycle และข้อมูลผล | หยุด/เปิดได้; QUEUED→PROCESSING→final; 1 row ต่อข้อความพร้อม seq/attempts/upstream/request ID และ UTC timestamps |
| TC-TESTAPI-01 | Must · API | `POST /api/test/reset` และ `/api/test/dispatcher` แบบไม่มี `X-Test-Key` · key ผิด · key ถูก; แล้ว reset ขณะมีข้อมูลและ upstream count (FR-14) [D3-M3] | ไม่มี/ผิด key → 403 หรือ 404 และข้อมูลไม่ถูกล้าง · key ถูก → 200 · หลัง reset ไม่มี `result-row` · `data-count` ของ upstream เป็น 0 · Dispatcher ทำงาน · รายการแรกหลัง reset ได้ `data-seq="1"` · บัญชีทั้ง 4 ยังล็อกอินได้ |
| TC-PARSER-01 | Must · unit | parse JSON object, invalid JSON, missing/non-string label, unknown label; คำนวณ logprob รวมรวมกรณี 0.57 | parse ไม่ได้หรือ label ไม่ใช่ string → null และ retry; label ถูก normalize; unknown label เก็บจริง; conf_pct integer 0–100 และใช้ epsilon ตามกติกากลาง |
| TC-BUILD-01 | Must · smoke | เปิดหน้าเว็บทุก role และตรวจ build-stamp/health | ทุกหน้าที่เข้าถึงได้แสดง STUDENT_TAG, AI_MODE, short commit, UTC (GPU เพิ่ม instance id); `/api/health` ได้ 200 `{"status":"ok"}` |
| TC-FILTER-01 | Could · UI | เปิด `/results` ค่าเริ่มต้นแล้วกรอง ALERT/WARN และล้างตัวกรอง | ค่าเริ่มต้นทุกสถานะและใหม่สุดบน; เลือก filter ซ่อนสถานะอื่นและล้างแล้วคืนครบ |
| TC-DATA-01 | Must · artifact | ตรวจ FR-19: train/validation split, seed, prompt, config, predictions และห้ามใช้ test split | split มี 8,000/800 แถวที่คำนวณซ้ำตรง SEED; ไม่มี test split; max_tokens=16; baseline/adapter ใช้ prompt/temp เดียวกัน; predictions ครบและคำนวณ metrics ซ้ำได้ |
| TC-SLO-01 | Must · artifact (GPU) | คำนวณซ้ำจาก `results/serving/loadgen_raw.jsonl` ตามนิยาม `hw_checker` (ช่วงวัด [เริ่มขั้น+10, +70) วินาที · nearest-rank · รอบแรกของแต่ละขั้น) สำหรับ `c1` `c2` `c3` แล้วเทียบ `summary.json` [D3-H5] | ทุกขั้นที่รายงานว่าผ่านมี p95 `ttft_ms` ≤2,000 · p5 `speed_tps` ≥15.0 · error rate <1% · ค่าใน `summary.json` ต่างจากที่คำนวณซ้ำ ≤1% และความจุ/จำนวน error เท่ากันพอดี · มี `nginx.conf` `nginx_c1.conf` `nginx_c2.conf` `nginx_access.log` `nginx_error.log` |
| TC-FAILOVER-02 | Must · artifact (GPU) | อ่าน `results/serving/failover_timeline.json` · `loadgen_raw.jsonl` (`config=failover`) · `nginx_error.log` (NFR-06) [D3-H5] | N_f = max(1, ⌊ความจุ c3 × 0.5⌋) · หยุด 8002 ที่วินาที 30±2 · error ของคำขอที่เริ่มใน [40, 90) = **0** · `nginx_error.log` มีบรรทัดเชื่อมต่อ 8002 ไม่ได้ภายใน 10 วินาทีหลังหยุด |
| TC-QUALITY-01 | Must · artifact (GPU) | ตรวจ `results/quality/baseline_predictions.jsonl` และ `predictions.jsonl` เทียบ `manifest.csv` · คำนวณ `macro_f1` `recall_neg` `accuracy_pct` บน **validation 800 แถว** ซ้ำจาก predictions ของ M3 ด้วยสูตร PROBLEM §6 (ทดสอบสูตรกับตัวอย่าง 8 ข้อความก่อน) · ไม่เปิดเนื้อหาชุดลับ [D3-H4] | ทั้ง 2 ไฟล์มี 1 บรรทัดต่อ 1 `id` ครบตาม manifest ไม่ซ้ำ · รายการล้มเหลวมี `error` และ `answer=null` ไม่ถูกตัดทิ้ง · prompt/`temperature 0`/`max_tokens 16` ชุดเดียวกัน · สูตรได้ 0.683 / 0.667 / 62.5 กับตัวอย่าง · ค่าใน `COMPARE.md` ตรงกับที่คำนวณซ้ำทุกตัว · **ค่าบนชุดลับ (เป้า ≥0.450 และ Δ ≥0.030) คำนวณโดย `hw_checker` เท่านั้น บันทึกเป็นข้อมูลหลังผู้สอนแจ้งผล ไม่ใช่เงื่อนไขผ่านของ D4** |

**จำนวนกรณี:** 49 IDs (รุ่น 1.0 มี 42 · D3 เพิ่ม TC-START-01, TC-SCHED-02, TC-SCHED-03, TC-LB-01, TC-FAILOVER-01, TC-FAILOVER-02, TC-TESTAPI-01) รวม 17 กรณีขั้นต่ำจาก PROBLEM.md §9 และ 32 กรณีเสริม (test case แบบกลุ่มรวม boundary ย่อยตามที่ระบุในขั้นตอน).

## 5. เกณฑ์ผ่าน/ออกจากการทดสอบ

1. จำนวน test case ที่นิยาม ≥30; มี TC-R1-1 ถึง TC-R1-3, TC-R2-1 ถึง TC-R2-2, TC-R3-1 ถึง TC-R3-6, TC-R4-1 ถึง TC-R4-4, TC-PRI-1, TC-MOCK-1 ครบ **17/17**.
2. Traceability ครอบคลุม FR-01–FR-20 (20/20) และ BR-G1–G12 + BR-R1–R4 (16/16); ไม่มี FR/BR ที่ไม่มีกรณีตรวจ.
3. Exit ของรอบ D4 (นับจาก `TEST-REPORT.md` ของรอบสุดท้ายกับ `BASE_URL=http://127.0.0.1:3430`) [D3-H7]:
   - 17/17 กรณีขั้นต่ำ และทุก TC ที่จับคู่กับ V1–V16 ใน §6.1 = **PASS 100%** · BLOCKED ในกลุ่มนี้ = **0**
   - Must ทั้งหมด: PASS ≥ **95%** ของจำนวน Must · BLOCKED ≤ **3** กรณี และต้องเป็นกรณี artifact (GPU) ที่ไฟล์จากระยะ M/C ยังไม่มีเท่านั้น โดยระบุ owner/เหตุผล/วันนัดรัน · BLOCKED ไม่นับเป็น PASS
   - defect ระดับ **S1** (กติกา R1–R4/G1–G12 ผิด, ข้อมูลหาย/บันทึกบางส่วน, สิทธิ์รั่ว, ระบบเปิดไม่ได้) เปิดค้าง = **0** · **S2** (ผิดเฉพาะการแสดงผล/ข้อความแต่ค่าใน data-* ถูก) เปิดค้าง ≤ **2** และมีเหตุผลรับความเสี่ยงใน TEST-REPORT
   - ทุก FAIL ถูกจัดเป็น เว็บผิด / แผนผิด / สคริปต์ผิด ครบ 100%
4. Functional reliability: 30-item batch สำเร็จครบใน ≤60 วินาที; retry ไม่เกิน 3 ครั้งต่อ item; failover 20/20 final status ไม่ใช่ ERROR; ไม่มี batch ที่ปฏิเสธแล้วบันทึกบางส่วน.
5. ความปลอดภัย: 100% ของ invalid/unauthorized test ได้ผลตามที่คาด; ไม่มีข้อความลูกค้าใน telemetry; ไม่มี credential จริงใน repository.
6. รายงานและหลักฐาน: **49/49** กรณีมี verdict (PASS/FAIL/BLOCKED), observed result, build stamp และ `evidence/gif/<TC-ID>.gif` ที่เปิดดูได้ (กรณีไม่ใช่ UI อัดหน้า `test/evidence/<TC-ID>.html` ตาม §3 ข้อ 6); GIF 10 fps, กว้าง 960 px, ≤3 MB และ ≤20 วินาที · รวม GIF ทั้งหมด ≤90 MB ตาม HOMEWORK-README [D3-H7]
7. GPU: TC-SLO-01, TC-FAILOVER-02, TC-QUALITY-01, TC-DATA-01 ผ่านจากไฟล์หลักฐานที่ commit แล้ว (ค่าที่คำนวณซ้ำตรงกับรายงาน ≤1%) · ไม่ให้ผล mock ใช้แทนผล GPU · ค่าบนชุดลับไม่ใช่เงื่อนไขออกของ D4 เพราะคำนวณได้โดย `hw_checker` เท่านั้น [D3-H4]

## 6. Traceability Matrix

| Requirement | Test case(s) |
|---|---|
| FR-01 Authentication | TC-AUTH-01, TC-RBAC-01 |
| FR-02 Authorization / RBAC | TC-AUTH-02, TC-OVERRIDE-02, TC-RBAC-01 |
| FR-03 Batch validation/submission | TC-BATCH-01, TC-BATCH-02, TC-BATCH-03, TC-CAP-01/02 |
| FR-04 Persistence and item fields | TC-DISPATCH-01, TC-R1-1..TC-MOCK-1 |
| FR-05 Dispatcher/outbox | TC-DISPATCH-01, TC-SCHED-01, TC-SCHED-02, TC-SCHED-03 |
| FR-06 Retries | TC-RETRY-01, TC-RETRY-02 |
| FR-07 Model response parsing | TC-PARSER-01, TC-RETRY-02 |
| FR-08 Status calculation | TC-R1-1..TC-R4-4, TC-PRI-1, TC-MOCK-1 |
| FR-09 Results view | TC-R1-1..TC-MOCK-1, TC-RBAC-01, TC-FILTER-01 |
| FR-10 Override/history | TC-OVERRIDE-01, TC-OVERRIDE-02 |
| FR-11 Daily report | TC-REPORT-01, TC-REPORT-02 |
| FR-12 CSV export | TC-CSV-01 |
| FR-13 Telemetry | TC-TELEM-01, TC-RBAC-01, TC-LB-01, TC-FAILOVER-01 |
| FR-14 Test API | TC-TESTAPI-01, TC-DISPATCH-01, TC-TELEM-01, TC-CAP-01/02 |
| FR-15 Mock AI | TC-MOCK-1, TC-RETRY-01 |
| FR-16 NGINX | TC-NGINX-01, TC-LB-01, TC-FAILOVER-01, TC-SLO-01, TC-FAILOVER-02 |
| FR-17 Build stamp | TC-BUILD-01 |
| FR-18 Health | TC-START-01, TC-BUILD-01 |
| FR-19 Train/eval artifacts | TC-DATA-01, TC-QUALITY-01 |
| FR-20 Results filter | TC-FILTER-01 |
| BR-G1 batch size | TC-BATCH-01 |
| BR-G2 item length/blank/Unicode/newline | TC-BATCH-02 |
| BR-G3 urgent limit | TC-BATCH-03 |
| BR-G4 urgent 4:1 order | TC-SCHED-01, TC-SCHED-02, TC-SCHED-03 |
| BR-G5 retries/timeout | TC-RETRY-01, TC-RETRY-02 |
| BR-G6 pending limit/Retry-After | TC-CAP-01, TC-CAP-02 |
| BR-G7 status precedence | TC-PRI-1 |
| BR-G8 override | TC-OVERRIDE-01, TC-OVERRIDE-02 |
| BR-G9 daily ok_rate | TC-REPORT-01 |
| BR-G10 red threshold | TC-REPORT-02 |
| BR-G11 CSV | TC-CSV-01 |
| BR-G12 role access | TC-RBAC-01, TC-AUTH-02 |
| BR-R1 neg boundary | TC-R1-1, TC-R1-2, TC-R1-3 |
| BR-R2 question | TC-R2-1, TC-R2-2 |
| BR-R3 pos/neu boundary | TC-R3-1..TC-R3-6 |
| BR-R4 length/label validity | TC-R4-1..TC-R4-4 |

### 6.1 ชุดทดสอบผู้สอน V1–V17 → Test Case [D3-H7]

| V | เรื่อง | Test case(s) |
|---|---|---|
| V1 | เปิดระบบ · health · ล็อกอิน 4 บัญชี · รหัสผิด · รายการปกติ OK | TC-START-01, TC-AUTH-01, TC-MOCK-1 |
| V2–V5 | R1 · R2 · R3 · R4 ค่าขอบ 3 จุด | TC-R1-1…3, TC-R2-1…2, TC-R3-1…6, TC-R4-1…4 |
| V6 | G7 | TC-PRI-1 |
| V7 | G1 · G2 | TC-BATCH-01, TC-BATCH-02 |
| V8 | G3 · `data-urgent` | TC-BATCH-03 |
| V9 | G4 | TC-SCHED-01, TC-SCHED-02, TC-SCHED-03 |
| V10 | G5 | TC-RETRY-01 |
| V11 | G6 | TC-CAP-01 |
| V12 | G8 | TC-OVERRIDE-01, TC-OVERRIDE-02 |
| V13 | G9 · G10 · G11 | TC-REPORT-01, TC-REPORT-02, TC-CSV-01 |
| V14 | G12 | TC-RBAC-01, TC-AUTH-02 |
| V15 | กระจายโหลด 2 upstream | TC-LB-01 |
| V16 | failover mock-ai-1 | TC-FAILOVER-01 |
| V17 | `BUG_MODE=1` | ไม่ใช่ TC ของแผนนี้ · ตรวจใน D5 (`test/BUG-HUNT.md`) ด้วยชุดเดียวกันทั้งหมด |
