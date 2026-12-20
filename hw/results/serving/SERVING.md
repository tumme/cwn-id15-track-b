# SERVING — Track B · ข้อ 2 VoiceOfCustomer (`hw-15b-msa8j5`)

- **ตัวเลขทั้งหมด:** มาจาก [`summary.json`](summary.json) ซึ่งคำนวณจาก [`loadgen_raw.jsonl`](loadgen_raw.jsonl)
- **วิธีวัด:** loadgen รันบนเครื่อง GPU (Modal, 2 × A10G) ยิงผ่าน NGINX ที่ `127.0.0.1:8080`
- **SLO ของข้อนี้:** `ttft_p95_ms` ≤ 2000 · `speed_p5_tps` ≥ 15 · error rate < 1%

## ความจุ 3 แบบ

| แบบ | การตั้งค่า | ความจุ (ผู้ใช้พร้อมกันสูงสุดที่ผ่าน SLO) | ขั้นที่ไม่ผ่าน |
|---|---|---:|---|
| `c1` | 1 replica vLLM บน GPU 0 · `--max-num-seqs 1` | **8** | n=16 (`ttft_p95_ms` 2967) · n=32 (6072) |
| `c2` | 1 replica บน GPU 0 · Continuous Batching `--max-num-seqs 64` | **64** | n=128 (`speed_p5_tps` 11.254) · n=256 (8.0) |
| `c3` | 2 replica (GPU 0 และ GPU 1) หลัง NGINX `least_conn` · replica ละ `--max-num-seqs 64` | **64** | n=128 (`speed_p5_tps` 8.439) · n=256 (4.689) |

- **อัตราส่วน `c2 ÷ c1`** = 64 ÷ 8 = **8.0**
- **อัตราส่วน `c3 ÷ c2`** = 64 ÷ 64 = **1.0**
- ทุกขั้นของทั้ง 3 แบบมี `error_rate_pct` = 0

## ค่าที่ตั้งจริง

| ค่า | ที่ตั้ง |
|---|---|
| จำนวน process | `c1`/`c2`: vLLM 1 process บน GPU 0 · `c3`: 2 process (GPU ละ 1) |
| `MAX_BATCH` | ไม่ใช้ (เป็นค่าของแทร็ก A) |
| `--max-num-seqs` | `c1` = 1 · `c2` = 64 · `c3` = 64 ต่อ replica |
| `--gpu-memory-utilization` | 0.88 |
| `--max-model-len` | 1024 |
| NGINX `max_fails` / `fail_timeout` | `max_fails=1 fail_timeout=30s` ([`nginx.conf`](nginx.conf)) |

## คอขวด

- **`c1` ติดคอขวดที่คิว ไม่ใช่ความเร็วของ GPU**
  - throughput คงที่ราว 5.2 rps ตั้งแต่ n=2 ถึง n=32 (5.167 → 5.183)
  - `ttft_p95_ms` เพิ่มเกือบตามจำนวนผู้ใช้: 253 → 666 → 1431 → 2967
  - เพราะ `--max-num-seqs 1` ทำให้คำขอต้องรอคิวทีละคำขอ
- **`c2` ติดคอขวดที่ความเร็วสร้าง token ต่อคำขอ**
  - throughput ขึ้นจาก 5.15 rps (n=1) เป็น 68.8 rps (n=64)
  - แต่ `speed_p5_tps` ลดจาก 42.6 เหลือ 15.4 ที่ n=64 และ 11.3 ที่ n=128 จึงตก SLO ข้อความเร็ว
  - ส่วน TTFT ยังผ่าน (1741 ms ที่ n=128)
- **`c3` ความจุไม่เพิ่มจาก `c2` แต่ throughput เพิ่ม**
  - เพิ่ม GPU ที่สองแล้ว ที่ n=64 throughput ขึ้นจาก 68.8 เป็น 90.7 rps (+32%) และ `ttft_p95_ms` ลดจาก 723 เป็น 518
  - ขั้นถัดไปในโปรโตคอลคือ n=128 ซึ่ง NGINX แบ่งให้ replica ละประมาณ 64 คำขอ เท่ากับจุดที่ `c2` เริ่มตก
  - ที่ n=128 `speed_p5_tps` ได้ 8.4 ต่ำกว่า 15
  - ความจุที่วัดได้จึงหยุดที่ 64 ทั้งสองแบบ เพราะขั้นของโปรโตคอลกระโดดจาก 64 ไป 128
- **ข้อสรุป:** คอขวดของ `c2`/`c3` คือความเร็ว decode ต่อคำขอเมื่อ batch ต่อ GPU ใหญ่ขึ้น
  - ถ้าต้องการความจุเกิน 64 ต้องเพิ่ม GPU เป็นมากกว่า 2 ใบ
  - หรือใช้โมเดลที่เล็กลงหรือ quantize ให้ decode เร็วขึ้น

## Failover

จาก [`failover_timeline.json`](failover_timeline.json) และ `summary.json`

- **วิธีทดสอบ:** ผู้ใช้ 32 คน ระหว่างวินาทีที่ 0–30 หยุด replica บน GPU 1
- **ช่วง 0–30 วินาที:** มี error 16 คำขอ เป็นสตรีมที่ขาด 8 สาย
- **ช่วง 30–40 และ 40–90 วินาที:** error เป็น 0
- **ผล:** `pass` = true
