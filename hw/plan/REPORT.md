# REPORT · p02-voc

**run:** `p02-voc-20261219-144350` · `/workspace/.agent-team/p02-voc-20261219-144350` · โจทย์: Build the whole homework for Track B (problem 02 VoiceOfCustomer, examinee 15) under hw/ exactly as /workspace/inputs/shared/HOMEWORK-README.md specifies: docs (phase A), web app + NGINX + mock AI (phase B), training/eval/serving/loadgen code for one Modal A10G:2 container (phases M/C), tests with Playwright GIFs (phase D). Facts: /workspace/inputs/b/PLATFORM.md. Problem: /workspace/inputs/b/PROBLEM.md.

## ตารางบล็อก (แผน vs จริง)

| บล็อก | สกิล | บัญชีแผน | บัญชีจริง | นาทีแผน | นาทีจริง | tokens (ไม่รวม cache read) | ครั้ง | สถานะ | ไฟล์ผล |
|---|---|---|---|---|---|---|---|---|---|
| **B01** | 🧠 yolo | yolo1(ทำ) | yolo2(ทำ) | 5.00 | 0.50 | 51,116 | 1 | ok | ✅ README.md |
| **B02** | 🧠 yolo | yolo2(ทำ) | yolo1(ทำ) | 12.50 | 9.65 | 218,757 | 1 | ok | ✅ docs/REQUIREMENTS.md |
| **B03** | 🔍 review | yolo1(ทำ), gyolo1(ตรวจ) | yolo2(ทำ), yolo1(ทำ), gyolo1(ตรวจ) | 18.13 | 2.28 | 394,564 | 3 | ok | ✅ docs/DESIGN.md |
| B04 | 🏆 best_of | yolo1(ตอบ), yolo2(ตอบ), gyolo1(ตัดสิน) | yolo1(ตอบ), yolo2(ตอบ), gyolo1(ตัดสิน) | 7.25 | 1.02 | 243,000 | 7 | ok | ✅ docs/BUGS-SECRET.md |
| **B05** | 🧠 yolo | yolo1(ทำ) | cyolo1(ทำ) | 25.00 | 18.47 | 175,216 | 1 | ok | ✅ app/web/lib/rules.ts |
| **B06** | 🧠 yolo | yolo1(ทำ) | gyolo2(ทำ) | 25.00 | 3.23 | 213,636 | 1 | ok | ✅ app/web/app/results/page.tsx |
| B07 | 🧠 yolo | yolo2(ทำ) | cyolo1(ทำ) | 12.50 | 4.45 | 63,998 | 1 | ok | ✅ app/docker-compose.yml |
| B08 | ⚖️ debate | yolo1(ตอบ), gyolo1(ตอบ), yolo2(ตัดสิน) | yolo2(ตอบ), yolo1(ตัดสิน) | 9.00 | 7.62 | 199,206 | 2 | ok | ✅ app/ai/train/RECIPE.md |
| B09 | 🧠 yolo | yolo2(ทำ) | yolo2(ทำ), cyolo1(ทำ) | 25.00 | 17.50 | 178,329 | 2 | ok | ✅ app/ai/train/train.py |
| B10 | 🧠 yolo | yolo1(ทำ) | cyolo1(ทำ), cyolo2(ทำ) | 25.00 | 14.02 | 890,828 | 5 | ok | ✅ app/ai/modal_pipeline.py |
| **B11** | 🧠 yolo | yolo2(ทำ) | cyolo1(ทำ) | 12.50 | 8.40 | 110,382 | 1 | ok | ✅ test/TEST-PLAN.md |
| **B12** | 🔍 review | yolo2(ทำ), gyolo1(ตรวจ) | yolo1(ทำ), yolo1(ตรวจ) | 7.25 | 8.37 | 316,299 | 3 | ok | ✅ test/PLAN-REVIEW.md |
| **B13** | 🧠 yolo | yolo2(ทำ) | cyolo1(ทำ) | 25.00 | 33.58 | 268,940 | 1 | ok | ✅ test/TEST-REPORT.md |
| **B14** | 🧠 yolo | yolo1(ทำ) | cyolo2(ทำ), yolo2(ทำ) | 12.50 | 16.27 | 160,291 | 2 | ok | ✅ plan/INTEGRATION.md |

- tokens รวมของบล็อก **3,484,562** = ผลรวมจาก ledger ของ run (31 การเรียก) **3,484,562** ✅ ตรงกัน
- การเรียกที่ไม่ใช่บล็อก (ตรวจความพร้อม ฯลฯ): 0 ครั้ง · 0 tokens (ไม่นับในตาราง)
- เวลารวม: แผน 142.9 นาที · จริง 616.9 นาที
- บล็อกเสร็จ 14/14

## ภาพ

![Gantt จริง](gantt-actual.png)

![แผน vs จริง](compare.png)

## ความต่างระหว่างแผนกับของจริง

- B01: แผน yolo1(ทำ) → จริง yolo2(ทำ)
- B02: แผน yolo2(ทำ) → จริง yolo1(ทำ)
- B03: แผน yolo1(ทำ), gyolo1(ตรวจ) → จริง yolo2(ทำ), yolo1(ทำ), gyolo1(ตรวจ)
- B05: แผน yolo1(ทำ) → จริง cyolo1(ทำ)
- B06: แผน yolo1(ทำ) → จริง gyolo2(ทำ)
- B07: แผน yolo2(ทำ) → จริง cyolo1(ทำ)
- B08: แผน yolo1(ตอบ), gyolo1(ตอบ), yolo2(ตัดสิน) → จริง yolo2(ตอบ), yolo1(ตัดสิน)
- B09: แผน yolo2(ทำ) → จริง yolo2(ทำ), cyolo1(ทำ)
- B10: แผน yolo1(ทำ) → จริง cyolo1(ทำ), cyolo2(ทำ)
- B11: แผน yolo2(ทำ) → จริง cyolo1(ทำ)
- B12: แผน yolo2(ทำ), gyolo1(ตรวจ) → จริง yolo1(ทำ), yolo1(ตรวจ)
- B13: แผน yolo2(ทำ) → จริง cyolo1(ทำ)
- B14: แผน yolo1(ทำ) → จริง cyolo2(ทำ), yolo2(ทำ)
- (export ส่งเป็นฝั่ง yolo/cyolo ไม่ผูกบัญชี เพื่อให้ failover ของ agent-team ทำงาน → agent-team เลือกบัญชีในฝั่งเองตามโหลด/โควตา ดู references/run.md)
- event worker_stop:  → โควตา 89% ≥ เกณฑ์ 80%
- event worker_switch: B07 yolo2→yolo1 บัญชี yolo2 หยุดรับงาน: โควตา 89% ≥ เกณฑ์ 80%

## ตัวปรับเวลา k (calib.json)

`/workspace/plans/calib.json`: {"yolo": 0.7004, "review": 0.4197, "best_of": 0.1403, "debate": 0.8463}

k = นาทีจริง ÷ นาทีแผน (ก่อนคูณ k) แยกตามสกิล · `plan` ครั้งถัดไปคูณเวลาแต่ละบล็อกด้วย k ของสกิลนั้น
