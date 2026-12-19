# PLAN · p02-voc

**โจทย์:** Build the whole homework for Track B (problem 02 VoiceOfCustomer, examinee 15) under hw/ exactly as /workspace/inputs/shared/HOMEWORK-README.md specifies: docs (phase A), web app + NGINX + mock AI (phase B), training/eval/serving/loadgen code for one Modal A10G:2 container (phases M/C), tests with Playwright GIFs (phase D). Facts: /workspace/inputs/b/PLATFORM.md. Problem: /workspace/inputs/b/PROBLEM.md.

วางแผนเมื่อ 19/12/2026 14:42 · MAX_AGENTS 6 · บัญชี gyolo1, yolo1, yolo2 · ตัวปรับเวลา k (ยังไม่มี calib.json → k=1)

> แผนนี้ยังไม่ได้รันจริง — KC-QUEST เลือกบัญชีจากโควตา แล้วจำลองเวลาตาม dependency

## 1) โควตาของแต่ละบัญชี

| บัญชี | แพลน | ใช้ไป 5 ชม. | ใช้ไปสัปดาห์ | headroom | รีเซ็ต/หมดอายุ (ชม.) | U | slot | ที่มา |
|---|---|---|---|---|---|---|---|---|
| gyolo1 | default | 40% | 0% | **60%** | 168.0 | 0.125 | 3 | สมมติ (--accounts) |
| yolo1 | default | 0% | 17% | **83%** | 168.0 | 0.125 | 3 | team.py quota |
| yolo2 | default | 1% | 9% | **91%** | 168.0 | 0.125 | 3 | team.py quota |


## 2) DAG + สกิล + บัญชี

![DAG](dag.png)

**สายวิกฤต:** B01 → B02 → B03 → B05 → B06 → B11 → B12 → B13 → B14 · ยาว 16.2M tok

## 3) ตารางแจกงาน (เหตุผล KC-QUEST ทุกบล็อก)

