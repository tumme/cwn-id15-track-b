# RECIPE · สูตรการเทรน (บล็อก B08)

> ข้อ 02 VoiceOfCustomer · แทร็ก B · เลขผู้สอบ 15 · ป้ายเครื่อง `hw-15b-msa8j5` · nonce `msa8j5xlvo2p`
> โมเดลตั้งต้นและตัวชี้วัดกำหนดโดย PROBLEM.md §3 และ §6 · ไฟล์นี้กำหนดสูตรเดียวที่สคริปต์เทรน (`app/ai/train/`) ต้องใช้
> อ้างอิง: PROBLEM.md §2 §3 §6 · HOMEWORK-README.md "ค่าที่ได้จาก nonce" · ข้อกำหนดของไฟล์ผล · K2 K4 K5 K6 · REQUIREMENTS.md FR-19 NFR-04 NFR-05 NFR-09 ASM-04

## 1. สูตร (ค่าเดียว ไม่มีทางเลือก)

| เรื่อง | ค่า |
|---|---|
| โมเดลตั้งต้น | `Qwen/Qwen3-4B-Instruct-2507` (4.02B params · 36 ชั้น · hidden 2560 · vocab 151,936 · `tie_word_embeddings=true`) โหลดเป็น **bf16** จาก volume `hf-cache` |
| วิธีเทรน (`method`) | **`lora`** (LoRA บนน้ำหนัก bf16 · ไม่ใช้ QLoRA) |
| LoRA | `r = 16` · `lora_alpha = 32` · `lora_dropout = 0.05` · `bias = "none"` · `task_type = CAUSAL_LM` · target = `q_proj k_proj v_proj o_proj gate_proj up_proj down_proj` ของทั้ง 36 ชั้น → พารามิเตอร์ที่เทรนได้ **33,030,144** (0.82%) |
| จำนวน epoch | **1** · ใช้ train split ที่เลือก 8,000 แถว และ oversample เฉพาะ train เป็น 10,203 ตัวอย่างก่อนเติมซ้ำ 5 แถวให้หาร global batch ลงตัว (รวม 10,208 ตัวอย่าง) |
| การรองรับคลาสน้อย | ทำซ้ำ `pos ×2` และ `q ×5`; `neu` และ `neg` ×1 · ใช้เฉพาะแถว train ที่เลือกแล้ว · validation และ split.json คง 800 และ 8,000 แถวเดิม |
| batch | per-device **8** × 2 GPU × gradient accumulation **2** = global **32** · 319 optimizer step ใน epoch เดียว · รวม **319 step** |
| ความยาวสูงสุด (`max_length`) | **640 token** ต่อแถว (prompt + ข้อความ + คำตอบ) · ห้ามตัดส่วนคำตอบ ถ้าแถวไหนยาวเกิน ให้ตัด token ท้ายของข้อความลูกค้าแทน แล้วนับจำนวนแถวที่ถูกตัดใน `train-config.json` → `truncated_rows` (ผลวัดจริงคาดว่าเป็น 0 ดู §3) |
| ก่อนส่งเข้าโมเดล | `text = raw[:500].strip()` คือตัดเหลือ 500 code point แรกตาม PROBLEM §2 แล้วตัดช่องว่างหัวท้ายตาม ASM-04 · ใช้ฟังก์ชันเดียวกันทั้งตอนเทรน วัดผล และ serve |
| คำตอบเป้าหมาย | ตรงตัวอักษร `{"label": "<pos|neu|neg|q>"}` + `<|im_end|>` (ได้ 8 token เมื่อวัดด้วย tokenizer จริง) · map จาก `category`: 0 → `pos` · 1 → `neu` · 2 → `neg` · 3 → `q` |
| loss | cross-entropy เฉพาะ token ของคำตอบ (คำตอบ + `<|im_end|>`) · token ของ system, user และ template ตั้ง label เป็น `-100` |
| prompt | system prompt และ user message ชุดเดียวกับ `results/train/prompt.md` (ชุดเดียวกับที่ใช้ทั้ง Baseline, โมเดลที่เทรน และ Serving) · ใช้ `tokenizer.apply_chat_template(..., add_generation_prompt=True)` · **system prompt ควรยาวไม่เกิน 64 token** (เหตุผลอยู่ใน §3) |
| optimizer | AdamW (torch fused) · `learning_rate = 2e-4` · `weight_decay = 0` · β = (0.9, 0.999) · grad clip 1.0 |
| schedule | warmup 10 step (3.1%) แล้ว cosine ลงถึง 0 ที่ step 319 |
| ความแม่นยำ | base เป็น bf16 · น้ำหนัก LoRA เป็น fp32 (ค่าตั้งต้นของ PEFT `autocast_adapter_dtype`) · คำนวณด้วย bf16 autocast · attention ใช้ `sdpa` |
| หน่วยความจำ | gradient checkpointing **เปิด** (`gradient_checkpointing_kwargs={"use_reentrant": False}` และ `model.enable_input_require_grads()`) |
| การจัด batch | `group_by_length=True` (ใช้คอลัมน์ `length` ที่คำนวณไว้ก่อน) · HF จะวาง mega-batch ที่ยาวที่สุดไว้เป็นก้อนแรก ถ้าหน่วยความจำไม่พอจะเห็นที่ step 1 ทันที |
| DDP บน 2 GPU | `torchrun --standalone --nproc_per_node 2` · backend NCCL · แต่ละ rank ถือโมเดลเต็มชุดบน `cuda:LOCAL_RANK` (ใช้ประมาณ 8 GB จาก 24 GB) · `ddp_find_unused_parameters=False` · sampler แบบ distributed length-grouped ใช้ seed = `SEED` · log, checkpoint และไฟล์ผลเขียนโดย rank 0 เท่านั้น |
| seed | `SEED = int(hashlib.sha256("msa8j5xlvo2p".encode()).hexdigest()[:8], 16)` = **2700152016** (ตรวจแล้ว น้อยกว่า 2³² จึงใช้กับ numpy ได้) · เรียก `transformers.set_seed(SEED)` **ก่อน**โหลดโมเดลและก่อน `get_peft_model` (ค่าเริ่มต้นของ LoRA A ใช้ RNG ของ torch) · `TrainingArguments(seed=SEED, data_seed=SEED)` · ใส่ในช่อง `seed` ของ `train-config.json` · ใช้ SEED เดียวกันในการแบ่งข้อมูล |
| ข้อมูล | train: `sorted(random.Random(SEED).sample(range(21628), 8000))` จาก split `train` · val: `sorted(random.Random(SEED).sample(range(2404), 800))` จาก split `validation` (เลขแถวเริ่มที่ 0 ตามลำดับของ dataset บน HF) · คอลัมน์ `texts`, `category` |
| framework | custom PyTorch training loop + PEFT ภายใต้ torchrun · เขียน log, วัด validation ทุกปลาย epoch และใช้ time guard ใน loop เดียวกัน |
| การวัดระหว่างเทรน | ทุกปลาย epoch: `val_loss` = loss แบบ teacher-forcing ของ 800 แถว (นับเฉพาะ token คำตอบ) · `val_metric` = **`macro_f1`** ตาม PROBLEM §6 จาก greedy decode (`do_sample=False`, `max_new_tokens=16` เท่า serving) · แบ่ง 400 แถวต่อ rank แล้ว all_gather · batch 32 · left padding · parse ด้วย parser ชุดเดียวกับ eval · JSON ผิดหรือ label นอก 4 ค่า = ตอบผิด (นับเป็น FN และไม่เป็น FP) |
| เลือก checkpoint | เลือกจาก **validation 800 แถวเท่านั้น**: ค่า `val_metric` (ไม่ปัด) สูงสุด · ถ้าเท่ากันเลือก `val_loss` ต่ำกว่า · ถ้ายังเท่าอีกเลือก step ที่น้อยกว่า · ผู้เข้าชิงคือ adapter ของทุกปลาย epoch (`checkpoint-319`) และ checkpoint ที่ time guard หยุดไว้ (ถ้ามี) · บันทึกใน `selected_checkpoint` |
| สิ่งที่บันทึก | adapter ของผู้เข้าชิงทุกตัวเก็บที่ `/vol/run15b/train/checkpoint-<step>/` (ประมาณ 130 MB ต่อตัว) · ตัวที่เลือกแพ็กเป็น `~/hw/results/train/weights/adapter.tar.gz` (`adapter_config.json` + `adapter_model.safetensors`) **ก่อนจบช่วง `train`** |

