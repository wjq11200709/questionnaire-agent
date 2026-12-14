# -*- coding: utf-8 -*-
import json, io, sys
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
rep = json.load(open(r"C:\Users\wjq\WorkBuddy\2026-10-17-12-56-43\model_train\compare_report.json", encoding="utf-8"))
from collections import Counter
for tag in ["english", "student", "source"]:
    rows = [r for r in rep if r["file"] == tag]
    print(tag, "total", len(rows), "agree", sum(1 for r in rows if r["agree"]))
# english 专项：Q8 与 16-19
print("\nenglish 关键列：")
for r in rep:
    if r["file"] == "english":
        c = r["col"]
        if any(k in c for k in ["打分题)8", "单选题)16", "单选题)17", "单选题)18", "单选题)19", "多选题)27"]):
            print(f"  {c[:38]}... 规则={r['rule']} 模型={r['model']}({r['conf']})")
