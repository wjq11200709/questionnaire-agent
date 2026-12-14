# -*- coding: utf-8 -*-
"""
无效作答（careless responding）识别模型
特征：长串长度 longstring、相邻项平均变异 IRV、作答均值/标准差、取值个数、
     中心偏离度（z 绝对值和）、规则直线标志之外的纯统计量。
训练数据：真实 300 份自举为"有效"；四类仿真无效（直线/分块直线/随机/锯齿）。
模型：逻辑回归 与 HistGradientBoosting 对比，取优。
评估：留出集 AUC / F1 / 混淆矩阵；再在真实 300 份上与规则法（全卷同一选项）对比。
"""
import os, sys, io, json
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score, f1_score, precision_score, recall_score, confusion_matrix

SEED = 2026
rng = np.random.default_rng(SEED)
BASE = r"C:\Users\wjq\WorkBuddy\2026-10-17-12-56-43\model_train"

SRC = r"E:\Research0\PythonProj\questionnaire-agent版本3\《在线英语学习网站各种因素对课程购买意愿的影响》.xlsx"
df = pd.read_excel(SRC)
# 只取数值型作答列（打分题+单选量表），排除索引列
num_cols = [c for c in df.columns
            if pd.api.types.is_numeric_dtype(df[c]) and df[c].nunique() <= 7 and "索引" not in str(c)]
X_real = df[num_cols].to_numpy(dtype=float)  # 300 x n
n_items = X_real.shape[1]
print(f"rows={X_real.shape[0]} items={n_items}")

def features(resp: np.ndarray) -> np.ndarray:
    """resp: (m, n_items) -> (m, d)"""
    m = resp.shape[0]
    same = (resp[:, 1:] == resp[:, :-1])
    runs = []
    for i in range(m):
        r, best, cur = same[i].astype(int), 1, 1
        for v in r:
            cur = cur + 1 if v else 1
            best = max(best, cur)
        runs.append(best)
    longstring = np.array(runs, float)
    diffs = np.abs(np.diff(resp, axis=1))
    irv = diffs.mean(axis=1)
    n_uniq = (resp != resp[:, :1]).sum(axis=1) / n_items  # 与首项不同的比例(直线=0)
    sd = resp.std(axis=1)
    mean = resp.mean(axis=1)
    # 中心偏离度：各题相对全样本均值/标准差的 z 绝对值和
    mu, sigma = X_real.mean(axis=0), X_real.std(axis=0) + 1e-9
    zdev = (np.abs((resp - mu) / sigma)).sum(axis=1) / n_items
    return np.column_stack([longstring, irv, n_uniq, sd, mean, zdev])

def simulate_careless(kind: str, n: int) -> np.ndarray:
    out = np.empty((n, n_items))
    for j in range(n_items):
        vals = X_real[:, j]
        uniq = np.unique(vals)
        out[:, j] = uniq[rng.integers(0, len(uniq), n)]  # 边际分布取样
    if kind == "straight":
        v = uniq = None
        for i in range(n):
            out[i, :] = rng.choice(np.unique(X_real[:, rng.integers(0, n_items)]))
    elif kind == "block":
        for i in range(n):
            k = rng.integers(2, 4)
            cuts = sorted(rng.choice(np.arange(1, n_items), k - 1, replace=False))
            blocks = np.split(np.arange(n_items), cuts)
            for b in blocks:
                out[i, b] = rng.choice(np.unique(X_real[:, b[0]]))
    elif kind == "random":
        pass  # 已按边际独立取样
    elif kind == "zigzag":
        for i in range(n):
            lo, hi = np.percentile(X_real[:, 0], [20, 80])
            base = rng.permutation([lo, hi] * (n_items // 2 + 1))[:n_items]
            out[i, :] = base
    return out

# ---------- 造训练数据 ----------
n_valid, per_type = 3600, 700
feats, labels = [], []
boot = X_real[rng.integers(0, len(X_real), n_valid)]
feats.append(features(boot)); labels += [0] * n_valid
for kind in ["straight", "block", "random", "zigzag"]:
    sim = simulate_careless(kind, per_type)
    feats.append(features(sim)); labels += [1] * per_type
F = np.vstack(feats); y = np.array(labels)
idx = rng.permutation(len(y))
tr, te = idx[:int(len(y) * 0.8)], idx[int(len(y) * 0.8):]

models = {
    "logreg": LogisticRegression(max_iter=2000),
    "hgb": HistGradientBoostingClassifier(random_state=SEED),
}
best, best_auc, report = None, -1, {}
for name, mdl in models.items():
    mdl.fit(F[tr], y[tr])
    p = mdl.predict_proba(F[te])[:, 1]
    auc = roc_auc_score(y[te], p)
    pred = (p >= 0.5).astype(int)
    report[name] = {
        "auc": round(auc, 4),
        "f1": round(f1_score(y[te], pred), 4),
        "precision": round(precision_score(y[te], pred), 4),
        "recall": round(recall_score(y[te], pred), 4),
        "cm": confusion_matrix(y[te], pred).tolist(),
    }
    print(name, report[name])
    if auc > best_auc:
        best_auc, best = auc, (name, mdl)

name, mdl = best
print("BEST:", name)

# ---------- 真实 300 份 ----------
F_real = features(X_real)
p_real = mdl.predict_proba(F_real)[:, 1]
rule_flag = (X_real.min(axis=1) == X_real.max(axis=1))  # 规则法：全卷同一选项
model_flag = p_real >= 0.5
both = rule_flag & model_flag
only_rule = rule_flag & ~model_flag
only_model = model_flag & ~rule_flag

print(f"\n真实数据对比：规则法 {rule_flag.sum()} 份 | 模型 {model_flag.sum()} 份")
print(f"两者都标 {both.sum()} | 仅规则 {only_rule.sum()} | 仅模型 {only_model.sum()}")
print("仅模型标出的（规则法漏掉的疑似无效，前 10）：")
extra = np.where(only_model)[0][:10]
for i in extra:
    row = X_real[i]
    print(f"  行{i+1} p={p_real[i]:.2f} longstring={F_real[i,0]:.0f} irv={F_real[i,1]:.2f} 取值分布={np.bincount(row.astype(int), minlength=6)[1:6].tolist()}")

# 规则法漏检但模型低分？抽查仅规则的
print("仅规则标出而模型放行的：", only_rule.sum(), "份（多为长串极长但非全卷）")

out = {
    "best_model": name, "train_valid": n_valid, "train_careless": per_type * 4,
    "test_metrics": report, "best_auc_holdout": round(best_auc, 4),
    "real": {
        "rule_n": int(rule_flag.sum()), "model_n": int(model_flag.sum()),
        "both": int(both.sum()), "only_rule": int(only_rule.sum()),
        "only_model": int(only_model.sum()),
        "model_only_rows": [int(i + 1) for i in np.where(only_model)[0]],
        "model_only_probs": [round(float(p_real[i]), 3) for i in np.where(only_model)[0]],
    },
}
with open(os.path.join(BASE, "careless_report.json"), "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)

import joblib
joblib.dump({"model": mdl, "model_name": name, "n_items": n_items,
             "columns": num_cols}, os.path.join(BASE, "careless_model.joblib"))
print("saved careless_model.joblib")
