# System Design Document · โจทย์ 2 · VoiceOfCustomer

> **โปรเจกต์:** VoiceOfCustomer — แยกอารมณ์ข้อความลูกค้าภาษาไทย (แทร็ก B: `Qwen/Qwen3-4B-Instruct-2507` + LoRA/QLoRA + vLLM + NGINX)  
> **ผู้จัดทำ:** เกียรติบรรจง ชาวน่าน (รหัสพนักงาน `33562` · เลขผู้สอบ `15` · Repository `cwn-id15-track-b`)  
> **ป้ายเครื่อง:** `hw-15b-<nonce6>` *(แทนที่ `<nonce6>` ด้วย 6 ตัวแรกของ `nonce` ในวัน T0)*  
> **อ้างอิง:** [โจทย์กลาง](../../../../../README.md) · [โจทย์ 2 · VoiceOfCustomer](../../../../../problems/02_voice_of_customer.md) · [REQUIREMENTS.md](REQUIREMENTS.md)

---

## 1. แผนภาพสถาปัตยกรรมและการออกแบบ (Mermaid 4 ภาพ)

### 1.1 Architecture Diagram (ระบบ 2 ฝั่ง: เครื่องเรา ↔ เครื่องที่เช่า 2 GPU)

ระบบแยกเป็น 2 ฝั่งที่สื่อสารกันด้วย HTTP โดยตรง (**ไม่มี message broker**): ฝั่งเครื่องเราเก็บฐานข้อมูล PostgreSQL, Outbox, Dispatcher และกติกาธุรกิจ R1–R4 / G1–G12 ทั้งหมด ส่วนฝั่งเครื่องเช่า GPU (หรือโหมดจำลอง `mock-ai-0`/`mock-ai-1`) คืนเฉพาะผลทำนายดิบ (`raw.text` + `logprobs`) ผ่าน NGINX `least_conn` โดยเครื่องเช่าไม่สามารถเรียกกลับมาหาเครื่องเราได้

```mermaid
flowchart LR
    subgraph Local["เครื่องเรา (Docker Compose · โหมดจำลองและโหมดจริง)"]
        U["ผู้ใช้ 3 บทบาท (Browser)"]
        W["Next.js Web App :3430 · Auth · Submit Text · Rules R1-R4 · Results · Report · Telemetry"]
        PG[("PostgreSQL 16 · Users · Batches · Outbox Items · Overrides · Stats")]
        D["Dispatcher Worker · G4 4:1 · G5 Retry 3x · Logprobs Parser"]
        U -->|"HTTP :3430"| W
        W <-->|"SQL + Atomic Tx"| PG
        D <-->|"FOR UPDATE SKIP LOCKED"| PG
    end

    subgraph MockMode["โหมดจำลอง (AI_MODE=mock · ใน Docker Compose เดียวกัน)"]
        MN["NGINX 1.27 :8080 · least_conn · Passive Failover · log_format hw"]
        M0["mock-ai-0 :8001 · Deterministic Text Mock"]
        M1["mock-ai-1 :8002 · Deterministic Text Mock"]
        MN -->|"least_conn"| M0
        MN -->|"least_conn"| M1
    end

    subgraph GpuNode["เครื่องที่เช่า 1 โหนด x 2 GPU (AI_MODE=gpu)"]
        GN["NGINX 1.27 :8080 · Bearer Auth · least_conn · proxy_buffering off"]
        V0["vLLM Replica GPU 0 · 127.0.0.1:8001 (CUDA 0) · Qwen3-4B + LoRA"]
        V1["vLLM Replica GPU 1 · 127.0.0.1:8002 (CUDA 1) · Qwen3-4B + LoRA"]
        GN -->|"least_conn + proxy_buffering off"| V0
        GN -->|"least_conn + proxy_buffering off"| V1
    end

    D -->|"HTTP POST /v1/chat/completions (AI_MODE=mock)"| MN
    D -->|"HTTP POST /v1/chat/completions + Bearer Key (AI_MODE=gpu)"| GN
```

---

### 1.2 Entity-Relationship Diagram (PostgreSQL Schema)

