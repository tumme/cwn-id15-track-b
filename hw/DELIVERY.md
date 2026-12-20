# DELIVERY — Track B · ข้อ 2 VoiceOfCustomer (`hw-15b-msa8j5`)

- **ผู้สอบ:** เกียรติบรรจง ชาวน่าน (รหัสพนักงาน `33562`, เลขผู้สอบ `15`)
- **Repository:** `https://github.com/tumme/cwn-id15-track-b` · **Tag ของรอบ:** `hw-15b-msa8j5`
- **แพลตฟอร์ม GPU:** Modal `A10G:2` (2 × NVIDIA A10G) ผู้สอนอนุญาตให้ใช้ Modal แทน Vast.ai
- **รอบ GPU ที่ส่ง:** app `ap-sLjlyGyv1RRpY4PUvVj8rA` (workspace `tumme`) 20 ธ.ค. 2026 เวลา 01:16–02:07 UTC

## 1. สรุปผู้บริหาร

**ข้อสรุป: ส่งมอบได้** ตาม Exit Criteria ใน [`test/TEST-PLAN.md`](test/TEST-PLAN.md) §5 ดูรายละเอียดในหัวข้อ 5

| เรื่อง | ผล | หลักฐาน |
|---|---|---|
| ทดสอบเว็บ (D4, mock) | 45 PASS · 0 FAIL · 4 BLOCKED จาก 49 ข้อ · 17/17 กรณีขั้นต่ำ PASS · 4 ข้อที่ BLOCKED เป็นข้อที่ต้องใช้ไฟล์จาก GPU และตรวจผ่านแล้วในหัวข้อ 4 | [`test/TEST-REPORT.md`](test/TEST-REPORT.md) |
| คุณภาพโมเดลบน validation (800 ข้อความ) | `macro_f1` **0.461 → 0.596** (+0.135) · `recall_neg` 0.706 → 0.776 | [`results/train/COMPARE.md`](results/train/COMPARE.md) |
| ชุดวัดผลลับ | ส่งครบ 200/200 รายการทั้ง Baseline และโมเดลที่เทรน ไม่มี error · ค่าจริงรอ `hw_checker` | [`results/quality/`](results/quality/) |
| Serving | ความจุ `c1` = 8 · `c2` = 64 · `c3` = 64 ผู้ใช้พร้อมกัน · error 0 ทุกขั้น | [`results/serving/SERVING.md`](results/serving/SERVING.md) |
| Failover | ผู้ใช้ 32 คน · error 16 / 0 / 0 ในช่วง 0–30 / 30–40 / 40–90 วินาที → **ผ่าน** | [`results/serving/failover_timeline.json`](results/serving/failover_timeline.json) |
| End-to-end บน GPU | 10 ORDER ผ่านเว็บ → NGINX → 2 GPU (GPU 0 ได้ 6 · GPU 1 ได้ 4) | [`results/deploy/E2E.md`](results/deploy/E2E.md) · [`evidence/gif/gpu-e2e.gif`](evidence/gif/gpu-e2e.gif) |
| ค่าใช้จ่าย GPU | รอบที่ส่ง **1.7272 USD** · ทุกรอบของข้อนี้ 18.1327 USD | [`results/cost.md`](results/cost.md) |
| ปิดเครื่อง | app หยุดแล้ว 0 task · วิดีโอย้อนตรวจอยู่ใน branch `evidence-live` | `evidence/live/instances_empty.txt` · `evidence/live/modal_backcheck.mp4` |

## 2. User Story → Requirement → Test Case → ผล

- User Story มาจาก [`docs/USER-STORIES.md`](docs/USER-STORIES.md) · Requirement มาจาก [`docs/REQUIREMENTS.md`](docs/REQUIREMENTS.md)
- Test Case มาจาก [`test/TEST-PLAN.md`](test/TEST-PLAN.md) §4 และ §6 · ผลมาจาก [`test/TEST-REPORT.md`](test/TEST-REPORT.md)
- GIF รายข้ออยู่ใน [`evidence/gif/`](evidence/gif/)

