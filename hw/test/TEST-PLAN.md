# Test Plan · P02 VoiceOfCustomer (Track B)

- **Examinee:** 15 (เกียรติบรรจง ชาวน่าน · 33562)
- **Scope:** 41 test cases · R1–R4 พร้อมค่าขอบ 3 จุด และ Test Case ขั้นต่ำของโจทย์ข้อ 2 ครบ 17 ข้อ · G1–G12 · FR-01..FR-16 (ตาราง Traceability ด้านล่าง) · รันด้วย Playwright ผ่านหน้าเว็บ (`AI_MODE=mock`) · TC-41 รันกับเว็บที่ตั้ง `BUG_MODE=1`

| ID | Rule | Test Case | Expected |
|---|---|---|---|
| TC-01 | V1 | Login & submit 1 normal OK Thai review ([[pos:92]] ส่งไวมาก) | `OK` |
| TC-02 | R1 | neg conf_pct=79 (boundary) → WARN | `WARN` |
| TC-03 | R1 | neg conf_pct=80 (boundary) → ALERT | `ALERT` |
| TC-04 | R1 | neg conf_pct=81 → ALERT | `ALERT` |
| TC-05 | R2 | q conf_pct=10 (`[[q:10]] มีสีดำไหม`) → WARN | `WARN` |
| TC-06 | R2 | q conf_pct=99 (`[[q:99]] มีสีดำไหม`) → WARN (R2 has no boundary) | `WARN` |
| TC-07 | R3 | pos conf_pct=49 (boundary) → WARN | `WARN` |
| TC-08 | R3 | pos conf_pct=50 (boundary) → OK | `OK` |
| TC-09 | R3 | neu conf_pct=49 (boundary) → WARN | `WARN` |
| TC-10 | R3 | neu conf_pct=50 (boundary) → OK | `OK` |
| TC-11 | R4 | L=2 ('ดี') → INVALID | `INVALID` |
| TC-12 | R4 | L=3 ('ดีๆ', boundary) → OK | `OK` |
| TC-13 | R4 | L=4 ('ดีนะ') → OK | `OK` |
| TC-14 | G2 | `[[pos:90]]` + 500 chars (boundary; lead-in not counted) → accepted, OK | `OK` |
| TC-15 | G2 | 501 chars (boundary) → whole batch rejected | `400` |
| TC-16 | R4 | label นอกรายการ (`[[xx:90]] ส่งช้า`) → INVALID | `INVALID` |
| TC-17 | G7 | R4 + R1 conflict (`[[neg:95]] แย`, L=2) → INVALID wins | `INVALID` |
| TC-18 | G7 | R4 + R2 conflict (`[[q:90]] ดี`, L=2) → INVALID wins over WARN | `INVALID` |
| TC-19 | G1 | Batch size 0 → 400 | `400` |
| TC-20 | G1 | Batch size 30 (boundary) → 201 | `201` |
| TC-21 | G1 | Batch size 31 (boundary) → 400 | `400` |
| TC-22 | G2 | บรรทัดว่างแทรกกลางชุด 3 บรรทัด → ปฏิเสธทั้งชุด ไม่บันทึกแถวใด · หน้า `/submit` ไม่มีช่องอัปโหลดไฟล์ (โจทย์: "ไม่รับไฟล์") | `400` |
| TC-23 | G3 | Urgent batch 5 texts (boundary) → 201 | `201` |
| TC-24 | G3 | Urgent batch 6 texts (boundary) → 400 | `400` |
| TC-25 | G4 | Urgent 4:1 scheduling fairness over normal queue (by `data-seq`) | `4:1` |
| TC-26 | G12 | Staff2 cannot view Staff1 items; Reviewer sees all | `Isolated` |
| TC-27 | G8 | Reviewer override with reason = 10 chars (boundary) updates status + audit | `200` |
| TC-28 | G8 | Reviewer override with reason = 9 chars (boundary) rejected | `400` |
| TC-29 | G10 | Daily report OK rate < 60.0% highlighted red + CSV export | `Red + CSV` |
| TC-30 | G12 | Admin /telemetry visible only to admin1; both NGINX upstreams (`least_conn`) receive work | `200/403` |
| TC-31 | R3 | pos conf_pct=51 → OK | `OK` |
| TC-32 | R3 | neu conf_pct=51 → OK | `OK` |
| TC-33 | FR-14 | ไม่มีส่วนนำ (`สินค้าถึงแล้ว`) → ค่าตั้งต้น `neu` 90 | `OK` |
| TC-34 | G5 | ข้อความมี `fail2` ล้มเหลว 2 ครั้ง ครั้งที่ 3 สำเร็จ | `OK/3` (status/`data-attempts`) |
| TC-35 | G5 | ข้อความมี `poison` ล้มเหลวครบ 3 ครั้ง → ERROR ไม่มีครั้งที่ 4 | `ERROR/3` |
| TC-36 | G6 | Dispatcher หยุด · คิวปกติ 200 รายการ แล้วส่งชุดปกติ 1 ข้อความ → 429 `Retry-After: 60` · ชุดด่วน 1 ข้อความยังรับ | `429/60 + urgent 201` |
| TC-37 | G9 | หน่วยงานที่มีแต่ INVALID (ตัวหาร 0) → ok_rate `NA` ไม่แดง | `NA` |
| TC-38 | G10 | OK 3 + WARN 2 = 60.0 (เท่ากับเกณฑ์) → ไม่แดง | `60.0 not red` |
| TC-39 | FR-13 | `build-stamp` มี tag ทุกหน้า (/login /submit /results /report /telemetry) และ `/api/health` = 200 | `stamp on 5 pages + health 200` |
| TC-40 | FR-16 | หน้า `/compare` แสดงผลก่อน/หลังเทรนจริงบน A10G (ค่าเดียวกับ `lib/compareData.ts`) | `real A10G metrics` |
| TC-41 | FR-15 | เว็บตั้ง `BUG_MODE=1`: input ของ TC-03 (`[[neg:80]]`) ต้องไม่ได้ ALERT → ชุดทดสอบจับบั๊กได้ | `detected` |

