# Test Report · P02 VoiceOfCustomer (Track B)

- **ผู้สอบ:** 15
- **รัน:** TC-01..TC-40 2026-12-19T04:31:29.785Z (UTC) · TC-41 2026-12-19T04:31:43.641Z (UTC, เว็บ `BUG_MODE=1`) · สคริปต์ [`e2e/tc_report.mjs`](e2e/tc_report.mjs) · ผลดิบ [`evidence/tc_results.json`](evidence/tc_results.json)
- **สภาพแวดล้อม:** เว็บ http://127.0.0.1:3432 · `AI_MODE=mock` (mock AI อ่านคำตอบจากส่วนนำ `[[<label>:<conf_pct>]]` ผ่าน NGINX 2 upstream · ไม่มีส่วนนำ = `neu` 90 · ข้อความมี `fail2` / `poison` จำลองความล้มเหลว) · Playwright Chromium headless 1280×800
- **วิธีรัน:** ทุก Test Case เริ่มจากล้างฐานข้อมูล (`POST /api/test/reset`) แล้วเปิด browser context ใหม่ที่อัดวิดีโอ ทำขั้นตอนผ่านหน้าเว็บจริง (login → ส่งข้อความ → ดูผล / แก้ผล / รายงาน / telemetry / compare) ตรวจผลด้วย assert แล้วแปลงวิดีโอเป็น GIF

```bash
PLAYWRIGHT_PATH=/abs/node_modules/playwright BASE_URL=http://127.0.0.1:3432 node hw/test/e2e/tc_report.mjs            # TC-01..TC-40
PLAYWRIGHT_PATH=/abs/node_modules/playwright BASE_URL=http://127.0.0.1:3432 BUG_WEB=1 node hw/test/e2e/tc_report.mjs  # TC-41 (เว็บตั้ง BUG_MODE=1)
```

## สรุป

| รายการ | ค่า |
|---|---|
| Test Case ทั้งหมด | 41 |
| ผ่าน | 41 |
| ไม่ผ่าน | 0 |
| GIF | 41 ไฟล์ · ใหญ่สุด 1.84 MB · ยาวสุด 10.76 s · รวม 28.3 MB (10 fps · กว้าง 960 px) |

## ผลรายข้อ

