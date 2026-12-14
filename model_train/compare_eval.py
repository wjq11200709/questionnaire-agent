# -*- coding: utf-8 -*-
"""
对比评估：规则法 (detect_column_types) vs 训练模型 (qtype_bert)
在三份真实问卷的全部题面上逐列对比，输出差异清单与 Q8 专项验证。
"""
import os, sys, io, json
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")

import torch
from transformers import BertTokenizerFast, BertForSequenceClassification
import pandas as pd

BASE = r"C:\Users\wjq\WorkBuddy\2026-10-17-12-56-43\model_train"
sys.path.insert(0, r"E:\Research0\PythonProj\questionnaire-agent版本3")
import categorical_stats as cs

MODEL = os.path.join(BASE, "qtype_bert")
LABELS = json.load(open(os.path.join(MODEL, "labels.json"), encoding="utf-8"))

tok = BertTokenizerFast.from_pretrained(MODEL)
model = BertForSequenceClassification.from_pretrained(MODEL)
model.eval()

def predict(texts):
    enc = tok(texts, truncation=True, padding=True, max_length=48, return_tensors="pt")
    with torch.no_grad():
        logits = model(**enc).logits
    probs = torch.softmax(logits, -1)
    conf, idx = probs.max(-1)
    return [(LABELS[i], float(c)) for i, c in zip(idx.tolist(), conf.tolist())]

FILES = [
    ("english", r"E:\Research0\PythonProj\questionnaire-agent版本3\《在线英语学习网站各种因素对课程购买意愿的影响》.xlsx"),
    ("student", r"E:\Research0\PythonProj\questionnaire-agent版本3\大学生理财产品选择情况.xlsx"),
    ("source", r"E:\Research0\PythonProj\questionnaire-agent版本3\问卷源数据.xlsx"),
]

report = []
diff_count = 0
total = 0
for tag, path in FILES:
    df = pd.read_excel(path)
    rule = cs.detect_column_types(df)
    cols = [str(c) for c in df.columns]
    preds = predict(cols)
    for col, (lab, conf) in zip(cols, preds):
        r = rule.get(col, "unknown")
        # 规则法的 ignore/unknown 与模型五分类不直接可比，标记出来
        agree = (r == lab)
        if not agree:
            diff_count += 1
        total += 1
        report.append({"file": tag, "col": col, "rule": r, "model": lab, "conf": round(conf, 3), "agree": agree})

with open(os.path.join(BASE, "compare_report.json"), "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)

print(f"total={total} agree={total-diff_count} diff={diff_count}")
print("\n--- 差异明细 ---")
for r in report:
    if not r["agree"]:
        print(f"[{r['file']}] {r['col'][:45]} | 规则={r['rule']} 模型={r['model']}({r['conf']})")

print("\n--- Q8 专项 ---")
for r in report:
    if r["file"] == "english" and r["col"].startswith("(打分题)8"):
        print(r)