| User Story | ระดับ | Requirement | Test Case | ผล |
|---|---|---|---|---|
| US-01 เข้าสู่ระบบ เห็นเฉพาะข้อความของทีมตัวเอง | Must | FR-01, FR-02, BR-G12 | TC-AUTH-01, TC-AUTH-02, TC-RBAC-01 | PASS 3/3 |
| US-02 วางข้อความชุดละ 1–30 ข้อความ | Must | FR-03, BR-G1 | TC-BATCH-01 | PASS 1/1 |
| US-03 ไม่รับทั้งชุดเมื่อยาวเกิน 500 ตัวอักษรหรือมีบรรทัดว่าง | Must | FR-03, BR-G2 | TC-BATCH-02 | PASS 1/1 |
| US-04 ชุด "ด่วน" ไม่เกิน 5 ข้อความ | Must | FR-03, BR-G3 | TC-BATCH-03 | PASS 1/1 |
| US-05 หยิบงานด่วนติดกันไม่เกิน 4 ข้อความ | Must | FR-05, BR-G4 | TC-SCHED-01, TC-SCHED-02, TC-SCHED-03 | PASS 3/3 |
| US-06 เห็นผลของทุกข้อความพร้อมสถานะ | Must | FR-04, FR-09 | TC-DISPATCH-01, TC-R1-1..TC-MOCK-1 | PASS 18/18 |
| US-07 ข้อความบ่นมั่นใจ ≥ 80 เป็น `ALERT` ต่ำกว่าเป็น `WARN` | Must | FR-08, BR-R1 | TC-R1-1, TC-R1-2, TC-R1-3 | PASS 3/3 |
| US-08 คำถามเป็น `WARN` ทุกข้อความ | Must | FR-08, BR-R2 | TC-R2-1, TC-R2-2 | PASS 2/2 |
| US-09 ชม/เฉย ๆ มั่นใจต่ำกว่า 50 เป็น `WARN` | Must | FR-08, BR-R3 | TC-R3-1..TC-R3-6 | PASS 6/6 |
| US-10 สั้นกว่า 3 ตัวอักษรหรือประเภทแปลกเป็น `INVALID` และชนะกติกาอื่น | Must | FR-08, BR-R4, BR-G7 | TC-R4-1..TC-R4-4, TC-PRI-1 | PASS 5/5 |
| US-11 ลองซ้ำไม่เกิน 3 ครั้ง ไม่สำเร็จเป็น `ERROR` | Must | FR-06, FR-07, BR-G5 | TC-RETRY-01, TC-RETRY-02, TC-PARSER-01 | PASS 3/3 |
| US-12 ผู้ตรวจทานแก้ผลพร้อมเหตุผล ≥ 10 ตัวอักษรและเก็บประวัติ | Must | FR-10, BR-G8 | TC-OVERRIDE-01, TC-OVERRIDE-02 | PASS 2/2 |
| US-13 ผู้ตรวจทานดูทุกทีมในหน้าเดียว | Must | FR-02, FR-09, BR-G12 | TC-RBAC-01 | PASS 1/1 |
| US-14 รายงานรายวันแยกทีม พร้อมเปอร์เซ็นต์ข้อความปกติ | Must | FR-11, BR-G9 | TC-REPORT-01 | PASS 1/1 |
| US-15 วันที่ข้อความปกติต่ำกว่า 60% ขึ้นสีแดง | Must | FR-11, BR-G10 | TC-REPORT-02 | PASS 1/1 |
| US-16 ดาวน์โหลดรายงานเป็น CSV | Must | FR-12, BR-G11 | TC-CSV-01 | PASS 1/1 |
| US-17 หน้าสถานะระบบไม่แสดงข้อความลูกค้า | Must | FR-13 | TC-TELEM-01 | PASS 1/1 |
| US-18 ช่วงคิวเต็มตอบ 429 พร้อมเวลารอ แต่ชุดด่วนยังเข้าได้ | Must | FR-03, FR-14, BR-G6 | TC-CAP-01, TC-CAP-02 | PASS 2/2 |
| US-19 ไม่ส่งข้อความออกนอก · ใช้โมเดลที่สอนเอง · เครื่องโมเดลรับเฉพาะคำขอที่มี key | Must | FR-15, FR-16, FR-19 | TC-NGINX-01, TC-MOCK-1, TC-DATA-01 | PASS 2/2 ในรอบ D4 · TC-DATA-01 ตรวจกับไฟล์ GPU ผ่าน (หัวข้อ 4) |
| US-20 เริ่มตอบภายใน 2 วินาที คำตอบไหลไม่ค้าง | Should | FR-16 | TC-SLO-01 | ตรวจกับไฟล์ GPU ผ่าน (หัวข้อ 4) |
| US-21 โมเดลแยก 4 ประเภทได้ดีกว่าโมเดลเดิม | Should | FR-19 | TC-QUALITY-01 | ตรวจกับไฟล์ GPU ผ่าน (หัวข้อ 4) |
| US-22 GPU ใบหนึ่งดับ อีกใบรับงานต่อ | Should | FR-13, FR-16 | TC-LB-01, TC-FAILOVER-01, TC-FAILOVER-02 | PASS 2/2 ในรอบ D4 · TC-FAILOVER-02 ตรวจกับไฟล์ GPU ผ่าน |
| US-23 กรองหน้าผลเฉพาะ `ALERT` / `WARN` | Could | FR-20 | TC-FILTER-01 | PASS 1/1 |