| ID | Rule | Test Case | คาดหวัง | ผลจริง | ผล | GIF | หมายเหตุ |
|---|---|---|---|---|---|---|---|
| TC-01 | V1 | Login & submit 1 normal OK Thai review ([[pos:92]] ส่งไวมาก) | `OK` | `OK` | ผ่าน | [GIF](../evidence/gif/TC-01-v1-login-submit-ok.gif) 0.6 MB · 3.96 s |  |
| TC-02 | R1 | neg conf_pct=79 (boundary) → WARN | `WARN` | `WARN` | ผ่าน | [GIF](../evidence/gif/TC-02-r1-neg79.gif) 0.63 MB · 3.96 s |  |
| TC-03 | R1 | neg conf_pct=80 (boundary) → ALERT | `ALERT` | `ALERT` | ผ่าน | [GIF](../evidence/gif/TC-03-r1-neg80.gif) 0.59 MB · 4 s |  |
| TC-04 | R1 | neg conf_pct=81 → ALERT | `ALERT` | `ALERT` | ผ่าน | [GIF](../evidence/gif/TC-04-r1-neg81.gif) 0.58 MB · 3.96 s |  |
| TC-05 | R2 | q conf_pct=10 (`[[q:10]] มีสีดำไหม`) → WARN | `WARN` | `WARN` | ผ่าน | [GIF](../evidence/gif/TC-05-r2-q10.gif) 0.53 MB · 4 s |  |
| TC-06 | R2 | q conf_pct=99 (`[[q:99]] มีสีดำไหม`) → WARN (R2 has no boundary) | `WARN` | `WARN` | ผ่าน | [GIF](../evidence/gif/TC-06-r2-q99.gif) 0.53 MB · 3.88 s |  |
| TC-07 | R3 | pos conf_pct=49 (boundary) → WARN | `WARN` | `WARN` | ผ่าน | [GIF](../evidence/gif/TC-07-r3-pos49.gif) 0.56 MB · 3.92 s |  |
| TC-08 | R3 | pos conf_pct=50 (boundary) → OK | `OK` | `OK` | ผ่าน | [GIF](../evidence/gif/TC-08-r3-pos50.gif) 0.56 MB · 3.96 s |  |
| TC-09 | R3 | neu conf_pct=49 (boundary) → WARN | `WARN` | `WARN` | ผ่าน | [GIF](../evidence/gif/TC-09-r3-neu49.gif) 0.57 MB · 3.96 s |  |
| TC-10 | R3 | neu conf_pct=50 (boundary) → OK | `OK` | `OK` | ผ่าน | [GIF](../evidence/gif/TC-10-r3-neu50.gif) 0.56 MB · 3.92 s |  |
| TC-11 | R4 | L=2 ('ดี') → INVALID | `INVALID` | `INVALID` | ผ่าน | [GIF](../evidence/gif/TC-11-r4-len2.gif) 0.5 MB · 3.96 s |  |
| TC-12 | R4 | L=3 ('ดีๆ', boundary) → OK | `OK` | `OK` | ผ่าน | [GIF](../evidence/gif/TC-12-r4-len3.gif) 0.55 MB · 4 s |  |
| TC-13 | R4 | L=4 ('ดีนะ') → OK | `OK` | `OK` | ผ่าน | [GIF](../evidence/gif/TC-13-r4-len4.gif) 0.53 MB · 3.96 s |  |
| TC-14 | G2 | `[[pos:90]]` + 500 chars (boundary; lead-in not counted) → accepted, OK | `OK` | `OK` | ผ่าน | [GIF](../evidence/gif/TC-14-g2-len500-prefix.gif) 0.64 MB · 3.96 s | รอบแรกไม่ผ่าน (เว็บผิด) แก้แล้ว · ข้อความที่แสดงคือ ก × 500 |
| TC-15 | G2 | 501 chars (boundary) → whole batch rejected | `400` | `400` | ผ่าน | [GIF](../evidence/gif/TC-15-g2-len501.gif) 0.56 MB · 4.64 s | เว็บแสดง "ข้อความบรรทัดที่ 1 ต้องยาว 1–500 ตัวอักษร (G2)" |
| TC-16 | R4 | label นอกรายการ (`[[xx:90]] ส่งช้า`) → INVALID | `INVALID` | `INVALID` | ผ่าน | [GIF](../evidence/gif/TC-16-r4-label-xx.gif) 0.59 MB · 3.96 s |  |
| TC-17 | G7 | R4 + R1 conflict (`[[neg:95]] แย`, L=2) → INVALID wins | `INVALID` | `INVALID` | ผ่าน | [GIF](../evidence/gif/TC-17-g7-invalid-over-alert.gif) 0.56 MB · 3.96 s |  |
| TC-18 | G7 | R4 + R2 conflict (`[[q:90]] ดี`, L=2) → INVALID wins over WARN | `INVALID` | `INVALID` | ผ่าน | [GIF](../evidence/gif/TC-18-g7-invalid-over-warn.gif) 0.56 MB · 3.96 s |  |
| TC-19 | G1 | Batch size 0 → 400 | `400` | `400` | ผ่าน | [GIF](../evidence/gif/TC-19-g1-batch-0.gif) 0.41 MB · 4.76 s | ปุ่มส่งถูกปิดเมื่อไม่มีข้อความ · ยิง API ด้วย `texts: []` ได้ 400 |
| TC-20 | G1 | Batch size 30 (boundary) → 201 | `201` | `201` | ผ่าน | [GIF](../evidence/gif/TC-20-g1-batch-30.gif) 0.87 MB · 5.56 s |  |
| TC-21 | G1 | Batch size 31 (boundary) → 400 | `400` | `400` | ผ่าน | [GIF](../evidence/gif/TC-21-g1-batch-31.gif) 0.53 MB · 4.56 s |  |
| TC-22 | G2 | บรรทัดว่างแทรกกลางชุด 3 บรรทัด → ปฏิเสธทั้งชุด ไม่บันทึกแถวใด · หน้า `/submit` ไม่มีช่องอัปโหลดไฟล์ (โจทย์: "ไม่รับไฟล์") | `400` | `400` | ผ่าน | [GIF](../evidence/gif/TC-22-g2-blank-line-no-file.gif) 0.62 MB · 5.88 s | ไม่พบ `input[type=file]` · ส่ง 3 บรรทัดที่มีบรรทัดว่างตรงกลาง → 400 · หน้า `/results` ไม่มีแถว |
| TC-23 | G3 | Urgent batch 5 texts (boundary) → 201 | `201` | `201` | ผ่าน | [GIF](../evidence/gif/TC-23-g3-urgent-5.gif) 0.66 MB · 3.88 s |  |
| TC-24 | G3 | Urgent batch 6 texts (boundary) → 400 | `400` | `400` | ผ่าน | [GIF](../evidence/gif/TC-24-g3-urgent-6.gif) 0.56 MB · 5.16 s |  |
| TC-25 | G4 | Urgent 4:1 scheduling fairness over normal queue (by `data-seq`) | `4:1` | `4:1 (UUUUNUUUUNUUNNNNNNNN)` | ผ่าน | [GIF](../evidence/gif/TC-25-g4-urgent-4to1.gif) 1.84 MB · 10.76 s | ลำดับตาม `data-seq` = UUUUN UUUUN UU NNNNNNNN (ด่วน 10 · ปกติ 10) |
| TC-26 | G12 | Staff2 cannot view Staff1 items; Reviewer sees all | `Isolated` | `Isolated` | ผ่าน | [GIF](../evidence/gif/TC-26-g12-unit-isolation.gif) 0.96 MB · 8.12 s | staff2 เห็น 0 รายการ (UI และ API) · reviewer1 เห็น 2 |
| TC-27 | G8 | Reviewer override with reason = 10 chars (boundary) updates status + audit | `200` | `200` | ผ่าน | [GIF](../evidence/gif/TC-27-g8-override-reason-10.gif) 0.87 MB · 7.64 s | เหตุผล "ABCDEFGHIJ" (10 ตัว) → 200 · สถานะเปลี่ยนเป็น OK |
| TC-28 | G8 | Reviewer override with reason = 9 chars (boundary) rejected | `400` | `400` | ผ่าน | [GIF](../evidence/gif/TC-28-g8-override-reason-9.gif) 0.9 MB · 7.6 s | เหตุผล "ABCDEFGHI" (9 ตัว) → 400 |
| TC-29 | G10/G11 | Daily report OK rate < 60.0% highlighted red + CSV export | `Red + CSV` | `Red + CSV` | ผ่าน | [GIF](../evidence/gif/TC-29-g10-report-red-csv.gif) 0.86 MB · 7.68 s | U1 ok_rate 50.0 (< 60.0) แถวแดง · CSV header ตรง G11 |
| TC-30 | G12 | Admin /telemetry visible only to admin1; both NGINX upstreams (`least_conn`) receive work | `200/403` | `200/403` | ผ่าน | [GIF](../evidence/gif/TC-30-g12-telemetry-admin-only.gif) 1.14 MB · 8.04 s | /api/telemetry: staff1 403 · reviewer1 403 · admin1 200 · upstream ทั้ง 2 ตัวมี count > 0 |
| TC-31 | R3 | pos conf_pct=51 → OK | `OK` | `OK` | ผ่าน | [GIF](../evidence/gif/TC-31-r3-pos51.gif) 0.53 MB · 3.96 s |  |
| TC-32 | R3 | neu conf_pct=51 → OK | `OK` | `OK` | ผ่าน | [GIF](../evidence/gif/TC-32-r3-neu51.gif) 0.54 MB · 4 s |  |
| TC-33 | FR-14 | ไม่มีส่วนนำ (`สินค้าถึงแล้ว`) → ค่าตั้งต้น `neu` 90 | `OK` | `OK` | ผ่าน | [GIF](../evidence/gif/TC-33-mock-no-lead-in.gif) 0.5 MB · 4 s |  |
| TC-34 | G5 | ข้อความมี `fail2` ล้มเหลว 2 ครั้ง ครั้งที่ 3 สำเร็จ | `OK/3` | `OK/3` | ผ่าน | [GIF](../evidence/gif/TC-34-g5-fail2-retry.gif) 0.69 MB · 5.88 s |  |
| TC-35 | G5 | ข้อความมี `poison` ล้มเหลวครบ 3 ครั้ง → ERROR ไม่มีครั้งที่ 4 | `ERROR/3` | `ERROR/3` | ผ่าน | [GIF](../evidence/gif/TC-35-g5-poison-error.gif) 0.66 MB · 6 s |  |
| TC-36 | G6 | Dispatcher หยุด · คิวปกติ 200 รายการ แล้วส่งชุดปกติ 1 ข้อความ → 429 `Retry-After: 60` · ชุดด่วน 1 ข้อความยังรับ | `429/60 + urgent 201` | `429/60 + urgent 201` | ผ่าน | [GIF](../evidence/gif/TC-36-g6-queue-cap-429.gif) 0.9 MB · 6.28 s | คิวปกติ 200 (10 ชุด × 20 ผ่าน API) แล้วส่งผ่านหน้าเว็บ |
| TC-37 | G9 | หน่วยงานที่มีแต่ INVALID (ตัวหาร 0) → ok_rate `NA` ไม่แดง | `NA` | `NA` | ผ่าน | [GIF](../evidence/gif/TC-37-g9-ok-rate-na.gif) 0.87 MB · 7.72 s |  |
| TC-38 | G10 | OK 3 + WARN 2 = 60.0 (เท่ากับเกณฑ์) → ไม่แดง | `60.0 not red` | `60.0 not red` | ผ่าน | [GIF](../evidence/gif/TC-38-g10-exact-60-not-red.gif) 0.91 MB · 7.64 s |  |
| TC-39 | FR-13 | `build-stamp` มี tag ทุกหน้า (/login /submit /results /report /telemetry) และ `/api/health` = 200 | `stamp on 5 pages + health 200` | `stamp on 5 pages + health 200` | ผ่าน | [GIF](../evidence/gif/TC-39-fr13-build-stamp-health.gif) 0.97 MB · 8.92 s |  |
| TC-40 | FR-16 | หน้า `/compare` แสดงผลก่อน/หลังเทรนจริงบน A10G (ค่าเดียวกับ `lib/compareData.ts`) | `real A10G metrics` | `real A10G metrics` | ผ่าน | [GIF](../evidence/gif/TC-40-fr16-compare-real-training.gif) 0.78 MB · 6.8 s | Macro-F1 validation 0.488 → 0.630 จากรอบ GPU real15b8 |
| TC-41 | FR-15 | เว็บตั้ง `BUG_MODE=1`: input ของ TC-03 (`[[neg:80]]`) ต้องไม่ได้ ALERT → ชุดทดสอบจับบั๊กได้ | `detected` | `detected` | ผ่าน | [GIF](../evidence/gif/TC-41-fr15-bug-mode-detected.gif) 0.52 MB · 4.04 s | รันกับเว็บ `BUG_MODE=1` · `[[neg:80]]` ได้ WARN แทน ALERT |

