# BUG-HUNT · D5 · VoiceOfCustomer

**Run:** 2026-12-19T12:52:16.210Z · **Mode:** BUG_MODE=1 · **URL:** http://127.0.0.1:3433 · **Build stamp:** STUDENT_TAG=hw-15b-msa8j5 · AI_MODE=mock · commit=unknown

**พบความผิดปกติที่ตรงกับ expected boundary: 3/3** (สามข้อที่โจทย์กำหนด)

| Rule probe | Test Case | Expected with BUG_MODE=0 | Observed with BUG_MODE=1 | Result | Evidence |
|---|---|---|---|---|---|
| neg confidence 80 ควรได้ ALERT | TC-R1-2 | ALERT | WARN | จับได้ | [GIF](evidence/bughunt/TC-R1-2.gif) · [JSON](evidence/bughunt/bug-hunt-results.json) |
| pos confidence 50 ควรได้ OK | TC-R3-2 | OK | WARN | จับได้ | [GIF](evidence/bughunt/TC-R3-2.gif) · [JSON](evidence/bughunt/bug-hunt-results.json) |
| ชุดด่วน 5 ข้อความต้องถูกรับตาม G3 | TC-BATCH-03 | HTTP 201; accepted count 5 | HTTP 422; {"error":"ชุดด่วนส่งได้ไม่เกิน 5 ข้อความ กรุณาแบ่งชุดแล้วส่งใหม่","code":"G3"} | จับได้ | [GIF](evidence/bughunt/TC-BATCH-03.gif) · [JSON](evidence/bughunt/bug-hunt-results.json) |

ชุดด่วนใช้ข้อความลูกค้าสังเคราะห์ภาษาไทยพร้อม `[[label:conf]]` prefix ของ mock mode; ไม่มีข้อมูลลูกค้าจริง

ก่อนบันทึกรายงานนี้ไม่ได้เปิด `docs/BUGS-SECRET.md` หรือ source กติกาใน `app/web/` ตามข้อกำหนด D5
