# System Design · แทร็ก B ข้อ 2 · VoiceOfCustomer

> **อ้างอิง:** `HOMEWORK-README.md` (ระบบที่ต้องสร้าง · กติกากลาง · รูปแบบล็อก NGINX · การวัด Serving · ข้อกำหนดของเว็บเพื่อการตรวจ) · `PROBLEM.md` ข้อ 2 · `PLATFORM.md` (Modal `A10G:2`) · [REQUIREMENTS.md](REQUIREMENTS.md) (FR-01…FR-20 · BR-G1…G12 · BR-R1…R4 · NFR-01…NFR-11 · ASM-01…ASM-10) · [TEST-DATA.md](TEST-DATA.md)
> **ค่าประจำข้อ:** เลขผู้สอบ `15` · แทร็ก B · ป้ายเครื่อง `STUDENT_TAG = hw-15b-msa8j5` · nonce `msa8j5xlvo2p` · docker compose project `id15-track-b`
> **โมเดล:** `Qwen/Qwen3-4B-Instruct-2507` + LoRA/QLoRA (adapter ชื่อ `voc-lora`) · vLLM 1 replica ต่อ GPU · upstream `127.0.0.1:8001` (GPU 0) และ `127.0.0.1:8002` (GPU 1)
> **ผู้ใช้เอกสารนี้:** B05 (backend · outbox · dispatcher · rules) · B06 (หน้าเว็บ · `data-testid`) · B07 (NGINX · mock-ai · docker compose) · B09/B10 (serve · loadgen · Modal) · B11–B14 (ทดสอบ)

