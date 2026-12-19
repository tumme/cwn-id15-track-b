# Exploration Notes · VoiceOfCustomer

## สภาพแวดล้อมและการเริ่มระบบ

- รัน `docker compose -f app/docker-compose.yml -f test/docker-compose.override.yml up -d --build` จากโฟลเดอร์ `app/` เมื่อวันที่ 2026-12-19
- Compose เดิม build ไม่ได้เพราะยังไม่มี `app/web/Dockerfile`; เพื่อไม่แก้ไฟล์ของ B07 ใช้ `test/Dockerfile.web` และ `test/docker-compose.override.yml` เป็น build/port override ชั่วคราวของการสำรวจ
- Build ของเว็บผ่าน `next build`; containers `db`, `mock-ai-0`, `mock-ai-1`, `nginx`, `web` เริ่มและผ่าน health check ตาม dependency
- NGINX API เปิดที่ `3430` (ค่าปริยายของ compose); override เผย UI ที่ `3433`. พอร์ต `3432` มี process อื่นครอบครอง จึงไม่ใช้ในผลสำรวจ. `/api/health` ตอบ `{"status":"ok"}` จาก `3433`
- `staff1`, `reviewer1`, `admin1` ใช้รหัสจำลอง `Hw-test-pass`. ผลสำรวจใช้ฐานข้อมูลจำลองและไม่ใช่หลักฐานของ AI_MODE=gpu

## บันทึกการสำรวจตาม Charter

### C1 · ผู้ส่งงานจัดการข้อความลูกค้า

Playwright เปิด `/login`, เข้าด้วย `staff1`, ไป `/submit` แล้วส่ง 4 ข้อความในชุดเดียว ผลบน `/results` มีครบ 4 แถวและเรียงใหม่ล่าสุดก่อน ผลที่สังเกตได้: `[[neg:79]]` → WARN, `[[neg:80]]` → ALERT, `[[q:99]]` → WARN, ไม่มี prefix → neu 90 / OK. ทุกแถวที่ตรวจมี seq เพิ่มจาก 1 ถึง 4, attempts 1, upstream และ request ID; ทีมแสดง U1.

### C2 · ผู้ตรวจทานแก้ผลอย่างมีร่องรอย

Playwright logout แล้วเข้าด้วย `reviewer1`; เห็นรายการ U1 พร้อมปุ่มแก้ผล เปิด dialog ของ WARN. บันทึก `ประชดนะคะ` แล้วหน้าแจ้งว่าเหตุผลต้องยาวอย่างน้อย 10 ตัวอักษรและไม่ปิด dialog. เติม `แซวเล่นค่ะ ระบบเข้าใจผิด`, เลือก OK และกดบันทึก; คำขอส่งแล้วโดยไม่มี error ในหน้า (ควรตรวจค่าหลัง reload/ประวัติซ้ำใน D4).

### C3 · หัวหน้าทีมตรวจรายงานและส่งออก

เปิด `/report` ด้วย reviewer: มีแถว U1 และ U2 เสมอ, U1 total 4 และ rate 50.0%, U2 total 0 และ rate NA. ปุ่มดาวน์โหลดทำให้ Playwright รับไฟล์ `voc-report-2026-12-19.csv`.

### C4 · ผู้ดูแลดูสถานะโดยไม่เห็นข้อมูลลูกค้า

Playwright logout แล้วเข้าด้วย `admin1`; หน้า `/telemetry` แสดง pending 0 และตาราง upstream ที่พบพร้อม state/count โดยไม่มีข้อความที่ส่งเข้าระบบ. ผล observed: `172.19.0.2:8001`, up, count 4.

## ข้อสังเกตสำหรับการทดสอบรอบถัดไป

- เปิด `/login` ที่ `3432` ครั้งแรกได้ 404 จาก process อื่นที่ครอบครองพอร์ตนั้น; NGINX ของ stack นี้อยู่ที่ `3430`, UI ใช้ `3433` ผ่าน test override
- พบ 404 ของ `/favicon.ico` ใน browser console; ไม่ขัดขวางการใช้งาน charter หลัก แต่บันทึกเป็น UI defect ให้ตรวจซ้ำ
- พบ 400 จากการบันทึก override ที่เหตุผลสั้น ซึ่งตรงกับผลคาดหวังของ BR-G8
- ควรรัน charter C5/C6 และค่าขอบทั้งหมดตาม `TEST-PLAN.md` ก่อนสรุปผล D4; การสำรวจนี้ไม่ได้แทนการรันทดสอบครบชุดหรือการทดสอบ GPU

