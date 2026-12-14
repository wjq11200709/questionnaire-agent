# -*- coding: utf-8 -*-
"""
题型分类模型训练：bert-base-chinese 微调，5 类。
数据：model_train/train.tsv / test.tsv（label\ttext）
输出：model_train/qtype_bert/（模型+分词器）+ 训练日志
"""
import os, sys, io, json
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")

import torch
from torch.utils.data import Dataset, DataLoader
from transformers import BertTokenizerFast, BertForSequenceClassification, get_linear_schedule_with_warmup
from sklearn.metrics import accuracy_score, f1_score, classification_report

BASE = r"C:\Users\wjq\WorkBuddy\2026-10-17-12-56-43\model_train"
LABELS = ["scale", "single", "multi", "multi_text", "open"]
L2I = {l: i for i, l in enumerate(LABELS)}

def load_tsv(path):
    texts, labels = [], []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line:
                continue
            lab, txt = line.split("\t", 1)
            texts.append(txt)
            labels.append(L2I[lab])
    return texts, labels

class QDataset(Dataset):
    def __init__(self, texts, labels, tokenizer, max_len=48):
        self.enc = tokenizer(texts, truncation=True, padding="max_length", max_length=max_len)
        self.labels = labels
    def __len__(self):
        return len(self.labels)
    def __getitem__(self, i):
        item = {k: torch.tensor(v[i]) for k, v in self.enc.items()}
        item["labels"] = torch.tensor(self.labels[i])
        return item

def main():
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print("device:", device)
    if device == "cuda":
        print("gpu:", torch.cuda.get_device_name(0))

    tokenizer = BertTokenizerFast.from_pretrained(os.path.join(BASE, "bert-base-chinese"))
    model = BertForSequenceClassification.from_pretrained(os.path.join(BASE, "bert-base-chinese"), num_labels=len(LABELS))
    model.to(device)

    tr_x, tr_y = load_tsv(os.path.join(BASE, "train.tsv"))
    te_x, te_y = load_tsv(os.path.join(BASE, "test.tsv"))
    train_ds = QDataset(tr_x, tr_y, tokenizer)
    test_ds = QDataset(te_x, te_y, tokenizer)
    train_dl = DataLoader(train_ds, batch_size=64, shuffle=True)
    test_dl = DataLoader(test_ds, batch_size=128)

    epochs = 3
    opt = torch.optim.AdamW(model.parameters(), lr=2e-5)
    total = len(train_dl) * epochs
    sched = get_linear_schedule_with_warmup(opt, int(total * 0.1), total)

    for ep in range(epochs):
        model.train()
        loss_sum, n = 0.0, 0
        for step, batch in enumerate(train_dl):
            batch = {k: v.to(device) for k, v in batch.items()}
            out = model(**batch)
            out.loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step(); sched.step(); opt.zero_grad()
            loss_sum += out.loss.item(); n += 1
            if step % 20 == 0:
                print(f"ep{ep+1} step{step}/{len(train_dl)} loss={out.loss.item():.4f}", flush=True)
        print(f"epoch {ep+1} avg loss {loss_sum/n:.4f}", flush=True)

    model.eval()
    preds, gold = [], []
    with torch.no_grad():
        for batch in test_dl:
            batch = {k: v.to(device) for k, v in batch.items()}
            logits = model(**batch).logits
            preds += logits.argmax(-1).cpu().tolist()
            gold += batch["labels"].cpu().tolist()
    acc = accuracy_score(gold, preds)
    f1 = f1_score(gold, preds, average="macro")
    print(f"TEST acc={acc:.4f} macro-F1={f1:.4f}")
    print(classification_report(gold, preds, target_names=LABELS, digits=4))

    save_dir = os.path.join(BASE, "qtype_bert")
    model.save_pretrained(save_dir)
    tokenizer.save_pretrained(save_dir)
    with open(os.path.join(save_dir, "labels.json"), "w", encoding="utf-8") as f:
        json.dump(LABELS, f, ensure_ascii=False)
    with open(os.path.join(BASE, "train_report.txt"), "w", encoding="utf-8") as f:
        f.write(f"acc={acc:.4f}\nmacro_f1={f1:.4f}\n")
        f.write(classification_report(gold, preds, target_names=LABELS, digits=4))
    print("saved to", save_dir)

if __name__ == "__main__":
    main()
