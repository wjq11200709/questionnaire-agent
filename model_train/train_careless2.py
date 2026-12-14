# -*- coding: utf-8 -*-
"""
无效作答（careless responding）识别模型 v2 —— 与 App 规则口径对齐
量表列：15 道打分题 + 4 道单选前缀同意度题（Q16-19），共 19 题。
规则法基线：直接调用项目内 stats_func.check_straight_line（80% 比例档 + 100% 严格档）。
模型：特征工程 + HistGradientBoosting / LogisticRegression 对比。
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
sys.path.insert(0, r"E:\Research0\PythonProj\questionnaire-agent版本3")
from stats_func import check_straight_line

SRC = r"E:\Research0\PythonProj\questionnaire-agent版本3\《在线英语学习网站各种因素对课程购买意愿的影响》.xlsx"
df = pd.read_excel(SRC)
q_cols = [c for c in df.columns
          if str(c).startswith("(打分题)")
          or (str(c).startswith("(单选题)") and any(f"{k}、" in str(c) for k in (16, 17, 18, 19)))]
print(f"量表列数={len(q_cols)}")
# 文字型同意度转数值（与 App 预处理同思路）
LIKERT = {"非常同意": 5, "完全同意": 5, "同意": 4, "比较同意": 4, "一般": 3, "中立": 3,
          "不同意": 2, "比较不同意": 2, "非常不同意": 1, "完全不同意": 1, "很不同意": 1}
for c in q_cols:
    if df[c].dtype == object:
        df[c] = df[c].astype(str).str.strip().map(LIKERT).combine_first(pd.to_numeric(df[c], errors="coerce"))
X_real = df[q_cols].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=float)
assert not np.isnan(X_real).any(), "量表列仍有非数值"
n_items = X_real.shape[1]

# ---- App 规则基线 ----
_, straight_idx = check_straight_line(df, q_cols)            # >=80%
_, strict_idx = check_straight_line(df, q_cols, ratio=1.0)   # 全卷同一
rule_set = set(straight_idx); strict_set = set(strict_idx)
print(f"App 规则(>=80%): {len(rule_set)} | 严格(全卷同一): {len(strict_set)}")

def features(resp: np.ndarray) -> np.ndarray:
    m = resp.shape[0]
    same = (resp[:, 1:] == resp[:, :-1])
    runs = []
    for i in range(m):
        r = same[i].astype(int)
        best, cur = 1, 1
        for v in r:
            cur = cur + 1 if v else 1
            best = max(best, cur)
        runs.append(best)
    longstring = np.array(runs, float)
    irv = np.abs(np.diff(resp, axis=1)).mean(axis=1)
    n_uniq = (resp != resp[:, :1]).sum(axis=1) / n_items
    sd = resp.std(axis=1)
    mean = resp.mean(axis=1)
    mu, sigma = X_real.mean(axis=0), X_real.std(axis=0) + 1e-9
    zdev = (np.abs((resp - mu) / sigma)).sum(axis=1) / n_items
    return np.column_stack([longstring, irv, n_uniq, sd, mean, zdev])

def simulate(kind: str, n: int) -> np.ndarray:
    out = np.empty((n, n_items))
    for j in range(n_items):
        uniq = np.unique(X_real[:, j])
        out[:, j] = uniq[rng.integers(0, len(uniq), n)]
    if kind == "straight":
        for i in range(n):
            out[i, :] = rng.choice(np.unique(X_real[:, rng.integers(0, n_items)]))
    elif kind == "block":
        for i in range(n):
            k = rng.integers(2, 4)
            cuts = sorted(rng.choice(np.arange(1, n_items), k - 1, replace=False))
            for b in np.split(np.arange(n_items), cuts):
                out[i, b] = rng.choice(np.unique(X_real[:, b[0]]))
    elif kind == "zigzag":
        lo, hi = np.percentile(X_real[:, 0], [20, 80])
        for i in range(n):
            out[i, :] = rng.permutation([lo, hi] * (n_items // 2 + 1))[:n_items]
    return out

n_valid, per_type = 3600, 700
feats, labels = [], []
feats.append(features(X_real[rng.integers(0, len(X_real), n_valid)])); labels += [0] * n_valid
for kind in ["straight", "block", "random", "zigzag"]:
    feats.append(features(simulate(kind, per_type))); labels += [1] * per_type
F = np.vstack(feats); y = np.array(labels)
idx = rng.permutation(len(y))
tr, te = idx[:int(len(y) * 0.8)], idx[int(len(y) * 0.8):]

models = {"logreg": LogisticRegression(max_iter=2000),
          "hgb": HistGradientBoostingClassifier(random_state=SEED)}
best, best_auc, report = None, -1, {}
for name, mdl in models.items():
    mdl.fit(F[tr], y[tr])
    p = mdl.predict_proba(F[te])[:, 1]
    pred = (p >= 0.5).astype(int)
    auc = roc_auc_score(y[te], p)
    report[name] = {"auc": round(auc, 4), "f1": round(f1_score(y[te], pred), 4),
                    "precision": round(precision_score(y[te], pred), 4),
                    "recall": round(recall_score(y[te], pred), 4),
                    "cm": confusion_matrix(y[te], pred).tolist()}
    print(name, report[name])
    if auc > best_auc:
        best_auc, best = auc, (name, mdl)
name, mdl = best
print("BEST:", name)

# ---- 真实 300 份对比 ----
F_real = features(X_real)
p_real = mdl.predict_proba(F_real)[:, 1]
model_idx = set(np.where(p_real >= 0.5)[0].tolist())

def ov(a, b):
    return len(a & b)

res = {
    "rule80": len(rule_set), "rule100": len(strict_set), "model": len(model_idx),
    "m80_both": ov(model_idx, rule_set), "m80_only_model": len(model_idx - rule_set),
    "m80_only_rule": len(rule_set - model_idx),
    "m100_both": ov(model_idx, strict_set), "m100_only_model": len(model_idx - strict_set),
    "m100_only_rule": len(strict_set - model_idx),
    "model_extra_rows": sorted(model_idx - rule_set),
    "model_extra_probs": [round(float(p_real[i]), 3) for i in sorted(model_idx - rule_set)],
}
print(json.dumps(res, ensure_ascii=False, indent=1))

out = {"best_model": name, "n_items": n_items, "q_cols": [str(c) for c in q_cols],
       "train_valid": n_valid, "train_careless": per_type * 4,
       "test_metrics": report, "real_compare": res}
with open(os.path.join(BASE, "careless_report.json"), "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
import joblib
joblib.dump({"model": mdl, "model_name": name, "n_items": n_items, "columns": [str(c) for c in q_cols]},
            os.path.join(BASE, "careless_model.joblib"))
print("saved")
