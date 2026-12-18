# Serving & Failover Report — Track B · ข้อ 2 VoiceOfCustomer (`hw-15b-msa8j5`)

## 1. ค่าที่ตั้งจริง (Configuration)
- **แพลตฟอร์ม:** Modal (`2× NVIDIA L4`, container `ta-01MA3W40VTB2C2EVRFCX22SWHR`)
- **Mode ที่วัด:** `c3` และ `failover` *(หมายเหตุ: ยังไม่ได้รัน `c1` และ `c2`)*
- **Workers:** 2 vLLM replicas (`127.0.0.1:8001` บน GPU 0, `127.0.0.1:8002` บน GPU 1), `dtype=bfloat16`, `--max-model-len 2048`, `--max-num-seqs 256`, `--gpu-memory-utilization 0.88`, `--enable-lora --lora-modules trained=/results/voc_t0/weights/adapter`
- **NGINX:** `least_conn`, `client_max_body_size 32m`, `max_fails=1`, `fail_timeout=30s`, `proxy_next_upstream error timeout non_idempotent`, `Authorization: Bearer`
- **SLO:** `TTFT p95 ≤ 2000.0 ms`, `speed p5 ≥ 15.0 tok/s`, `error_rate < 1.0%`

## 2. ผล Load Test (`c3`) — ความจุ `N = 128`

| N | Requests | Error Rate | TTFT p95 (ms) | Speed p5 (tok/s) | Tokens/s | Status |
|---:|---:|---:|---:|---:|---:|---|
| `1` | `13` | `0.0%` | `89.52` | `28.08` | `27.38` | `PASS` |
| `2` | `26` | `0.0%` | `113.98` | `27.92` | `54.95` | `PASS` |
| `4` | `52` | `0.0%` | `123.61` | `27.77` | `109.52` | `PASS` |
| `8` | `103` | `0.0%` | `126.09` | `27.46` | `213.97` | `PASS` |
| `16` | `202` | `0.0%` | `133.25` | `26.86` | `418.3` | `PASS` |
| `32` | `381` | `0.0%` | `140.77` | `24.5` | `799.03` | `PASS` |
| `64` | `716` | `0.0%` | `176.66` | `22.97` | `1497.67` | `PASS` |
| `128` | `1191` | `0.0%` | `207.86` | `19.52` | `2504.22` | `PASS` |
| `256` | `1616` | `0.0%` | `405.43` | `13.71` | `3373.23` | `FAIL` |
| `512` | `2430` | `0.0%` | `4657.06` | `9.21` | `5078.73` | `FAIL` |

- **ความจุสูงสุดที่ผ่าน SLO (`c3`):** **`N = 128`** (`ttft_p95 = 207.86 ms`, `speed_p5 = 19.52 tok/s`, `0.0% error`)

## 3. ผล Failover (`N = 8`, 90s, หยุด `127.0.0.1:8002` ที่ `t = 30s`)
- `[0, 30)`: `6` errors (`stream_broken=6` — คำขอที่กำลัง stream ค้างอยู่ตอนหยุด `8002` ที่ `t=30s`)
- `[30, 40)`: `0` errors (`stream_broken=0`)
- `[40, 90)`: `0` errors (`stream_broken=0`)
- **ผลลัพธ์:** **`PASS`**

## 4. การระบุคอขวด
ที่ `N = 256` ค่า `TTFT p95` ยังอยู่ในเกณฑ์ (`405.43 ms ≤ 2000 ms`) แต่ `speed_p5` ลดลงจาก `19.52 tok/s` (ที่ `N = 128`) เหลือ `13.71 tok/s` (ต่ำกว่า SLO `15 tok/s`) และที่ `N = 512` `TTFT p95` พุ่งเป็น `4657.06 ms` โดย `speed_p5` เหลือ `9.21 tok/s` แสดงว่าคอขวดอยู่ที่ memory bandwidth / decode batch concurrency ของ L4 เมื่อมี active sequences สูงพร้อม LoRA (Punica kernel)