## ข้อที่ไม่ผ่าน

ไม่มี · ผ่านทุกข้อ (41/41) ในรอบสุดท้าย

## ประวัติการรันและการแก้

1. **แก้แผนก่อนรัน** (เทียบ README G1–G12 และโจทย์ข้อ 2) · ดูตารางด้านล่าง
2. **รอบแรก (32 ข้อ) · ผ่าน 31/32** · TC-14 ไม่ผ่าน จัดเป็น **เว็บผิด**: `[[pos:90]]` + ข้อความ 500 ตัวอักษรถูกปฏิเสธ 400 แต่โจทย์ข้อ 2 หัวข้อ 4 กำหนดว่าส่วนนำและช่องว่างที่ตามมา **ไม่นับ** ในเพดาน 500 ตัวอักษร ทั้ง `POST /api/batches` และหน้า `/submit` นับทั้งบรรทัด (500 + 11 = 511)
   - **แก้:** เพิ่ม `messageLength()` ใน `app/web/lib/rules.ts` ตัดส่วนนำ `[[label:conf]] ` ก่อนนับ · `app/api/batches/route.ts` ใช้ `messageLength()` ตรวจ G2 · หน้า `/submit` ตัดส่วนนำก่อนเตือน · เพิ่ม unit test ใน `test/rules-explain.test.mjs`
   - build เว็บใหม่ รัน TC-01/14/15/22 ผ่าน แล้วรันครบ 32 ข้อผ่านทั้งหมด
