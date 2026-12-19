# PROMPTS · บันทึกพรอมต์ที่ใช้จริง (แทร็ก B · ข้อ 2 · เลขผู้สอบ 15)

ต่อท้ายเท่านั้น หนึ่งหัวข้อต่อหนึ่งพรอมต์ · คำตอบของ AI เก็บที่ `results/answers/<รหัสขั้น>-<บล็อก>.md`

รูปแบบ: `## <วันที่> · <บล็อก> · <รหัสขั้น> · <เครื่องมือ/บัญชี>` แล้วตามด้วยพรอมต์ในกล่องข้อความ

## 2026-12-19 · plan · เป้าหมายรวมของทีม agent

```text
Build the whole homework for Track B (problem 02 VoiceOfCustomer, examinee 15) under hw/ exactly as /workspace/inputs/shared/HOMEWORK-README.md specifies: docs (phase A), web app + NGINX + mock AI (phase B), training/eval/serving/loadgen code for one Modal A10G:2 container (phases M/C), tests with Playwright GIFs (phase D). Facts: /workspace/inputs/b/PLATFORM.md. Problem: /workspace/inputs/b/PROBLEM.md.
```

## 2026-12-19 · B01 · โครงโปรเจกต์ · Claude Code (yolo2)

```text
บล็อก B01: Project skeleton hw/
Create the folder tree of section 'โครงของ repository ที่ส่ง' in HOMEWORK-README.md. README.md must have the student's examinee number and problem. Add PROMPTS.md (start a log of prompts used) and results/answers/.
เกณฑ์เสร็จ: README.md names examinee 15, problem 07, repo, tag; folders docs/ app/ plan/ results/ test/ evidence/ exist with .gitkeep; .gitignore ignores .env, node_modules, weights
```

## 2026-12-19 · B02 · A1 A2 A4(test data) · Claude Code (yolo1)

```text
บล็อก B02: User Stories, Requirements, Test Data (A1 A2 A4a)
Steps A1, A2 and the test-data half of A4 in HOMEWORK-README.md. Read the customer interview in PROBLEM.md section 1.1 and the rules tables. Also write docs/USER-STORIES.md and docs/TEST-DATA.md.
ไฟล์ผล: docs/REQUIREMENTS.md
เกณฑ์เสร็จ: docs/USER-STORIES.md has >=15 stories with Must/Should/Could and interview quotes; docs/REQUIREMENTS.md has FR, BR G1-G12 and R1-R4 with 3 boundary points each, >=6 NFR with SLO, story->requirement table; docs/TEST-DATA.md has data for every boundary
```

## 2026-12-19 · B03 · A3 · Claude Code (yolo2)

```text
บล็อก B03: System design (A3)
Step A3. Read docs/REQUIREMENTS.md. The reviewer checks it against HOMEWORK-README.md sections A3 and 'ข้อกำหนดของเว็บเพื่อการตรวจ'.
ไฟล์ผล: docs/DESIGN.md
เกณฑ์เสร็จ: 4 Mermaid diagrams (architecture, ER, sequence, state); Dispatcher<->NGINX API contract; outbox + dispatcher design for G3-G6; every data-testid of 'ข้อกำหนดของเว็บเพื่อการตรวจ'
```
