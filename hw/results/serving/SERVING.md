# SERVING — Track B · ข้อ 2 VoiceOfCustomer (`hw-15b-msa8j5`)

เครื่อง: Modal `A10G:2` (NVIDIA A10 24 GB × 2) instance `ta-01MA65HYP37EE4J136EA6PHPJR` · โมเดล Qwen3-4B-Instruct-2507 + LoRA `trained` บน vLLM · ตัวเลขทั้งหมดมาจาก [`summary.json`](summary.json), [`loadgen_raw.jsonl`](loadgen_raw.jsonl) และ `heartbeat.jsonl` ของ branch `evidence-live`

SLO ของข้อ 2: p95 ของ `ttft_ms` ≤ **2,000 ms** · p5 ของความเร็ว ≥ **15 token/s** · error rate < **1%** · loadgen ยิงที่ NGINX `http://127.0.0.1:8080` บนเครื่องเดียวกัน ด้วยข้อความจากชุดวัดผลลับ `max_tokens = 16` แบบ stream

> รอบนี้รันด้วย `--resume`: ใช้ adapter และผล eval ของรอบก่อนหน้า (real15b8 ซึ่งหยุดกลางคันระหว่าง c2 เพราะ Modal workspace ถูกปิด) แล้ววัด Serving c1–c3 และ failover ใหม่ทั้งหมดในรอบนี้ · ไฟล์ใน `serving/` ทุกไฟล์มาจากรอบนี้

## ความจุ 3 แบบ

| แบบ | การตั้งค่า | ความจุ (N สูงสุดที่ผ่าน SLO) | ttft p95 ที่ความจุ | speed p5 ที่ความจุ | throughput ที่ความจุ | ขั้นแรกที่ไม่ผ่าน |
|---|---|---:|---:|---:|---:|---|
| `c1` | vLLM 1 ตัวบน GPU 0 · `--max-num-seqs 1` (ทีละคำขอ) | **4** | 1,166.24 ms | 46.50 tok/s | 2.700 req/s | N=8: ttft p95 2,668.34 ms |
| `c2` | vLLM 1 ตัวบน GPU 0 · continuous batching `--max-num-seqs 256` | **64** | 286.80 ms | 23.28 tok/s | 83.550 req/s | N=128: speed p5 14.66 tok/s |
| `c3` | vLLM 2 ตัว (GPU 0: 8001 · GPU 1: 8002) · `--max-num-seqs 256` · NGINX `least_conn` | **256** | 476.22 ms | 15.15 tok/s | 215.000 req/s | N=512: speed p5 8.68 tok/s |

- อัตราส่วน `c2 ÷ c1` = 64 ÷ 4 = **16.0**
- อัตราส่วน `c3 ÷ c2` = 256 ÷ 64 = **4.0**
- ทุกขั้นที่รันมี error rate 0.0%

## ค่าที่ตั้งจริง

| ค่า | ใช้จริง | ที่มา |
|---|---|---|
| จำนวน vLLM | c1 = 1 · c2 = 1 · c3 = 2 (1 ต่อ GPU) | `app/ai/serve/launch_vllm_2gpu.sh` |
| `--max-num-seqs` | c1 = 1 · c2/c3 = 256 | `launch_vllm_2gpu.sh` |
| `--max-model-len` · `--gpu-memory-utilization` | 2048 · 0.88 | `launch_vllm_2gpu.sh` · `app/ai/modal_pipeline.py` |
| LoRA | `--enable-lora --lora-modules trained=<adapter>` · Baseline ใช้ชื่อโมเดลตั้งต้น | `launch_vllm_2gpu.sh` |
| `max_fails` · `fail_timeout` | `max_fails=1 fail_timeout=30s` ทุก server | [`nginx.conf`](nginx.conf) · [`nginx_c1.conf`](nginx_c1.conf) · [`nginx_c2.conf`](nginx_c2.conf) |
| retry ของ NGINX | `proxy_next_upstream error timeout non_idempotent` · `proxy_next_upstream_tries 2` · `proxy_connect_timeout 3s` · `proxy_read_timeout 60s` | `nginx.conf` |
| สถานะ upstream ร่วมกันทุก worker | `zone track_b_c3 256k` | `nginx.conf` |

ไฟล์ `nginx*.conf` ใน repo ใส่ `YOUR_API_KEY` แทนค่าจริง

## คอขวด

ช่วงเวลาของแต่ละแบบนับจากเวลาส่งคำขอแรกถึงคำขอสุดท้ายใน `loadgen_raw.jsonl` แล้วเฉลี่ย `util_pct` จาก heartbeat ในช่วงนั้น

| แบบ | GPU 0 เฉลี่ย / สูงสุด | GPU 1 เฉลี่ย / สูงสุด |
|---|---|---|
| c1 | 94.0% / 100% | 0.0% / 0% (ไม่ได้ใช้) |
| c2 | 98.8% / 100% | 0.0% / 0% (ไม่ได้ใช้) |
| c3 | 94.4% / 100% | 95.3% / 100% |

