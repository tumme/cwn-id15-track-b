# DELIVERY — Track B · ข้อ 2 VoiceOfCustomer (`hw-15b-msa8j5`)

- **ผู้สอบ:** เกียรติบรรจง ชาวน่าน (รหัสพนักงาน `33562`, เลขผู้สอบ `15`)
- **Repository:** `https://github.com/tumme/cwn-id15-track-b` · **Tag ของรอบ:** `hw-15b-msa8j5`
- **แพลตฟอร์ม GPU:** Modal `A10G:2` (2 × NVIDIA A10G) · ใช้ Modal แทน Vast.ai

## 1. สรุปผู้บริหาร

**ข้อสรุป: ส่งมอบได้** — ผ่าน Exit Criteria ครบทั้ง 4 ข้อใน [`test/TEST-PLAN.md`](test/TEST-PLAN.md)

| เรื่อง | ผล | หลักฐาน |
|---|---|---|
| ทดสอบเว็บ | Test Case ผ่าน **41/41** · เว็บผิด 3 ข้อที่พบระหว่างทดสอบและตรวจไขว้ (TC-14, TC-40, TC-22) แก้แล้วและรันซ้ำผ่าน | [`test/TEST-REPORT.md`](test/TEST-REPORT.md) |
| จับ bug ที่ฝังไว้ | จับได้ **3/3** | [`test/BUG-HUNT.md`](test/BUG-HUNT.md) |
| ตรวจไขว้ Test Plan | Gemini (Google `agy`) · ข้อรุนแรงสูง 1 ข้อ แก้แล้ว | [`test/PLAN-REVIEW.md`](test/PLAN-REVIEW.md) |
| ค่าใช้จ่าย GPU | รอบที่ส่ง (b8 + b9) 5.1010 USD · ทุกรอบใน workspace นี้ 15.2147 USD | [`results/cost.md`](results/cost.md) |
| คุณภาพโมเดลบน validation (800 ข้อความ) | `macro_f1` **0.488 → 0.630** (+0.142) · เกณฑ์บนชุดลับคือ ≥ 0.450 และดีกว่า Baseline ≥ 0.030 | [`results/train/COMPARE.md`](results/train/COMPARE.md) |
| ชุดวัดผลลับ | ส่งครบ 200/200 รายการทั้ง Baseline และโมเดลที่เทรน · ค่าจริงรอ `hw_checker` | [`results/quality/`](results/quality/) |
| Serving | ความจุ c1 = 4 · c2 = 64 · c3 = **256** ผู้ใช้พร้อมกัน (SLO ttft p95 ≤ 2,000 ms · speed p5 ≥ 15 tok/s) | [`results/serving/SERVING.md`](results/serving/SERVING.md) |
| Failover | N = 128 · error 64 · 0 · 0 → **ผ่าน** (error เกิดเฉพาะ stream ที่ค้างบน GPU 1 ตอนหยุด) | [`results/serving/failover_timeline.json`](results/serving/failover_timeline.json) |
| End-to-end บน GPU | 10 ORDER ผ่านเว็บ → NGINX → 2 GPU (GPU 0 ได้ 5 · GPU 1 ได้ 5) | [`results/deploy/E2E.md`](results/deploy/E2E.md) · [`evidence/gif/gpu-e2e.gif`](evidence/gif/gpu-e2e.gif) |

## 2. User Story → Requirement → Test Case → ผล

ทุก User Story ระดับ Must (16 เรื่อง) มี Test Case อย่างน้อย 1 ข้อ และผ่านทุกข้อ

- Requirement มาจากตารางใน [`docs/REQUIREMENTS.md`](docs/REQUIREMENTS.md)
- Test Case มาจากตาราง Traceability ใน [`test/TEST-PLAN.md`](test/TEST-PLAN.md)
- ผลมาจาก [`test/evidence/tc_results.json`](test/evidence/tc_results.json) · GIF รายข้ออยู่ใน [`evidence/gif/`](evidence/gif/)