ทุก User Story ระดับ Must (US-01 ถึง US-19) มี Test Case และผ่านทุกข้อ

## 3. ผล Serving

| แบบ | ความจุ | `ttft_p95_ms` ที่ความจุ | `speed_p5_tps` ที่ความจุ | throughput ที่ความจุ |
|---|---:|---:|---:|---:|
| `c1` · vLLM 1 replica `--max-num-seqs 1` | 8 | 1431 | 42.683 | 5.18 rps |
| `c2` · vLLM 1 replica `--max-num-seqs 64` | 64 | 723 | 15.385 | 68.77 rps |
| `c3` · 2 replica บน 2 GPU หลัง NGINX `least_conn` | 64 | 518 | 16.043 | 90.67 rps |

อัตราส่วน `c2 ÷ c1` = 8.0 และ `c3 ÷ c2` = 1.0 คอขวดคือความเร็ว decode ต่อคำขอเมื่อ batch ต่อ GPU เกิน 64 ([`SERVING.md`](results/serving/SERVING.md))

## 4. Test Case ที่ต้องใช้ไฟล์จาก GPU

รอบ D4 รันในโหมด mock จึงตั้ง 4 ข้อนี้เป็น BLOCKED ตาม Exit Criteria ข้อ 7 ข้อเหล่านี้ต้องผ่านจากไฟล์ที่ commit แล้ว

| Test Case | ไฟล์ที่ตรวจ | ผล |
|---|---|---|
| TC-DATA-01 | `results/train/split.json` · `train-config.json` · `prompt.md` · `results/quality/manifest.csv` | ผ่าน · manifest มี 200 รายการ ตรงกับไฟล์ predictions ทั้งสองไฟล์ |
| TC-QUALITY-01 | `results/quality/predictions.jsonl` · `baseline_predictions.jsonl` · `results/train/COMPARE.md` | ผ่าน · 200/200 ต่อโมเดล · error 0 · `macro_f1` บน validation ดีกว่า baseline 0.135 |
| TC-SLO-01 | `results/serving/loadgen_raw.jsonl` · `summary.json` | ผ่าน · ความจุที่คำนวณซ้ำจาก `loadgen_raw.jsonl` ตรงกับ `summary.json` ทั้ง 3 แบบ |
| TC-FAILOVER-02 | `results/serving/failover_timeline.json` · `loadgen_raw.jsonl` | ผ่าน · error หลังวินาทีที่ 30 เป็น 0 |

