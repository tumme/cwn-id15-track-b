#!/usr/bin/env python3
"""
Track B: Qwen3-4B (QLoRA) / Qwen3-VL-2B (LoRA) Fine-tuning script (hw_checker K2 & K5 compliant).
- Uses SEED derived from NONCE.
- Hard wall-clock stop at MAX_MINUTES (default 55m < 60m K5 limit).
- Logs every optimizer step to train-log.csv and every epoch to val-log.csv in real time.
- Saves LoRA adapter and packs ~/hw/results/train/weights/adapter.tar.gz + train-config.json + model-card.json.
"""
import argparse
import csv
import hashlib
import json
import os
import random
import subprocess
import tarfile
import time
from datetime import datetime, timezone

import numpy as np
import torch
from datasets import load_dataset
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    BitsAndBytesConfig,
    Trainer,
    TrainerCallback,
    TrainingArguments,
)


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def gpu_mem_mb() -> int:
    try:
        out = subprocess.check_output(
            ["/usr/bin/nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
            text=True,
        )
        return int(float(out.strip().splitlines()[0]))
    except Exception:
        return 0


def compute_seed(nonce: str) -> int:
    return int(hashlib.sha256(nonce.encode()).hexdigest()[:8], 16)


class HwEvidenceCallback(TrainerCallback):
    def __init__(self, tag: str, train_csv: str, val_csv: str, t_start: float, max_minutes: float):
        self.tag = tag
        self.train_csv = train_csv
        self.val_csv = val_csv
        self.t_start = t_start
        self.max_minutes = max_minutes
        self.best_epoch = 0
        self.best_val_loss = 1e9

    def on_log(self, args, state, control, logs=None, **kwargs):
        if not logs:
            return
        if "loss" in logs:
            with open(self.train_csv, "a", newline="") as f:
                csv.writer(f).writerow([
                    self.tag, utc_now(), state.global_step,
                    round(state.epoch or 0.0, 3), f"{logs['loss']:.6f}",
                    f"{logs.get('learning_rate', 0.0):.8f}", gpu_mem_mb(),
                ])
        if "eval_loss" in logs:
            ep = round(state.epoch or 0.0, 2)
            vl = float(logs["eval_loss"])
            if vl < self.best_val_loss:
                self.best_val_loss = vl
                self.best_epoch = int(round(ep))
            with open(self.val_csv, "a", newline="") as f:
                csv.writer(f).writerow([
                    self.tag, utc_now(), ep, state.global_step, f"{vl:.6f}", f"{logs.get('eval_metric', 0.0):.6f}",
                ])
        if (time.time() - self.t_start) >= self.max_minutes * 60.0:
            control.should_training_stop = True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nonce", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--base-model", default="Qwen/Qwen3-4B-Instruct-2507")
    ap.add_argument("--method", default="qlora", choices=["lora", "qlora"])
    ap.add_argument("--train-jsonl", required=True, help="JSONL with {'text': ...} formatted chat samples")
    ap.add_argument("--val-jsonl", required=True)
    ap.add_argument("--out-dir", default=os.path.expanduser("~/hw/results/train"))
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--batch-size", type=int, default=4)
    ap.add_argument("--grad-accum", type=int, default=4)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--lora-rank", type=int, default=16)
    ap.add_argument("--max-len", type=int, default=512)
    ap.add_argument("--max-minutes", type=float, default=55.0)
    args = ap.parse_args()

    seed = compute_seed(args.nonce)
    random.seed(seed)
    np.random.seed(seed % (2**32 - 1))
    torch.manual_seed(seed % (2**31 - 1))

    os.makedirs(args.out_dir, exist_ok=True)
    weights_dir = os.path.join(args.out_dir, "weights")
    adapter_dir = os.path.join(args.out_dir, "adapter_out")
    os.makedirs(weights_dir, exist_ok=True)

    train_csv = os.path.join(args.out_dir, "train-log.csv")
    val_csv = os.path.join(args.out_dir, "val-log.csv")
    with open(train_csv, "w", newline="") as f:
        csv.writer(f).writerow(["tag", "ts_utc", "step", "epoch", "train_loss", "lr", "gpu_mem_mb"])
    with open(val_csv, "w", newline="") as f:
        csv.writer(f).writerow(["tag", "ts_utc", "epoch", "step", "val_loss", "val_metric"])

    tokenizer = AutoTokenizer.from_pretrained(args.base_model, trust_remote_code=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    bnb_cfg = None
    if args.method == "qlora":
        bnb_cfg = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.bfloat16,
            bnb_4bit_use_double_quant=True,
        )

    model = AutoModelForCausalLM.from_pretrained(
        args.base_model,
        quantization_config=bnb_cfg,
        torch_dtype=torch.bfloat16,
        device_map="auto",
        trust_remote_code=True,
    )
    if args.method == "qlora":
        model = prepare_model_for_kbit_training(model)

    lora_cfg = LoraConfig(
        r=args.lora_rank,
        lora_alpha=args.lora_rank * 2,
        lora_dropout=0.05,
        bias="none",
        task_type="CAUSAL_LM",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    )
    model = get_peft_model(model, lora_cfg)

    ds = load_dataset("json", data_files={"train": args.train_jsonl, "validation": args.val_jsonl})

    def tok_fn(batch):
        out = tokenizer(batch["text"], truncation=True, max_length=args.max_len, padding="max_length")
        out["labels"] = out["input_ids"].copy()
        return out

    tok_ds = ds.map(tok_fn, batched=True, remove_columns=ds["train"].column_names)

    t_start = time.time()
    cb = HwEvidenceCallback(args.tag, train_csv, val_csv, t_start, args.max_minutes)

    t_args = TrainingArguments(
        output_dir=os.path.join(args.out_dir, "hf_runs"),
        num_train_epochs=args.epochs,
        per_device_train_batch_size=args.batch_size,
        per_device_eval_batch_size=args.batch_size,
        gradient_accumulation_steps=args.grad_accum,
        learning_rate=args.lr,
        bf16=True,
        logging_steps=1,
        eval_strategy="epoch",
        save_strategy="epoch",
        load_best_model_at_end=True,
        seed=seed % (2**31 - 1),
        report_to="none",
    )

    trainer = Trainer(
        model=model,
        args=t_args,
        train_dataset=tok_ds["train"],
        eval_dataset=tok_ds["validation"],
        callbacks=[cb],
    )
    trainer.train()

    elapsed = round(time.time() - t_start, 2)
    model.save_pretrained(adapter_dir)
    tokenizer.save_pretrained(adapter_dir)

    tar_path = os.path.join(weights_dir, "adapter.tar.gz")
    with tarfile.open(tar_path, "w:gz") as tar:
        tar.add(adapter_dir, arcname="adapter")

    cfg = {
        "tag": args.tag,
        "base_model": args.base_model,
        "method": args.method,
        "seed": seed,
        "epochs": args.epochs,
        "batch_size": args.batch_size * args.grad_accum,
        "learning_rate": args.lr,
        "lora_rank": args.lora_rank,
        "gpus": torch.cuda.device_count() or 1,
        "selected_checkpoint": f"adapter.tar.gz (epoch {cb.best_epoch})",
    }
    json.dump(cfg, open(os.path.join(args.out_dir, "train-config.json"), "w"), indent=2)

    card = {
        "tag": args.tag,
        "base_model": args.base_model,
        "train_seconds": elapsed,
        "best_epoch": cb.best_epoch,
        "files": [{"name": "adapter.tar.gz", "sha256": sha256_file(tar_path), "bytes": os.path.getsize(tar_path)}],
    }
    json.dump(card, open(os.path.join(args.out_dir, "model-card.json"), "w"), indent=2)
    print(f"Track B training complete in {elapsed}s -> {tar_path}")


if __name__ == "__main__":
    main()
