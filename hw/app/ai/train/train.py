#!/usr/bin/env python3
"""Train the VoiceOfCustomer LoRA adapter for track B / examinee 15.

This deliberately has no hidden-evaluation code. It reads only the selected rows from
/data/voc/{train,validation}; checkpoint ranking uses validation greedy macro-F1.
Run setup with ``python train.py --prepare-only`` and training with
``torchrun --standalone --nproc_per_node 2 train.py``.
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import datetime as dt
import hashlib
import json
import math
import os
import random
import shutil
import sys
import tarfile
import tempfile
import time
from collections import deque
from pathlib import Path
from typing import Any

from voc_common import (
    ADAPTER_NAME, BASE_MODEL, CATEGORY_TO_LABEL, EXPECTED_TRAIN_COUNTS,
    EXPECTED_VAL_COUNTS, LABELS, N_TRAIN, N_VAL, SEED, TAG, TRAIN_SPLIT_SIZE,
    VAL_SPLIT_SIZE, class_counts, load_prompt, load_split, metrics, parse_label,
    parse_utc, preprocess, row_id, select_rows, sha256_file, sha256_text,
    target_text, utc_now_iso_ms,
)

EPOCHS = 1
GLOBAL_BATCH = 32
PER_DEVICE_BATCH = 8
GRAD_ACCUM = 2
LR = 2e-4
WARMUP_STEPS = 10
OVERSAMPLE_MULTIPLIERS = {"pos": 2, "neu": 1, "neg": 1, "q": 5}
MAX_LENGTH = 640
LORA_TARGETS = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]
TRAIN_COLUMNS = ["tag", "ts_utc", "step", "epoch", "train_loss", "lr", "gpu_mem_mb"]
VAL_COLUMNS = ["tag", "ts_utc", "epoch", "step", "val_loss", "val_metric"]


def default_results_root() -> Path:
    return Path(os.environ.get("VOC_RESULTS_ROOT", str(Path.home() / "hw" / "results")))


def atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def selected_rows(root: Path) -> tuple[list[dict], list[dict], list[int], list[int]]:
    # These are the only split paths opened by training. Never add a test path here.
    raw_train = load_split(root / "train")
    raw_val = load_split(root / "validation")
    if len(raw_train) != TRAIN_SPLIT_SIZE or len(raw_val) != VAL_SPLIT_SIZE:
        raise RuntimeError(
            f"dataset row counts differ from PROBLEM.md: train={len(raw_train)}, "
            f"validation={len(raw_val)}"
        )
    train_idx = select_rows(TRAIN_SPLIT_SIZE, N_TRAIN)
    val_idx = select_rows(VAL_SPLIT_SIZE, N_VAL)

    def normalize(rows: list[dict], indices: list[int]) -> list[dict]:
        out = []
        for i in indices:
            row = rows[i]
            category = int(row["category"])
            if category not in CATEGORY_TO_LABEL:
                raise RuntimeError(f"unexpected category {category} at source row {i}")
            text = preprocess(str(row["texts"] or ""))
            out.append({"source_row": i, "id": row_id("train" if rows is raw_train else "val", i),
                        "text": text, "label": CATEGORY_TO_LABEL[category]})
        return out

    train = normalize(raw_train, train_idx)
    val = normalize(raw_val, val_idx)
    train_counts = class_counts(r["label"] for r in train)
    val_counts = class_counts(r["label"] for r in val)
    if train_counts != EXPECTED_TRAIN_COUNTS or val_counts != EXPECTED_VAL_COUNTS:
        raise RuntimeError(
            "selected class counts do not match B08's source-order sanity check; "
            f"train={train_counts}, val={val_counts}"
        )
    return train, val, train_idx, val_idx


def oversample_train_only(rows: list[dict], *, batch_multiple: int = GLOBAL_BATCH,
                          seed: int = SEED) -> list[dict]:
    """Repeat only selected train examples; validation is never passed to this helper."""
    if not rows:
        raise ValueError("cannot oversample an empty training split")
    if batch_multiple < 1:
        raise ValueError("batch_multiple must be positive")
    expanded = [row for label in LABELS for row in rows
                if row["truth"] == label
                for _ in range(OVERSAMPLE_MULTIPLIERS[label])]
    unknown = {row["truth"] for row in rows} - set(LABELS)
    if unknown:
        raise ValueError(f"unexpected training labels: {sorted(unknown)}")
    # DDP needs the same full number of examples on each rank and every accumulated
    # optimizer step must contain GLOBAL_BATCH rows. Add deterministic train-only repeats.
    rng = random.Random(seed)
    while len(expanded) % batch_multiple:
        expanded.append(expanded[rng.randrange(len(expanded))])
    return expanded


def prepare_artifacts(data_root: Path, results_root: Path) -> tuple[list[dict], list[dict]]:
    train, val, train_idx, val_idx = selected_rows(data_root)
    out = results_root / "train"
    out.mkdir(parents=True, exist_ok=True)
    split = {
        "tag": TAG,
        "seed": SEED,
        "train": [{"id": r["id"], "sha256": sha256_text(r["text"])} for r in train],
        "val": [{"id": r["id"], "sha256": sha256_text(r["text"])} for r in val],
    }
    atomic_json(out / "split.json", split)
    tc = class_counts(r["label"] for r in train)
    vc = class_counts(r["label"] for r in val)
    card = "\n".join([
        "# DATA-CARD · VoiceOfCustomer · Track B",
        "",
        f"Tag: `{TAG}`  ", f"Dataset: `pythainlp/wisesight_sentiment`  ",
        f"Seed: `{SEED}` (derived from the assigned nonce)  ",
        "Selection: sorted `random.Random(SEED).sample(...)`; source rows are zero-based.  ",
        "Text: first 500 Unicode code points, then trim; only selected train and validation rows are used.",
        "",
        "| Split | pos | neu | neg | q | Total |",
        "|---|---:|---:|---:|---:|---:|",
        f"| train | {tc['pos']} | {tc['neu']} | {tc['neg']} | {tc['q']} | {len(train)} |",
        f"| validation | {vc['pos']} | {vc['neu']} | {vc['neg']} | {vc['q']} | {len(val)} |",
        "",
        "The `test` split and unselected rows were not read for training or checkpoint selection.",
        "",
    ])
    (out / "DATA-CARD.md").write_text(card, encoding="utf-8")
    return train, val


def _lazy_training_imports():
    try:
        import numpy as np
        import torch
        import torch.distributed as dist
        from peft import LoraConfig, get_peft_model
        from torch.nn.utils.rnn import pad_sequence
        from torch.utils.data import DataLoader, Dataset
        from transformers import AutoModelForCausalLM, AutoTokenizer, get_cosine_schedule_with_warmup, set_seed
    except ImportError as exc:
        raise SystemExit(
            "Training needs torch, transformers, peft, numpy, datasets/pyarrow; "
            "use the course CUDA image. CPU smoke mode uses only the standard library."
        ) from exc
    return locals()


def _encode_prompt(tokenizer, text: str, system: str, max_length: int = MAX_LENGTH) -> list[int]:
    messages = [{"role": "system", "content": system}, {"role": "user", "content": text}]
    ids = tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True)
    ids = list(ids)
    if len(ids) > max_length:
        # The fixed system/template is never cut. Caller shrinks customer text first.
        raise ValueError("prompt alone exceeds max_length")
    return ids


def encode_example(tokenizer, row: dict, system: str) -> dict:
    original = row["text"]
    text = original

    def full_and_prefix(value: str):
        messages = [{"role": "system", "content": system}, {"role": "user", "content": value}]
        prefix = list(tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True))
        full_messages = messages + [{"role": "assistant", "content": target_text(row["label"])}]
        full = list(tokenizer.apply_chat_template(full_messages, tokenize=True, add_generation_prompt=False))
        return prefix, full

    prefix, full = full_and_prefix(text)
    # Keep the full answer and trim only the tail of customer text if needed.
    if len(full) > MAX_LENGTH:
        lo, hi = 0, len(text)
        best = None
        while lo <= hi:
            mid = (lo + hi) // 2
            p, f = full_and_prefix(text[:mid])
            if len(f) <= MAX_LENGTH and len(p) <= len(f):
                best, lo = (p, f, text[:mid]), mid + 1
            else:
                hi = mid - 1
        if best is None:
            raise RuntimeError("system prompt plus target cannot fit max_length=640")
        prefix, full, text = best
    if len(prefix) > len(full):
        raise RuntimeError("chat template prefix is longer than its completed message")
    labels = [-100] * len(prefix) + full[len(prefix):]
    if len(labels) != len(full) or all(x == -100 for x in labels):
        raise RuntimeError("target tokens were lost while building labels")
    return {"input_ids": full, "labels": labels, "length": len(full),
            "truncated": text != original, "id": row["id"], "truth": row["label"],
            "prompt_ids": prefix}


def _grouped_order(lengths: list[int], batch_size: int, seed: int, epoch: int) -> list[int]:
    """Shuffle mega-batches by length while retaining deterministic row coverage."""
    rng = random.Random(seed + epoch)
    indices = list(range(len(lengths)))
    rng.shuffle(indices)
    mega = max(batch_size * 50, batch_size)
    chunks = [indices[i:i + mega] for i in range(0, len(indices), mega)]
    for chunk in chunks:
        chunk.sort(key=lambda i: lengths[i], reverse=True)
    rng.shuffle(chunks)
    return [i for chunk in chunks for i in chunk]


def _collate(rows: list[dict], pad_id: int, torch, pad_sequence) -> dict:
    ids = [torch.tensor(r["input_ids"], dtype=torch.long) for r in rows]
    labels = [torch.tensor(r["labels"], dtype=torch.long) for r in rows]
    input_ids = pad_sequence(ids, batch_first=True, padding_value=pad_id)
    label_ids = pad_sequence(labels, batch_first=True, padding_value=-100)
    attention = torch.zeros_like(input_ids)
    for index, source in enumerate(ids):
        attention[index, :len(source)] = 1
    return {"input_ids": input_ids, "attention_mask": attention, "labels": label_ids}


def _local_validation_loss(model, rows: list[dict], rank: int, world: int, tokenizer, torch, pad_sequence, device) -> float:
    model.eval()
    local = rows[rank::world]
    total_loss = 0.0
    total_tokens = 0
    batch_size = 16  # global validation batch 32 across the two replicas
    with torch.no_grad():
        for offset in range(0, len(local), batch_size):
            batch_rows = local[offset:offset + batch_size]
            batch = _collate(batch_rows, tokenizer.pad_token_id, torch, pad_sequence)
            batch = {k: v.to(device) for k, v in batch.items()}
            with torch.autocast("cuda", dtype=torch.bfloat16):
                output = model(**batch)
            n_tokens = int((batch["labels"][:, 1:] != -100).sum().item())
            total_loss += float(output.loss.detach().float().item()) * n_tokens
            total_tokens += n_tokens
            del output, batch
    stats = torch.tensor([total_loss, total_tokens], device=device, dtype=torch.float64)
    torch.distributed.all_reduce(stats)
    model.train()
    return float((stats[0] / stats[1]).item()) if stats[1].item() else float("inf")


def _validation_predictions(model, val_rows: list[dict], val_enc: list[dict], tokenizer,
                            system: str, rank: int, world: int, torch, device) -> tuple[list[str], list[str]]:
    model.eval()
    local_records = [(idx, val_rows[idx], val_enc[idx]) for idx in range(rank, len(val_rows), world)]
    local_pred = []
    batch_size = 16
    base_model = model.module if hasattr(model, "module") else model
    with torch.no_grad():
        for offset in range(0, len(local_records), batch_size):
            records = local_records[offset:offset + batch_size]
            # left padding is required for batched causal generation.
            prompts = [r[2]["prompt_ids"] for r in records]
            width = max(map(len, prompts))
            input_ids = torch.full((len(prompts), width), tokenizer.pad_token_id,
                                   dtype=torch.long, device=device)
            attention = torch.zeros_like(input_ids)
            for i, ids in enumerate(prompts):
                input_ids[i, width-len(ids):] = torch.tensor(ids, dtype=torch.long, device=device)
                attention[i, width-len(ids):] = 1
            with torch.autocast("cuda", dtype=torch.bfloat16):
                generated = base_model.generate(input_ids=input_ids, attention_mask=attention,
                                                do_sample=False, max_new_tokens=16,
                                                pad_token_id=tokenizer.pad_token_id,
                                                eos_token_id=tokenizer.eos_token_id)
            decoded = tokenizer.batch_decode(generated[:, width:], skip_special_tokens=True)
            for (idx, _row, _enc), text in zip(records, decoded):
                pred, _err = parse_label(text)
                local_pred.append((idx, pred))
    gathered: list[Any] = [None] * world
    torch.distributed.all_gather_object(gathered, local_pred)
    ordered: list[str | None] = [None] * len(val_rows)
    for part in gathered:
        for idx, pred in part:
            ordered[idx] = pred
    model.train()
    return [r["label"] for r in val_rows], ordered  # type: ignore[return-value]


def _phase_start_seconds() -> float:
    raw = os.environ.get("TRAIN_PHASE_START_UTC")
    if not raw:
        return time.time()
    try:
        return parse_utc(raw)
    except Exception as exc:
        raise SystemExit(f"invalid TRAIN_PHASE_START_UTC: {raw!r}") from exc


def _write_csv_header(path: Path, columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerow(columns)


def train(data_root: Path, results_root: Path, prompt_file: Path | None) -> None:
    deps = _lazy_training_imports()
    np, torch, dist = deps["np"], deps["torch"], deps["dist"]
    LoraConfig, get_peft_model = deps["LoraConfig"], deps["get_peft_model"]
    AutoModelForCausalLM, AutoTokenizer = deps["AutoModelForCausalLM"], deps["AutoTokenizer"]
    get_cosine_schedule_with_warmup, set_seed = deps["get_cosine_schedule_with_warmup"], deps["set_seed"]
    pad_sequence = deps["pad_sequence"]

    if not torch.cuda.is_available():
        raise SystemExit("GPU training requires CUDA; use --smoke for the CPU-only preflight")
    world = int(os.environ.get("WORLD_SIZE", "1"))
    rank = int(os.environ.get("RANK", "0"))
    local_rank = int(os.environ.get("LOCAL_RANK", "0"))
    if world != 2:
        raise SystemExit("B08 recipe requires torchrun --standalone --nproc_per_node 2")
    if not dist.is_initialized():
        dist.init_process_group(backend="nccl", init_method="env://")
    torch.cuda.set_device(local_rank)
    device = torch.device("cuda", local_rank)
    if torch.cuda.device_count() < 2:
        raise SystemExit("two visible CUDA devices are required")

    # Prompt is fixed before training; this script never reads hidden-eval input.
    system, prompt_hash = load_prompt(prompt_file or (results_root / "train" / "prompt.md"))
    train_rows, val_rows = prepare_artifacts(data_root, results_root) if rank == 0 else (None, None)
    dist.barrier()
    if rank != 0:
        train_rows, val_rows, _, _ = selected_rows(data_root)
    assert train_rows is not None and val_rows is not None

    set_seed(SEED)  # before both base-model setup and PEFT's initial adapter weights
    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL, use_fast=True)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "right"
    train_enc = [encode_example(tokenizer, row, system) for row in train_rows]
    effective_train_enc = oversample_train_only(train_enc)
    val_enc = [encode_example(tokenizer, row, system) for row in val_rows]
    steps_per_epoch = len(effective_train_enc) // GLOBAL_BATCH
    total_steps = EPOCHS * steps_per_epoch
    if len(effective_train_enc) % GLOBAL_BATCH or steps_per_epoch < 1:
        raise RuntimeError("oversampled train rows must form complete global batches")
    truncated_rows = sum(int(x["truncated"]) for x in train_enc)
    if rank == 0:
        out = results_root / "train"
        _write_csv_header(out / "train-log.csv", TRAIN_COLUMNS)
        _write_csv_header(out / "val-log.csv", VAL_COLUMNS)

    model = AutoModelForCausalLM.from_pretrained(
        BASE_MODEL, torch_dtype=torch.bfloat16, attn_implementation="sdpa",
        low_cpu_mem_usage=True,
    )
    # from_pretrained() returns in eval mode; gradient checkpointing requires train mode.
    model.train()
    model.config.use_cache = False
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model.enable_input_require_grads()
    lora = LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, bias="none",
                      task_type="CAUSAL_LM", target_modules=LORA_TARGETS)
    model = get_peft_model(model, lora)
    if rank == 0:
        trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
        if trainable != 33_030_144:
            raise RuntimeError(f"unexpected LoRA trainable parameter count: {trainable}")
    model.to(device)
    model.train()
    model = torch.nn.parallel.DistributedDataParallel(
        model, device_ids=[local_rank], output_device=local_rank,
        find_unused_parameters=False,
    )
    model.train()
    optimizer = torch.optim.AdamW(
        [p for p in model.parameters() if p.requires_grad], lr=LR,
        betas=(0.9, 0.999), weight_decay=0.0, fused=True,
    )
    scheduler = get_cosine_schedule_with_warmup(
        optimizer, num_warmup_steps=WARMUP_STEPS, num_training_steps=total_steps,
    )
    outdir = results_root / "train"
    # B08 keeps intermediate candidates on the persistent Modal volume; only the selected
    # portable archive belongs in results/train/weights and in the GitHub Release.
    checkpoints = Path(os.environ.get("VOC_CHECKPOINT_ROOT", "/vol/run15b/train"))
    checkpoints.mkdir(parents=True, exist_ok=True)
    phase_start = _phase_start_seconds()
    deadline = phase_start + 52 * 60
    rolling_step_times: deque[float] = deque(maxlen=20)
    previous_step = time.monotonic()
    global_step = 0
    candidates: list[dict] = []
    stop_reason = "completed"
    train_log = (outdir / "train-log.csv").open("a", encoding="utf-8", newline="") if rank == 0 else None
    train_writer = csv.DictWriter(train_log, fieldnames=TRAIN_COLUMNS) if train_log else None

    try:
        for epoch in range(EPOCHS):
            order = _grouped_order([x["length"] for x in effective_train_enc],
                                   PER_DEVICE_BATCH * world, SEED, epoch)
            # Build each global micro-batch from adjacent lengths, then shard it per rank.
            global_batches = [order[i:i + PER_DEVICE_BATCH * world]
                              for i in range(0, len(order), PER_DEVICE_BATCH * world)]
            batches = [batch[rank * PER_DEVICE_BATCH:(rank + 1) * PER_DEVICE_BATCH]
                       for batch in global_batches]
            expected_micro_batches = steps_per_epoch * GRAD_ACCUM
            if len(batches) != expected_micro_batches:
                raise RuntimeError(
                    f"expected {expected_micro_batches} micro-batches/rank/epoch, got {len(batches)}"
                )
            for batch_start in range(0, len(batches), GRAD_ACCUM):
                if rank == 0:
                    torch.cuda.reset_peak_memory_stats(device)
                optimizer.zero_grad(set_to_none=True)
                losses = []
                for micro in range(GRAD_ACCUM):
                    ids = batches[batch_start + micro]
                    batch = _collate([effective_train_enc[i] for i in ids],
                                     tokenizer.pad_token_id, torch, pad_sequence)
                    batch = {k: v.to(device, non_blocking=True) for k, v in batch.items()}
                    sync = contextlib.nullcontext() if micro == GRAD_ACCUM - 1 else model.no_sync()
                    with sync:
                        with torch.autocast("cuda", dtype=torch.bfloat16):
                            loss = model(**batch).loss
                        losses.append(float(loss.detach().float().item()))
                        (loss / GRAD_ACCUM).backward()
                    del batch, loss
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                used_lr = float(optimizer.param_groups[0]["lr"])
                optimizer.step()
                scheduler.step()
                global_step += 1
                now_mono = time.monotonic()
                rolling_step_times.append(now_mono - previous_step)
                previous_step = now_mono

                rank_loss = torch.tensor(sum(losses) / len(losses), dtype=torch.float64, device=device)
                dist.all_reduce(rank_loss)
                rank_loss /= world
                stop_tensor = torch.zeros(1, dtype=torch.int32, device=device)
                if rank == 0:
                    avg_step = sum(rolling_step_times) / len(rolling_step_times)
                    # Keep the recipe's 90s validation + 120s finalize reserve.
                    if time.time() + avg_step + 210 > deadline:
                        stop_tensor.fill_(1)
                dist.broadcast(stop_tensor, src=0)
                stop_after_step = bool(stop_tensor.item())
                if rank == 0 and train_writer:
                    epoch_value = epoch + ((batch_start // GRAD_ACCUM + 1) / steps_per_epoch)
                    train_writer.writerow({
                        "tag": TAG, "ts_utc": utc_now_iso_ms(), "step": global_step,
                        "epoch": f"{epoch_value:.6f}", "train_loss": f"{rank_loss.item():.8f}",
                        "lr": f"{used_lr:.10g}",
                        "gpu_mem_mb": int(torch.cuda.max_memory_allocated(device) / (1024 * 1024)),
                    })
                    train_log.flush()
                if stop_after_step:
                    stop_reason = "time_budget"
                    break

            # Every complete epoch and the final time-guard step is a checkpoint candidate.
            val_loss = _local_validation_loss(model, val_enc, rank, world, tokenizer, torch, pad_sequence, device)
            truth, pred = _validation_predictions(model, val_rows, val_enc, tokenizer, system,
                                                 rank, world, torch, device)
            val_metric = metrics(truth, pred)["macro_f1_raw"]
            epoch_value = (global_step / steps_per_epoch)
            checkpoint_name = f"checkpoint-{global_step}"
            if rank == 0:
                checkpoint_dir = checkpoints / checkpoint_name
                checkpoint_dir.mkdir(parents=True, exist_ok=True)
                unwrapped = model.module
                unwrapped.save_pretrained(checkpoint_dir, safe_serialization=True)
                with (outdir / "val-log.csv").open("a", encoding="utf-8", newline="") as vf:
                    csv.DictWriter(vf, fieldnames=VAL_COLUMNS).writerow({
                        "tag": TAG, "ts_utc": utc_now_iso_ms(), "epoch": f"{epoch_value:.6f}",
                        "step": global_step, "val_loss": f"{val_loss:.8f}",
                        "val_metric": f"{val_metric:.4f}",
                    })
                candidates.append({"name": checkpoint_name, "step": global_step,
                                   "epoch": epoch_value, "val_loss": val_loss,
                                   "val_metric": val_metric})
            dist.barrier()
            if stop_after_step or global_step >= total_steps:
                break

        if rank == 0:
            if not candidates:
                raise RuntimeError("training produced no validation checkpoint candidate")
            # Higher unrounded validation macro-F1, then lower val loss, then lower step.
            best = sorted(candidates, key=lambda c: (-c["val_metric"], c["val_loss"], c["step"]))[0]
            selected_dir = checkpoints / best["name"]
            weights_dir = outdir / "weights"
            weights_dir.mkdir(parents=True, exist_ok=True)
            archive = weights_dir / "adapter.tar.gz"
            fd, tmp_name = tempfile.mkstemp(prefix="adapter-", suffix=".tar.gz", dir=weights_dir)
            os.close(fd)
            try:
                with tarfile.open(tmp_name, "w:gz") as tar:
                    for name in ("adapter_config.json", "adapter_model.safetensors"):
                        source = selected_dir / name
                        if not source.is_file():
                            raise RuntimeError(f"missing adapter asset {source}")
                        tar.add(source, arcname=name)
                os.replace(tmp_name, archive)
            finally:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)
            elapsed = max(0.0, time.time() - phase_start)
            gpu_names = [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]
            versions = {
                "python": sys.version.split()[0], "torch": torch.__version__,
                "transformers": __import__("transformers").__version__,
                "peft": __import__("peft").__version__,
                "numpy": np.__version__,
            }
            config = {
                "tag": TAG, "base_model": BASE_MODEL, "method": "lora", "seed": SEED,
                "epochs": EPOCHS, "batch_size": GLOBAL_BATCH,
                "per_device_batch_size": PER_DEVICE_BATCH,
                "gradient_accumulation_steps": GRAD_ACCUM, "learning_rate": LR,
                "train_source_rows": len(train_enc), "train_effective_rows": len(effective_train_enc),
                "train_effective_class_counts": class_counts(row["truth"] for row in effective_train_enc),
                "oversample_multipliers": OVERSAMPLE_MULTIPLIERS,
                "optimizer_steps_per_epoch": steps_per_epoch, "total_optimizer_steps": total_steps,
                "lora_rank": 16, "lora_alpha": 32, "lora_dropout": 0.05,
                "lora_target": LORA_TARGETS, "max_length": MAX_LENGTH,
                "truncated_rows": truncated_rows, "gpus": 2, "world_size": world,
                "gpu_names": gpu_names, "warmup_steps": WARMUP_STEPS,
                "lr_scheduler": "cosine", "gradient_checkpointing": True,
                "group_by_length": True,
                "val_metric": "macro_f1 (PROBLEM §6) greedy max_new_tokens=16 on 800 val rows",
                "selected_checkpoint": best["name"], "selected_metric_raw": best["val_metric"],
                "selected_val_loss": best["val_loss"], "stop_reason": stop_reason,
                "train_seconds": round(elapsed, 3), "prompt_sha256": prompt_hash,
                "versions": versions,
            }
            atomic_json(outdir / "train-config.json", config)
            _plot_curves(outdir / "train-log.csv", outdir / "val-log.csv", outdir / "curves.png")
            model_card = {
                "tag": TAG, "base_model": BASE_MODEL, "train_seconds": round(elapsed, 3),
                "best_epoch": best["epoch"], "selected_checkpoint": best["name"],
                "selection": "validation macro_f1 descending, val_loss ascending, step ascending",
                "files": [{"name": "adapter.tar.gz", "sha256": sha256_file(archive),
                           "bytes": archive.stat().st_size}],
            }
            atomic_json(outdir / "model-card.json", model_card)
            print(json.dumps({"status": "complete", "selected_checkpoint": best["name"],
                              "stop_reason": stop_reason, "train_seconds": round(elapsed, 3)}))
    finally:
        if train_log:
            train_log.close()
        dist.barrier()
        dist.destroy_process_group()


def _plot_curves(train_csv: Path, val_csv: Path, target: Path) -> None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise RuntimeError("matplotlib is required to write curves.png") from exc
    with train_csv.open(encoding="utf-8", newline="") as f:
        train = list(csv.DictReader(f))
    with val_csv.open(encoding="utf-8", newline="") as f:
        vals = list(csv.DictReader(f))
    fig, axes = plt.subplots(1, 2, figsize=(12, 4), dpi=140)
    axes[0].plot([int(r["step"]) for r in train], [float(r["train_loss"]) for r in train], lw=0.8)
    axes[0].set(title="Train loss", xlabel="Optimizer step", ylabel="Loss")
    if vals:
        x = [float(r["epoch"]) for r in vals]
        axes[1].plot(x, [float(r["val_loss"]) for r in vals], marker="o", label="val_loss")
        axes[1].set_ylabel("Loss")
        second = axes[1].twinx()
        second.plot(x, [float(r["val_metric"]) for r in vals], marker="s", color="tab:orange", label="macro_f1")
        second.set_ylabel("Macro-F1")
    axes[1].set(title="Validation", xlabel="Epoch")
    fig.tight_layout()
    target.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(target)
    plt.close(fig)


def cpu_smoke() -> None:
    # Covers the CPU-available contract and selection logic without importing a GPU stack.
    assert SEED == 2700152016
    a = select_rows(TRAIN_SPLIT_SIZE, N_TRAIN)
    b = select_rows(TRAIN_SPLIT_SIZE, N_TRAIN)
    assert a == b and len(a) == 8000 and a == sorted(a) and len(set(a)) == 8000
    assert len(select_rows(VAL_SPLIT_SIZE, N_VAL)) == 800
    assert sha256_text("ไทย") == hashlib.sha256("ไทย".encode()).hexdigest()
    label, error = parse_label('{"label": "neg"}')
    assert label == "neg" and error is None
    assert parse_label("not-json")[0] is None
    assert GLOBAL_BATCH == PER_DEVICE_BATCH * 2 * GRAD_ACCUM
    sample = ([{"truth": "pos"}] * 2 + [{"truth": "neu"}] * 3 +
              [{"truth": "neg"}] * 2 + [{"truth": "q"}])
    effective = oversample_train_only(sample, batch_multiple=GLOBAL_BATCH)
    counts = class_counts(row["truth"] for row in effective)
    assert counts["pos"] >= 4 and counts["q"] >= 5
    assert len(effective) % GLOBAL_BATCH == 0
    print("CPU smoke: PASS (seed, deterministic splits, labels, train-only oversampling, no hidden-eval access)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, default=Path(os.environ.get("VOC_DATA_ROOT", "/data/voc")))
    parser.add_argument("--results-root", type=Path, default=default_results_root())
    parser.add_argument("--prompt", type=Path, default=None)
    parser.add_argument("--prepare-only", action="store_true", help="create setup split.json and DATA-CARD.md")
    parser.add_argument("--smoke", action="store_true", help="CPU-only preflight; no data or model is loaded")
    args = parser.parse_args()
    if args.smoke:
        cpu_smoke()
    elif args.prepare_only:
        prepare_artifacts(args.data_root, args.results_root)
        print(f"prepared {args.results_root / 'train' / 'split.json'} and DATA-CARD.md")
    else:
        train(args.data_root, args.results_root, args.prompt)


if __name__ == "__main__":
    main()
