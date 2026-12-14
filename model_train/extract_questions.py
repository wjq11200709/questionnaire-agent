# -*- coding: utf-8 -*-
"""提取三份问卷的题面与规则法题型判定，存为 JSON 供后续使用"""
import json, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
import pandas as pd
sys.path.insert(0, r"E:\Research0\PythonProj\questionnaire-agent版本3")
import categorical_stats as cs

FILES = [
    ("english", r"E:\Research0\PythonProj\questionnaire-agent版本3\《在线英语学习网站各种因素对课程购买意愿的影响》.xlsx"),
    ("student", r"E:\Research0\PythonProj\questionnaire-agent版本3\大学生理财产品选择情况.xlsx"),
    ("source", r"E:\Research0\PythonProj\questionnaire-agent版本3\问卷源数据.xlsx"),
]

out = {}
for tag, path in FILES:
    df = pd.read_excel(path)
    types = cs.detect_column_types(df)
    cols = []
    for c in df.columns:
        s = df[c]
        cols.append({
            "col": str(c),
            "rule_type": types.get(c, "unknown"),
            "n_unique": int(s.nunique(dropna=True)),
            "dtype": str(s.dtype),
            "sample": [str(x)[:40] for x in s.dropna().unique()[:5]],
        })
    out[tag] = {"rows": len(df), "cols": cols}
    print(f"[{tag}] rows={len(df)} cols={len(cols)}")

with open(r"C:\Users\wjq\WorkBuddy\2026-10-17-12-56-43\model_train\real_questions.json", "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
print("saved")
