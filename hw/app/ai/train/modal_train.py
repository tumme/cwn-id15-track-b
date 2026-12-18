"""
Track B (Problem 02 · VoiceOfCustomer) — Multi-GPU 2× NVIDIA L4 DDP LoRA training
+ Before vs After validation Macro-F1 comparison on Modal.

Usage (rehearsal):
    modal run hw/app/ai/train/modal_train.py --nonce dryrun-voc --tag hw-15b-dry --name voc_rehearsal --max-samples 800 --epochs 2
Usage (real T0):
    modal run hw/app/ai/train/modal_train.py --nonce <NONCE> --tag hw-15b-<NONCE6> --name voc_t0 --max-samples 0 --epochs 2
"""
import os
import subprocess
import modal

N_GPUS = 2

TRAIN_WORKER_CODE = r'''
import argparse, csv, hashlib, json, math, os, re, tarfile, time
from datetime import datetime, timezone
import torch
import torch.nn.functional as F
import torch.distributed as dist
from datasets import load_from_disk, concatenate_datasets
from peft import LoraConfig, get_peft_model
from sklearn.metrics import f1_score, accuracy_score
from transformers import AutoModelForCausalLM, AutoTokenizer, Trainer, TrainingArguments, TrainerCallback

LABELS = ["pos", "neu", "neg", "q"]
SYS_PROMPT = (
    "คุณคือระบบจัดประเภทความเห็นลูกค้าภาษาไทย ตอบเป็น JSON รูปแบบเดียวเท่านั้น: "
    '{"label":"pos|neu|neg|q"} โดย pos=ชม/พอใจ, neu=กลางๆ/ข่าว, neg=ตำหนิ/ไม่พอใจ, q=คำถาม'
)

def make_messages(text, label=None):
    msgs = [
        {"role": "system", "content": SYS_PROMPT},
        {"role": "user", "content": str(text)[:500]},
    ]
    if label is not None:
        msgs.append({"role": "assistant", "content": json.dumps({"label": label}, ensure_ascii=False)})
    return msgs

def parse_label(txt):
    m = re.search(r'"label"\s*:\s*"(pos|neu|neg|q)"', txt)
    if m:
        return m.group(1)
    for lb in LABELS:
        if lb in txt.lower():
            return lb
    return "neu"

@torch.no_grad()
def eval_subset(model, tokenizer, val_ds, n_eval=100, tag="eval"):
    model.eval()
    preds, golds = [], []
    subset = val_ds.select(range(min(n_eval, len(val_ds))))
    for row in subset:
        prompt = tokenizer.apply_chat_template(
            make_messages(row["texts"]), tokenize=False, add_generation_prompt=True
        )
        inputs = tokenizer(prompt, return_tensors="pt", truncation=True, max_length=1024).to(model.device)
        out = model.generate(**inputs, max_new_tokens=16, do_sample=False, pad_token_id=tokenizer.eos_token_id)
        gen = tokenizer.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)
        preds.append(parse_label(gen))
        golds.append(LABELS[int(row["category"])])
    mf1 = float(f1_score(golds, preds, labels=LABELS, average="macro", zero_division=0))
    per_cls = {lb: round(float(v), 4) for lb, v in zip(LABELS, f1_score(golds, preds, labels=LABELS, average=None, zero_division=0))}
    acc = float(accuracy_score(golds, preds))
    print(f"[{tag}] n={len(golds)} macro_f1={mf1:.4f} acc={acc:.4f} per_class={per_cls}", flush=True)
    return {"n": len(golds), "macro_f1": round(mf1, 4), "accuracy": round(acc, 4), "per_class_f1": per_cls}

class SimpleDataset(torch.utils.data.Dataset):
    def __init__(self, ds, tokenizer, max_len=768):  # 500 Thai chars + system prompt must keep the answer
        self.samples = []
        for row in ds:
            lb = LABELS[int(row["category"])]
            full = tokenizer.apply_chat_template(make_messages(row["texts"], lb), tokenize=False)
            prompt = tokenizer.apply_chat_template(make_messages(row["texts"]), tokenize=False, add_generation_prompt=True)
            full_ids = tokenizer(full, truncation=True, max_length=max_len)["input_ids"]
            prompt_len = len(tokenizer(prompt, truncation=True, max_length=max_len)["input_ids"])
            labels = [-100] * min(prompt_len, len(full_ids)) + full_ids[min(prompt_len, len(full_ids)):]
            self.samples.append({"input_ids": full_ids, "labels": labels})
        self.pad_id = tokenizer.pad_token_id

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, i):
        return self.samples[i]

def collate(batch, pad_id):
    max_l = max(len(x["input_ids"]) for x in batch)
    input_ids, attn, labels = [], [], []
    for x in batch:
        l = len(x["input_ids"])
        pad = max_l - l
        input_ids.append(x["input_ids"] + [pad_id] * pad)
        attn.append([1] * l + [0] * pad)
        labels.append(x["labels"] + [-100] * pad)
    return {
        "input_ids": torch.tensor(input_ids, dtype=torch.long),
        "attention_mask": torch.tensor(attn, dtype=torch.long),
        "labels": torch.tensor(labels, dtype=torch.long),
    }

def utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"

def append_row(path, cols, row):
    new = not os.path.exists(path)
    with open(path, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(cols)
        w.writerow(row)

@torch.no_grad()
def val_scores(model, tokenizer, val_rows, bs=32):
    """Score the 4 possible answers per text (sum of answer-token logprobs): val_loss = mean token
    loss of the gold answer, val_metric = macro-F1 of the best-scoring answer. One forward pass each."""
    was_training = model.training
    model.eval()
    cands = [(i, lb) for i in range(len(val_rows)) for lb in LABELS]
    ds = SimpleDataset([{"texts": val_rows[i]["texts"], "category": LABELS.index(lb)} for i, lb in cands], tokenizer)
    score, gold_loss, gold_tok = {}, 0.0, 0
    pad = tokenizer.pad_token_id
    for s in range(0, len(ds), bs):
        batch = [ds[j] for j in range(s, min(s + bs, len(ds)))]
        L = max(len(x["input_ids"]) for x in batch)
        # left padding puts every answer at the end, so only the last K positions need logits
        ids = torch.tensor([[pad] * (L - len(x["input_ids"])) + x["input_ids"] for x in batch], device=model.device)
        lab = torch.tensor([[-100] * (L - len(x["labels"])) + x["labels"] for x in batch], device=model.device)
        attn = (torch.arange(L, device=model.device)[None] >= torch.tensor([L - len(x["input_ids"]) for x in batch], device=model.device)[:, None]).long()
        K = int((lab != -100).sum(1).max()) + 1
        logits = model(input_ids=ids, attention_mask=attn, position_ids=(attn.cumsum(-1) - 1).clamp(min=0),
                       logits_to_keep=K).logits[:, :-1].float()
        tgt = lab[:, L - K + 1:]
        nll = F.cross_entropy(logits.transpose(1, 2), tgt.clamp(min=0), reduction="none") * (tgt != -100)
        for k in range(nll.shape[0]):
            i, lb = cands[s + k]
            score[(i, lb)] = -float(nll[k].sum())
            if LABELS[int(val_rows[i]["category"])] == lb:
                gold_loss += float(nll[k].sum()); gold_tok += int((tgt[k] != -100).sum())
    preds = [max(LABELS, key=lambda lb: score[(i, lb)]) for i in range(len(val_rows))]
    golds = [LABELS[int(r["category"])] for r in val_rows]
    if was_training:
        model.train()
    return gold_loss / max(gold_tok, 1), float(f1_score(golds, preds, labels=LABELS, average="macro", zero_division=0))

class LogCallback(TrainerCallback):
    """README formats: train-log.csv one row per optimizer step, val-log.csv one row per epoch."""
    TRAIN_COLS = ["tag", "ts_utc", "step", "epoch", "train_loss", "lr", "gpu_mem_mb"]
    VAL_COLS = ["tag", "ts_utc", "epoch", "step", "val_loss", "val_metric"]

    def __init__(self, out_dir, tag, tokenizer, val_rows):
        self.out_dir, self.tag, self.tok, self.val_rows = out_dir, tag, tokenizer, val_rows

    def on_log(self, args, state, control, logs=None, **kwargs):
        if not state.is_world_process_zero or not logs or "loss" not in logs:
            return
        append_row(os.path.join(self.out_dir, "train-log.csv"), self.TRAIN_COLS,
                   [self.tag, utc(), state.global_step, max(1, math.ceil(state.epoch or 0)), round(logs["loss"], 5),
                    f"{logs.get('learning_rate', 0):.6g}", round(torch.cuda.memory_reserved() / 1e6, 1)])

    def on_epoch_end(self, args, state, control, model=None, **kwargs):
        if not state.is_world_process_zero:
            return
        vl, vm = val_scores(model, self.tok, self.val_rows)
        append_row(os.path.join(self.out_dir, "val-log.csv"), self.VAL_COLS,
                   [self.tag, utc(), round(state.epoch), state.global_step, round(vl, 5), round(vm, 5)])
        print(f"[VAL] epoch={round(state.epoch)} val_loss={vl:.4f} macro_f1={vm:.4f}", flush=True)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nonce", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--max-samples", type=int, default=800)
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--eval-n", type=int, default=100)
    ap.add_argument("--upsample-q", type=int, default=5)
    ap.add_argument("--split", required=True, help="split.json written in setup: the only rows used")
    args = ap.parse_args()

    local_rank = int(os.environ.get("LOCAL_RANK", "0"))
    is_main = local_rank == 0
    os.makedirs(args.out_dir, exist_ok=True)
    seed = int(hashlib.sha256(args.nonce.encode()).hexdigest()[:8], 16)  # problem formula, no modulo
    torch.manual_seed(seed)

    model_id = "Qwen/Qwen3-4B-Instruct-2507"
    tokenizer = AutoTokenizer.from_pretrained(model_id)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token

    # only the rows of split.json (8,000 train / 800 validation); texts are cut to 500 chars in make_messages
    split = json.load(open(args.split))
    tr_idx = [r["id"] for r in split["train"]]
    if args.max_samples > 0:  # dry run only
        tr_idx = tr_idx[:args.max_samples]
    train_raw = load_from_disk("/data/voc/train").select(tr_idx).shuffle(seed=seed)
    val_raw = load_from_disk("/data/voc/validation").select([r["id"] for r in split["val"]])
    if args.upsample_q > 1:
        q_only = train_raw.filter(lambda r: int(r["category"]) == 3)
        if len(q_only) > 0:
            train_raw = concatenate_datasets([train_raw] + [q_only] * (args.upsample_q - 1)).shuffle(seed=seed)
            if is_main:
                print(f"[UPSAMPLE] Added {len(q_only) * (args.upsample_q - 1)} rare 'q' rows -> total train={len(train_raw)}", flush=True)

    base_model = AutoModelForCausalLM.from_pretrained(
        model_id, dtype=torch.bfloat16, device_map={"": f"cuda:{local_rank}"}
    )

    before_metrics = None
    if is_main:
        before_metrics = eval_subset(base_model, tokenizer, val_raw, n_eval=args.eval_n, tag="BEFORE (Base Qwen3-4B)")
    if dist.is_initialized():
        dist.barrier()

    base_model.config.use_cache = False
    base_model.enable_input_require_grads()
    lora_cfg = LoraConfig(
        r=16, lora_alpha=32, lora_dropout=0.05, bias="none", task_type="CAUSAL_LM",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    )
    model = get_peft_model(base_model, lora_cfg)
    if is_main:
        model.print_trainable_parameters()

    train_ds = SimpleDataset(train_raw, tokenizer)
    t_start = time.time()
    t_args = TrainingArguments(
        output_dir=os.path.join(args.out_dir, "ckpt"),
        num_train_epochs=args.epochs,
        per_device_train_batch_size=4,
        gradient_accumulation_steps=4,
        learning_rate=2e-4,
        lr_scheduler_type="cosine",
        warmup_steps=10,
        bf16=True,
        gradient_checkpointing=True,
        gradient_checkpointing_kwargs={"use_reentrant": False},
        logging_steps=1,
        save_strategy="steps",
        save_steps=200,
        save_total_limit=2,
        report_to="none",
        ddp_find_unused_parameters=False,
        seed=seed,
    )
    trainer = Trainer(
        model=model,
        args=t_args,
        train_dataset=train_ds,
        data_collator=lambda b: collate(b, tokenizer.pad_token_id),
        callbacks=[LogCallback(args.out_dir, args.tag, tokenizer, val_raw)],
    )
    ckpt_dir = os.path.join(args.out_dir, "ckpt")
    has_ckpt = os.path.isdir(ckpt_dir) and any(d.startswith("checkpoint-") for d in os.listdir(ckpt_dir))
    trainer.train(resume_from_checkpoint=True if has_ckpt else None)
    train_sec = round(time.time() - t_start, 2)

    if is_main:
        unwrapped = trainer.model.module if hasattr(trainer.model, "module") else trainer.model
        after_metrics = eval_subset(unwrapped, tokenizer, val_raw, n_eval=args.eval_n, tag="AFTER (LoRA Trained)")
        w_dir = os.path.join(args.out_dir, "weights")
        adapter_dir = os.path.join(w_dir, "adapter")
        os.makedirs(adapter_dir, exist_ok=True)
        unwrapped.save_pretrained(adapter_dir)
        tokenizer.save_pretrained(adapter_dir)
        tar_path = os.path.join(w_dir, "adapter.tar.gz")
        with tarfile.open(tar_path, "w:gz") as tf:
            tf.add(adapter_dir, arcname="adapter")
        report = {
            "problem": "02_VoiceOfCustomer",
            "model": model_id,
            "gpus": f"{os.environ.get('WORLD_SIZE', '?')}x {torch.cuda.get_device_name(0)} (DDP torchrun)",
            "nonce": args.nonce,
            "tag": args.tag,
            "seed": seed,
            "train_samples": len(train_ds),
            "epochs": args.epochs,
            "train_seconds": train_sec,
            "before": before_metrics,
            "after": after_metrics,
            "delta_macro_f1": round(after_metrics["macro_f1"] - before_metrics["macro_f1"], 4),
            "adapter_mb": round(os.path.getsize(tar_path) / (1024 * 1024), 2),
        }
        open(os.path.join(args.out_dir, "comparison_report.json"), "w").write(json.dumps(report, indent=2, ensure_ascii=False))
        print("COMPARISON_REPORT:", json.dumps(report, ensure_ascii=False), flush=True)

if __name__ == "__main__":
    main()
'''