ฐานข้อมูลเก็บผู้ใช้ (`users`), session (`sessions`), ชุดข้อความ (`batches`), รายการข้อความที่ทำหน้าที่เป็น Outbox ในตัว (`items`), ประวัติการแก้สถานะ (`item_overrides`), สถิติสุขภาพของ upstream (`upstream_stats`), และสถานะระบบ (`system_state`)

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : "has"
    USERS ||--o{ BATCHES : "submits"
    USERS ||--o{ ITEM_OVERRIDES : "overrides"
    BATCHES ||--|{ ITEMS : "contains"
    ITEMS ||--o{ ITEM_OVERRIDES : "has_history"

    USERS {
        uuid id PK
        text username UK
        text password_hash
        text display_name
        text role "staff | reviewer | admin"
        text unit "U1 | U2 | NULL"
    }

    SESSIONS {
        text token PK
        uuid user_id FK
        timestamptz expires_at
    }

    BATCHES {
        uuid id PK
        uuid submitted_by FK
        text unit "U1 | U2"
        boolean urgent
        integer item_count
        timestamptz created_at
    }

    ITEMS {
        uuid id PK
        uuid batch_id FK
        integer item_index "1-based line number in batch"
        text unit "U1 | U2"
        boolean urgent
        bigint enqueue_order UK "Monotonic order accepted into outbox"
        text raw_text "Original line including mock prefix if any"
        text clean_text "Trimmed text without mock prefix"
        integer char_len "Unicode code points L of clean_text"
        text status "QUEUED | PROCESSING | OK | WARN | ALERT | INVALID | ERROR"
        text original_status "NULL until first final status"
        bigint dispatch_seq "First pickup seq starting at 1"
        integer attempts "0..3"
        text pred_label "pos | neu | neg | q | other raw label | NULL"
        integer conf_pct "0..100 | NULL"
        jsonb raw_response "text, logprobs, completion_tokens"
        text x_upstream
        text request_id
        text error_message
        timestamptz created_at
        timestamptz completed_at
    }

    ITEM_OVERRIDES {
        uuid id PK
        uuid item_id FK
        text prev_status
        text new_status
        text reason
        uuid overridden_by FK
        timestamptz created_at
    }

    UPSTREAM_STATS {
        text upstream PK "Same value as X-Upstream"
        integer response_count
        timestamptz last_response_at
        integer ok_count
        integer err_count
        boolean last_ok
        timestamptz last_ok_at
        timestamptz last_err_at
        timestamptz updated_at
    }

    SYSTEM_STATE {
        text key PK "dispatcher_paused | urgent_streak | last_dispatch_seq | vast_instance_id"
        text value
        timestamptz updated_at
    }
```

---

### 1.3 Sequence Diagram (เส้นทางของชุดข้อความ 1 ชุด ตั้งแต่ส่งจนดูผลและรายงาน)

```mermaid
sequenceDiagram
    actor Staff as "เจ้าหน้าที่ทีมโซเชียล (staff1 / staff2)"
    participant Web as "Next.js Web (:3430)"
    participant DB as "PostgreSQL Outbox"
    participant Disp as "Dispatcher"
    participant Nginx as "NGINX least_conn (:8080)"
    participant AI as "vLLM (GPU 0/1) หรือ mock-ai-0/1"
    actor Reviewer as "หัวหน้าทีมดูแลลูกค้า (reviewer1)"

    Staff->>Web: "1. POST /api/batches (text lines, urgent)"
    Web->>Web: "2. ตรวจสิทธิ์ G12, G1 (1-30), G2 (1-500 chars ไม่รับบรรทัดว่าง), G3 (urgent <= 5)"
    Web->>DB: "3. Tx LOCK batches/items -> ตรวจ G6 (P + n <= 200 หรือ 429 + Retry-After)"
    DB-->>Web: "บันทึก batches + items (QUEUED)"
    Web-->>Staff: "201 Created (รับทั้งชุด)"

    loop "วนจนกว่า Outbox ว่าง (เมื่อ dispatcher_paused = false)"
        Disp->>DB: "4. Tx Advisory Lock -> หยิบ 1 แถวตาม G4 (ด่วน 4 : ปกติ 1) + ออก seq ครั้งแรก -> PROCESSING"
        Disp->>Nginx: "5. POST /v1/chat/completions + Authorization Bearer + text"
        Nginx->>AI: "6. least_conn (proxy_buffering off + passive failover)"
        AI-->>Nginx: "JSON {label} + token logprobs"
        Nginx-->>Disp: "7. Response + X-Request-Id + X-Upstream"
        alt "HTTP 200 และแปลง JSON + logprobs สำเร็จ"
            Disp->>Disp: "8. คำนวณ conf_pct จาก logprobs -> ตัดสิน R1-R4 และ G7"
            Disp->>DB: "9. บันทึก status, original_status, raw, x_upstream, request_id + อัปเดต upstream_stats"
        else "HTTP != 200 หรือ timeout > 60s หรือ JSON/logprobs เสีย"
            Disp->>DB: "10. G5: attempts < 3 -> คืน QUEUED | attempts == 3 -> ERROR (answer=null)"
        end
    end

    Staff->>Web: "11. เปิด /results (ดูข้อความ อารมณ์ ความมั่นใจ และสถานะของทีมตน)"
    Web->>DB: "SELECT items WHERE unit = user.unit ORDER BY created_at DESC"
    DB-->>Web: "รายการทั้งหมดในหน้าเดียว (ไม่แบ่งหน้า)"
    Web-->>Staff: "แสดง result-row พร้อม data-* ครบ"

    Reviewer->>Web: "12. เปิด /report (วันที่ตาม Asia/Bangkok) หรือแก้ผลตาม G8"
    Web->>DB: "รวมสถานะล่าสุดแยกทีม U1 และ U2 คำนวณ ok_rate (G9/G10)"
    Web-->>Reviewer: "แสดง report-row และปุ่มส่งออก CSV (G11)"
```

---

### 1.4 State Diagram (วงจรชีวิตสถานะของ 1 รายการข้อความ)

```mermaid
stateDiagram-v2
    [*] --> QUEUED : "รับทั้งชุดตาม G1-G3 และ G6"
    QUEUED --> PROCESSING : "หยิบตาม G4 และเพิ่ม attempts"
    PROCESSING --> QUEUED : "ล้มเหลวครั้งที่ 1 หรือ 2 (HTTP/timeout/JSON) คง seq เดิม"
    PROCESSING --> ERROR : "ล้มเหลวครั้งที่ 3 เก็บ answer เป็น null"
    PROCESSING --> INVALID : "R4: L < 3 หรือ label นอก {pos,neu,neg,q} (G7 สูงสุด)"
    PROCESSING --> ALERT : "R1: L >= 3 และ label=neg และ conf_pct >= 80"
    PROCESSING --> WARN : "R1 (neg < 80) หรือ R2 (q) หรือ R3 (pos/neu < 50)"
    PROCESSING --> OK : "R3: L >= 3 และ label ใน {pos,neu} และ conf_pct >= 50"
    WARN --> OK : "ตัวอย่าง G8: reviewer1 แก้ผลพร้อมเหตุผล >= 10 ตัวอักษร"
    ALERT --> WARN : "ตัวอย่าง G8: reviewer1 แก้ผลพร้อมเหตุผล >= 10 ตัวอักษร"
    note right of OK : "รายงานใช้สถานะล่าสุดและเก็บผลแรกใน data-original-status"
```

---

## 2. API Contract ระหว่าง Dispatcher ↔ NGINX ↔ vLLM

ฝั่ง Dispatcher เรียก NGINX ด้วยมาตรฐาน OpenAI Chat Completions API ของ vLLM ชุดเดียวกันทั้งโหมด GPU (`AI_MODE=gpu`) และโหมดจำลอง (`AI_MODE=mock`)

### 2.1 Endpoints ที่ NGINX เปิดบนพอร์ต `8080`

| Method & Path | การยืนยันตัวตน | หน้าที่ |
|---|---|---|
| `POST /v1/chat/completions` | ต้องมี `Authorization: Bearer <AI_API_KEY>` (ไม่มี/ผิด → `401`) | ส่งข้อความลูกค้า 1 ข้อความเพื่อรับ JSON `{"label": "..."}` + `logprobs` |
| `GET /v1/models` | ต้องมี `Authorization: Bearer <AI_API_KEY>` | ตรวจความพร้อมของ upstream vLLM / mock-ai |
| `GET /lb-health` | ต้องมี `Authorization: Bearer <AI_API_KEY>` | ตรวจว่า NGINX ทำงานอยู่ (`200 {"status":"ok"}`) |

### 2.2 Request Contract (`POST /v1/chat/completions`)

**Headers:**
- `Content-Type: application/json`
- `Authorization: Bearer <AI_API_KEY>`
- `X-Item-Id: <uuid>` (สำหรับติดตามตัวรายการในโหมดจำลอง เช่น นับจำนวนครั้งของ `fail2`; vLLM เพิกเฉยอย่างปลอดภัย)
- `X-Item-Attempt: <1|2|3>` (จำนวนครั้งปัจจุบันสำหรับการทดสอบ `fail2`)

**JSON Body (ใช้ system prompt และพารามิเตอร์เดียวกันทั้ง Baseline, Trained, และ Serving):**
```json
{
  "model": "<AI_MODEL เช่น voc-trained หรือ Qwen/Qwen3-4B-Instruct-2507>",
  "temperature": 0,
  "max_tokens": 16,
  "logprobs": true,
  "top_logprobs": 1,
  "messages": [
    {
      "role": "system",
      "content": "คุณคือผู้เชี่ยวชาญแยกอารมณ์ข้อความลูกค้าภาษาไทย ตอบเป็น JSON 1 ก้อนเท่านั้น ห้ามมีข้อความอื่น รูปแบบ: {\"label\":\"pos|neu|neg|q\"}"
    },
    {
      "role": "user",
      "content": "<ข้อความลูกค้าที่ส่งเข้าประมวลผล>"
    }
  ]
}
```
> **หมายเหตุโหมดจำลอง (`AI_MODE=mock`):** Dispatcher ส่ง `raw_text` (รวมส่วนนำ `[[<label>:<conf_pct>]] ` หากมี) ใน `messages[1].content` เพื่อให้ `mock-ai-0`/`mock-ai-1` สร้างคำตอบ JSON และ `logprobs` จำลองที่ให้ค่า `conf_pct` ตรงตามส่วนนำ

### 2.3 Response Contract จาก NGINX

**Response Headers (NGINX แนบทุกคำขอด้วย `always`):**
- `X-Request-Id`: ค่า `$request_id` ความยาว 32 ตัวอักษรฐาน 16 ที่ NGINX สร้าง
- `X-Upstream`: ค่า `$upstream_addr` (โหมด GPU: `127.0.0.1:8001` หรือ `127.0.0.1:8002`; โหมดจำลอง: ที่อยู่ของ `mock-ai-0` หรือ `mock-ai-1`)

**Response Body (HTTP 200):**
```json
{
  "id": "chatcmpl-...",
  "model": "voc-trained",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "{\"label\":\"neg\"}"
      },
      "logprobs": {
        "content": [
          { "token": "{\"label\":\"", "logprob": -0.0001 },
          { "token": "neg", "logprob": -0.0725 },
          { "token": "\"}", "logprob": -0.0002 }
        ]
      }
    }
  ],
  "usage": { "prompt_tokens": 92, "completion_tokens": 6, "total_tokens": 98 }
}
```

### 2.4 การแปลงคำตอบและการคำนวณ `conf_pct` จาก `logprobs`

1. อ่านข้อความจาก `choices[0].message.content` และแปลงด้วย `JSON.parse` ต้องได้ JSON object ที่มีช่อง `label` เป็น string (หากแปลง JSON ไม่ได้ หรือไม่มี `label` เป็น string → `answer = null` เข้าสู่การลองซ้ำ G5)
2. ทำความสะอาดค่า `label`: `normalizedLabel = rawLabel.trim().toLowerCase()`
   - **สำคัญสำหรับ VoiceOfCustomer:** หาก `normalizedLabel` ไม่ใช่หนึ่งใน `{"pos", "neu", "neg", "q"}` (เช่น `"xx"`) **ไม่ถือเป็น G5 error** แต่ให้เก็บค่า `label` ตามจริงใน `answer` และส่งเข้ากติกา **R4 → `INVALID`**
3. **การคำนวณความมั่นใจจาก `logprobs` เท่านั้น (ห้ามให้โมเดลพิมพ์ตัวเลขความมั่นใจเอง):**
   - ต่อสตริง `token` จาก `choices[0].logprobs.content` ทีละตัวพร้อมบันทึกช่วง offset `[start, end)`
   - หาช่วง `[valStart, valEnd)` ของค่าใน `"label": "<value>"` (ไม่รวมเครื่องหมายคำพูด)
   - คัดเลือกทุก token ที่ซ้อนทับภายใน `[valStart, valEnd)` เก็บลง `raw.logprobs = [{token, logprob}, ...]` (หากไม่มี `logprobs` ให้ถือว่าคำตอบผิดรูปแบบ → `answer = null`, เข้า G5)
   - คำนวณ `conf = Math.exp(sum(logprob))` และ `conf_pct = Math.max(0, Math.min(100, Math.floor(conf * 100)))` (จำนวนเต็ม `0–100`)
4. **ความยาวข้อความ `L`**: `L = Array.from(clean_text).length` (จำนวน Unicode code point หลังตัดช่องว่างหัวท้าย และไม่นับส่วนนำ mock `[[<label>:<conf_pct>]] `)

### 2.5 การตั้งค่า vLLM และ NGINX (แทร็ก B)

- **พอร์ต upstream โหมด GPU (ตายตัวตามแทร็ก B):**
  - GPU 0 (`CUDA_VISIBLE_DEVICES=0`): vLLM replica ที่ `127.0.0.1:8001`
  - GPU 1 (`CUDA_VISIBLE_DEVICES=1`): vLLM replica ที่ `127.0.0.1:8002`
  - พารามิเตอร์เริ่มต้น vLLM: `--max-num-seqs 256 --gpu-memory-utilization 0.90 --enable-lora --lora-modules voc-trained=<path_to_adapter>` (เสิร์ฟทั้ง Baseline และ Trained ผ่านช่อง `model` โดยไม่ต้องรีสตาร์ต)
- **การตั้งค่า NGINX พอร์ต `8080`:**
  - `upstream`: `least_conn`, `server 127.0.0.1:8001 max_fails=1 fail_timeout=30s;`, `server 127.0.0.1:8002 max_fails=1 fail_timeout=30s;`
  - Streaming & Failover: `proxy_buffering off;`, `proxy_http_version 1.1;`, `proxy_connect_timeout 2s;`, `proxy_read_timeout 60s;`, `proxy_next_upstream error timeout http_502 http_503 http_504 non_idempotent;`
  - Authentication: ตรวจ `$http_authorization = "Bearer <AI_API_KEY>"` หากไม่ตรงตอบ `401`
- **รูปแบบล็อก NGINX (ใช้เหมือนกันทั้งโหมด GPU และโหมดจำลอง):**

```nginx
log_format hw '$request_id|$msec|$upstream_addr|$upstream_response_time|$request_time|$status|$request_method|$uri|hw-15b-<nonce6>';
access_log /root/hw/results/serving/nginx_access.log hw;   # โหมดจำลอง mount ที่ hw/app/logs/nginx_access.log
error_log  /root/hw/results/serving/nginx_error.log warn;
add_header X-Request-Id $request_id always;
add_header X-Upstream   $upstream_addr always;
```

---

## 3. การออกแบบ Outbox และ Dispatcher สำหรับ G3, G4, G5, G6

### 3.1 การรับชุดข้อความแบบ Atomic (G1, G2, G3, G6)

เมื่อ `POST /api/batches` ได้รับคำขอจาก `staff1` (`U1`) หรือ `staff2` (`U2`):
1. **ตรวจความถูกต้องเบื้องต้น (ก่อนเปิดธุรกรรมฐานข้อมูล):**
   - แยกข้อความจาก `submit-text` ตามบรรทัด (`\r\n` หรือ `\n`) โดย **ไม่ลบ** บรรทัดว่างที่แทรกกลางหรือหัวท้าย (ยกเว้นกรณีทั้งช่องว่างไม่มีข้อความเลย = 0 รายการ)
   - **G1**: จำนวนบรรทัด `n` ต้องอยู่ในช่วง `1..30` (หาก `0` หรือ `> 30` → HTTP `422` ปฏิเสธทั้งชุด)
   - **G2**: สำหรับทุกบรรทัด:
     - หากอยู่ในโหมดจำลอง (`AI_MODE=mock`) และขึ้นต้นด้วย `^\[\[([^\]:]+):(\d+)\]\] ` ให้แยกส่วนนำออกก่อนคำนวณ `clean_text = rest.trim()` (ถ้าไม่มีส่วนนำ `clean_text = line.trim()`)
     - นับ `L = Array.from(clean_text).length` (Unicode code point รวมสระและวรรณยุกต์ไทย)
     - หากบรรทัดใดมี `L === 0` (บรรทัดว่าง) หรือ `L > 500` → HTTP `422` ปฏิเสธทั้งชุด ไม่บันทึกแถวใด
   - **G3**: หาก `urgent = true` จำนวนข้อความ `n` ต้อง `<= 5` (หาก `> 5` → HTTP `422` ปฏิเสธทั้งชุด) *(ใน `BUG_MODE=1` BUG-03 เปลี่ยนเป็น `< 5` ทำให้ขนาด 5 ถูกปฏิเสธ)*
2. **เปิดธุรกรรม PostgreSQL (`BEGIN`) เพื่อตรวจ G6 และเขียน Outbox แบบ Atomic:**
   - `LOCK TABLE batches, items IN SHARE ROW EXCLUSIVE MODE` เพื่อป้องกัน race condition เมื่อส่งชุดพร้อมกัน
   - **G6 (เฉพาะชุดปกติ `urgent = false`)**:
     - คำนวณ `P = SELECT count(*) FROM items WHERE urgent = false AND status IN ('QUEUED', 'PROCESSING')`
     - หาก `P + n > 200`: คำนวณ `retryAfter = Math.max(60, Math.ceil((P + n - 200) / 8) * 60)` → `ROLLBACK` → ตอบ HTTP `429` พร้อม header `Retry-After: <retryAfter>` และข้อความแจ้งเตือนใน `submit-error`
     - ชุดด่วน (`urgent = true`) **ไม่ถูกนับใน `P` และไม่ถูกปฏิเสธด้วย G6**
   - ผ่านทุกเงื่อนไข → `INSERT INTO batches` + `INSERT INTO items` (สถานะ `QUEUED`, `attempts = 0`, `dispatch_seq = NULL`, `item_index = 1..n`, `enqueue_order` เพิ่มทีละ 1) → `COMMIT` → ตอบ HTTP `201`

### 3.2 การหยิบงานจาก Outbox ตามลำดับ 4 : 1 (G4)

Dispatcher ใช้ worker pool (4 concurrent HTTP workers เพื่อให้ชุด 30 ข้อความในโหมดจำลองเสร็จภายใน ~2 วินาที) โดยแยกขั้นตอน **Pick (Serialized ใน DB Transaction)** ออกจาก **Invoke AI (Concurrent HTTP)**:

1. เปิดธุรกรรมสั้นและรับ `pg_advisory_xact_lock(42002)` ทุก worker รวมถึง `POST /api/test/dispatcher` ใช้ lock เดียวกัน หาก `system_state['dispatcher_paused'] === 'true'` จบธุรกรรมทันทีโดยไม่หยิบงาน
2. คัดเลือก 1 แถวที่ `status = 'QUEUED'` ด้วย `FOR UPDATE SKIP LOCKED`:
   - หากมีแถวรอลองซ้ำ (`dispatch_seq IS NOT NULL`) ให้หยิบลองซ้ำก่อนตาม `dispatch_seq ASC` โดยไม่เปลี่ยน `dispatch_seq` และไม่นับเพิ่ม `urgent_streak`
   - สำหรับแถวที่ยังไม่เคยหยิบ (`dispatch_seq IS NULL`):
     - ตรวจว่ามีแถวปกติ (`urgent = false`) รออยู่หรือไม่ และอ่าน `urgent_streak` จาก `system_state`
     - ถ้ามีแถวปกติรออยู่ **และ** `urgent_streak >= 4` → เลือกแถวปกติที่ `enqueue_order ASC` แล้วตั้ง `urgent_streak = 0`
     - มิฉะนั้น → เลือกแถวด่วนที่ `enqueue_order ASC` แล้วเพิ่ม `urgent_streak = urgent_streak + 1` (หากไม่มีแถวด่วน จึงเลือกแถวปกติแล้วตั้ง `urgent_streak = 0`)
     - เมื่อไม่มีแถวปกติรออยู่เลย สามารถหยิบแถวด่วนต่อเนื่องได้ไม่จำกัดตาม FIFO
   - กำหนด `dispatch_seq`: เพิ่ม `system_state['last_dispatch_seq']` จาก 0 ทีละ 1 ในธุรกรรมเดียวกันแล้วบันทึกในแถว
   - อัปเดต `status = 'PROCESSING'` และ `attempts = attempts + 1` แล้ว `COMMIT`
3. ส่ง HTTP ไปยัง NGINX ทันที

### 3.3 การลองซ้ำสูงสุด 3 ครั้งและการอัปเดต Telemetry (G5)

- เรียก `POST ${AI_BASE_URL}/v1/chat/completions` ด้วย timeout **60 วินาที** (จบที่ 60 วินาทีรับผล, เกิน 60 วินาทีนับว่าล้มเหลว)
- อ่าน header `X-Request-Id` และ `X-Upstream` จากคำตอบ NGINX โดยตรง (ห้ามสร้างเอง)
- **กรณีสำเร็จ (HTTP 200 + แปลง JSON ที่มี `label` string + ดึง `logprobs` ได้):**
  - คำนวณ `conf_pct = floor(exp(sum(logprob)) * 100)`
  - ประเมินสถานะด้วยฟังก์ชัน `classifyItemStatus({ label, conf_pct, char_len })` ตามกติกา R1–R4 และ G7 (`INVALID > ALERT > WARN > OK`)
  - บันทึก `status`, `original_status = status`, `pred_label`, `conf_pct`, `raw_response`, `x_upstream`, `request_id`, `completed_at = now()`
  - อัปเดต `upstream_stats`: `response_count += 1`, `ok_count += 1`, `last_ok = true`, `last_response_at = now()`, `last_ok_at = now()`
- **กรณีล้มเหลว (HTTP ≠ 200, timeout > 60s, เครือข่ายล้ม, JSON แปลงไม่ได้, หรือไม่มี `logprobs`):**
  - อัปเดต `upstream_stats` (หากทราบ upstream): `err_count += 1`, `last_ok = false`, `last_err_at = now()` (หากมี HTTP response ให้นับ `response_count += 1` และ `last_response_at = now()`)
  - ถ้า `attempts < 3`: คืน `status = 'QUEUED'`, เก็บ `error_message` (คง `dispatch_seq` และ `attempts` เดิมเพื่อลองซ้ำ)
  - ถ้า `attempts >= 3`: ตั้ง `status = 'ERROR'`, `original_status = 'ERROR'`, `pred_label = NULL`, `conf_pct = NULL`, `raw_response = ...`, `x_upstream`, `request_id`, `completed_at = now()` และหยุดไม่ส่งครั้งที่ 4

### 3.4 นิยามสถานะ `up` / `down` บนหน้า `/telemetry`

- แสดง `upstream-row` 1 แถวต่อ upstream ที่ตั้งค่าไว้ (เริ่มต้น `data-count = "0"`)
- `data-state = "down"` เมื่อคำขอล่าสุดที่ส่งไป upstream นี้ล้มเหลว (`last_ok = false`) **หรือ** ไม่มีคำตอบจาก upstream นี้ภายใน 30 วินาทีล่าสุดขณะที่ upstream อื่นมีคำตอบในช่วง 30 วินาทีล่าสุด; กรณีอื่นเป็น `"up"`

---

## 4. ข้อกำหนดของเว็บเพื่อการตรวจ (ครบ 5 ส่วน)

### ส่วนที่ 1 · การเปิดระบบ

```bash
cd hw/app
cp .env.example .env
docker compose up -d --build
```

- หลังคำสั่งที่ 3 จบ `GET http://127.0.0.1:3430/api/health` ต้องตอบ HTTP `200` พร้อม `{"status":"ok"}` ภายใน **600 วินาที** โดยไม่ต้องแก้ไฟล์ใด
- ค่าใน `.env.example` เป็นโหมดจำลอง: `AI_MODE=mock` · `ENABLE_TEST_API=1` · `TEST_KEY=hw-test-key` · `BUG_MODE=0` · `MOCK_DELAY_MS=200` · `STUDENT_TAG=hw-15b-<nonce6>`
- ชื่อ service ใน `docker-compose.yml` ต้องใช้ชื่อตายตัว: `web` · `db` · `nginx` · `mock-ai-0` · `mock-ai-1`
- NGINX ของโหมดจำลองใช้ `least_conn` + Failover และ `log_format hw` เขียนล็อกที่ `hw/app/logs/nginx_access.log` (mount ออกมานอก container)
- ชุดขนาด 30 ข้อความต้องได้สถานะสุดท้ายครบภายใน **60 วินาที**