3. **ตรวจแผนกับ Test Case ขั้นต่ำของโจทย์ข้อ 2 (หัวข้อ 9) และ Traceability** · ขาด TC-MOCK-1 (`สินค้าถึงแล้ว`) · TC-R4-4 และ TC-PRI-1 ใช้ข้อความไม่ตรงโจทย์ · G5 G6 G9 (NA) G10 (ค่าขอบ 60.0) ไม่มี Test Case · FR-13 FR-15 FR-16 ไม่มี Test Case → เพิ่ม TC-33..TC-41 และตาราง Traceability
4. **รอบที่สาม (40 ข้อ) · ผ่าน 39/40** · TC-40 ไม่ผ่าน จัดเป็น **เว็บผิด**: หน้า `/compare` ยังแสดงข้อมูลชุดซ้อม (2× L4 · hidden_eval จำลอง) ไม่ใช่ผลเทรนจริง
   - **แก้:** สร้าง `lib/compareData.ts` ใหม่จาก `results/train/val_predictions.jsonl` ของรอบ GPU real15b8 (Validation 800 ข้อความ ยิงผ่าน NGINX ทั้ง Baseline และ LoRA) ข้อความ input ดึงจาก `pythainlp/wisesight_sentiment` และตรง sha256 ใน `split.json` ครบ 800 ข้อ