image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install("torch", "transformers>=4.51", "peft", "accelerate", "datasets", "scikit-learn", "numpy")
)
data = modal.Volume.from_name("hw-data")
hf_cache = modal.Volume.from_name("hf-cache", create_if_missing=True)
results = modal.Volume.from_name("hw-results", create_if_missing=True)

app = modal.App("cwn-voc-2gpu-ddp", image=image)

@app.function(
    gpu=f"A10G:{N_GPUS}",
    volumes={"/data": data, "/root/.cache/huggingface": hf_cache, "/results": results},
    timeout=70 * 60,
)
def train_voc_2gpu(nonce: str, tag: str, name: str, max_samples: int, epochs: int, eval_n: int, upsample_q: int):
    worker = "/root/voc_ddp_worker.py"
    open(worker, "w").write(TRAIN_WORKER_CODE)
    out_dir = f"/results/{name}"
    try:
        subprocess.run(
            [
                "torchrun", f"--nproc_per_node={N_GPUS}", worker,
                "--nonce", nonce, "--tag", tag, "--out-dir", out_dir,
                "--max-samples", str(max_samples), "--epochs", str(epochs),
                "--eval-n", str(eval_n), "--upsample-q", str(upsample_q),
            ],
            check=True,
        )
    finally:
        results.commit()
        hf_cache.commit()

@app.local_entrypoint()
def main(
    nonce: str = "dryrun-voc-02",
    tag: str = "hw-15b-dry",
    name: str = "voc_rehearsal",
    max_samples: int = 0,
    epochs: int = 2,
    eval_n: int = 200,
    upsample_q: int = 5,
):
    train_voc_2gpu.remote(nonce, tag, name, max_samples, epochs, eval_n, upsample_q)