### ส่วนที่ 2 · บัญชีทดสอบ

รหัสผ่านของทุกบัญชีคือ `Hw-test-pass` (ใช้ได้เฉพาะโหมดจำลอง)

| ชื่อผู้ใช้ | บทบาทในโจทย์กลาง | บทบาทใน VoiceOfCustomer | หน่วยงาน |
|---|---|---|---|
| `staff1` | ผู้ส่งงาน | เจ้าหน้าที่ทีม Facebook | `U1` |
| `staff2` | ผู้ส่งงาน | เจ้าหน้าที่ทีม LINE | `U2` |
| `reviewer1` | ผู้ตรวจทาน | หัวหน้าทีมดูแลลูกค้า | ทุกหน่วยงาน |
| `admin1` | ผู้ดูแลระบบ | เจ้าหน้าที่ไอทีของแบรนด์ | — |

### ส่วนที่ 3 · ตัวประมวลผลจำลองและ API สำหรับทดสอบ

- `mock-ai-0` และ `mock-ai-1` ใช้ API contract `/v1/chat/completions` เดียวกับฝั่ง GPU และหน่วงเวลา `MOCK_DELAY_MS` มิลลิวินาทีต่อรายการ
- รูปแบบข้อความนำหน้าของ VoiceOfCustomer:
  - ข้อความที่ขึ้นต้นด้วย `[[<label>:<conf_pct>]] ` (ตามด้วยช่องว่าง 1 ตัวและข้อความ) เช่น `[[neg:85]] ส่งของช้ามาก` → ตอบ `{"label":"neg"}` พร้อม `logprobs` ที่คำนวณ `floor(exp(sum(logprob)) * 100)` ได้เท่ากับ `85` พอดี
  - ข้อความที่ไม่มีส่วนนำ → ค่าตั้งต้น `label = "neu"`, `conf_pct = 90`
  - ส่วนนำและช่องว่างที่ตามมา **ไม่นับ** ใน `L` และไม่นับในเพดาน 500 ตัวอักษร
  - ข้อความที่มีคำว่า `poison` → mock ตอบ HTTP `500` ทุกครั้ง
  - ข้อความที่มีคำว่า `fail2` → mock ตอบ HTTP `500` ใน 2 ครั้งแรกของรายการนั้น (ตรวจจาก `X-Item-Attempt` / `X-Item-Id`) แล้วตอบปกติในครั้งที่ 3 (ใช้ทดสอบ G5)