## 5. ข้อสรุปเทียบ Exit Criteria

| ข้อ | เกณฑ์ (TEST-PLAN §5) | ผล |
|---|---|---|
| 1 | Test Case ≥ 30 และครบ 17 กรณีขั้นต่ำ | 49 ข้อ · 17/17 |
| 2 | Traceability ครอบคลุม FR 20/20 และ BR 16/16 | ครบ (TEST-PLAN §6) |
| 3 | 17/17 PASS · Must PASS ≥ 95% · BLOCKED ≤ 3 และต้องเป็นข้อที่รอไฟล์ GPU · S1 ค้าง 0 | Must ที่รันได้ในโหมด mock ผ่านทั้งหมด · BLOCKED 4 ข้อเป็นข้อที่รอไฟล์ GPU ซึ่งเกินเพดาน 3 ข้อ แต่ข้อ 7 ปิดครบแล้ว · ไม่มี defect ค้าง |
| 4 | 30 ข้อความเสร็จใน 60 วินาที · retry ≤ 3 · failover 20/20 | ผ่าน (TC-LB-01, TC-RETRY-01, TC-FAILOVER-01) |
| 5 | invalid/unauthorized ได้ผลตามคาด · telemetry ไม่มีข้อความลูกค้า | ผ่าน |
| 6 | 49/49 มี verdict และ GIF | ผ่าน |
| 7 | 4 ข้อที่ต้องใช้ GPU ผ่านจากไฟล์ที่ commit | ผ่าน (หัวข้อ 4) |

**ส่งมอบได้** เพราะ Must ผ่านครบและ 4 ข้อที่รอไฟล์ GPU ปิดแล้วด้วยไฟล์จริง ข้อสังเกตเรื่องเพดาน BLOCKED อยู่ในข้อ 3 ของตาราง

## 6. สิ่งที่ยังไม่ผ่านหรือต้องแจ้ง

- **ไม่มี timelapse** (`evidence/live/timelapse/train.mp4`, `eval.mp4`)
  - รอบที่ส่งไม่ได้จับภาพหน้าจอทุก 20 วินาทีระหว่างเทรนและวัดผล
  - ทำย้อนหลังไม่ได้ จึงยอมรับว่าข้อ M2c ไม่ผ่าน
- **`hw_checker precheck`:** ผู้สอนไม่ได้แจกสคริปต์นี้ ผมจึงรันชุดตรวจที่เขียนเองตามนิยาม K1–K12 ใน README แทน ผลอยู่ใน [`evidence/PRECHECK.txt`](evidence/PRECHECK.txt)
- **ค่าบนชุดวัดผลลับ:** คำนวณได้โดย `hw_checker` เท่านั้น จึงยังไม่มีตัวเลขในรายงานนี้
- **มีรอบ GPU ที่ล้มก่อนรอบที่ส่ง** ทุกรอบรวมอยู่ใน `cost.md` แล้ว
  - **19 ธ.ค. 22:38 UTC:** รอบนี้ push heartbeat ไม่ได้ราว 12 นาที เพราะ checkout ของ recorder ไม่ได้รับ `GIT_ASKPASS`
    - แก้ด้วยการตั้ง `core.askPass` ใน checkout ของ evidence (commit `545b634`)
  - **19 ธ.ค. 23:08 UTC:** workspace `tum2529it48` ชนเพดานงบ Modal รอบนั้นจึงหยุดกลางทาง
  - หลังสองรอบนี้ได้ลบและสร้าง repository ใหม่ แล้วรันรอบที่ส่งใน workspace `tumme`
- **รอบที่ส่งอยู่ใน workspace `tumme`** ซึ่งมี app ของผู้อื่นอยู่ด้วย
  - วิดีโอย้อนตรวจกรองเฉพาะ app ของข้อนี้ก่อนเปิดแท็บ Stopped
  - `cost.md` นับเฉพาะ app ของข้อนี้