5. **รอบที่สี่** · build เว็บใหม่แล้วรันครบ 41 ข้อ ผ่านทั้งหมด
6. **หลังตรวจไขว้แผน ([`PLAN-REVIEW.md`](PLAN-REVIEW.md))** · ผู้ตรวจพบข้อรุนแรงสูง 1 ข้อ: TC-22 คาดหวังให้อัปโหลดไฟล์ `.txt` ได้ (`201`) แต่โจทย์ข้อ 2 หัวข้อ 4 ระบุว่า "ระบบรับแค่ข้อความตัวอักษรอย่างเดียว ไม่รับไฟล์" และ "มีบรรทัดว่างแทรกมา ก็ไม่รับทั้งชุด"
   - **จัดเป็นแผนผิด** (TC-22 ทดสอบสิ่งที่โจทย์ห้าม) **และเว็บผิด** (หน้า `/submit` และ `/results` มีช่องอัปโหลดไฟล์ · หน้า `/submit` ตัดบรรทัดว่างทิ้งก่อนส่ง ทำให้ชุดที่มีบรรทัดว่างแทรกผ่านได้)
   - **แก้เว็บ:** ลบช่องอัปโหลดไฟล์ทั้ง 2 หน้า · หน้า `/submit` ส่งบรรทัดว่างไปให้ server ตรวจ (ตัดเฉพาะบรรทัดว่างท้ายสุด) server ตอบ 400 ทั้งชุดตาม G2
   - **แก้แผน:** TC-22 เป็น "บรรทัดว่างแทรกกลางชุด → 400 ไม่บันทึกแถวใด และไม่มีช่องอัปโหลดไฟล์"
7. **รอบสุดท้าย** · build เว็บใหม่แล้วรันครบ 41 ข้อ ผ่านทั้งหมด (ผลในตารางด้านบน)