| บล็อก | สกิล | ชื่อ | ขนาด · c | รอ | rank | บัญชี (บทบาท) | เริ่ม–จบ (นาที) | เหตุผล KC-QUEST |
|---|---|---|---|---|---|---|---|---|
| **B01** | 🧠 yolo | Project skeleton hw/ | S · 0.6 | – | 16.2 | yolo1 (ทำ) | 0.0–5.0 | ทำ: yolo1 34.8 (U=0.125 F=0.002 S=0.984 S=1.0 L=0.0) · 0.60M ≈ 5ชม. 1.56% / สัปดาห์ 0.2% · อันดับ 2 yolo2 34.6 |
| **B02** | 🧠 yolo | User Stories, Requirements, Test Data (A1 A2 A4a) | M · 1.5 | B01 | 15.6 | yolo2 (ทำ) | 5.0–17.5 | ทำ: yolo2 33.8 (U=0.125 F=0.005 S=0.951 S=0.963 L=0.0) · 1.50M ≈ 5ชม. 3.9% / สัปดาห์ 0.49% · อันดับ 2 yolo1 33.7 |
| **B03** | 🔍 review | System design (A3) | M · 1.5 | B02 | 14.1 | yolo1 (ทำ), gyolo1 (ตรวจ) | 17.5–35.6 | ทำ: yolo1 28.8 (U=0.125 F=0.006 S=0.93 S=0.87 L=0.333) · 1.50M ≈ 5ชม. 3.9% / สัปดาห์ 0.49% · อันดับ 2 yolo2 28.4 <br> ตรวจ: gyolo1 19.4 (U=0.125 F=0.001 S=0.573 S=0.609 L=0.333) · 0.45M ≈ 5ชม. 1.17% / สัปดาห์ 0.15% |
| B08 | ⚖️ debate | Training recipe decision | S · 0.6 | B02 | 8.1 | yolo1 (ตอบ), gyolo1 (ตอบ), yolo2 (ตัดสิน) | 17.5–26.5 | ตอบ: yolo1 27.1 (U=0.125 F=0.002 S=0.969 S=0.5 L=0.0) · 0.60M ≈ 5ชม. 1.56% / สัปดาห์ 0.2% · อันดับ 2 yolo2 26.6 <br> ตอบ: gyolo1 19.1 (U=0.125 F=0.002 S=0.584 S=0.35 L=0.0) · 0.60M ≈ 5ชม. 1.56% / สัปดาห์ 0.2% <br> ตัดสิน: yolo2 26.7 (U=0.125 F=0.001 S=0.946 S=0.5 L=0.0) · 0.18M ≈ 5ชม. 0.47% / สัปดาห์ 0.06% |
| B04 | 🏆 best_of | Secret bugs for BUG_MODE (A4b) | S · 0.6 | B02 | 13.2 | yolo1 (ตอบ), yolo2 (ตอบ), gyolo1 (ตัดสิน) | 26.5–33.8 | ตอบ: yolo1 27.6 (U=0.125 F=0.002 S=0.914 S=0.815 L=0.333) · 0.60M ≈ 5ชม. 1.56% / สัปดาห์ 0.2% · อันดับ 2 yolo2 26.7 <br> ตอบ: yolo2 26.7 (U=0.125 F=0.002 S=0.853 S=0.815 L=0.333) · 0.60M ≈ 5ชม. 1.56% / สัปดาห์ 0.2% · อันดับ 2 gyolo1 18.6 <br> ตัดสิน: gyolo1 18.8 (U=0.125 F=0.001 S=0.568 S=0.57 L=0.333) · 0.18M ≈ 5ชม. 0.47% / สัปดาห์ 0.06% |
| B09 | 🧠 yolo | Train / eval / serve code | L · 3 | B08 | 7.5 | yolo2 (ทำ) | 26.5–51.5 | ทำ: yolo2 25.2 (U=0.125 F=0.011 S=0.868 S=0.463 L=0.0) · 3.00M ≈ 5ชม. 7.8% / สัปดาห์ 0.98% · อันดับ 2 yolo1 21.6 |
| **B05** | 🧠 yolo | Web backend: DB, outbox, rules, dispatcher, APIs | L · 3 | B03, B04 | 12.6 | yolo1 (ทำ) | 35.6–60.6 | ทำ: yolo1 29.4 (U=0.125 F=0.012 S=0.836 S=0.778 L=0.0) · 3.00M ≈ 5ชม. 7.8% / สัปดาห์ 0.98% · อันดับ 2 yolo2 25.2 |
| B07 | 🧠 yolo | NGINX + 2 mock AI + docker compose | M · 1.5 | B03 | 8.1 | yolo2 (ทำ) | 35.6–48.1 | ทำ: yolo2 21.5 (U=0.125 F=0.005 S=0.814 S=0.5 L=0.333) · 1.50M ≈ 5ชม. 3.9% / สัปดาห์ 0.49% · อันดับ 2 yolo1 21.2 |
| **B06** | 🧠 yolo | Web UI pages + test ids | L · 3 | B05 | 9.6 | yolo1 (ทำ) | 60.6–85.6 | ทำ: yolo1 25.5 (U=0.125 F=0.012 S=0.758 S=0.593 L=0.0) · 3.00M ≈ 5ชม. 7.8% / สัปดาห์ 0.98% · อันดับ 2 yolo2 25.2 |
| **B11** | 🧠 yolo | Charters, exploration, Test Plan (D1 D2) | M · 1.5 | B06, B07 | 6.6 | yolo2 (ทำ) | 85.6–98.1 | ทำ: yolo2 22.8 (U=0.125 F=0.005 S=0.775 S=0.407 L=0.0) · 1.50M ≈ 5ชม. 3.9% / สัปดาห์ 0.49% · อันดับ 2 yolo1 22.0 |
| B10 | 🧠 yolo | Loadgen, failover, Modal pipeline, GPU scenes | L · 3 | B06, B07, B09 | 4.5 | yolo1 (ทำ) | 85.6–110.6 | ทำ: yolo1 19.6 (U=0.125 F=0.012 S=0.68 S=0.278 L=0.0) · 3.00M ≈ 5ชม. 7.8% / สัปดาห์ 0.98% · อันดับ 2 yolo2 16.5 |
| **B12** | 🔍 review | Cross-vendor Test Plan review (D3) | S · 0.6 | B11 | 5.1 | yolo2 (ทำ), gyolo1 (ตรวจ) | 98.1–105.4 | ทำ: yolo2 21.1 (U=0.125 F=0.002 S=0.759 S=0.315 L=0.0) · 0.60M ≈ 5ชม. 1.56% / สัปดาห์ 0.2% · อันดับ 2 gyolo1 16.6 <br> ตรวจ: gyolo1 16.8 (U=0.125 F=0.001 S=0.563 S=0.22 L=0.0) · 0.18M ≈ 5ชม. 0.47% / สัปดาห์ 0.06% |
| **B13** | 🧠 yolo | Playwright E2E + GIFs + bug hunt (D4 D5) | L · 3 | B12 | 4.5 | yolo2 (ทำ) | 105.4–130.4 | ทำ: yolo2 19.6 (U=0.125 F=0.011 S=0.681 S=0.278 L=0.0) · 3.00M ≈ 5ชม. 7.8% / สัปดาห์ 0.98% · อันดับ 2 yolo1 15.1 |
| **B14** | 🧠 yolo | Integrate + full test run | M · 1.5 | B10, B13 | 1.5 | yolo1 (ทำ) | 130.4–142.9 | ทำ: yolo1 16.1 (U=0.125 F=0.006 S=0.641 S=0.093 L=0.0) · 1.50M ≈ 5ชม. 3.9% / สัปดาห์ 0.49% · อันดับ 2 yolo2 16.1 |

