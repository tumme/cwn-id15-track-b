# Model Comparison Report — Track B · ข้อ 2 VoiceOfCustomer (`hw-15b-msa8j5`)

## 1. ตัวชี้วัดบน Validation Set (`n = 200`)

| Metric | Baseline (`Qwen/Qwen3-4B-Instruct-2507`) | Trained (`voc_t0` LoRA) | Delta (Δ) |
|---|---:|---:|---:|
| **Macro-F1** | `0.3916` | **`0.5690`** | **`+0.1774`** |
| **Accuracy** | `0.4650` | **`0.6850`** | **`+0.2200`** |
| `pos` F1 | `0.2581` | `0.4138` | `+0.1557` |
| `neu` F1 | `0.4908` | `0.7321` | `+0.2413` |
| `neg` F1 | `0.6842` | `0.7664` | `+0.0822` |
| `q` F1 | `0.1333` | `0.3636` | `+0.2303` |

- แหล่งข้อมูล: `hw/results/train/comparison_report.json` และ `hw/results/train/train-log.csv`
- ชุดวัดผลลับ: `hw/results/quality/predictions.jsonl` (200/200) และ `hw/results/quality/baseline_predictions.jsonl` (200/200)

## 2. การวิเคราะห์ Training Loss & Overfitting (จาก `train-log.csv`)
- **Step 10 (epoch 0.014):** `loss = 1.0055`
- **Step 370 (epoch 0.503):** `loss = 0.0815`
- **Step 730 (epoch 0.993):** `loss = 0.0748`
- **หมายเหตุ:** รอบนี้เทรน `1 epoch` (23,532 แถวหลัง upsample `q` × 5, ใช้เวลา `2526.45s`) เพื่อให้จบภายในงบเวลา 60–70 นาที จึงยังไม่มี `val_loss` แยก ≥ 2 epoch

**สิ่งที่ควรทำต่อ:**
1. เก็บ `val_loss` ราย epoch และเพิ่ม `eval_n` เป็นทั้ง validation set เพื่อตรวจวัด overfitting ได้ละเอียดขึ้น
2. ทดลองปรับน้ำหนัก loss (class-weighted cross-entropy) แทน/คู่กับ `upsample_q=5` เพื่อลดความเสี่ยง overfitting ในคลาส `q`