## 2. งบเวลา (ช่วง `train` ต้องไม่เกิน 60 นาที)

ช่วง `train` ของ K5 นับจาก heartbeat แรกถึงบรรทัดสุดท้ายของช่วง ดังนั้นการโหลดโมเดลก็นับรวมด้วย ตัวโมเดลต้องอยู่ใน `hf-cache` มาตั้งแต่ช่วง `setup` (ห้ามดาวน์โหลดในช่วง `train`)

**วิธีประมาณ:** FLOPs ต่อ token ≈ 6N = 6 × 4.02e9 = 2.4e10 (forward 2N + recompute จาก checkpointing 2N + backward ถึง activation 2N · base ถูก freeze จึงไม่ต้องคิด gradient ของน้ำหนัก base · ส่วนของ LoRA น้อยกว่า 1%) · ตัวเลข A10G ใช้ค่าคร่าว ๆ ประมาณ 70 TFLOPS dense bf16 ต่อใบ และ**สมมติว่าใช้ได้จริงเพียง 20–30%** คือ 14–21 TFLOPS ต่อใบ หรือ 28–42 TFLOPS เมื่อรวม 2 ใบ · all-reduce ของ DDP ส่งเฉพาะ gradient ของ LoRA (33M × 4 B = 132 MB ต่อ step ผ่าน PCIe ประมาณ 15 ms) จึงไม่ใช่คอขวด · สูตรใหม่นี้ขยายจำนวนแถวที่ประมวลผลต่อ epoch เป็น 10,208 ÷ 8,000 = **1.276×** แต่ลดจาก 500 เหลือ 319 optimizer steps รวม จึงคาดว่าอยู่ในงบเดิมได้สบายกว่า