| ID | แผนเดิม | แก้เป็น | เหตุผล |
|---|---|---|---|
| TC-05, TC-06 | q conf 79 / 80 | `[[q:10]]` / `[[q:99]]` | ตรง Test Case ขั้นต่ำของโจทย์ (TC-R2-1/2) · R2 ไม่มีค่าขอบ |
| TC-14 | R4 · L=500 → OK | G2 · ส่วนนำ + 500 ตัวอักษร → OK | เพดาน 500 เป็นกติกา G2 และส่วนนำไม่นับ |
| TC-15 | R4 · L=501 → INVALID | G2 · 501 ตัวอักษร → 400 | G2: เกิน 500 ปฏิเสธทั้งชุด |
| TC-16 | `[[other:90]]` | `[[xx:90]] ส่งช้า` | ตรง TC-R4-4 ของโจทย์ |
| TC-17 | `[[neg:90]] ดี` | `[[neg:95]] แย` | ตรง TC-PRI-1 ของโจทย์ |
| TC-18 | R1 ALERT + R2 WARN → ALERT | `[[q:90]] ดี` → INVALID | รายการเดียวมี label เดียว เข้า R1 และ R2 พร้อมกันไม่ได้ |
| TC-25 | Rule G3 | G4 | ลำดับ 4 : 1 คือ G4 |
| TC-26 | Rule G8 | G12 | สิทธิ์ดูตามหน่วยงานคือ G12 |
| TC-27, TC-28 | G9 · ขอบ 5 ตัวอักษร | G8 · ขอบ 10 / 9 ตัวอักษร | G8 กำหนดเหตุผล ≥ 10 ตัวอักษร |
| TC-22 | อัปโหลด `.txt` → 201 | บรรทัดว่างแทรก → 400 · ไม่มีช่องอัปโหลดไฟล์ | โจทย์ "ไม่รับไฟล์" · พบจาก PLAN-REVIEW |
| TC-30 | "NGINX upstream round-robin" | upstream ทั้ง 2 ตัว (`least_conn`) ได้รับงาน | `nginx.conf` ใช้ `least_conn` |
| เพิ่ม TC-31..TC-41 | — | ค่าขอบ 51 ของ R3 · TC-MOCK-1 · G5 G6 G9 G10 · FR-13 FR-15 FR-16 | Test Case ขั้นต่ำ และ Traceability |
| ทั้งแผน | ไม่มี Exit Criteria · ไม่มี Traceability | เพิ่ม Exit Criteria 4 ข้อ และตาราง Requirement → Test Case | D2c, D2d |

## Exit Criteria และข้อสรุป

ตาม Exit Criteria ใน [`TEST-PLAN.md`](TEST-PLAN.md#exit-criteria)

| เกณฑ์ | ค่าที่ได้ | ผ่าน |
|---|---|---|
| เว็บผิดที่ยังไม่ได้แก้ = 0 ข้อ | 0 (TC-14, TC-40 และ TC-22 แก้แล้ว รันซ้ำผ่าน) | ✅ |
| Test Case ของกฎ R1–R4 และ TC-MOCK-1 ผ่าน 100 % | 18/18 | ✅ |
| Test Case ทั้งหมดผ่าน ≥ 95 % | 41/41 = 100.0 % | ✅ |
| ทุกข้อที่ไม่ผ่านจัดสาเหตุแล้ว | TC-14 และ TC-40 = เว็บผิด · TC-22 = แผนผิดและเว็บผิด · แก้แล้วทั้งหมด | ✅ |

**ข้อสรุป: ส่งมอบได้ (ฝั่งเว็บ)** ผ่านครบทุกเกณฑ์ของ Test Plan · ผล Serving บน GPU (c1–c3 และ failover) อยู่นอกขอบเขตรายงานนี้ ดู `results/serving/SERVING.md`

## ข้อจำกัด

- รันกับ mock AI (`AI_MODE=mock`) เพื่อกำหนด label และ conf_pct ได้แน่นอนทุกข้อ ผลกับโมเดลจริงบน GPU อยู่ใน `results/deploy/E2E.md` และ `evidence/gif/gpu-*.gif`
- TC-40 ใช้ผลรอบ GPU real15b8 · ถ้ารัน GPU ใหม่ต้องสร้าง `compareData.ts` ใหม่และรัน TC-40 ซ้ำ
- TC-41 ตรวจเฉพาะ BUG-01 (R1 ขอบ 80) · BUG-02 (R4) และ BUG-03 (G3) ถูกจับโดย TC-12 และ TC-24 ในโหมดเดียวกันตามตรรกะ แต่รอบนี้ไม่ได้รันซ้ำทั้งชุดในโหมดบั๊ก
- `evidence/gif/TC-01-voc-e2e.gif` เป็น GIF ชุดเก่าจากสคริปต์ `voc_e2e.mjs` ส่วน GIF ของรายงานนี้คือ `TC-01-v1-login-submit-ok.gif`