- API ทดสอบ (เปิดเมื่อ `ENABLE_TEST_API=1` และต้องมี header `X-Test-Key: hw-test-key`):

| API | ผล |
|---|---|
| `POST /api/test/reset` | ล้างรายการ ผล สถิติ upstream และรายงานทั้งหมด คงบัญชีผู้ใช้ · ตั้ง Dispatcher เป็นทำงาน · ตั้งเลข `data-seq` และ `urgent_streak` กลับเป็น 0 |
| `POST /api/test/dispatcher` | รับ body `{"paused": true}` หรือ `{"paused": false}` เพื่อหยุดหรือเปิด Dispatcher (ใช้ทดสอบ G4 และ G6) |

### ส่วนที่ 4 · หน้าเว็บ, `data-testid` และ `data-*`

| หน้า | เส้นทาง | `data-testid` ที่ต้องมี |
|---|---|---|
| เข้าสู่ระบบ | `/login` | `login-username` · `login-password` · `login-submit` · `login-error` |
| ส่งงาน | `/submit` | `submit-text` (`textarea` 1 บรรทัดต่อ 1 ข้อความ · ไม่ใช้ `submit-files`) · `submit-urgent` (checkbox) · `submit-send` · `submit-error` |
| ผล | `/results` | `result-row` (1 แถวต่อ 1 ข้อความ) · ในแถวมีปุ่ม `override-open` (เห็นเฉพาะ `reviewer1`) |
| แก้ผล | กล่องโต้ตอบ | `override-status` (select) · `override-reason` · `override-submit` · `override-error` |
| รายงานรายวัน | `/report` | `report-date` (input type=date) · `report-row` (1 แถวต่อ 1 ทีม) · `report-export-csv` |
| สถานะระบบ | `/telemetry` | `telemetry-pending` (จำนวนรายการปกติที่ `QUEUED` + `PROCESSING`) · `upstream-row` (1 แถวต่อ 1 upstream) |
| ทุกหน้า | — | `build-stamp` ท้ายหน้า แสดง `STUDENT_TAG` · `AI_MODE` · รหัส commit แบบสั้น · เวลา UTC ของเซิร์ฟเวอร์ (โหมด GPU แสดง instance id ของ Vast.ai ด้วย) |