สารบัญ: [1. แผนภาพ 4 ภาพ](#1-แผนภาพ-mermaid-4-ภาพ) · [2. API contract Dispatcher ↔ NGINX](#2-api-contract-ระหว่าง-dispatcher--nginx) · [3. Outbox และ Dispatcher (G3–G6)](#3-การออกแบบ-outbox-และ-dispatcher-g3--g4--g5--g6) · [4. ข้อกำหนดของเว็บเพื่อการตรวจ (5 ส่วน)](#4-ข้อกำหนดของเว็บเพื่อการตรวจ-ครบ-5-ส่วน) · [5. API ของเว็บ](#5-api-ของเว็บ-เครื่องเรา) · [6. ค่าตั้งค่า](#6-ค่าตั้งค่า-env) · [7. โครงไฟล์และเจ้าของ](#7-โครงไฟล์และบล็อกที่รับผิดชอบ) · [8. Traceability](#8-traceability-requirement--design)

---

## 1. แผนภาพ Mermaid 4 ภาพ

### 1.1 Architecture (ระบบ 2 ฝั่ง · ไม่มีโบรกเกอร์ข้อความ)

ฝั่ง **เครื่องเรา** เก็บข้อมูล คิว (Outbox ในตาราง `items`) และกติกาทั้งหมด · ฝั่ง **เครื่องที่เช่า** (Modal container เดียว `A10G:2`) คืนเฉพาะผลของโมเดล · Dispatcher เป็นฝ่ายเรียก NGINX เสมอ (เครื่องที่เช่าเรียกกลับไม่ได้) · โหมดจำลองใช้ NGINX config และรูปแบบล็อกเดียวกัน แต่ upstream เป็น `mock-ai-0` และ `mock-ai-1`

```mermaid
flowchart LR
    subgraph LOCAL["เครื่องเรา · docker compose project id15-track-b"]
        direction TB
        B["เบราว์เซอร์<br/>staff1 U1 · staff2 U2<br/>reviewer1 · admin1"]
        subgraph WEBC["service web · Next.js · พอร์ต 3430<br/>host WEB_PORT · บนเครื่องเราใช้ 3432"]
            UI["หน้าเว็บ<br/>/login /submit /results<br/>/report /telemetry"]
            API["API routes<br/>ตรวจสิทธิ์ G12 · ตรวจชุด G1 G2 G3 G6<br/>แก้ผล G8 · รายงาน G9 G10 G11"]
            RULES["lib/rules.ts<br/>R1-R4 + G7 · ชุดเดียวทั้ง 2 โหมด<br/>BUG_MODE"]
            DISP["Dispatcher worker<br/>ในโปรเซสเดียวกับเว็บ<br/>G4 ด่วน 4 ต่อปกติ 1 · G5 ลองซ้ำ 3 ครั้ง"]
        end
        DB[("service db · PostgreSQL 16<br/>users · batches · items = Outbox<br/>overrides · ai_calls · upstream_stats<br/>dispatcher_state")]
        subgraph MOCK["AI_MODE=mock"]
            NGM["service nginx · NGINX 1.27 :8080<br/>Bearer key · least_conn · passive failover<br/>log_format hw → logs/nginx_access.log"]
            M0["service mock-ai-0 :8001<br/>กลุ่ม GPU 0"]
            M1["service mock-ai-1 :8002<br/>กลุ่ม GPU 1"]
        end
    end
    subgraph GPU["เครื่องที่เช่า · Modal function gpu A10G:2 · container เดียวตลอดงาน"]
        direction TB
        TUN["Modal tunnel https<br/>→ พอร์ต 8080 พอร์ตเดียวที่เปิดออก"]
        NGG["NGINX 1.27 :8080<br/>Bearer key · least_conn · proxy_buffering off<br/>max_fails=1 fail_timeout=30s"]
        V0["vLLM replica 127.0.0.1:8001<br/>CUDA_VISIBLE_DEVICES=0<br/>Qwen3-4B-Instruct-2507 + voc-lora"]
        V1["vLLM replica 127.0.0.1:8002<br/>CUDA_VISIBLE_DEVICES=1<br/>Qwen3-4B-Instruct-2507 + voc-lora"]
        REC["recorder.py · heartbeat<br/>→ branch evidence-live"]
    end
    B -->|HTTP cookie session| UI
    UI --> API
    API --> RULES
    API <-->|SQL transaction + advisory lock| DB
    DISP <-->|FOR UPDATE SKIP LOCKED| DB
    DISP --> RULES
    DISP -->|"mock: POST http://nginx:8080/v1/chat/completions<br/>Authorization Bearer AI_API_KEY"| NGM
    NGM -->|least_conn| M0
    NGM -->|least_conn| M1
    DISP -->|"gpu: POST AI_BASE_URL/v1/chat/completions<br/>Authorization Bearer AI_API_KEY"| TUN
    TUN --> NGG
    NGG -->|least_conn| V0
    NGG -->|least_conn| V1
```

| ส่วน | อยู่ที่ | ทำอะไร | requirement |
|---|---|---|---|
| `web` (Next.js 15 · Node 22) | เครื่องเรา · container พอร์ต `3430` · host `${WEB_PORT:-3430}` (บนเครื่องเราตั้ง `WEB_PORT=3432`) | หน้าเว็บทั้งหมด · API · ตรวจสิทธิ์ · ตรวจชุด · **แปลงผลของโมเดลเป็นสถานะ** · รายงาน · `/telemetry` · มี Dispatcher worker วิ่งในโปรเซสเดียวกัน (เริ่มจาก `instrumentation.ts`) | FR-01…FR-18 |
| `db` (PostgreSQL 16) | เครื่องเรา (ไม่เปิดพอร์ตออก host) | บัญชี · รายการ · ผลของโมเดล · สถานะ · ประวัติการแก้ผล · **Outbox** | FR-04 · FR-05 |
| Dispatcher | ใน `web` | หยิบจาก Outbox ตาม G4 → HTTP ไป NGINX พร้อม `Authorization: Bearer <AI_API_KEY>` → บันทึกผล · ลองซ้ำตาม G5 | FR-05 · FR-06 |
| `nginx` (1.27) | เครื่องเรา (mock) / Modal container (gpu) · พอร์ต `8080` | ตรวจ key · `least_conn` · passive failover · ใส่ `X-Upstream` `X-Request-Id` · ล็อก `hw` | FR-16 |
| `mock-ai-0` · `mock-ai-1` | เครื่องเรา · พอร์ต `8001` · `8002` | ตอบด้วย API contract เดียวกับ vLLM (ข้อ 2) จากส่วนนำ `[[label:conf]]` | FR-15 |
| vLLM × 2 | Modal container · `127.0.0.1:8001` / `8002` | โมเดลตั้งต้น + `--lora-modules voc-lora=<adapter>` · Baseline เรียกด้วย `model` = ชื่อโมเดลตั้งต้น | FR-19 · NFR-01…06 |

### 1.2 ER Diagram (PostgreSQL)

```mermaid
erDiagram
    USERS ||--o{ BATCHES : "ส่ง"
    BATCHES ||--|{ ITEMS : "มี 1 ถึง 30 รายการ"
    ITEMS ||--o{ AI_CALLS : "ถูกส่งไม่เกิน 3 ครั้ง"
    ITEMS ||--o{ OVERRIDES : "ถูกแก้ผล"
    USERS ||--o{ OVERRIDES : "เป็นผู้แก้"
    UPSTREAM_STATS ||--o{ AI_CALLS : "ตอบคำขอ"

    USERS {
        bigint id PK
        text username UK "staff1 staff2 reviewer1 admin1"
        text password_hash "bcrypt ของ Hw-test-pass"
        text role "submitter reviewer admin"
        text unit "U1 หรือ U2 · null สำหรับ reviewer และ admin"
    }
    BATCHES {
        bigint id PK
        bigint created_by FK
        text unit "U1 U2"
        boolean urgent
        int item_count "1 ถึง 30 · ด่วนไม่เกิน 5"
        timestamptz received_at
    }
    ITEMS {
        bigint id PK "ลำดับรับเข้า FIFO"
        bigint batch_id FK
        text unit "สำเนาจาก batch ใช้กรองสิทธิ์"
        boolean urgent "data-urgent"
        int item_no "data-item เริ่มที่ 1"
        text text "บรรทัดตามที่วาง"
        int char_len "L หลังตัดส่วนนำ"
        text status "QUEUED PROCESSING OK WARN ALERT INVALID ERROR"
        text original_status "สถานะแรกที่ระบบคิด"
        int seq "data-seq เลขหยิบครั้งแรก"
        smallint attempts "0 ถึง 3"
        timestamptz next_attempt_at "เวลาที่ลองซ้ำได้"
        timestamptz received_at "ใช้หาวันตาม Asia Bangkok"
        timestamptz picked_at "เวลาเริ่มส่งครั้งล่าสุด"
        timestamptz completed_at
        text label "answer.label"
        smallint conf_pct "answer.conf_pct 0 ถึง 100"
        jsonb raw "text logprobs completion_tokens"
        text x_upstream "X-Upstream ล่าสุด"
        text request_id "X-Request-Id ล่าสุด"
        text last_error
    }
    AI_CALLS {
        bigint id PK
        bigint item_id FK
        smallint attempt "1 ถึง 3"
        int epoch "รุ่นข้อมูลหลัง reset"
        text request_id "32 hex จาก NGINX"
        text x_upstream "ค่าดิบของ header"
        int http_status "0 เมื่อต่อไม่ได้หรือ timeout"
        timestamptz t_send
        timestamptz t_recv
        boolean ok
        text error
    }
    OVERRIDES {
        bigint id PK
        bigint item_id FK
        text from_status
        text to_status "OK WARN ALERT INVALID"
        text reason "อย่างน้อย 10 ตัวอักษร"
        bigint by_user FK
        timestamptz at
    }
    UPSTREAM_STATS {
        text upstream PK "ค่าเดียวกับ X-Upstream เช่น 127.0.0.1:8001"
        int response_count "data-count"
        text last_result "ok หรือ fail"
        timestamptz last_attempt_at
        timestamptz last_response_at
    }
    DISPATCHER_STATE {
        smallint id PK "แถวเดียว id 1"
        boolean paused
        int seq_counter "reset เป็น 0"
        int urgent_streak "ด่วนติดกัน"
        int epoch "เพิ่มทุกครั้งที่ reset"
    }
```

ดัชนีและข้อจำกัดที่ต้องมี (migration `app/web/db/schema.sql` · B05)

| ตาราง | ดัชนี / constraint | ใช้กับ |
|---|---|---|
| `items` | `CHECK (status IN ('QUEUED','PROCESSING','OK','WARN','ALERT','INVALID','ERROR'))` · `CHECK (attempts BETWEEN 0 AND 3)` · `UNIQUE (seq)` | G5 · G4 |
| `items` | `idx_items_queue (status, urgent, id) WHERE status = 'QUEUED'` | การหยิบ G4 |
| `items` | `idx_items_pending_normal (urgent, status)` | นับ P ของ G6 และ `telemetry-pending` |
| `items` | `idx_items_unit_day (unit, received_at)` | `/results` · `/report` |
| `overrides` | เพิ่มต่อท้ายเท่านั้น (ไม่มี UPDATE/DELETE ในโค้ด ยกเว้น `/api/test/reset`) | G8 |
| `dispatcher_state` | `CHECK (id = 1)` · แถวเดียวสร้างตอน migrate | G4 · reset |

### 1.3 Sequence (ชุด 1 ชุด ตั้งแต่ส่งจนดูผล แก้ผล และรายงาน)

```mermaid
sequenceDiagram
    autonumber
    actor S as staff1 ทีม Facebook U1
    participant W as web API และหน้าเว็บ
    participant DB as PostgreSQL Outbox
    participant D as Dispatcher ใน web
    participant N as NGINX 8080 least_conn
    participant G as upstream 8001 หรือ 8002<br/>vLLM หรือ mock-ai
    actor R as reviewer1 หัวหน้าทีม

    S->>W: POST /api/batches text และ urgent
    W->>W: แยกบรรทัด ASM-01 แล้วตรวจ G1 G2 G3
    alt ผิด G1 G2 หรือ G3
        W-->>S: 422 code G1 G2 หรือ G3 แสดงใน submit-error ไม่บันทึกแถวใด
    else ผ่าน
        W->>DB: BEGIN และ pg_advisory_xact_lock admission
        W->>DB: ชุดปกติ นับ P ของรายการปกติ QUEUED และ PROCESSING
        alt ชุดปกติ และ P บวก n เกิน 200
            W->>DB: ROLLBACK
            W-->>S: 429 พร้อม Retry-After แสดงใน submit-error
        else รับ
            W->>DB: INSERT batches และ items สถานะ QUEUED attempts 0 แล้ว COMMIT
            W->>DB: NOTIFY outbox
            W-->>S: 201 batch_id และจำนวนรายการ
        end
    end

    loop จนคิวว่าง · worker 4 ตัว · หยุดได้ด้วย POST /api/test/dispatcher
        D->>DB: BEGIN · ล็อกแถว dispatcher_state · เลือกรายการตาม G4 ด้วย FOR UPDATE SKIP LOCKED
        D->>DB: PROCESSING · attempts บวก 1 · seq ครั้งแรกเท่านั้น · COMMIT
        D->>N: POST /v1/chat/completions พร้อม Bearer key และ X-Item-Id X-Item-Attempt
        N->>G: least_conn · ต่อไม่ได้หรือ timeout จะลองอีก upstream
        G-->>N: 200 chat completion พร้อม logprobs หรือ 500
        N-->>D: คำตอบ พร้อม X-Upstream และ X-Request-Id
        D->>DB: INSERT ai_calls และอัปเดต upstream_stats
        alt 200 และแปลง answer ได้
            D->>D: conf_pct จาก logprobs แล้วคิด R1-R4 และ G7 ด้วย rules.ts
            D->>DB: status และ original_status เป็น OK WARN ALERT หรือ INVALID
        else ล้มเหลว และ attempts น้อยกว่า 3
            D->>DB: กลับเป็น QUEUED · seq เดิม · next_attempt_at เลื่อนไป
        else ล้มเหลวครั้งที่ 3
            D->>DB: ERROR และไม่มีครั้งที่ 4
        end
    end

    S->>W: เปิด /results ทุก 1 วินาทีจนครบ
    W->>DB: SELECT items ของ U1 เรียงใหม่อยู่บน
    W-->>S: result-row พร้อม data-seq data-attempts data-upstream data-request-id
    R->>W: POST /api/items/id/override สถานะใหม่และเหตุผล
    alt เหตุผลสั้นกว่า 10 ตัวอักษร หรือไม่ใช่ reviewer
        W-->>R: 400 หรือ 403 แสดงใน override-error
    else ผ่าน G8
        W->>DB: INSERT overrides และ UPDATE items.status · original_status คงเดิม
        W-->>R: 200
    end
    R->>W: GET /report และ /api/report/csv วันที่ตาม Asia Bangkok
    W->>DB: นับตามสถานะล่าสุดต่อทีม
    W-->>R: report-row 2 แถว และไฟล์ CSV
```

### 1.4 State (วงจรชีวิตของ 1 รายการ)

```mermaid
stateDiagram-v2
    state RULES <<choice>>
    [*] --> REJECTED : ชุดผิด G1 G2 G3 หรือ G6
    REJECTED --> [*] : ไม่บันทึกแถวใดของชุดนั้น
    [*] --> QUEUED : รับชุด attempts 0 seq ว่าง
    QUEUED --> PROCESSING : Dispatcher หยิบตาม G4 attempts บวก 1
    PROCESSING --> QUEUED : ล้มเหลว และ attempts น้อยกว่า 3
    PROCESSING --> ERROR : ล้มเหลวครั้งที่ 3
    PROCESSING --> RULES : HTTP 200 และแปลง answer ได้
    RULES --> INVALID : R4 L น้อยกว่า 3 หรือ label นอก 4 ค่า
    RULES --> ALERT : R1 neg และ conf_pct 80 ขึ้นไป
    RULES --> WARN : R1 neg ต่ำกว่า 80 หรือ R2 q หรือ R3 ต่ำกว่า 50
    RULES --> OK : R3 pos หรือ neu และ conf_pct 50 ขึ้นไป
    WARN --> OK : G8 reviewer แก้ผล เหตุผล 10 ตัวอักษรขึ้นไป
    ALERT --> WARN : G8 reviewer แก้ผล
    OK --> ALERT : G8 reviewer แก้ผล
    ERROR --> INVALID : G8 reviewer แก้ผล
    note right of RULES
        G7 เลือกสถานะที่สำคัญที่สุด
        INVALID มากกว่า ALERT มากกว่า WARN มากกว่า OK
    end note
    note right of ERROR
        สถานะสุดท้าย 5 ค่าแก้ไปมาได้ด้วย G8
        ปลายทางเป็น OK WARN ALERT INVALID เท่านั้น
        original_status ไม่เปลี่ยน
    end note
```

| สถานะ | ความหมาย | นับใน P (G6) | นับใน `total` ของรายงาน | ตัวคิด `ok_rate` |
|---|---|---|---|---|
| `QUEUED` · `PROCESSING` | รอใน Outbox · กำลังส่ง | ✔ (เฉพาะ `urgent = false`) | ✘ | ✘ |
| `OK` | ปกติ | ✘ | ✔ | ตัวตั้งและตัวหาร |
| `WARN` · `ALERT` | ต้องมีคนดู · ต้องจัดการทันที | ✘ | ✔ | ตัวหาร |
| `INVALID` · `ERROR` | ใช้ไม่ได้ · ประมวลผลไม่สำเร็จ 3 ครั้ง | ✘ | ✔ | ✘ |

`POST /api/test/reset` ลบทุกแถวของ `batches` `items` `ai_calls` `overrides` `upstream_stats` (รายการทุกสถานะออกจากวงจร) และคง `users`

---

## 2. API contract ระหว่าง Dispatcher ↔ NGINX

Contract เดียวกันทั้ง `AI_MODE=mock` และ `AI_MODE=gpu` · เป็น OpenAI Chat Completions ของ vLLM · `mock-ai-0`/`mock-ai-1` ต้องตอบรูปแบบเดียวกันทุกช่องที่ Dispatcher อ่าน

### 2.1 ที่อยู่และ endpoint

| โหมด | `AI_BASE_URL` | upstream ที่ NGINX เห็น (`$upstream_addr` = `X-Upstream`) |
|---|---|---|
| `mock` | `http://nginx:8080` (ชื่อ service ในเครือข่าย compose) | `<IP ของ container mock-ai-0>:8001` · `<IP ของ container mock-ai-1>:8002` |
| `gpu` | URL ของ Modal tunnel ที่ชี้พอร์ต `8080` เช่น `https://<id>.modal.run` (เปลี่ยนทุกครั้งที่เปิด · อ่านจาก `.env`) | `127.0.0.1:8001` · `127.0.0.1:8002` |

| Method · path | key | ใช้ทำอะไร |
|---|---|---|
| `POST /v1/chat/completions` | ต้องมี `Authorization: Bearer <AI_API_KEY>` · ไม่มี/ผิด → `401` | ประมวลผลข้อความ 1 รายการ (Dispatcher · สคริปต์วัดผล · loadgen) |
| `GET /v1/models` | ต้องมี key | ดูชื่อโมเดลที่ replica เปิด (`Qwen/Qwen3-4B-Instruct-2507` · `voc-lora`) |
| `GET /nginx-health` | ไม่ต้องมี key · ไม่ส่งต่อ upstream · ไม่มีข้อมูลลูกค้า | healthcheck ของ container NGINX (ตอบ `200 ok`) |

### 2.2 คำขอ (Dispatcher → NGINX)

Headers

| header | ค่า | หมายเหตุ |
|---|---|---|
| `Authorization` | `Bearer ${AI_API_KEY}` | อ่านจาก `.env` เท่านั้น ห้ามอยู่ในโค้ดหรือล็อก |
| `Content-Type` | `application/json` | |
| `X-Item-Id` | `items.id` | mock ใช้เป็น key สำรองของตัวนับ `fail2` · vLLM ไม่สนใจ |
| `X-Item-Attempt` | `1` · `2` · `3` (= `attempts` หลังเพิ่ม) | mock ใช้ตัดสิน `fail2` แบบไม่มีสถานะ (ทำงานถูกแม้ 2 ครั้งแรกไปคนละ upstream) |

Dispatcher **ไม่ส่ง** `X-Request-Id` เอง · NGINX สร้าง `$request_id` ทุกคำขอ

Body (Dispatcher ใช้ `stream: false` · loadgen ใช้ `stream: true` ตามการวัด Serving)

```json
{
  "model": "voc-lora",
  "messages": [
    {"role": "system", "content": "<system prompt ชุดเดียวกับ results/train/prompt.md>"},
    {"role": "user", "content": "<ข้อความของรายการ>"}
  ],
  "temperature": 0,
  "max_tokens": 16,
  "logprobs": true,
  "top_logprobs": 1,
  "stream": false
}
```

| ช่อง | ค่า | ที่มา |
|---|---|---|
| `model` | `AI_MODEL` (ค่าเริ่มต้น `voc-lora` = adapter) · Baseline ใช้ `Qwen/Qwen3-4B-Instruct-2507` (ไม่ใส่ adapter) | PROBLEM §3 |
| `messages[0]` | system prompt ชุดเดียวที่ใช้ทั้ง Baseline · โมเดลที่เทรน · Serving · เว็บ · ต้นฉบับอยู่ที่ `results/train/prompt.md` (B08/B09) · เว็บเก็บสำเนาใน `app/web/lib/prompt.ts` และมี unit test ตรวจว่าตรงกัน | PROBLEM §10 |
| `messages[1].content` | `gpu`: ข้อความหลังตัดช่องว่างหัวท้าย **และ** ตัดส่วนนำ `[[label:conf]] ` ถ้ามี (ข้อความ 500 ตัวแรก) · `mock`: บรรทัดเต็มหลังตัดช่องว่างหัวท้าย (มีส่วนนำ) ให้ mock อ่าน | ASM-03 · ASM-04 |
| `temperature` · `max_tokens` | `0` · `16` | PROBLEM §3 |
| `logprobs` · `top_logprobs` | `true` · `1` | กติกากลาง (ห้ามให้โมเดลพิมพ์ตัวเลขความมั่นใจ) |

### 2.3 คำตอบ (NGINX → Dispatcher)

Headers ที่ NGINX แนบทุกคำตอบ (`always` · รวม 401 และ 5xx)

| header | ค่า | Dispatcher ทำอะไร |
|---|---|---|
| `X-Request-Id` | `$request_id` 32 ตัวฐาน 16 | บันทึกใน `ai_calls.request_id` และ `items.request_id` ตามที่ได้รับ ไม่สร้างเอง → `data-request-id` |
| `X-Upstream` | `$upstream_addr` เช่น `127.0.0.1:8002` · ถ้า NGINX ลองหลายตัวจะเป็น `127.0.0.1:8002, 127.0.0.1:8001` · 401 = ว่างหรือ `-` | บันทึกค่าดิบใน `ai_calls.x_upstream` · `items.x_upstream` = **ที่อยู่ตัวสุดท้าย** (ตัวที่ตอบ) → `data-upstream` · ที่อยู่ก่อนหน้าในรายการ = ล้มเหลว (ข้อ 3.5) |

Body เมื่อสำเร็จ (HTTP 200 · ช่องที่ Dispatcher อ่าน)

```json
{
  "id": "chatcmpl-8f2c",
  "object": "chat.completion",
  "model": "voc-lora",
  "choices": [{
    "index": 0,
    "message": {"role": "assistant", "content": "{\"label\": \"neg\"}"},
    "logprobs": {"content": [
      {"token": "{\"", "logprob": 0.0},
      {"token": "label", "logprob": 0.0},
      {"token": "\":", "logprob": -0.0001},
      {"token": " \"", "logprob": 0.0},
      {"token": "neg", "logprob": -0.0726},
      {"token": "\"}", "logprob": 0.0}
    ]},
    "finish_reason": "stop"
  }],
  "usage": {"prompt_tokens": 96, "completion_tokens": 6, "total_tokens": 102}
}
```

### 2.4 การแปลงคำตอบเป็น `answer` (FR-07 · `app/web/lib/answer.ts`)

1. `text` = `choices[0].message.content` · ตัดช่องว่างหัวท้าย · ถ้ามีข้อความอื่นปน ใช้ JSON object ก้อนแรก (`{` ถึง `}` ที่จับคู่กัน)
2. `JSON.parse` · ต้องเป็น object และ `label` เป็น string · ไม่ผ่าน → `answer = null` (นับเป็นความล้มเหลวของครั้งนั้นตาม G5)
3. `label` = `label.trim().toLowerCase()` · ค่านอก `pos` `neu` `neg` `q` เก็บตามจริง (เข้า R4 → `INVALID`) — ASM-06
4. หา token ของ **ค่า** `label`: ต่อ `token` ของ `logprobs.content` ตามลำดับพร้อมจำช่วง `[start, end)` ของแต่ละ token · หาช่วงค่าในข้อความที่ต่อแล้วด้วย `/"label"\s*:\s*"([^"]*)"/` (ช่วงของกลุ่มที่ 1) · เลือกทุก token ที่ช่วงซ้อนกับช่วงค่า → `raw.logprobs = [{token, logprob}, …]` · ไม่มี logprobs หรือเลือกได้ 0 token → `answer = null`
5. `conf_pct = clamp(floor(exp(Σ logprob) × 100 + 1e-9), 0, 100)` — ASM-05 (`+1e-9` กัน exp(ln 0.57) × 100 = 56.999… กลายเป็น 56 · เทียบค่าขอบด้วยจำนวนเต็มเสมอ)
6. เก็บ `raw = {text, logprobs, completion_tokens}` และ `answer = {label, conf_pct}`

### 2.5 การจัดประเภทผลของ 1 ครั้ง (G5)

| สิ่งที่เกิด | `ai_calls.http_status` | ผล | upstream ที่ถูกนับ (ข้อ 3.5) |
|---|---|---|---|
| 200 + แปลง `answer` ได้ ภายใน 60 วินาที | 200 | **สำเร็จ** → คิดสถานะ | ตัวสุดท้ายใน `X-Upstream`: `response_count + 1` · `last_result = ok` |
| 200 แต่ `answer = null` (JSON เสีย · ไม่มี `label` · ไม่มี logprobs) | 200 | ล้มเหลว | ตัวสุดท้าย: `response_count + 1` · `last_result = ok` (upstream ยังตอบ) |
| 500 จาก upstream (mock `poison` · `fail2` ครั้ง 1–2 · vLLM error) | 500 | ล้มเหลว | ตัวสุดท้าย: `response_count + 1` · `last_result = ok` |
| 502 · 503 · 504 จาก NGINX (ต่อ upstream ไม่ได้ทุกตัว / upstream timeout) | 502–504 | ล้มเหลว | ทุกตัวใน `X-Upstream`: `last_result = fail` |
| 401 (key ผิด) | 401 | ล้มเหลว · log `AI_API_KEY ไม่ตรง` | ไม่มี |
| ต่อ NGINX ไม่ได้ · ไม่มีคำตอบครบภายใน 60 วินาที | 0 | ล้มเหลว | ไม่ทราบ upstream → ไม่นับ |

- timeout ต่อครั้ง: `AbortController` ที่ 60.5 วินาที นับจากส่งจนอ่าน body ครบ (ตอบที่ 60 วินาที = สำเร็จ · 61 = ไม่สำเร็จ ตาม BR-G5) · NGINX ตั้ง `proxy_read_timeout 65s` เพื่อให้ Dispatcher เป็นผู้ตัดสิน timeout
- **ห้าม** ใส่ `http_500` ใน `proxy_next_upstream` — ถ้า NGINX ลองซ้ำ 500 เอง `fail2` จะถูกนับ 2 ครั้งในคำขอเดียว และ `poison` จะไปโดนทั้ง 2 upstream

### 2.6 NGINX (template เดียว · 2 ชุดค่า)

ไฟล์ `app/nginx/nginx.conf.template` (B07 · โหมดจำลอง) และ `app/ai/serve/nginx.conf.template` (B09/B10 · โหมด GPU · คัดลอกที่ใช้จริงไป `results/serving/nginx.conf`) ใช้โครงเดียวกัน แทนค่าด้วย `envsubst` ตอนเริ่ม (image ทางการ `nginx:1.27` แทนเฉพาะตัวแปรที่ตั้งไว้ จึงไม่แตะ `$request_id` ฯลฯ)

```nginx
log_format hw '$request_id|$msec|$upstream_addr|$upstream_response_time|$request_time|$status|$request_method|$uri|hw-15b-msa8j5';
access_log ${NGINX_LOG_DIR}/nginx_access.log hw;     # mock: /var/log/hw → mount ./logs · gpu: /root/hw/results/serving
error_log  ${NGINX_LOG_DIR}/nginx_error.log warn;

map $http_authorization $hw_auth_ok {
    default                    0;
    "Bearer ${AI_API_KEY}"     1;
}

upstream voc_backend {
    least_conn;
    server ${UPSTREAM_0} max_fails=1 fail_timeout=30s;   # mock: mock-ai-0:8001 · gpu: 127.0.0.1:8001
    server ${UPSTREAM_1} max_fails=1 fail_timeout=30s;   # mock: mock-ai-1:8002 · gpu: 127.0.0.1:8002
    keepalive 64;
}

server {
    listen 8080;
    add_header X-Request-Id $request_id always;
    add_header X-Upstream   $upstream_addr always;

    location = /nginx-health { access_log off; return 200 "ok\n"; }

    location /v1/ {
        if ($hw_auth_ok = 0) { return 401 '{"error":"unauthorized"}'; }
        proxy_pass http://voc_backend;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_buffering off;                 # สตรีม SSE ของ loadgen
        proxy_connect_timeout 2s;            # upstream ดับ → ย้ายเร็ว (V16 · failover)
        proxy_read_timeout 65s;
        proxy_send_timeout 65s;
        proxy_next_upstream error timeout http_502 http_503 http_504 non_idempotent;
        proxy_next_upstream_tries 2;
    }
}
```

- ป้าย `hw-15b-msa8j5` เป็นข้อความตายตัวท้าย `log_format` (template แทนจาก `STUDENT_TAG` ได้ แต่ไฟล์ผลต้องได้ข้อความนี้)
- ล็อกไฟล์เดียวต่อเนื่อง ไม่หมุนไฟล์ · โหมดจำลองเขียนที่ `hw/app/logs/nginx_access.log` และ `nginx_error.log` (ไม่ใช้ `/var/log/nginx/*.log` เพราะ image ทางการลิงก์ไป stdout)
- โหมด GPU: upstream ทุกตัวเป็น `127.0.0.1` เท่านั้น (K8) · ค่า `max_fails` `fail_timeout` ที่ใช้จริงรายงานใน `SERVING.md` · แบบ `c1`/`c2` ใช้ `nginx_c1.conf`/`nginx_c2.conf` ที่มี upstream `127.0.0.1:8001` ตัวเดียว
- คำขอที่ key ผิดก็ถูกเขียนลงล็อก (`$status` = 401 · `$upstream_addr` = `-`)

### 2.7 พฤติกรรมของ `mock-ai-0` / `mock-ai-1` (FR-15 · B07)

| อินพุต (`messages[-1].content` หลัง trim) | คำตอบ |
|---|---|
| มีคำว่า `poison` (ที่ใดก็ได้) | HTTP 500 `{"error":"poison"}` ทุกครั้ง |
| มีคำว่า `fail2` และ `X-Item-Attempt` ≤ 2 (ไม่มี header → ใช้ตัวนับในหน่วยความจำต่อ `X-Item-Id`) | HTTP 500 `{"error":"fail2"}` · ครั้งที่ 3 ตอบปกติ |
| ขึ้นต้นด้วย `[[<label>:<conf_pct>]]` (regex `^\[\[([^:\]]*):(\d{1,3})\]\]`) | 200 · `content = {"label": "<label>"}` · token ค่า `label` 1 token ที่ `logprob = ln((c + 0.5) ÷ 100)` (c = 100 → 0) จึงได้ `conf_pct = c` พอดี · token อื่น `logprob = 0` |
| ไม่มีส่วนนำ | 200 · `label = neu` · `conf_pct = 90` |
| ทุกคำขอ | หน่วง `MOCK_DELAY_MS` (ค่าเริ่มต้น 200 ms) ก่อนตอบ · ตรวจ `Authorization` ไม่ต้อง (NGINX ตรวจแล้ว) · `"stream": true` ตอบเป็น SSE `data: {...}` ทีละ token จบด้วย `data: [DONE]` และ `usage` (ให้ loadgen ทดสอบในเครื่องได้) |
| `GET /v1/models` · `GET /health` | 200 |

`mock-ai-0` listen `8001` · `mock-ai-1` listen `8002` เพื่อให้ `X-Upstream` บอกกลุ่ม GPU ได้เหมือนโหมด GPU

NGINX แปลงชื่อ `mock-ai-0`/`mock-ai-1` เป็น IP ตอนเริ่มเท่านั้น จึงตั้ง `nginx` `depends_on: mock-ai-0, mock-ai-1 (service_healthy)` · หลังเริ่มแล้ว `docker compose stop mock-ai-1` (V16) ไม่ทำให้ NGINX ล่ม เพราะ IP ถูกจำไว้แล้วและการต่อไม่ได้เข้า `proxy_next_upstream error`

---

## 3. การออกแบบ Outbox และ Dispatcher (G3 · G4 · G5 · G6)

Outbox = ตาราง `items` เอง (แถวสถานะ `QUEUED` คือคิว) · ไม่มีโบรกเกอร์ · การรับชุดเขียนรายการทั้งชุดใน transaction เดียว (ทั้งหมดหรือไม่มีเลย) · Dispatcher อ่านคิวด้วย `FOR UPDATE SKIP LOCKED`

### 3.1 รับชุด `POST /api/batches` (G1 · G2 · **G3** · **G6**) — `app/web/lib/admission.ts` + `app/web/lib/validate-batch.ts`

ลำดับตรวจตาม ASM-02: G1 → G2 → G3 → G6 · ข้อแรกที่ผิดเป็นข้อความที่แสดง · ขั้น 2–5 (G1 G2 G3) เป็นฟังก์ชันบริสุทธิ์ `validateBatch(text, urgent)` ใน `validate-batch.ts` (ไม่แตะฐานข้อมูล · unit test ได้) · ขั้น 6–8 (G6 + บันทึก) อยู่ใน `admission.ts`

1. สิทธิ์: ต้องเป็น `submitter` (`staff1`/`staff2`) · `unit` มาจาก session ไม่ใช่จาก body · อื่น → 403
2. แยกบรรทัด (ASM-01): `\r\n`/`\r` → `\n` · ตัด `\n` ตัวเดียวท้ายสุด · `split('\n')` · n = จำนวนบรรทัด (textarea ว่าง = 0)
3. **G1:** `1 ≤ n ≤ 30` ไม่ผ่าน → `422 {code:"G1"}`
4. **G2:** ทุกบรรทัด L = จำนวน code point หลัง trim และตัดส่วนนำ (ASM-03) ต้อง `1 ≤ L ≤ 500` · ไม่ผ่าน → `422 {code:"G2", line}` (บรรทัดว่าง → "มีบรรทัดว่างที่บรรทัด k")
5. **G3:** ถ้า `urgent = true` ต้อง `n ≤ 5` · `n = 6` → `422 {code:"G3"}` (ตรวจก่อนแตะฐานข้อมูล ไม่มีแถวใดถูกเขียน)
6. เปิด transaction · `SELECT pg_advisory_xact_lock(hashtext('voc_admission'))` (ทุกชุดทั้งด่วนและปกติใช้ lock เดียวกัน เพื่อให้ `items.id` เรียงตามลำดับรับจริง และกันชุดพร้อมกันทำ P เกิน 200)
7. **G6 (เฉพาะชุดปกติ):**
   ```sql
   SELECT count(*) AS p FROM items WHERE urgent = false AND status IN ('QUEUED','PROCESSING');
   ```
   ถ้า `p + n > 200` → `ROLLBACK` · ตอบ `429` header `Retry-After: max(60, ceil((p + n − 200) ÷ 8) × 60)` คิดด้วยจำนวนเต็ม `((p + n − 200 + 7) div 8) × 60` · body `{code:"G6", retry_after, pending:p}` · `submit-error` แสดง "ระบบเต็ม ลองใหม่อีก N นาที" · ชุดด่วนข้ามขั้นนี้ (ไม่นับใน P และไม่ถูกปฏิเสธด้วย G6)
8. `INSERT batches` 1 แถว · `INSERT items` n แถวตามลำดับบรรทัด (`item_no` 1…n · `status = 'QUEUED'` · `attempts = 0` · `seq = NULL` · `char_len = L` · `received_at = now()`) · `COMMIT` · `NOTIFY outbox` ปลุก Dispatcher · ตอบ `201 {batch_id, count}`

| ค่าขอบ | ผล |
|---|---|
| ด่วน 5 / 6 รายการ | 201 · `data-urgent="true"` ทั้ง 5 / 422 G3 ไม่บันทึก |
| P + n = 199 / 200 / 201 | 201 / 201 / 429 `Retry-After: 60` |
| P + n = 208 / 209 | 429 `Retry-After: 60` / 429 `Retry-After: 120` |

### 3.2 การหยิบตามลำดับ 4 : 1 (**G4**) — `app/web/lib/dispatcher.ts`

Dispatcher มี worker `DISPATCH_CONCURRENCY` ตัว (ค่าเริ่มต้น 4 · ชุด 30 รายการ × 200 ms ÷ 4 ≈ 1.5 วินาที และกระจายไปทั้ง 2 upstream) · แยก **การหยิบ** (สั้น · ทีละตัวใน transaction) ออกจาก **การเรียก HTTP** (ขนานกัน) · ตื่นเมื่อได้ `NOTIFY outbox` หรือทุก 200 ms

การหยิบ 1 ครั้ง (transaction เดียว):

```sql
BEGIN;
SELECT paused, seq_counter, urgent_streak, epoch
  FROM dispatcher_state WHERE id = 1 FOR UPDATE;          -- ล็อกตัวนับ → การหยิบเรียงกันทีละครั้ง เลข seq ไม่มีช่องว่าง
-- paused = true → COMMIT และไม่หยิบ

-- (ก) รายการรอลองซ้ำ: เคยถูกหยิบแล้ว (seq ไม่ว่าง) ไม่ใช้วัด G4 และไม่เปลี่ยนตัวนับ
SELECT id FROM items
 WHERE status = 'QUEUED' AND seq IS NOT NULL AND next_attempt_at <= now()
 ORDER BY seq LIMIT 1 FOR UPDATE SKIP LOCKED;

-- (ข) ถ้าไม่มี (ก): การหยิบครั้งแรก
--   normal_waiting = EXISTS(SELECT 1 FROM items WHERE status='QUEUED' AND seq IS NULL AND urgent = false)
--   ถ้า normal_waiting และ urgent_streak >= 4  → เลือกคิวปกติ
--   มิฉะนั้น                                   → เลือกคิวด่วน (ว่าง → คิวปกติ)
SELECT id, urgent FROM items
 WHERE status = 'QUEUED' AND seq IS NULL AND urgent = :want_urgent
 ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED;              -- FIFO ตามลำดับรับ (id เรียงตามเวลารับ แล้วตาม item_no)

UPDATE items SET status = 'PROCESSING', attempts = attempts + 1,
                 seq = COALESCE(seq, :seq_counter + 1), picked_at = now()
 WHERE id = :id;
-- เฉพาะการหยิบครั้งแรก:
UPDATE dispatcher_state SET seq_counter = seq_counter + 1,
       urgent_streak = CASE WHEN :urgent THEN urgent_streak + 1 ELSE 0 END
 WHERE id = 1;
COMMIT;
```

- `seq` = `data-seq` ให้ครั้งแรกที่ถูกหยิบ เริ่มที่ 1 เพิ่มทีละ 1 ทั้งระบบ ไม่เปลี่ยนเมื่อลองซ้ำ (ASM-07) · ตัวนับอยู่ในตารางและถูกล็อก จึง rollback พร้อมรายการ (ไม่ใช้ `SEQUENCE` ที่ทำให้เลขกระโดด)
- `urgent_streak` นับด่วนติดกันของการหยิบครั้งแรก · กลับเป็น 0 เมื่อหยิบปกติ · ไม่มีปกติรอ → หยิบด่วนต่อได้ไม่จำกัด · เมื่อปกติเข้ามาตอนตัวนับ ≥ 4 รายการถัดไปต้องเป็นปกติทันที (TD-G4-4)
- ผลของ V9 (หยุด → ปกติ 10 → ด่วน 5 + 5 → เปิด): `U01 U02 U03 U04 N01 U05 U06 U07 U08 N02 U09 U10 N03 … N10` · ด่วนทั้ง 10 ถูกหยิบก่อน `N03` (TD-G4-1)
- หยุด/เปิด: `POST /api/test/dispatcher {"paused": bool}` เขียน `dispatcher_state.paused` ใต้ล็อกแถวเดียวกัน → หลังตอบ 200 จะไม่มีการหยิบใหม่ (คำขอที่ส่งไปแล้วทำต่อจนจบ)
- รายการค้าง `PROCESSING` (web ล่มกลางทาง): ตอนเริ่ม web และทุก 30 วินาที รายการที่ `picked_at` เก่ากว่า 90 วินาที ถือเป็นความล้มเหลว 1 ครั้งตามข้อ 3.3

### 3.3 การลองซ้ำ 3 ครั้ง (**G5**)

หลังหยิบ worker เรียก NGINX ตามข้อ 2 แล้วบันทึกผลใน transaction เดียว:

```text
BEGIN
  ถ้า dispatcher_state.epoch ≠ epoch ตอนหยิบ → ROLLBACK ทิ้งผล (มี reset ระหว่างทาง)
  INSERT ai_calls (item_id, attempt, epoch, request_id, x_upstream, http_status, t_send, t_recv, ok, error)
  อัปเดต upstream_stats ตามข้อ 2.5
  สำเร็จ                → status = rules(answer, char_len, BUG_MODE) · original_status = status (ครั้งแรก)
                           label · conf_pct · raw · x_upstream · request_id · completed_at
  ล้มเหลว · attempts < 3 → status = 'QUEUED' · next_attempt_at = now() + 500 ms × attempts · last_error
                           (seq · received_at · urgent เดิม → ได้คิวก่อนรายการที่มาทีหลัง · ยังนับใน P · ASM-08)
  ล้มเหลว · attempts = 3 → status = original_status = 'ERROR' · completed_at · ไม่มีครั้งที่ 4
  (UPDATE ... WHERE id = :id AND status = 'PROCESSING')
COMMIT
```

| กรณี (V10) | ลำดับ | `data-attempts` | `data-status` |
|---|---|---|---|
| ข้อความมี `fail2` | 500 · 500 · 200 | 3 | ตามกติกา R1–R4 |
| ข้อความมี `poison` | 500 · 500 · 500 | 3 | `ERROR` |
| รายการอื่นในชุดเดียวกัน | 200 | 1 | ตามกติกา |
| `mock-ai-1` ถูกหยุด (V16) | NGINX ต่อ `:8002` ไม่ได้ → ลอง `:8001` ในคำขอเดียวกัน (`proxy_next_upstream error timeout`) · หลังนั้น `max_fails=1` พัก `:8002` 30 วินาที | 1 (ส่วนใหญ่) | ไม่ใช่ `ERROR` |

ผู้ส่งงานส่งรายการ `ERROR` ใหม่ได้โดยวางข้อความเดิมเป็นชุดใหม่ (รายการใหม่ `attempts = 0`)

### 3.4 การคิดสถานะ (R1–R4 · G7) — `app/web/lib/rules.ts`

ฟังก์ชันบริสุทธิ์ `computeStatus({label, conf_pct, L}, bugMode)` ใช้ทั้งโหมดจำลองและโหมด GPU · เทียบด้วยจำนวนเต็มเท่านั้น

```text
hits = []
if L < 3 or label ∉ {pos, neu, neg, q}      → hits += INVALID      (R4)
if label = neg: conf_pct ≥ 80 ? ALERT : WARN                       (R1)
if label = q                                → hits += WARN         (R2)
if label ∈ {pos, neu}: conf_pct < 50 ? WARN : OK                   (R3)
status = max(hits) ตามลำดับ INVALID > ALERT > WARN > OK            (G7)
```

`BUG_MODE=1` สลับเงื่อนไขที่ค่าขอบ 3 กติกา (เลือกจาก R1–R4 และ G3–G6) ด้วย `if (BUG_MODE)` 3 จุดในโมดูลกติกาเท่านั้น · ห้ามแสดง `BUG_MODE` ใน `build-stamp` หรือหน้าใด · กติกาที่ผิดและตำแหน่งสวิตช์อยู่ใน `BUGS-SECRET.md` (B04) เท่านั้น ไม่เขียนที่นี่ เพราะผู้ทดสอบ (ระยะ D · D5) อ่านเอกสารนี้ได้แต่ห้ามรู้บั๊กก่อนทำ Bug Hunt

### 3.5 สถิติ upstream สำหรับ `/telemetry`

- `upstream_stats` มี 1 แถวต่อที่อยู่ที่เคยเห็นใน `X-Upstream` ตั้งแต่ reset (โหมดจำลองที่อยู่เป็น IP ของ container จึงรู้หลังมีคำตอบแรก)
- `response_count` (`data-count`) = จำนวนคำตอบ HTTP ที่ได้จาก upstream นั้น (ที่อยู่ตัวสุดท้ายใน `X-Upstream`) รวม 500 · `last_result = ok` · `last_response_at = now()`
- ที่อยู่ที่ไม่ใช่ตัวสุดท้ายใน `X-Upstream` หรือคำตอบ 502/504 จาก NGINX → `last_result = fail` · `last_attempt_at = now()` · ไม่เพิ่มจำนวน
- `data-state = "down"` เมื่อ `last_result = fail` **หรือ** (`last_response_at` ว่างหรือเก่ากว่า 30 วินาที **และ** มี upstream อื่นที่ `last_response_at` อยู่ใน 30 วินาทีล่าสุด) · กรณีอื่น `up` (คิดตอนอ่าน ไม่เก็บ)
- `telemetry-pending` = P (คำสั่ง SQL เดียวกับ G6) · หน้า `/telemetry` ไม่แสดงข้อความลูกค้า

### 3.6 `POST /api/test/reset`

transaction เดียว: `TRUNCATE ai_calls, overrides, items, batches, upstream_stats RESTART IDENTITY` · `UPDATE dispatcher_state SET paused = false, seq_counter = 0, urgent_streak = 0, epoch = epoch + 1` · คง `users` · ผลของคำขอที่ค้างอยู่ก่อน reset ถูกทิ้งด้วย `epoch` (ไม่เพิ่ม `data-count` หลัง reset)

---

## 4. ข้อกำหนดของเว็บเพื่อการตรวจ (ครบ 5 ส่วน)

> ยกมาจาก `HOMEWORK-README.md` หัวข้อ "ข้อกำหนดของเว็บเพื่อการตรวจ" ทุกข้อ พร้อมวิธีที่ระบบนี้ทำตาม · ชุดทดสอบ Playwright ของผู้สอนรันกับเว็บโหมดจำลองใน GitHub Actions

### ส่วนที่ 1 · การเปิดระบบ

```bash
cd hw/app
cp .env.example .env
docker compose up -d --build
```

| ข้อกำหนด | การออกแบบ |
|---|---|
| หลังคำสั่งที่ 3 `GET http://127.0.0.1:3430/api/health` → 200 `{"status":"ok"}` ภายใน **600 วินาที** โดยไม่ต้องแก้ไฟล์ใด | `web` รัน migration (`CREATE TABLE IF NOT EXISTS`) + seed 4 บัญชีตอนเริ่ม แล้วจึงตอบ health · health ทำ `SELECT 1` (DB ไม่พร้อม → 503) · `web` `depends_on: db (service_healthy)` · build ใช้ `next build` output `standalone` · พอร์ต: container listen `3430` · host publish `${WEB_PORT:-3430}:3430` · `.env.example` ไม่ตั้ง `WEB_PORT` จึงได้ `3430` ตามข้อกำหนด · บนเครื่องเราใส่ `WEB_PORT=3432` ใน `.env` (PLATFORM) — ดูหมายเหตุพอร์ตในข้อ 6 |
| ค่าใน `.env.example` เป็นโหมดจำลอง: `AI_MODE=mock` · `ENABLE_TEST_API=1` · `TEST_KEY=hw-test-key` · `BUG_MODE=0` · `MOCK_DELAY_MS=200` · `STUDENT_TAG=hw-15b-msa8j5` | มีครบทุกตัว + ค่าอื่นในข้อ 6 (ไม่มีความลับจริง · `AI_API_KEY` ของโหมดจำลองเป็นค่าทดสอบ) |
| service ต้องชื่อ `web` · `db` · `nginx` · `mock-ai-0` · `mock-ai-1` | `app/docker-compose.yml` มี 5 service ชื่อนี้ · `name: id15-track-b` |
| NGINX โหมดจำลอง `least_conn` + Failover + รูปแบบล็อกกลาง เขียนที่ `hw/app/logs/nginx_access.log` (mount ออกนอก container) | ข้อ 2.6 · volume `./logs:/var/log/hw` · `NGINX_LOG_DIR=/var/log/hw` |
| ชุด 30 รายการได้สถานะสุดท้ายครบภายใน 60 วินาที | worker 4 ตัว × `MOCK_DELAY_MS=200` ≈ 1.5 วินาที (NFR-08) |

### ส่วนที่ 2 · บัญชีทดสอบ

รหัสผ่านทุกบัญชี `Hw-test-pass` (seed เฉพาะ `AI_MODE=mock` หรือเมื่อตั้ง `SEED_TEST_USERS=1` · เก็บเป็น bcrypt)

| ชื่อผู้ใช้ | บทบาท (`users.role`) | หน่วยงาน | ในเรื่องนี้ | หน้าแรกหลังล็อกอิน |
|---|---|---|---|---|
| `staff1` | ผู้ส่งงาน (`submitter`) | `U1` | ทีม Facebook | `/submit` |
| `staff2` | ผู้ส่งงาน (`submitter`) | `U2` | ทีม LINE | `/submit` |
| `reviewer1` | ผู้ตรวจทาน (`reviewer`) | ทุกหน่วยงาน | หัวหน้าทีมดูแลลูกค้า | `/results` |
| `admin1` | ผู้ดูแลระบบ (`admin`) | — | เจ้าหน้าที่ไอที | `/telemetry` |

สิทธิ์ (G12 · ตรวจทั้ง middleware ของหน้าและทุก API)

| หน้า / API | staff1 | staff2 | reviewer1 | admin1 | ยังไม่ล็อกอิน |
|---|---|---|---|---|---|
| `/submit` · `POST /api/batches` | ✔ U1 | ✔ U2 | 403 | 403 | → `/login` / 401 |
| `/results` · `GET /api/items` | ✔ เฉพาะ U1 | ✔ เฉพาะ U2 | ✔ ทุกหน่วย | 403 | → `/login` / 401 |
| `override-open` · `POST /api/items/{id}/override` | ไม่เห็นปุ่ม · 403 | ไม่เห็นปุ่ม · 403 | ✔ | 403 | 401 |
| `/report` · `GET /api/report` · `GET /api/report/csv` | 403 | 403 | ✔ | 403 | → `/login` / 401 |
| `/telemetry` · `GET /api/telemetry` | 403 | 403 | 403 | ✔ | → `/login` / 401 |

ผู้ที่ล็อกอินแล้วแต่ไม่มีสิทธิ์เปิดหน้า → middleware ตอบ **403** (หน้า "ไม่มีสิทธิ์" พร้อมลิงก์ไป `/login`) — ข้อกำหนดการตรวจยอมรับทั้ง "พากลับ `/login`" และ "403" (FR-02 · TD-G12-5…7 ยอมรับทั้ง 2 แบบ) · เลือก 403 เพื่อให้ API และหน้าเว็บตอบแบบเดียวกัน และไม่ทำให้ผู้ใช้ที่ล็อกอินอยู่หลุดจาก session · ยังไม่ล็อกอิน → redirect `/login` · session = cookie `voc_session` (HttpOnly · SameSite=Lax · HMAC-SHA256 ด้วย `SESSION_SECRET` · เก็บ `user_id` `role` `unit`)

### ส่วนที่ 3 · ตัวประมวลผลจำลองและ API สำหรับทดสอบ

| ข้อกำหนด | การออกแบบ |
|---|---|
| `mock-ai-0` และ `mock-ai-1` ใช้ API contract เดียวกับฝั่ง GPU · ผลมาจากข้อความนำหน้าตาม "รูปแบบจำลอง" · ใช้เวลา `MOCK_DELAY_MS` ต่อรายการ | ข้อ 2.7: `[[<label>:<conf_pct>]] ข้อความ` · ไม่มีส่วนนำ = `neu` 90 · ส่วนนำและช่องว่าง 1 ตัวไม่นับใน L และเพดาน 500 |
| ชื่อไฟล์มีข้อความต่อท้ายได้ เช่น `_a` | โจทย์นี้รับข้อความเท่านั้น (ไม่มี `submit-files`) · ข้อความหลังส่วนนำเป็นอะไรก็ได้ |
| มีคำว่า `poison` → HTTP 500 ทุกครั้ง · มี `fail2` → 500 ใน 2 ครั้งแรกของรายการนั้น แล้วปกติครั้งที่ 3 | ตัดสินจาก `X-Item-Attempt` (ไม่ขึ้นกับว่าไป upstream ไหน) · NGINX ไม่ลองซ้ำ 500 |
| API ทดสอบเปิดเมื่อ `ENABLE_TEST_API=1` และต้องมี header `X-Test-Key: hw-test-key` | ปิดอยู่ → 404 · key ไม่ตรง `TEST_KEY` → 403 · ไม่ต้องล็อกอิน |

| API | ผล | การออกแบบ |
|---|---|---|
| `POST /api/test/reset` | ล้างรายการ ผล และรายงานทั้งหมด คงบัญชี · ตั้ง Dispatcher เป็นทำงาน · ตั้งเลข `data-seq` กลับเป็น 0 | ข้อ 3.6 · ตอบ `200 {"ok":true}` |
| `POST /api/test/dispatcher` body `{"paused": true}` / `{"paused": false}` | หยุด/เปิด Dispatcher (ทดสอบ G4 และ G6: หยุด → ส่งชุด → เปิด) | ข้อ 3.2 · ตอบ `200 {"paused": <bool>}` · body ผิด → 400 |

### ส่วนที่ 4 · หน้าเว็บและ `data-testid`

| หน้า | เส้นทาง | `data-testid` ที่ต้องมี | การออกแบบ |
|---|---|---|---|
| เข้าสู่ระบบ | `/login` | `login-username` · `login-password` · `login-submit` · `login-error` | `login-error` แสดงเมื่อรหัสผิด ("ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง") หรือเมื่อถูกพามาเพราะไม่มีสิทธิ์ |
| ส่งงาน | `/submit` | `submit-text` (textarea 1 บรรทัดต่อ 1 ข้อความ) · `submit-urgent` (checkbox) · `submit-send` · `submit-error` | โจทย์นี้ใช้ `submit-text` (ไม่มี `submit-files`) · ตัวนับบรรทัดและ L ระหว่างพิมพ์ช่วยผู้ใช้ แต่ตัดสินที่ server · ปฏิเสธ → ข้อความไทยใน `submit-error` และไม่ล้าง textarea · สำเร็จ → ล้าง textarea และแสดงลิงก์ไป `/results` |
| ผล | `/results` | `result-row` (1 แถวต่อ 1 รายการ) · ในแถวมีปุ่ม `override-open` (เห็นเฉพาะผู้มีสิทธิ์) | แถวแสดงข้อความ · `label` · `conf_pct` · สถานะ (สี) · ทีม · ด่วน · ครั้งที่ส่ง · ปุ่ม `override-open` render เฉพาะ `reviewer1` และรายการสถานะสุดท้าย · ดึง `GET /api/items` ทุก 1 วินาทีขณะยังมีรายการไม่สุดท้าย |
| แก้ผล | กล่องโต้ตอบ | `override-status` (select) · `override-reason` · `override-submit` · `override-error` | กล่องแสดงข้อความ สถานะเดิมที่ระบบคิด (`original_status`) สถานะปัจจุบัน `label` `conf_pct` · `override-status` มี `OK` `WARN` `ALERT` `INVALID` · เหตุผล < 10 ตัวอักษร → `override-error` และไม่บันทึก |
| รายงานรายวัน | `/report` | `report-date` (input type=date) · `report-row` (1 แถวต่อ 1 หน่วยงาน) · `report-export-csv` | เปิดมาเป็นวันนี้ตาม Asia/Bangkok · 2 แถวเสมอ (`U1` แล้ว `U2`) · เปลี่ยนวันแล้วโหลดใหม่ · `report-export-csv` = ลิงก์ `GET /api/report/csv?date=YYYY-MM-DD` |
| สถานะระบบ | `/telemetry` | `telemetry-pending` (จำนวนรายการปกติที่ `QUEUED` + `PROCESSING`) · `upstream-row` (1 แถวต่อ 1 upstream) | ดึง `GET /api/telemetry` ทุก 2 วินาที · ไม่มีข้อความลูกค้า |
| ทุกหน้า | — | `build-stamp` ท้ายหน้า แสดง `STUDENT_TAG` · `AI_MODE` · รหัส commit แบบสั้น · เวลา UTC ของเซิร์ฟเวอร์ (โหมด GPU แสดง instance id ด้วย) | footer ใน root layout (รวม `/login`) render ฝั่ง server: `hw-15b-msa8j5 · mock · <GIT_COMMIT> · 2026-12-19T08:15:30Z` · โหมด GPU ต่อท้าย `· modal <GPU_INSTANCE_ID>` |

Attribute ขององค์ประกอบ

| องค์ประกอบ | แอตทริบิวต์ | ค่าในระบบนี้ (คอลัมน์ต้นทาง) |
|---|---|---|
| `result-row` | `data-item` | `items.item_no` ลำดับข้อความในชุด เริ่มที่ 1 |
| | `data-unit` | `items.unit` (`U1`/`U2`) |
| | `data-urgent` | `true` / `false` |
| | `data-status` | `items.status` ปัจจุบัน (หลังแก้ผล) · `QUEUED`/`PROCESSING` ระหว่างรอ |
| | `data-original-status` | `items.original_status` (ว่างจนกว่าจะได้สถานะแรก) |
| | `data-seq` | `items.seq` เลขลำดับที่ Dispatcher หยิบครั้งแรก เริ่มที่ 1 เพิ่มทีละ 1 ทั้งระบบ · **ว่าง** เมื่อยังไม่ถูกหยิบ |
| | `data-attempts` | `items.attempts` 0–3 |
| | `data-upstream` | `items.x_upstream` ที่อยู่ตัวสุดท้ายของ `X-Upstream` ครั้งล่าสุด (ว่างถ้ายังไม่มี) |
| | `data-request-id` | `items.request_id` ค่า `X-Request-Id` ครั้งล่าสุด |
| `report-row` | `data-unit` | `U1` / `U2` |
| | `data-ok-rate` | เช่น `90.0` หรือ `NA` · `t = ⌊(2000·OK + D) ÷ (2·D)⌋` แสดง `⌊t/10⌋.(t mod 10)` เมื่อ D = OK + WARN + ALERT > 0 (ห้ามใช้ `toFixed`) |
| | `data-alert` | `red` เมื่อ `t < 600` · `none` เมื่อ `t ≥ 600` หรือ `NA` |
| | `data-total` | OK + WARN + ALERT + INVALID + ERROR (เฉพาะสถานะสุดท้าย) |
| | `data-n-ok` · `data-n-warn` · `data-n-alert` · `data-n-invalid` · `data-n-error` | นับตามสถานะ **ล่าสุด** ของรายการที่ `received_at` ตรงกับวันที่เลือกตาม Asia/Bangkok |
| `upstream-row` | `data-upstream` | `upstream_stats.upstream` (ค่าเดียวกับ `X-Upstream`) |
| | `data-state` | `up` / `down` ตามข้อ 3.5 (`down` เมื่อคำขอล่าสุดไป upstream นี้ล้มเหลว หรือไม่มีคำตอบจาก upstream นี้ใน 30 วินาทีล่าสุดขณะที่ upstream อื่นมี) |
| | `data-count` | `upstream_stats.response_count` จำนวนคำตอบตั้งแต่ reset |

กติกาของหน้า

- `/results` แสดงทุกรายการที่ผู้ใช้มีสิทธิ์เห็นในหน้าเดียว **ไม่แบ่งหน้า** (อย่างน้อย 300 แถว · API ไม่มี `LIMIT` ต่ำกว่า 1000) รายการใหม่อยู่บน (`ORDER BY id DESC`)
- `/report` เปิดมาเป็นวันนี้ตาม Asia/Bangkok · `total` = จำนวนรายการที่ได้สถานะสุดท้ายแล้ว (`OK` + `WARN` + `ALERT` + `INVALID` + `ERROR`) · SQL: `(received_at AT TIME ZONE 'Asia/Bangkok')::date = $date`
- CSV (G11): `Content-Type: text/csv; charset=utf-8` · UTF-8 ไม่มี BOM · `Content-Disposition: attachment; filename="report-YYYY-MM-DD.csv"` · บรรทัดแรก `date,unit,total,ok,warn,alert,invalid,error,ok_rate` · แถว `U1` แล้ว `U2` · ตัวเลขมาจากฟังก์ชันเดียวกับ `report-row`
- คำขอที่ถูกปฏิเสธแสดงข้อความใน `submit-error` หรือ `override-error` และ **ไม่บันทึกรายการใดในชุดนั้น** · การปฏิเสธตาม G6 ตอบ HTTP **429** พร้อม `Retry-After` ที่ `POST /api/batches`
- ผู้ใช้ที่ไม่มีสิทธิ์เข้าหน้าใด ถูกพากลับ `/login` (ยังไม่ล็อกอิน) หรือได้ **403** (ล็อกอินแล้วแต่ผิดบทบาท)

### ส่วนที่ 5 · สิ่งที่ชุดทดสอบของผู้สอนตรวจ (หมวด V · 22 คะแนน · K14)

| รหัส | ทดสอบอะไร | กติกา | คะแนน | ส่วนของการออกแบบที่รองรับ |
|---|---|---|---|---|
| V1 | เปิดระบบได้ · `/api/health` · ล็อกอินครบ 4 บัญชี · รหัสผิดเข้าไม่ได้ · รายการปกติได้ `OK` | — | 1 | ส่วนที่ 1–2 · `สินค้าถึงแล้ว` → `neu` 90 → `OK` |
| V2 · V3 · V4 · V5 | กติกาเฉพาะโจทย์ที่ค่าขอบ 3 จุด | R1 · R2 · R3 · R4 | ข้อละ 2 | ข้อ 3.4 · mock ให้ `conf_pct` ตรงค่าที่ขอ (ข้อ 2.7) · L นับ code point หลังตัดส่วนนำ |
| V6 | รายการที่เข้าหลายเงื่อนไขได้สถานะตามลำดับ | G7 | 1 | ข้อ 3.4 (`[[neg:95]] แย` → `INVALID`) |
| V7 | ขนาดชุด 30 และ 31 · ขนาดรายการพอดีขีดจำกัดและเกิน | G1 · G2 | 1 | ข้อ 3.1 ขั้น 3–4 |
| V8 | ชุดด่วน 5 รายการรับ · 6 รายการปฏิเสธ · `data-urgent` ถูก | G3 | 1 | ข้อ 3.1 ขั้น 5 |
| V9 | หยุด Dispatcher → ปกติ 10 และด่วน 5 + 5 → เปิด → `data-seq` ไม่มีด่วนติดกันเกิน 4 ขณะมีปกติรอ และด่วนทุกรายการถูกหยิบก่อนปกติรายการที่ 3 | G4 | 1 | ข้อ 3.2 |
| V10 | `fail2` ได้ผลปกติ `data-attempts` = 3 · `poison` ได้ `ERROR` `data-attempts` = 3 · รายการอื่นในชุดได้ผลครบ | G5 | 1 | ข้อ 2.5 · 2.7 · 3.3 |
| V11 | หยุด Dispatcher → ค้าง 200 รับ · รายการที่ 201 ได้ 429 + `Retry-After: 60` · ชุดด่วนยังรับ | G6 | 1 | ข้อ 3.1 ขั้น 6–7 |
| V12 | การแก้ผล: สิทธิ์ · เหตุผล 9 · 10 · 11 ตัวอักษร · สถานะเดิมยังอยู่ | G8 | 1 | ข้อ 5 (`POST /api/items/{id}/override`) · `data-original-status` ไม่เปลี่ยน |
| V13 | อัตราปกติและสีแดงที่ค่าขอบ 3 จุด · ไม่นับ `INVALID` · เปลี่ยนตามการแก้ผล (1) · CSV คอลัมน์ถูกและตัวเลขตรงกับ `report-row` (1) | G9 · G10 · G11 | 2 | ส่วนที่ 4 (`data-ok-rate` จำนวนเต็ม) · รายงานใช้ `items.status` ล่าสุด |
| V14 | `staff2` ไม่เห็นรายการของ `U1` · `admin1` ส่งงานและแก้ผลไม่ได้ · `staff1` เปิด `/telemetry` ไม่ได้ | G12 | 1 | ส่วนที่ 2 ตารางสิทธิ์ |
| V15 | ส่ง 30 รายการ → `upstream-row` 2 แถว `data-count` > 0 ทั้งคู่ และ `nginx_access.log` มี upstream 2 ที่อยู่ | — | 1 | worker 4 ตัว + `least_conn` · ข้อ 3.5 |
| V16 | `docker compose stop mock-ai-1` → รอ 10 วินาที → ส่ง 20 รายการ → สถานะสุดท้ายที่ไม่ใช่ `ERROR` ครบ 20 | — | 1 | `proxy_next_upstream error timeout` + `proxy_connect_timeout 2s` + `max_fails=1` + G5 สำรองอีก 2 ครั้ง |
| V17 | เปิดเว็บด้วย `BUG_MODE=1` แล้วชุดทดสอบไม่ผ่านอย่างน้อย 3 กติกา (ในกลุ่ม R1–R4 และ G3–G6) | — | 1 | ข้อ 3.4 · `BUGS-SECRET.md` |

V2–V5: ถูกครบ 3 จุดได้ 2 · ผิด 1 จุดได้ 1 · ผิดตั้งแต่ 2 จุดได้ 0 · V13: ได้ส่วนละ 1 · ข้ออื่นได้คะแนนเมื่อผ่านทุกเงื่อนไขในแถว

---

## 5. API ของเว็บ (เครื่องเรา)

ทุก API ตอบ JSON (ยกเว้น CSV) · ข้อผิดพลาดรูปแบบ `{"error": "<ข้อความไทย>", "code": "<G1|G2|G3|G6|G8|AUTH|...>"}`

| Method · path | สิทธิ์ | คำขอ | คำตอบ |
|---|---|---|---|
| `GET /api/health` | ทุกคน | — | `200 {"status":"ok"}` · DB ไม่พร้อม `503` |
| `POST /api/auth/login` | ทุกคน | `{username, password}` | `200 {role, unit, home}` + cookie · ผิด `401` |
| `POST /api/auth/logout` | ล็อกอิน | — | `200` ลบ cookie |
| `GET /api/me` | ล็อกอิน | — | `{username, role, unit}` |
| `POST /api/batches` | submitter | `{"text": "<บรรทัด\nบรรทัด>", "urgent": bool}` | `201 {batch_id, count}` · `422 {code: G1/G2/G3}` · `429 {code: G6, retry_after}` + `Retry-After` · `401`/`403` |
| `GET /api/items` | submitter (หน่วยตัวเอง) · reviewer (ทั้งหมด) | `?status=` (ไม่บังคับ · FR-20) | `{items: [{id, item_no, unit, urgent, text, char_len, status, original_status, seq, attempts, label, conf_pct, x_upstream, request_id, received_at}]}` ใหม่อยู่บน |
| `POST /api/items/{id}/override` | reviewer | `{"status": "OK\|WARN\|ALERT\|INVALID", "reason": "..."}` | `200 {item}` · reason trim < 10 code point → `400 {code: G8}` · สถานะไม่ถูก → `400` · รายการยังไม่สุดท้าย → `409` · บทบาทอื่น `403` |
| `GET /api/report?date=YYYY-MM-DD` | reviewer | ไม่ใส่ date = วันนี้ Asia/Bangkok | `{date, rows: [{unit, total, ok, warn, alert, invalid, error, ok_rate, alert_flag}]}` |
| `GET /api/report/csv?date=YYYY-MM-DD` | reviewer | | `text/csv` ตาม G11 |
| `GET /api/telemetry` | admin | — | `{pending, upstreams: [{upstream, state, count}]}` |
| `POST /api/test/reset` | `X-Test-Key` | — | `200 {"ok": true}` |
| `POST /api/test/dispatcher` | `X-Test-Key` | `{"paused": bool}` | `200 {"paused": bool}` |

การแก้ผล (G8) ทำใน transaction: `SELECT … FOR UPDATE` รายการ → ตรวจสถานะสุดท้าย → `INSERT overrides (from_status = status ปัจจุบัน, to_status, reason, by_user, at = now())` → `UPDATE items SET status = to_status` · `original_status` ไม่เปลี่ยน (ASM-09)

---

## 6. ค่าตั้งค่า (`.env`)

| ตัวแปร | `.env.example` (โหมดจำลอง) | โหมด GPU | ใช้ที่ |
|---|---|---|---|
| `AI_MODE` | `mock` | `gpu` | web · build-stamp |
| `ENABLE_TEST_API` | `1` | `0` | web |
| `TEST_KEY` | `hw-test-key` | — | web |
| `BUG_MODE` | `0` | `0` | web (โมดูลกติกา · ตาม `BUGS-SECRET.md`) · ไม่แสดงในหน้าใด |
| `MOCK_DELAY_MS` | `200` | — | mock-ai |
| `STUDENT_TAG` | `hw-15b-msa8j5` | `hw-15b-msa8j5` | web · nginx log_format |
| `AI_BASE_URL` | `http://nginx:8080` | URL ของ Modal tunnel | Dispatcher |
| `AI_API_KEY` | `mock-local-key` (ค่าทดสอบ ไม่ใช่ความลับ) | ค่าจาก Modal secret `hw-api-key` ใส่ใน `.env` ที่ไม่ commit | Dispatcher · nginx |
| `AI_MODEL` | `voc-lora` | `voc-lora` | Dispatcher |
| `WEB_PORT` | ไม่ตั้ง (compose ใช้ `3430`) · บนเครื่องเรา `3432` | `3432` | docker compose (host port → container `3430`) |
| `DISPATCH_CONCURRENCY` | `4` | `4` | Dispatcher |
| `DATABASE_URL` | `postgres://voc:voc@db:5432/voc` | เหมือนกัน | web |
| `SESSION_SECRET` | ค่าสุ่มตัวอย่าง (โหมดจำลอง) | ค่าสุ่มใหม่ | web |
| `GIT_COMMIT` | ว่าง → web อ่านจาก build arg / `unknown` | `git rev-parse --short HEAD` | build-stamp |
| `GPU_INSTANCE_ID` | ว่าง | Modal task id | build-stamp |

**หมายเหตุพอร์ต:** `PLATFORM.md` ให้พอร์ตเว็บบนเครื่องเราเป็น `3432` และตั้งค่าได้ แต่ส่วนที่ 1 ให้ชุดตรวจยิง `http://127.0.0.1:3430` หลัง `cp .env.example .env` โดยไม่แก้ไฟล์ใด · การออกแบบ: compose ใช้ `"${WEB_PORT:-3430}:3430"` และ `.env.example` ไม่ตั้ง `WEB_PORT` (ได้ 3430 ตามข้อกำหนดการตรวจ) · บนเครื่องเราใส่ `WEB_PORT=3432` ใน `.env` ที่ไม่ commit · ทำให้ได้ทั้ง 2 ข้อ: ชุดตรวจได้ `3430` โดยไม่แก้ไฟล์ และเครื่องเราใช้ `3432` ได้โดยไม่ชนพอร์ตของงานอื่น

---

## 7. โครงไฟล์และบล็อกที่รับผิดชอบ

```text
hw/app/
├── docker-compose.yml          B07 · name id15-track-b · web db nginx mock-ai-0 mock-ai-1
├── .env.example                B07 · ค่าในข้อ 6
├── logs/                       nginx_access.log · nginx_error.log (mount)
├── nginx/nginx.conf.template   B07 · ข้อ 2.6
├── mock-ai/                    B07 · ข้อ 2.7 (server.py หรือ server.js · ไม่มี dependency ภายนอก)
├── web/                        B05 + B06 · Next.js
│   ├── db/schema.sql           ข้อ 1.2
│   ├── instrumentation.ts      migrate + seed + เริ่ม Dispatcher
│   ├── middleware.ts           สิทธิ์ของหน้า (ส่วนที่ 2)
│   ├── lib/rules.ts            ข้อ 3.4 (R1–R4 · G7 · BUG_MODE)
│   ├── lib/validate-batch.ts   ข้อ 3.1 ขั้น 2–5 (G1 G2 G3 · ฟังก์ชันบริสุทธิ์)
│   ├── lib/admission.ts        ข้อ 3.1 ขั้น 6–8 (G6 · transaction · INSERT)
│   ├── lib/dispatcher.ts       ข้อ 3.2 · 3.3 · 3.5 (G4 G5 · upstream)
│   ├── lib/answer.ts           ข้อ 2.4 (JSON · logprobs → conf_pct)
│   ├── lib/report.ts           G9 G10 G11
│   ├── lib/prompt.ts           system prompt (ตรงกับ results/train/prompt.md)
│   └── app/{login,submit,results,report,telemetry}/page.tsx · app/api/**
└── ai/                         B09 · B10 · โหมด GPU บน Modal container เดียว
    ├── train/  eval/  loadgen/
    └── serve/                  start_vllm.sh (8001 CUDA 0 · 8002 CUDA 1) · nginx.conf.template · modal tunnel 8080
```

---

## 8. Traceability (Requirement → Design)

| Requirement | ส่วนของเอกสารนี้ |
|---|---|
| FR-01 · FR-02 · BR-G12 | ส่วนที่ 2 (ตารางสิทธิ์ · middleware · session) |
| FR-03 · FR-04 · BR-G1 · G2 · **G3** · **G6** | ข้อ 3.1 · ข้อ 5 |
| FR-05 · **BR-G4** | ข้อ 3.2 |
| FR-06 · **BR-G5** | ข้อ 2.5 · 3.3 |
| FR-07 | ข้อ 2.4 |
| FR-08 · BR-R1–R4 · BR-G7 | ข้อ 3.4 · ภาพ 1.4 |
| FR-09 · FR-20 | ส่วนที่ 4 (`result-row`) · ข้อ 5 `GET /api/items` |
| FR-10 · BR-G8 | ข้อ 5 · ภาพ 1.4 · ตาราง `overrides` |
| FR-11 · FR-12 · BR-G9 · G10 · G11 | ส่วนที่ 4 (`report-row` · CSV) |
| FR-13 | ข้อ 3.5 · ส่วนที่ 4 (`upstream-row`) |
| FR-14 | ส่วนที่ 3 · ข้อ 3.6 |
| FR-15 | ข้อ 2.7 |
| FR-16 | ข้อ 2.6 |
| FR-17 · FR-18 | ส่วนที่ 4 (`build-stamp`) · ส่วนที่ 1 |
| FR-19 | ข้อ 2.2 (prompt เดียว · `max_tokens 16` · Baseline = โมเดลตั้งต้น) · ภาพ 1.1 ฝั่ง Modal |
| NFR-01…03 · NFR-06 | ข้อ 2.6 (`proxy_buffering off` · failover) · ภาพ 1.1 |
| NFR-07 | ข้อ 2.2 (key จาก `.env`) · ข้อ 2.6 (401) · ข้อ 3.5 (telemetry ไม่มีข้อความ) |
| NFR-08 | ส่วนที่ 1 (worker 4 ตัว) |
| NFR-10 | ข้อ 2.4 ขั้น 5 · ส่วนที่ 4 (`data-ok-rate` จำนวนเต็ม) |
| NFR-11 | ส่วนที่ 4 (ไม่แบ่งหน้า · ข้อความไทย) |