| User Story | ระดับ | Requirement | Test Case | ผล |
|---|---|---|---|---|
| US-01 เข้าสู่ระบบและจำกัดการมองเห็นเฉพาะทีม (RBAC) | Must | FR-01, FR-02, FR-13, G12 | TC-01, TC-26, TC-30, TC-39 | ผ่าน 4/4 |
| US-02 วางข้อความลูกค้าเป็นชุดครั้งละ 1–30 ข้อความ | Must | FR-03, FR-04, G1 | TC-14, TC-15, TC-19..TC-25, TC-36 | ผ่าน 10/10 |
| US-03 ตรวจความยาวข้อความ 1–500 ตัวอักษรและปฏิเสธบรรทัดว่างทั้งชุด | Must | FR-03, G2 | TC-14, TC-15, TC-19..TC-24 | ผ่าน 8/8 |
| US-04 ทำเครื่องหมาย "ด่วน" สำหรับข้อความจากโพสต์กระแสชุดละไม่เกิน 5 ข้อความ | Must | FR-03, FR-04, FR-15, G3 | TC-14, TC-15, TC-19..TC-25, TC-36, TC-41 | ผ่าน 11/11 |
| US-05 จัดลำดับคิวประมวลผล ด่วน 4 : ปกติ 1 | Must | FR-04, FR-14, G4 | TC-25, TC-33, TC-36 | ผ่าน 3/3 |
| US-06 ป้องกันคิวล้นช่วงโปรลดราคาด้วยเพดานงานปกติ 200 ข้อความและ HTTP 429 | Must | FR-03, FR-04, FR-14, G6 | TC-14, TC-15, TC-19..TC-25, TC-33, TC-36 | ผ่าน 11/11 |
| US-07 แยกข้อความเชิงลบ (`neg`) ตามความมั่นใจ ≥ 80 เป็น `ALERT` และ < 80 เป็น `WARN` | Must | FR-05, FR-07, FR-15, R1, G7 | TC-02..TC-04, TC-17, TC-18 | ผ่าน 5/5 |
| US-08 แยกข้อความคำถาม (`q`) เป็น `WARN` ทุกข้อความ | Must | FR-05, FR-07, R2, G7 | TC-05, TC-06, TC-17, TC-18 | ผ่าน 4/4 |
| US-09 แยกข้อความชม (`pos`) และเฉย ๆ (`neu`) ที่มั่นใจต่ำกว่า 50 เป็น `WARN` | Must | FR-05, FR-07, R3, G7 | TC-07..TC-10, TC-17, TC-18, TC-31, TC-32 | ผ่าน 8/8 |
| US-10 คัดกรองข้อความสั้นกว่า 3 ตัวอักษรหรือประเภทผิดรูปแบบเป็น `INVALID` | Must | FR-03, FR-05, FR-07, FR-15, R4, G7 | TC-11..TC-13, TC-16..TC-18 | ผ่าน 6/6 |
| US-11 ลองประมวลผลซ้ำอัตโนมัติสูงสุด 3 ครั้งเมื่อระบบคิดไม่สำเร็จ | Must | FR-04, FR-05, FR-06, FR-14, G5 | TC-01..TC-14, TC-16..TC-18, TC-25, TC-33..TC-36 | ผ่าน 22/22 |
| US-12 ดูผลแยกอารมณ์ของทั้งทีม Facebook และทีม LINE ในหน้าเดียว | Must | FR-02, FR-08, FR-13, G12 | TC-01..TC-14, TC-16..TC-18, TC-22, TC-26, TC-30, TC-39 | ผ่าน 21/21 |
| US-13 แก้ไขสถานะข้อความพร้อมเหตุผลอย่างน้อย 10 ตัวอักษรและเก็บประวัติผลเดิม | Must | FR-02, FR-09, G8, G12 | TC-26..TC-28, TC-30 | ผ่าน 4/4 |
| US-14 ดูรายงานรายวันแยกทีม Facebook / LINE พร้อมแจ้งสีแดงเมื่ออัตราปกติต่ำกว่า 60.0% | Must | FR-02, FR-10, G9, G10, G12 | TC-26, TC-29, TC-30, TC-37, TC-38 | ผ่าน 5/5 |
| US-15 ดาวน์โหลดรายงานรายวันเป็นไฟล์ CSV | Must | FR-02, FR-11, G11, G12 | TC-26, TC-29, TC-30 | ผ่าน 3/3 |
| US-16 ดูหน้าสถานะระบบ (`/telemetry`) โดยไม่เห็นข้อความลูกค้า | Must | FR-02, FR-12, FR-13, FR-14, G12 | TC-26, TC-30, TC-33, TC-39 | ผ่าน 4/4 |
| US-17 ใช้โมเดลที่เทรนเองที่มีคุณภาพ `macro_f1` ≥ 0.450 และดีกว่า Baseline ≥ 0.030 | Should | FR-16 | TC-40 | ผ่าน 1/1 |
| US-18 รักษาความเร็วการตอบสนอง SLO, Failover บน 2 GPU และความปลอดภัยข้อมูล | Could | FR-16 | TC-40 | ผ่าน 1/1 |

US-17 และ US-18 (คุณภาพโมเดล · SLO · Failover) ทดสอบบนเว็บได้เฉพาะหน้า `/compare` (TC-40) ผลจริงอยู่ในหัวข้อที่ 1 และ 3

## 3. ผล Serving