| องค์ประกอบ | แอตทริบิวต์ `data-*` ที่ต้องมี |
|---|---|
| `result-row` | `data-item` (ลำดับของข้อความในชุด เริ่มที่ `1`) · `data-unit` (`U1`/`U2`) · `data-urgent` (`true`/`false`) · `data-status` · `data-original-status` · `data-seq` (เลขลำดับที่ Dispatcher หยิบครั้งแรก เริ่มที่ 1 เพิ่มทีละ 1 ทั้งระบบ · ว่างเมื่อยังไม่ถูกหยิบ) · `data-attempts` (`0`–`3`) · `data-upstream` · `data-request-id` |
| `report-row` | `data-unit` · `data-ok-rate` (เช่น `90.0` หรือ `NA`) · `data-alert` (`red`/`none`) · `data-total` · `data-n-ok` · `data-n-warn` · `data-n-alert` · `data-n-invalid` · `data-n-error` |
| `upstream-row` | `data-upstream` (ค่าเดียวกับ `X-Upstream`) · `data-state` (`up` หรือ `down`) · `data-count` (จำนวนคำตอบที่ได้จาก upstream นี้ตั้งแต่ reset) |

- หน้า `/results` แสดงทุกรายการที่ผู้ใช้มีสิทธิ์เห็นในหน้าเดียว **ไม่แบ่งหน้า** (อย่างน้อย 300 แถว) เรียงรายการใหม่อยู่บน
- หน้า `/report` เปิดมาเป็นวันปัจจุบันตามเวลา `Asia/Bangkok` · `total = ok + warn + alert + invalid + error`
- คำขอที่ถูกปฏิเสธต้องแสดงข้อความใน `submit-error` หรือ `override-error` และ **ไม่บันทึกรายการใดในชุดนั้น** · การปฏิเสธตาม G6 ต้องตอบ HTTP `429` พร้อม `Retry-After`
- ผู้ใช้ที่ไม่มีสิทธิ์เข้าหน้าใดต้องถูกพากลับ `/login` หรือได้รหัส HTTP `403`