| รายการ | system prompt 121 token (กรณีแย่) | system prompt 49 token (ตามคำแนะนำ) |
|---|---|---|
| token ต่อ epoch (รวม padding 2.5%) | 1.55 M | 0.955 M |
| โหลดโมเดลจาก volume + tokenize + เริ่ม DDP | 3.0 นาที | 3.0 นาที |
| epoch เดียว (ข้อมูล oversample ×1.276; ใช้ได้ 20% → 30%) | 28.1 → 18.8 นาที | 17.5 → 11.6 นาที |
| วัด validation epoch เดียว | 1.5 นาที | 1.5 นาที |
| เลือก checkpoint · แพ็ก tar · sha256 · `curves.png` · `model-card.json` | 1.0 นาที | 1.0 นาที |
| **รวม** | **33.6 → 24.3 นาที** | **23.0 → 17.1 นาที** |

**Time guard (บังคับใช้ ทำให้ไม่เกิน 60 นาทีแม้ประมาณผิด):** ตัวจัดลำดับงาน (orchestrator) ส่งเวลาที่เขียน `train` ลง `~/hw/PHASE` ผ่าน env `TRAIN_PHASE_START_UTC` · deadline = เวลานั้น + **52 นาที** · ทุก optimizer step ให้ rank 0 คำนวณว่า `now + เวลาเฉลี่ยต่อ step + 90 วินาที (eval) + 120 วินาที (finalize) > deadline` หรือไม่ ถ้าใช่ ให้ broadcast ธงหยุดไปทุก rank → วัด validation ของ step นั้น (เขียนเป็นแถวใน `val-log.csv` โดย `epoch` เป็นทศนิยม) → นับเป็นผู้เข้าชิง → finalize · บันทึก `stop_reason = "time_budget"` · ถ้าเทรนจบเองบันทึก `"completed"` · orchestrator เขียน `eval` ลง `PHASE` ทันทีที่ torchrun จบ

