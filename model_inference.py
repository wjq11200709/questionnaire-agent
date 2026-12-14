"""训练好的小模型推理接口 —— 题型识别（BERT）与无效作答识别（HGB）。

设计三条原则：
1. 懒加载：进程内首次调用才载入权重（BERT 约 410MB），不拖慢页面启动；
2. 优雅降级：依赖（transformers / torch / joblib）或权重缺失时返回 None，
   调用方沿用规则引擎，绝不抛异常打断分析流程；
3. 路径可配：默认读项目内 model_train/，可用环境变量 QAGENT_MODEL_DIR 覆盖。

模型来源见 model_train/README.md：
  - qtype_bert/           bert-base-chinese 微调，5 类题型，测试集 acc=1.0
  - careless_model.joblib 6 维作答特征 + HistGradientBoosting，留出集 AUC=0.9957
"""

from __future__ import annotations

import os
import json
from functools import lru_cache

import numpy as np
import pandas as pd

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")   # anaconda OMP 冲突
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

_MODEL_DIR_ENV = "QAGENT_MODEL_DIR"
_DEFAULT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "model_train")

QTYPE_LABELS_PATH = "labels.json"
QTYPE_WEIGHT_DIR = "qtype_bert"
CARELESS_WEIGHT = "careless_model.joblib"
QTYPE_CONF_FLOOR = 0.70      # 与规则分歧时，模型置信度达到此值才覆盖
CARELESS_THRESHOLD = 0.50    # 无效作答判定阈值

# 文字型李克特选项 → 1~5 分（模型训练时的映射，推理端保持一致）
LIKERT_MAP = {
    "非常同意": 5, "完全同意": 5, "很同意": 5,
    "同意": 4, "比较同意": 4, "基本同意": 4,
    "一般": 3, "中立": 3, "说不清": 3,
    "不同意": 2, "比较不同意": 2,
    "非常不同意": 1, "完全不同意": 1, "很不同意": 1,
}


def model_dir() -> str:
    """模型根目录（可用 QAGENT_MODEL_DIR 指向别处）。"""
    return os.environ.get(_MODEL_DIR_ENV) or _DEFAULT_DIR


def _path(*parts) -> str:
    return os.path.join(model_dir(), *parts)


# ---------------------------------------------------------------- 题型识别（BERT）
@lru_cache(maxsize=1)
def _load_qtype():
    """载入 BERT 题型分类器，失败返回 None（含原因）。"""
    weight_dir = _path(QTYPE_WEIGHT_DIR)
    if not os.path.isdir(weight_dir):
        return None, f"未找到题型模型目录：{weight_dir}"
    try:
        import torch
        from transformers import BertTokenizerFast, BertForSequenceClassification
    except Exception as exc:  # 依赖缺失（启动环境未装 transformers）
        return None, f"缺少 transformers/torch：{type(exc).__name__}: {exc}"

    try:
        tokenizer = BertTokenizerFast.from_pretrained(weight_dir, local_files_only=True)
        model = BertForSequenceClassification.from_pretrained(weight_dir, local_files_only=True)
        model.eval()
        labels = ["scale", "single", "multi", "multi_text", "open"]
        label_file = _path(QTYPE_WEIGHT_DIR, QTYPE_LABELS_PATH)
        if os.path.exists(label_file):
            with open(label_file, encoding="utf-8") as f:
                labels = json.load(f)
        return {"tokenizer": tokenizer, "model": model, "labels": labels,
                "torch": torch, "device": "cpu"}, "ok"
    except Exception as exc:
        return None, f"题型模型载入失败：{type(exc).__name__}: {exc}"


def qtype_available() -> bool:
    """题型模型是否可用（不触发完整推理，仅确认依赖与权重）。"""
    bundle, _ = _load_qtype()
    return bundle is not None


def qtype_status() -> str:
    """题型模型的可用状态说明，供界面展示。"""
    bundle, msg = _load_qtype()
    if bundle is None:
        return msg
    return f"题型模型已加载（bert 微调，{len(bundle['labels'])} 类）"


def predict_question_types(texts, batch_size: int = 32):
    """批量预测题型。

    返回 [(label, prob), ...]，顺序与 texts 一致；模型不可用时返回 None。
    prob 为模型对所选类别的 softmax 置信度。
    """
    bundle, _ = _load_qtype()
    if bundle is None or not texts:
        return None
    torch, model, tokenizer = bundle["torch"], bundle["model"], bundle["tokenizer"]
    out = []
    try:
        with torch.no_grad():
            for start in range(0, len(texts), batch_size):
                chunk = [str(t) for t in texts[start:start + batch_size]]
                enc = tokenizer(chunk, truncation=True, padding=True,
                                max_length=48, return_tensors="pt")
                logits = model(**enc).logits
                probs = torch.softmax(logits, dim=-1).cpu().numpy()
                for row in probs:
                    idx = int(row.argmax())
                    out.append((bundle["labels"][idx], float(row[idx])))
    except Exception:
        return None
    return out