## 4) Gantt แผน

![Gantt](gantt-plan.png)

## 5) รอบแจกงาน

| นาทีที่ | บล็อกที่เริ่ม |
|---|---|
| 0 | B01→yolo1 |
| 5 | B02→yolo2 |
| 17.5 | B08→yolo1+gyolo1+yolo2, B03→yolo1+gyolo1 |
| 26.5 | B09→yolo2, B04→yolo1+yolo2+gyolo1 |
| 35.6 | B05→yolo1, B07→yolo2 |
| 60.6 | B06→yolo1 |
| 85.6 | B11→yolo2, B10→yolo1 |
| 98.1 | B12→yolo2+gyolo1 |
| 105.4 | B13→yolo2 |
| 130.4 | B14→yolo1 |

## 6) สรุป

- บล็อก 14 · แจกได้ 14 · agent พร้อมกันสูงสุด 6/6
- เวลาประมาณ 142.9 นาที (แท่ง Gantt) · ไฟล์ผลของทีม: `/workspace/plans/p02-voc/app/`

ต่อไป: `dagplan.py export p02-voc` → `dagplan.py run p02-voc` → `dagplan.py report p02-voc`

## 7) สิ่งที่ผู้สอบแก้หรือสั่งเพิ่มระหว่างรัน (เปิดเผยทั้งหมด)

ทุกข้อด้านล่างเป็นการแก้ที่คนทำเอง ไม่ได้มาจากทีม AI ผลของแต่ละข้ออยู่ใน `agent-team/ledger.jsonl` และ `agent-team/state.json`

**แพตช์ของ dag-planner ใน container** (สกิลจาก `00_resource/skills` ยังไม่รองรับบัญชี Gemini)
1. `kcquest.py` `kind_of()`: ให้บัญชี `gyolo*` ถูกนับเป็นฝั่งเดียวกับ `cyolo` ตอนจัดบัญชี
2. `dagplan.py` `parse_accounts`: รับชื่อบัญชีรูปแบบ `^[cg]?yolo[1-9][0-9]*$`
3. `dagplan.py` `cmd_run`: เก็บบัญชีที่ใส่โควตาสมมติไว้ (`gyolo1`) ในรายชื่อ worker
4. สกิล `agent-team` ใช้ฉบับจาก `01_week02/04_MultiAccount_Skill/_solution/skills` ซึ่งรองรับ `gyolo`