## 3. ค่าที่วัดจริงประกอบสูตร (2026-12-19)

วัดด้วย `tokenizer.json` ของ `Qwen/Qwen3-4B-Instruct-2507` บนแถวที่เลือกด้วย SEED จาก parquet ของ `pythainlp/wisesight_sentiment` (เฉพาะ split `train` และ `validation`) และครอบข้อความด้วย chat template ของ Qwen

| ค่า | train (8,000) | validation (800) |
|---|---|---|
| คลาส pos / neu / neg / q | 1,435 / 4,369 / 2,004 / 192 | 140 / 414 / 228 / 18 |
| จำนวนตัวอย่างที่เห็นใน epoch หลัง oversample + batch padding (pos / neu / neg / q) | **2,871 / 4,370 / 2,007 / 960** | ไม่เปลี่ยน validation |
| ความยาวข้อความ (ตัวอักษร) เฉลี่ย / สูงสุด | 80.5 / 500 | 80.9 / 500 |
| token ของข้อความ เฉลี่ย / p99 / สูงสุด | 46.5 / 284 / 354 | 47.0 / 291 / 338 |
| ทั้งแถว (system prompt 121 token) เฉลี่ย / p99 / สูงสุด | 188.5 / 426 / 496 | 189.1 / 433 / 480 |
| ทั้งแถว (system prompt ภาษาอังกฤษ 49 token) เฉลี่ย / สูงสุด | 116.5 / 424 | — |
| padding ต่อ epoch: จัดตามความยาว vs สุ่ม (micro-batch 8) | +2.5% vs **+89.9%** | — |

สรุป: `max_length = 640` เผื่อที่ว่างให้ system prompt ยาวขึ้นได้อีกประมาณ 140 token โดยไม่ต้องตัดแถวใด · system prompt กินประมาณ 64% ของ token ในแต่ละแถว ถ้ายาวไม่เกิน 64 token จะลดเวลาเทรนได้ประมาณ 40% · ถ้าไม่จัด batch ตามความยาว token ที่ต้องคำนวณจะเพิ่มเกือบเท่าตัว · คลาส q ใน validation มีเพียง 18 แถว (q ตอบถูกหรือผิด 1 แถว ทำให้ recall ของ q เปลี่ยน 5.6%) ค่า val_metric ระหว่าง epoch จึงแกว่งได้ จึงต้องมีลำดับการตัดสินเมื่อเสมอกันตาม §1

## 4. เหตุผลที่เลือกสูตรนี้ (2 ข้อ)

1. **เทรนเสร็จในเวลาที่กำหนดและแก้การพลาดคลาสส่วนน้อยจาก smoke run**
   Smoke run รอบก่อนให้ validation macro-F1 **0.444** เทียบ Baseline **0.490** (C2c ต้อง ≥ 0.450 และ C2b ต้องดีกว่า Baseline อย่างน้อย 0.030 ซึ่งเท่ากับ ≥ 0.520) · โมเดลไม่ทาย `q` ถูกเลย (**TP 0/18**) และทาย `neu` เกิน (**FP 208**) · สูตรรอบนี้จึงทำซ้ำตัวอย่าง `q ×5` กับ `pos ×2` เฉพาะ train ที่เลือกแล้ว ไม่เปลี่ยน validation หรือ split ลับ · ใช้ 1 epoch: 10,208 ตัวอย่าง / 32 = **319 optimizer steps** เทียบสูตรเดิม 500 step · ประมาณกรณีแย่ที่สุดแบบปรับตามปริมาณข้อมูลอยู่ที่ **33.6 นาที** รวมโหลด ประเมิน และบันทึก (ระบบจริงยังไม่รันสูตรนี้ในรอบแก้) · time guard 52 นาทีเป็นเพดานสำรอง · LoRA bf16 ใช้ DDP 2 GPU โดยไม่ต้องใช้ QLoRA และไม่เพิ่มค่าใช้ GPU จาก 24 GB