| แบบ | ความจุ | ttft p95 ที่ความจุ | speed p5 ที่ความจุ | throughput |
|---|---:|---:|---:|---:|
| c1 · vLLM 1 ตัว ทีละคำขอ | 4 | 1,166.24 ms | 46.50 tok/s | 2.700 req/s |
| c2 · vLLM 1 ตัว continuous batching | 64 | 286.80 ms | 23.28 tok/s | 83.550 req/s |
| c3 · vLLM 2 ตัวบน 2 GPU, NGINX `least_conn` | **256** | 476.22 ms | 15.15 tok/s | 215.000 req/s |

- อัตราส่วน c2 ÷ c1 = 16.0 · c3 ÷ c2 = 4.0
- Failover: หยุด GPU 1 ระหว่างโหลด N = 128 · error ช่วง [0, 30) · [30, 40) · [40, 90) = 64 · 0 · 0
  - error 64 รายการคือ stream ที่เริ่มบน GPU 1 ก่อนหยุดเครื่อง
  - หลังหยุด คำขอทั้งหมดไปที่ GPU 0
- รายละเอียดและการวิเคราะห์อยู่ใน [`results/serving/SERVING.md`](results/serving/SERVING.md)

## 4. สิ่งที่ยังไม่ผ่านหรือยังไม่ครบ

| เรื่อง | สถานะ | ผลกระทบ |
|---|---|---|
| `results/cost.md` (E1a) | ใช้รายงานบิลของ Modal แทน `vast_billing.csv` · ไม่รวมรอบ L4 ช่วงแรกที่รันใน workspace เดิม | E1a |
| ไฟล์ Vast.ai ใน `evidence-live` | ใช้ Modal แทน: มี `modal_instance_start/end.json` และ `instances_empty.txt` (จาก `modal app list`) · บิลอยู่ใน `results/modal_billing.csv` · วิดีโอย้อนตรวจ `evidence/live/modal_backcheck.mp4` (41 วินาที, 1280×720: หน้า Apps ไม่มี app ทำงาน + หน้า Usage & billing, เบลออีเมลและยอดเงิน) | E1b · E1c |
| `agent-team/` (`board.md` · `state.json` · `ledger.jsonl`) | ไม่มี · งานไม่ได้รันผ่าน `agent-team` · `plan/REPORT.md` ใช้เวลาจาก git และ heartbeat กับ token จาก transcript ของ Claude Code แทน | B3b |
| รอบ GPU 2 ช่วง | รอบ b8 เทรนและวัดผลเสร็จแล้ว แต่ Modal ปิด workspace ระหว่างวัด Serving · รอบ b9 ใช้ผลเทรน/วัดผลเดิมจาก volume แล้วทำ serve · load · failover ใหม่ทั้งหมด (`--resume`) · heartbeat ของ b9 ครอบคลุมทุกไฟล์ผล | แจ้งผู้สอน |
| รายการที่ตอบผิดใน `COMPARE.md` (M4b) | ระบุ 5 `id` ตามเกณฑ์ใหม่ของ t0_kit (3–10 `id` ผิดจริง ≥ 80%) · เลือกจากการอ่านและสถิติป้ายของข้อความคล้ายกัน ไม่ได้เทียบเฉลยลับ | M4b |
| Release `hw-final` | ยังไม่สร้าง · ต้องแนบ `adapter.tar.gz` | — |

## 5. ข้อสรุปตาม Exit Criteria

| Exit Criteria | ผล | ผ่าน |
|---|---|---|
| 1. เว็บผิดที่ยังไม่ได้แก้ = 0 ข้อ | พบ 3 ข้อ (TC-14 นับ `[[label:conf]]` รวมในความยาว 500 · TC-40 ข้อมูลหน้า `/compare` เก่า · TC-22 มีช่องอัปโหลดไฟล์และตัดบรรทัดว่างทิ้ง) แก้แล้วทั้งหมด · เหลือ 0 | ✅ |
| 2. Test Case ของ R1–R4 และ TC-MOCK-1 (TC-02..TC-13, TC-16..TC-18, TC-31..TC-33) ผ่าน 100 % | 18/18 | ✅ |
| 3. Test Case ทั้งหมดผ่าน ≥ 95 % (≥ 39/41) | 41/41 | ✅ |
| 4. ข้อที่ไม่ผ่านถูกจัดสาเหตุครบ | TC-14, TC-40 = "เว็บผิด" · TC-22 = "แผนผิด" และ "เว็บผิด" · วิธีแก้อยู่ใน `TEST-REPORT.md` | ✅ |

**ส่งมอบได้** ทั้งฝั่งเว็บและโมเดล รายการในหัวข้อที่ 4 เป็นเอกสารและหลักฐานปิดงานที่ต้องเติมก่อนส่ง ไม่กระทบผลทดสอบ