# ------------------------------------------------------- 无效作答识别（HGB + 特征）
@lru_cache(maxsize=1)
def _load_careless():
    path = _path(CARELESS_WEIGHT)
    if not os.path.exists(path):
        return None, f"未找到无效作答模型：{path}"
    try:
        import joblib
        bundle = joblib.load(path)
    except Exception as exc:
        return None, f"无效作答模型载入失败：{type(exc).__name__}: {exc}"
    if isinstance(bundle, dict) and "model" in bundle:
        return bundle, "ok"
    return {"model": bundle, "model_name": "unknown"}, "ok"


def careless_available() -> bool:
    bundle, _ = _load_careless()
    return bundle is not None


def careless_status() -> str:
    bundle, msg = _load_careless()
    if bundle is None:
        return msg
    return f"无效作答模型已加载（{bundle.get('model_name', 'model')}）"


def _to_numeric_matrix(df: pd.DataFrame, q_cols):
    """取量表列并转数值：文字型李克特按映射表转 1~5，缺失按列中位数补齐。"""
    frame = df[q_cols].copy()
    for col in frame.columns:
        if frame[col].dtype == object:
            frame[col] = (frame[col].astype(str).str.strip().map(LIKERT_MAP)
                          .combine_first(pd.to_numeric(frame[col], errors="coerce")))
        else:
            frame[col] = pd.to_numeric(frame[col], errors="coerce")
    frame = frame.apply(lambda s: s.fillna(s.median()), axis=0)
    matrix = frame.to_numpy(dtype=float)
    if np.isnan(matrix).any():          # 整列都是缺失时中位数也是 NaN
        matrix = np.nan_to_num(matrix, nan=3.0)
    return matrix


def careless_features(matrix: np.ndarray) -> np.ndarray:
    """6 维作答特征，与训练脚本 train_careless2.py 完全一致。

    [最长连续相同段, 相邻题平均绝对差(IRV), 偏离首题的比例,
     作答标准差, 作答均值, 逐题 z 偏离均值]
    """
    matrix = np.asarray(matrix, dtype=float)
    if matrix.ndim == 1:
        matrix = matrix.reshape(1, -1)
    n_rows, n_items = matrix.shape
    same = (matrix[:, 1:] == matrix[:, :-1])
    runs = np.ones(n_rows, dtype=float)
    for i in range(n_rows):
        best, cur = 1, 1
        for flag in same[i]:
            cur = cur + 1 if flag else 1
            best = max(best, cur)
        runs[i] = best
    irv = np.abs(np.diff(matrix, axis=1)).mean(axis=1)
    n_uniq = (matrix != matrix[:, :1]).sum(axis=1) / n_items
    sd = matrix.std(axis=1)
    mean = matrix.mean(axis=1)
    mu, sigma = matrix.mean(axis=0), matrix.std(axis=0) + 1e-9
    zdev = (np.abs((matrix - mu) / sigma)).sum(axis=1) / n_items
    return np.column_stack([runs, irv, n_uniq, sd, mean, zdev])


def score_careless(df: pd.DataFrame, q_cols, threshold: float = CARELESS_THRESHOLD):
    """对每位受访者打"无效作答"概率。

    返回 dict：
      prob    —— 与 df 行序对齐的概率数组（模型不可用时为 None）
      flag    —— 概率 >= threshold 的行索引（DataFrame 原索引）
      table   —— 明细表（序号/概率/最长连续相同/IRV），供界面展示
      message —— 状态说明
    """
    bundle, msg = _load_careless()
    if bundle is None:
        return {"prob": None, "flag": [], "table": None, "message": msg}

    q_cols = [c for c in q_cols if c in df.columns]
    if len(q_cols) < 3:
        return {"prob": None, "flag": [], "table": None,
                "message": "量表题少于 3 道，无效作答模型不适用。"}

    matrix = _to_numeric_matrix(df, q_cols)
    if len(matrix) == 0 or matrix.shape[1] < 2:
        return {"prob": None, "flag": [], "table": None,
                "message": "有效作答行不足，跳过模型判定。"}
    try:
        features = careless_features(matrix)
        prob = bundle["model"].predict_proba(features)[:, 1]
    except Exception as exc:
        return {"prob": None, "flag": [], "table": None,
                "message": f"模型打分失败：{type(exc).__name__}: {exc}"}

    flag = [df.index[i] for i in np.where(prob >= threshold)[0]]
    table = pd.DataFrame({
        "行号": [int(i) + 1 for i in range(len(prob))],
        "无效概率": np.round(prob, 3),
        "最长连续相同": features[:, 0].astype(int),
        "相邻题平均差": np.round(features[:, 1], 3),
    })
    table = table.sort_values("无效概率", ascending=False).head(20)
    note = (f"模型判定 {len(flag)} 份（阈值 {threshold}）"
            f"；特征口径与训练一致（6 维）")
    return {"prob": prob, "flag": flag, "table": table, "message": note,
            "n_items": len(q_cols)}