2. **สิ่งที่เทรนเหมือนกับสิ่งที่วัดและ serve ทุกจุด ผลที่ได้จึงต่างจาก Baseline เพราะ adapter อย่างเดียว**
   คำตอบเป้าหมายคือ `{"label": "..."}` ตรงตัวอักษรตาม PROBLEM §4 ยาว 8 token จึงอยู่ใน `max_tokens = 16` พอดี และ `conf_pct = exp(Σlogprob)` สะท้อนความมั่นใจของ token label จริง · prompt ชุดเดียวกับ Baseline บน base bf16 ตัวเดียวกัน · `r = 16` เท่ากับค่าตั้งต้น `--max-lora-rank 16` ของ vLLM จึงเปิด Baseline และโมเดลที่เทรนใน replica เดียวกันด้วย `--lora-modules` ได้ (PROBLEM §3) · การเลือก checkpoint ใช้ `macro_f1` จาก greedy decode 16 token ซึ่งเป็นตัวชี้วัดหลักและวิธีถอดรหัสเดียวกับที่ใช้คิดคะแนน C2b/C2c (ไม่ใช้ loss แทน) และใช้เฉพาะ validation 800 แถว จึงไม่ผิดข้อห้ามของ K6 · การทำซ้ำแถว train ช่วยให้โมเดลเห็น `q` และ `pos` บ่อยขึ้นโดยไม่แก้ชุดประเมิน แต่ logprob อาจเปลี่ยนตาม prior ที่โมเดลเรียน จึงต้องรายงานผล validation จริงและยังยึด C2b/C2c ตามเกณฑ์เดิม · ไม่มีการปรับสูตรจากชุดลับ

## 5. ข้อห้ามและการป้องกัน (ต้องเขียนลงโค้ด)

- สคริปต์เทรนอ่านเฉพาะ `/data/voc/train` และ `/data/voc/validation` · assert ว่าขนาด split เป็น 21,628 และ 2,404 · ห้ามมีโค้ดอ่าน split `test` · `split.json` เขียนในช่วง `setup` (มี `id` และ sha256 ของข้อความหลัง trim ตามข้อกำหนด)
- zip ของชุดวัดผลลับมากับ image อยู่แล้ว แต่**ห้ามแตะในช่วง `train`** · สคริปต์ eval แตก zip หลัง `PHASE = eval` และหลังตรวจว่า `train-config.json` มี `selected_checkpoint` แล้วเท่านั้น
- ห้ามปรับ prompt หรือค่าใดตามผลของชุดวัดผลลับ · ค่าในตาราง §1 ตรึงไว้ ถ้าต้องเปลี่ยนต้องแก้ไฟล์นี้และบันทึกเหตุผลก่อนเช่าเครื่อง
- ถ้า OOM ที่ step 1 (mega-batch ที่ยาวที่สุดอยู่ก้อนแรก) ให้แก้เฉพาะ per-device 4 × accumulation 4 (global ยังเป็น 32 · step, LR และ schedule เหมือนเดิม) แล้วบันทึกใน `train-config.json` · ห้ามแก้ค่าอื่น

## 6. ไฟล์ผลที่สูตรนี้ต้องสร้าง (ในช่วง `train`)