1. **c1 ติดที่การทำทีละคำขอ:** throughput คงที่ 2.65–2.72 req/s ทุกขั้น (N=1 ถึง 16) ขณะที่ ttft p95 โตตาม N (56.5 → 419.79 → 1,166.24 → 2,668.34 ms) เพราะคำขอต่อคิวรอ · ความเร็วต่อคำขอยังคงที่ราว 46.5 tok/s จึงไม่ใช่ปัญหาความเร็ว decode แต่เป็นคิว
2. **c2 continuous batching เพิ่มความจุ 16 เท่า:** throughput ขึ้นจาก 2.8 (N=1) เป็น 83.55 req/s (N=64) · คอขวดย้ายมาที่ความเร็วต่อคำขอ: speed p5 ลดจาก 46.29 เป็น 23.28 tok/s ที่ N=64 และ 14.66 tok/s ที่ N=128 ซึ่งต่ำกว่า SLO 15 tok/s ขณะที่ ttft p95 ที่ N=128 ยังแค่ 431.85 ms · GPU 0 ใช้เฉลี่ย 98.8% จึงเป็น GPU เต็ม
3. **c3 กระจาย 2 GPU:** ความจุเป็น 4 เท่าของ c2 (256) · throughput ที่ N=128 ได้ 166.43 req/s (เกือบ 2 เท่าของ c2 ที่ N=64 ซึ่งมีภาระต่อ GPU เท่ากัน) · ทั้งสอง GPU ใช้เฉลี่ยราว 95% · ที่ N=512 speed p5 เหลือ 8.68 tok/s จึงอิ่มตัวที่ speed ต่อคำขอเหมือน c2
4. ข้อเสนอถ้าต้องการความจุเพิ่ม: เพิ่ม GPU (ภาระต่อ GPU ที่ผ่าน SLO ราว 64–128 ผู้ใช้) หรือลดความยาว prompt (system prompt ส่งทุกคำขอ) เพื่อลดงาน prefill ต่อคำขอ

## Failover

| เรื่อง | ค่า |
|---|---|
| ผู้ใช้พร้อมกัน N_f | max(1, ⌊256 × 0.5⌋) = **128** |
| เวลาเริ่ม (t0) | 2026-12-19T04:06:17.890Z |
| หยุด vLLM บน GPU 1 (8002) ด้วย `SIGKILL` ทั้ง process tree | 2026-12-19T04:06:47.891Z (วินาทีที่ 30) |
| error ช่วง [0, 30) · [30, 40) · [40, 90) | 64 · 0 · **0** → ผ่าน |
| stream ขาดกลางทาง ช่วงเดียวกัน | 64 · 0 · 0 |
| `nginx_error.log` | `upstream prematurely closed connection` และ `connect() failed (111: Connection refused) while connecting to upstream` ไปที่ `127.0.0.1:8002` เวลา 2026/12/19 04:06:48 (ภายใน 1 วินาทีหลังหยุด) |
| heartbeat | หน่วยความจำ GPU 1 จาก 19,859 MB เหลือ 3 MB ใน heartbeat ถัดไป (4.9 วินาทีหลังหยุด) |
| เปิด 8002 กลับ | 2026-12-19T04:07:48.802Z |

error 64 รายการใน [0, 30) ของ `summary.json` นับตามเวลาเริ่มคำขอ: ทั้ง 64 รายการเป็น stream ที่เริ่มก่อนวินาทีที่ 30 และกำลังถูกตอบจาก 8002 ตอนที่ถูกหยุด (`stream_broken`) · คำขอที่เริ่มหลังหยุดมี 6,086 รายการ: 6,078 ไป 8001 ตรง และ 8 รายการลอง 8002 ก่อนแล้ว NGINX ส่งต่อไป 8001 สำเร็จ (`x_upstream` = `127.0.0.1:8002, 127.0.0.1:8001`) จึงไม่มี error ในช่วง [30, 90)

ภาพหน้าเว็บระหว่างโหลดและ failover: [`evidence/gif/gpu-load.gif`](../../evidence/gif/gpu-load.gif) · [`evidence/gif/gpu-failover.gif`](../../evidence/gif/gpu-failover.gif)

**ที่มาของ `nginx_access.log`:** ไฟล์นี้คือล็อก NGINX ของ 2 รอบต่อกันตามเวลา โดยไม่แก้บรรทัดใด · 17,714 บรรทัดแรกมาจากรอบ real15b8 (eval: คำขอของ `predictions.jsonl` และ `baseline_predictions.jsonl`) · 105,562 บรรทัดถัดมามาจากรอบ real15b9 (serve · load · failover) · ไม่มี `request_id` ซ้ำกันระหว่าง 2 รอบ
