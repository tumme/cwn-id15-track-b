# PLAN — Track B · ข้อ 2 VoiceOfCustomer (`hw-15b-msa8j5`)

> **หมายเหตุตามจริง:** `blocks.json` (12 บล็อก) เขียนไว้ตั้งแต่ช่วงสร้างงาน แต่เอกสารนี้ เวลาประมาณการ DAG และ Gantt เขียนเพิ่มเมื่อ 19 ธ.ค. 2569 หลังงานส่วนใหญ่เสร็จแล้ว จึงไม่ใช่แผนที่วางไว้ก่อนเริ่มงานจริง

## บล็อกงาน

มาจาก [`blocks.json`](blocks.json) · ใช้ 10 สกิล · มีบล็อก `review` 2 บล็อก (B05, B12)

| บล็อก | งาน | สกิล | ขึ้นกับ | ประมาณการ (นาที) | เริ่ม–จบตามแผน (นาทีที่) |
|---|---|---|---|---:|---|
| **B01** | Read interview & author 15+ User Stories | `agile-product-owner` | — | 45 | 0–45 |
| **B02** | Write FR/BR (G1-G12, R1-R4) & NFR | `product-manager-toolkit` | B01 | 60 | 45–105 |
| **B03** | Design system architecture & PostgreSQL outbox | `senior-architect` | B02 | 45 | 105–150 |
| B04 | Author test data matrix & 3 secret boundary bugs | `senior-qa` | B02 | 45 | 105–150 |
| **B05** | Review Phase A docs against rubric A1-A4 | `review` | B03, B04 | 20 | 150–170 |
| **B06** | Build PostgreSQL outbox, rules engine & dispatcher | `senior-backend` | B05 | 90 | 170–260 |
| **B07** | Build Next.js UI (/login, /submit, /results, /report, /telemetry) | `senior-frontend` | B06 | 120 | 260–380 |
| B08 | Configure NGINX least_conn failover & mock-ai-0/1 | `senior-devops` | B06 | 45 | 260–305 |
| **B09** | Run Playwright E2E V1-V17, charters & bug-hunt GIFs | `pw` | B07, B08 | 120 | 380–500 |
| B10 | Train Qwen3-4B-Instruct-2507 (LoRA 4 classes: pos / neu / neg / q) on 2x GPU DDP (<=60m) | `senior-ml-engineer` | B05 | 60 | 170–230 |
| B11 | Serve 2-GPU behind NGINX, run hidden_eval, loadgen & failover | `senior-devops` | B08, B10 | 90 | 305–395 |
| **B12** | Final review, hw_checker precheck, DELIVERY.md & hw-final tag | `review` | B09, B11 | 45 | 500–545 |

## DAG และ Gantt

![DAG](dag.png)

![Gantt plan](gantt-plan.png)

- **Critical path:** B01 → B02 → B03 → B05 → B06 → B07 → B09 → B12 รวม **545 นาที** (ตัวหนาในตาราง)
- **งานขนาน:** B03 กับ B04 ทำพร้อมกันได้หลัง B02 · B07 กับ B08 ทำพร้อมกันหลัง B06 · B10 (เทรนบน GPU) เริ่มได้ทันทีหลัง B05 ขนานกับสายเว็บ

## บล็อกที่เสี่ยงที่สุด: B11 (เปิดบริการ 2 GPU · วัดผล · load · failover)

- **พึ่งระบบภายนอก:** ต้องเช่า GPU 2 ใบ บัญชีหรือโควตาของผู้ให้บริการ GPU มีปัญหาเมื่อไรก็ทำต่อไม่ได้
- **ทำซ้ำแพง:** หนึ่งรอบใช้เวลาราว 40–60 นาทีและเสียเงินจริง ถ้าผิดตอนท้าย (failover) ต้องรันใหม่เกือบทั้งรอบ
- **ตรวจตามรูปแบบเคร่งครัด:** schema ของคำตอบ ล็อก NGINX และ heartbeat ต้องตรงกับ README ทุกช่อง ผิดช่องเดียวก็ไม่ผ่าน K-check
- **อยู่ปลาย DAG:** ขึ้นกับ B08 และ B10 ถ้า B10 ช้า B11 และ B12 ช้าตาม
- **การลดความเสี่ยง:** ซ้อมด้วย dry run บน CPU ก่อน · แยกไปป์ไลน์เป็นช่วง (phase) และเขียนผลลง volume ทุกช่วง เพื่อให้รันต่อจากช่วงที่ค้างได้

## What-if: บัญชีหนึ่งโควตาหมด

**สถานการณ์:** บัญชี Claude ที่ใช้เขียนโค้ดโควตาหมดระหว่าง B07 (สร้างหน้าเว็บ)

1. ย้ายบล็อกที่เหลือของสายเว็บ (B07 ส่วนที่เหลือ · B09) ไปบัญชีที่ 2 ซึ่งเป็นอีกค่าย (Google Antigravity / Gemini) โดยส่งต่อผ่านไฟล์ในโฟลเดอร์ `hw/` และ `blocks.json` ไม่พึ่งประวัติแชต
2. บล็อก `review` (B05 · B12) และ PLAN-REVIEW ต้องใช้ค่ายต่างจากผู้เขียน ถ้าบัญชีที่ 2 ต้องเขียนโค้ดแทน ให้รอบัญชีแรกกลับมาตรวจ หรือใช้บัญชีที่ 3 ที่เป็นอีกค่าย
3. สายเทรน (B10) ไม่กระทบ เพราะรันบน GPU ด้วยสคริปต์ที่เขียนเสร็จแล้ว
4. **ผลต่อแผน:** critical path ยาวขึ้นราวเวลาที่ใช้ส่งต่องาน (ประเมิน +30 นาที) ถ้าไม่มีบัญชีสำรองเลย B07–B09–B12 จะหยุดรอจนโควตารีเซ็ต

**สิ่งที่เกิดจริงคล้ายกัน:** ระหว่าง B11 ของ Track B บัญชี Modal ถูกปิด (workspace disabled) ตอน 10:03 วันที่ 19 ธ.ค. ผลเทรนและวัดผลเก็บไว้ใน volume แล้ว จึงเพิ่มโหมด `--resume` ให้ทำเฉพาะ serve · load · failover ใหม่หลังเปิดบัญชีคืน