## Traceability · Requirement → Test Case

อ้างอิงรหัสใน [`docs/REQUIREMENTS.md`](../docs/REQUIREMENTS.md)

| Requirement | Test Case |
|---|---|
| R1 | TC-02, TC-03, TC-04 |
| R2 | TC-05, TC-06, TC-18 |
| R3 | TC-07, TC-08, TC-09, TC-10, TC-31, TC-32 |
| R4 | TC-11, TC-12, TC-13, TC-16, TC-17, TC-18 |
| G1 | TC-19, TC-20, TC-21 |
| G2 | TC-14, TC-15, TC-22 |
| G3 | TC-23, TC-24 |
| G4 | TC-25 |
| G5 | TC-34, TC-35 |
| G6 | TC-36 |
| G7 | TC-17, TC-18 |
| G8 | TC-27, TC-28 |
| G9 | TC-29, TC-37 |
| G10 | TC-29, TC-38 |
| G11 | TC-29 |
| G12 | TC-26, TC-30 |
| FR-01 การยืนยันตัวตน | TC-01, TC-26, TC-39 |
| FR-02 RBAC | TC-26, TC-30 |
| FR-03 การส่งชุดข้อความ | TC-14, TC-15, TC-19..TC-24 |
| FR-04 Outbox และ Dispatcher | TC-25, TC-36 |
| FR-05 การเรียกโมเดลและแปลงคำตอบ | TC-01..TC-14, TC-16..TC-18, TC-33 (ผ่าน mock) |
| FR-06 การลองซ้ำ | TC-34, TC-35 |
| FR-07 การคำนวณสถานะ | TC-02..TC-14, TC-16..TC-18, TC-31, TC-32 |
| FR-08 หน้า /results | TC-01..TC-14, TC-16..TC-18, TC-22 |
| FR-09 การแก้สถานะ | TC-27, TC-28 |
| FR-10 รายงานรายวัน | TC-29, TC-37, TC-38 |
| FR-11 CSV | TC-29 |
| FR-12 /telemetry | TC-30 |
| FR-13 build-stamp | TC-39 |
| FR-14 โหมดจำลองและ Test API | TC-33 (และทุกข้อที่รันด้วย mock) |
| FR-15 BUG_MODE | TC-41 |
| FR-16 ไปป์ไลน์เทรน วัดผล Serving | TC-40 · ผลบน GPU จริงอยู่ใน `results/serving/` และ `evidence/gif/gpu-*.gif` |

## Exit Criteria

ส่งมอบได้เมื่อครบทุกข้อ

1. Test Case ที่จัดเป็น "เว็บผิด" ที่ยังไม่ได้แก้ = 0 ข้อ
2. Test Case ของกฎ R1–R4 และ Test Case ขั้นต่ำ TC-MOCK-1 (TC-02..TC-13, TC-16..TC-18, TC-31..TC-33) ผ่าน 100 %
3. Test Case ทั้งหมดผ่าน ≥ 95 % (≥ 39 จาก 41 ข้อ)
4. ทุกข้อที่ไม่ผ่านถูกจัดเป็น เว็บผิด / แผนผิด / สคริปต์ผิด พร้อมแนวทางแก้