**การปรับ run ของ agent-team** (run เดียวตลอด ใช้ `--resume` ต่อจาก run เดิม)
1. run แรกเริ่มด้วย 2 บัญชี (`yolo1`, `yolo2`) ถูกหยุดตอนอยู่บล็อกแรก แล้วเริ่ม run นี้ใหม่ด้วย 3 บัญชี
2. B03, B04 ล้มรอบแรกเพราะ agent-team ไม่ส่งงานให้ `gyolo1` (โควตา Gemini รายสัปดาห์ ≥ เกณฑ์ 80%) จึงแก้ `state.json` ให้เกณฑ์เป็น 101 และเพิ่ม `cyolo1` เข้า pool แล้ว resume
3. `yolo2` หมดโควตา 5 ชั่วโมง (B09 ล้ม) จึงกำหนดบัญชีของบล็อกใหญ่ใหม่ผ่าน `--set <block>.account=...` และแก้ `planned/pinned` ใน `state.json` ผ่านฟังก์ชัน `update()` ของ `team.py` ได้แก่ B05, B07, B09, B10, B11, B14 → Codex และ B06, B13 → Gemini ในรอบนั้น
4. เพิ่มบัญชีระหว่างรัน: `gyolo2`, `cyolo2`
5. หยุด run ชั่วคราวราว 15:37–15:43 (นำเครื่องออกนอกสถานที่) แล้ว resume; บล็อก B06 ที่เพิ่งเริ่มถูกทำใหม่
6. Gemini ทั้ง 2 บัญชีหมดโควตารายสัปดาห์ หลังจากนั้นย้าย B12, B13 ไปบัญชี Claude/Codex
7. B14 รอบแรกของทั้ง 2 แทร็ก รายงานว่าไม่ผ่านเกณฑ์เสร็จ (E2E รันผิดพอร์ต) จึงตั้งสถานะเป็น `bad_output` แล้ว resume ด้วย prompt รอบแก้ (รอบ 2) บน `yolo2` ผลรอบ 2 อยู่ใน `plan/INTEGRATION.md`
8. `graph.json` ที่ export แล้วถูกปรับข้อความในพรอมต์ ให้แต่ละบล็อกเขียนไฟล์ที่จำเป็นครบและรันทดสอบจริงก่อนตอบ และกำหนดผู้ตรวจของบล็อก `review` เป็น `gyolo`
9. `plan/blocks.json` ของแทร็ก B: แก้คำพิมพ์ผิดในเกณฑ์เสร็จของ B01 จาก "problem 07" เป็น "problem 02" หลังรัน (README.md ที่ทีมเขียนระบุข้อ 2 ถูกต้องอยู่แล้ว)
10. ก่อนรัน GPU จริง ผู้สอบรัน smoke test บน Modal ด้วยสำเนาโค้ด (ส่ง evidence ไป git ชั่วคราวใน container) และรันไดรเวอร์ฝั่ง Mac กับเว็บในเครื่อง แล้วส่งปัญหาที่พบให้ทีมแก้ผ่าน `bad_output` + `--resume` ของบล็อก B10 บนบัญชี Codex: รอบ 2 (prompt.md, ฟังก์ชัน Modal ซ้อน, เวอร์ชัน torch, import ชน, mount volume, OOM, คุณภาพหลังเทรนต่ำกว่า baseline), รอบ 3 (พอร์ตเว็บโหมด GPU ชน nginx, path หลักฐาน, C1 ต้องใช้ 10 รายการแรกของ `ORDER` และเขียน `E2E.md`), รอบ 4 (nginx keep-alive ทำให้ upstream ถูกปิดชั่วคราว จน failover มี error ในช่วง [40, 90)), รอบ 5 (ไม่ให้การเก็บหลักฐานยกเลิก GPU run) โค้ดทั้งหมดเขียนโดยทีม ผลแต่ละรอบอยู่ใน `plan/INTEGRATION.md`
11. ผู้สอบตั้งค่าเฉพาะเครื่องใน `app/.env` (ไม่อยู่ใน git): `WEB_PORT=3432`