- `train-log.csv`: 1 บรรทัดต่อ optimizer step (319 บรรทัดถ้าจบ epoch) ตามรูปแบบ `tag,ts_utc,step,epoch,train_loss,lr,gpu_mem_mb` · `tag = hw-15b-msa8j5` · `train_loss` = ค่าเฉลี่ยของ micro-batch ที่สะสมใน step นั้น เฉลี่ยข้าม rank · `gpu_mem_mb` = peak ที่ allocate ของ rank 0 ใน step นั้น
- `val-log.csv`: 1 บรรทัดต่อ epoch ตามรูปแบบ `tag,ts_utc,epoch,step,val_loss,val_metric` (val_metric ปัด 4 ตำแหน่ง · ตอนเลือกใช้ค่าที่ไม่ปัด) · มีผู้เข้าชิงอย่างน้อย 1 checkpoint
- `train-config.json`: `tag` · `base_model` · `method: "lora"` · `seed: 2700152016` · `epochs: 1` · `batch_size: 32` · `train_source_rows: 8000` · `train_effective_rows: 10208` · `train_effective_class_counts` · `oversample_multipliers` · `optimizer_steps_per_epoch: 319` · `learning_rate: 0.0002` · `lora_rank: 16` · `lora_alpha: 32` · `lora_dropout: 0.05` · `lora_target` · `max_length: 640` · `truncated_rows` · `gpus: 2` · `warmup_steps: 10` · `lr_scheduler: "cosine"` · `gradient_checkpointing: true` · `group_by_length: true` · `val_metric: "macro_f1 (PROBLEM §6) greedy max_new_tokens=16 on 800 val rows"` · `selected_checkpoint` · `stop_reason` · `train_seconds` · `prompt_sha256` · versions
- `weights/adapter.tar.gz` · `model-card.json` (`tag` · `base_model` · `train_seconds` · `best_epoch` · `files` พร้อม sha256 และ bytes) · `curves.png` (train_loss ต่อ step และ val_loss / val_metric ต่อ epoch)

**หมายเหตุ:** `val_metric` ใน `val-log.csv` ใช้เลือก checkpoint เท่านั้น ส่วนตัวเลขใน `COMPARE.md` (M4a) ต้องคำนวณจาก `val_predictions.jsonl` ที่ได้จาก vLLM ผ่าน NGINX ในช่วง `eval` ซึ่งอาจต่างจาก HF generate ไม่กี่แถวเพราะความต่างทางตัวเลข ห้ามคัดลอกค่าข้ามกัน

## 7. รายการตรวจ (ทำซ้ำได้โดยไม่ใช้ GPU)

| # | ตรวจ | วิธี |
|---|---|---|
| 1 | seed ตรงสูตร | `python3 -c "import hashlib;print(int(hashlib.sha256(b'msa8j5xlvo2p').hexdigest()[:8],16))"` → `2700152016` = `train-config.json.seed` |
| 2 | ค่าในสูตรตรงกับไฟล์ | `method = lora` · `lora_rank = 16` · `epochs = 1` · `batch_size = 32` · `train_effective_rows = 10208` · `optimizer_steps_per_epoch = 319` · `gpus = 2` · `learning_rate = 0.0002` · `max_length = 640` |
| 3 | เทรนบน 2 GPU | `train-config.json` มี `world_size = 2` และชื่อ GPU 2 ใบ · heartbeat ช่วง `train` แสดง util ทั้ง 2 ใบ |
| 4 | ไม่เกิน 60 นาที | ts แรกถึง ts สุดท้ายของ `train-log.csv` และช่วง `train` ใน heartbeat ≤ 60 นาที · `stop_reason` เป็น `completed` หรือ `time_budget` |
| 5 | เลือกจาก validation เท่านั้น | `selected_checkpoint` = step ของแถวใน `val-log.csv` ที่มี `val_metric` สูงสุด (ตัดสินเสมอด้วย `val_loss` แล้ว step) · `split.json` ไม่มีแถวของ `test` (K6) · oversampling เปลี่ยนเฉพาะจำนวนครั้งที่เห็น train row หลังบันทึก split.json แล้ว |
| 6 | จำนวนแถวตรง | `split.json` มี train 8,000 แถว (pos 1,435 · neu 4,369 · neg 2,004 · q 192) และ val 800 แถว (140 · 414 · 228 · 18) |