### ส่วนที่ 5 · สิ่งที่ชุดทดสอบของผู้สอนตรวจ (ตาราง V1–V17 · 22 คะแนน · K14)

| รหัส | ทดสอบอะไร | กติกา | คะแนน |
|---|---|---|---|
| **V1** | เปิดระบบได้ · `/api/health` · ล็อกอินครบ 4 บัญชี · รหัสผิดเข้าไม่ได้ · รายการปกติได้ `OK` | — | 1 |
| **V2** | กติกา R1 ที่ค่าขอบ 3 จุด (`[[neg:79]]` · `[[neg:80]]` · `[[neg:81]]`) | R1 | 2 |
| **V3** | กติกา R2 (`[[q:10]]` · `[[q:99]]`) | R2 | 2 |
| **V4** | กติกา R3 ที่ค่าขอบ 3 จุด (`pos` และ `neu` ที่ `49` · `50` · `51`) | R3 | 2 |
| **V5** | กติกา R4 ที่ค่าขอบ 3 จุด (`ดี` L=2 · `ดีๆ` L=3 · `ดีนะ` L=4 และ `[[xx:90]]`) | R4 | 2 |
| **V6** | รายการที่เข้าหลายเงื่อนไขได้สถานะตามลำดับความสำคัญ (เช่น `[[neg:95]] แย` → `INVALID`) | G7 | 1 |
| **V7** | ขนาดชุด 30 และ 31 · ความยาวข้อความ 500 และ 501 · บรรทัดว่าง | G1 · G2 | 1 |
| **V8** | ชุดด่วน 5 รายการรับ · 6 รายการปฏิเสธ · `data-urgent` ถูก | G3 | 1 |
| **V9** | หยุด Dispatcher → ส่งปกติ 10 และด่วน 5 + 5 → เปิด → ตรวจ `data-seq` ว่าไม่มีด่วนติดกันเกิน 4 ขณะมีปกติรอ และด่วนทุกรายการถูกหยิบก่อนปกติรายการที่ 3 | G4 | 1 |
| **V10** | `fail2` ได้ผลปกติ `data-attempts` = 3 · `poison` ได้ `ERROR` `data-attempts` = 3 · รายการอื่นในชุดได้ผลครบ | G5 | 1 |
| **V11** | หยุด Dispatcher → ค้าง 200 รับ · รายการที่ 201 ได้ 429 + `Retry-After: 60` · ชุดด่วนยังรับ | G6 | 1 |
| **V12** | การแก้ผล: สิทธิ์ · เหตุผล 9 · 10 · 11 ตัวอักษร · สถานะเดิมยังอยู่ | G8 | 1 |
| **V13** | อัตราปกติและสีแดงที่ค่าขอบ 3 จุด (`59.9`/`60.0`/`60.1`) · ไม่นับ `INVALID` · เปลี่ยนตามการแก้ผล (1) · ไฟล์ CSV คอลัมน์ถูกและตัวเลขตรงกับ `report-row` (1) | G9 · G10 · G11 | 2 |
| **V14** | `staff2` ไม่เห็นรายการของ `U1` · `admin1` ส่งงานและแก้ผลไม่ได้ · `staff1` เปิด `/telemetry` ไม่ได้ | G12 | 1 |
| **V15** | ส่ง 30 รายการ → `upstream-row` 2 แถว `data-count` > 0 ทั้งคู่ และ `nginx_access.log` มี upstream 2 ที่อยู่ | — | 1 |
| **V16** | `docker compose stop mock-ai-1` → รอ 10 วินาที → ส่ง 20 รายการ → ได้สถานะสุดท้ายที่ไม่ใช่ `ERROR` ครบ 20 | — | 1 |
| **V17** | เปิดเว็บด้วย `BUG_MODE=1` แล้วชุดทดสอบของผู้สอนไม่ผ่านอย่างน้อย 3 กติกา (ในกลุ่ม R1–R4 และ G3–G6) | — | 1 |

> **เกณฑ์การให้คะแนนหมวด V:** V2–V5 ถูกครบ 3 จุดได้ 2 · ผิด 1 จุดได้ 1 · ผิดตั้งแต่ 2 จุดได้ 0 · V13 ได้ส่วนละ 1 ตามวงเล็บในแถว · ข้ออื่นได้คะแนนเมื่อผ่านทุกเงื่อนไขในแถว ไม่ผ่านเงื่อนไขใดได้ 0
