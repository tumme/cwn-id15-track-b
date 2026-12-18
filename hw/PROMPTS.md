# บันทึกพรอมต์ที่ใช้จริง · cwn-id15-track-b (ข้อ 2 VoiceOfCustomer)

## ระยะ A · Requirement & Design
- สร้างเอกสาร `USER-STORIES.md`, `REQUIREMENTS.md`, `DESIGN.md`, `TEST-DATA.md`, `BUGS-SECRET.md` ตามโจทย์ข้อ 2 VoiceOfCustomer (4 classes: `pos`, `neu`, `neg`, `q`) และกติกากลาง G1–G12, R1–R4

## ระยะ B · Planning & Build
- วางแผน DAG (`hw/plan/blocks.json`, 12 blocks) และพัฒนาเว็บแอป Next.js + PostgreSQL + NGINX + mock-ai + unit/E2E tests

## ระยะ M · Model Training
- ตั้งค่า T0 ด้วย `t0_init.py --track b --problem 2 --nonce msa8j5xlvo2p` (`TAG=hw-15b-msa8j5`)
- ปรับ `hw/app/ai/train/modal_train.py` เพิ่ม `save_strategy="steps"` (`save_steps=200`) + auto-resume และสั่งรันผ่าน `modal deploy` + `.spawn()` (2× NVIDIA L4 DDP, `Qwen/Qwen3-4B-Instruct-2507` + LoRA `r=16`, 1 epoch, 23,532 แถวหลัง upsample `q` × 5)

## ระยะ C · Deploy & Serving
- สร้าง `hw/app/ai/serve/modal_app.py` (2× L4, NGINX :8080 → 2 vLLM replicas `8001`, `8002`, `--max-model-len 2048`, LoRA alias `trained`) และอัปเดต `nginx.conf` / `launch_vllm_2gpu.sh`
- รัน `run_eval.py` ทั้ง `trained` และ `baseline` (200 ข้อความ), `run_loadgen.py --mode c3`, และ `--mode failover` (90s)
- ดึงไฟล์ผลและปิด Modal app (`0 tasks`)

## ระยะ D · Verification
- ตรวจ `/health` (200), `/v1/models` ไม่มี token (401), logprobs จริงใน `predictions.jsonl`, และตรวจ K7 `request_id` ใน `nginx_access.log` (ผ่าน 100%)

## ระยะ E · ปิดงาน
- จัดทำ `model-card.json`, `train-config.json`, `COMPARE.md`, `SERVING.md`, `deploy/E2E.md`, `cost.md`, `DELIVERY.md` และอัปเดต `submission.json`
