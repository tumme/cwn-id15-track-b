# Delivery Summary — Track B · ข้อ 2 VoiceOfCustomer (`hw-15b-msa8j5`)

- **ผู้สอบ:** เกียรติบรรจง ชาวน่าน (รหัสพนักงาน `33562`, เลขผู้สอบ `15`)
- **Repository:** `https://github.com/tumme/cwn-id15-track-b`
- **Tag:** `hw-15b-msa8j5` · **แพลตฟอร์ม GPU:** Modal (`2× NVIDIA L4`)

## สรุปผลการส่งมอบตามเกณฑ์

| หมวด | สถานะ | หลักฐานอ้างอิง |
|---|---|---|
| Model Training (`voc_t0`, LoRA 1 epoch) | ผ่าน (`Macro-F1: 0.3916 → 0.5690`, `+0.1774`) | `hw/results/train/comparison_report.json`, `COMPARE.md`, `model-card.json` |
| Hidden Eval (`trained` & `baseline`, 200 ข้อความ) | ผ่าน (`200/200` ทั้งคู่, มี logprobs, K7 100%) | `hw/results/quality/predictions.jsonl`, `baseline_predictions.jsonl` |
| Serving `c3` (SLO `TTFT ≤ 2000 ms`, `speed ≥ 15 tps`) | ผ่าน (`Capacity N = 128`, `0% err`, K7 100%) | `hw/results/serving/summary.json`, `SERVING.md` |
| Failover (`N = 8`, หยุด GPU 1 `:8002`) | ผ่าน (`errors_40_90 = 0`) | `hw/results/serving/failover_timeline.json` |
| ความปลอดภัย (ไม่หลุด `.env` / key / weights / input) | ผ่าน | `.gitignore` |

## รายการที่ยังไม่ครบตามโครงเกณฑ์กลาง (แจ้งตามจริง)
1. รันบน **Modal** โดยไม่ได้เปิด `recorder.py` → ยังไม่มี `heartbeat.jsonl`, `timelapse/`, และไฟล์ Vast.ai ใน branch `evidence-live` (มีเฉพาะ `evidence/live/TAG`)
2. ยังไม่ได้รัน loadgen `c1` / `c2`
3. ยังไม่ได้สร้าง GitHub Release `hw-final` แนบ `adapter.tar.gz` (และยังต้องกรอกยอด USD จริงใน `cost.md`)
