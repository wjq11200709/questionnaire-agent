# -*- coding: utf-8 -*-
"""模型接入冒烟测试：不启动 Streamlit，直接验证推理模块与融合逻辑。

跑法（在项目根目录）：
    C:\\Users\\wjq\\.venv-bert-qt\\Scripts\\python.exe model_train\\smoke_test.py
输出写入 model_train/smoke_test_out.txt，便于核对。
"""
import os, sys, io, json, traceback

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QAGENT_MODEL_DIR", os.path.join(ROOT, "model_train"))

import numpy as np
import pandas as pd

import model_inference as mi
import categorical_stats as cs
import stats_func
from data_prep import prepare_survey_data

XLSX = os.path.join(ROOT, "《在线英语学习网站各种因素对课程购买意愿的影响》.xlsx")
out = []


def log(*a):
    line = " ".join(str(x) for x in a)
    out.append(line)
    print(line, flush=True)


def main():
    log("=" * 70)
    log("python:", sys.executable)
    log("模型目录:", mi.model_dir())
    log("题型模型:", mi.qtype_status())
    log("无效作答模型:", mi.careless_status())

    # ---------- 1. 题型识别：单条 + 批量
    log("\n[1] 题型模型单条推理")
    samples = [
        "(打分题)1、我对该网站的课程内容感到满意",
        "(单选题)2、您的性别是",
        "(多选题)3、您使用过该平台的哪些功能",
        "4、您对该网站还有什么意见或建议（可多选并填写）",
        "5、请简要描述您使用该平台的感受",
    ]
    preds = mi.predict_question_types(samples)
    if preds:
        for text, (lab, prob) in zip(samples, preds):
            log(f"  {text}  ->  {lab}  ({prob:.3f})")
    else:
        log("  模型不可用，跳过（降级路径正常）")

    # ---------- 2. 真实问卷：规则 vs 融合
    log("\n[2] 真实问卷题型识别对比")
    raw = pd.read_excel(XLSX)
    clean, prep_log, likert = prepare_survey_data(raw)
    scale_hint = [d["字段"] for d in likert]
    log(f"  原始 {raw.shape} -> 预处理后 {clean.shape}，量表题 {len(scale_hint)} 道")

    rule_types = cs.detect_column_types(clean, scale_hint=scale_hint)
    fused, detail = cs.detect_column_types_fused(clean, scale_hint=scale_hint)
    diff = [(c, rule_types[c], fused[c]) for c in rule_types if rule_types[c] != fused[c]]
    log(f"  规则判定分布: {pd.Series(rule_types).value_counts().to_dict()}")
    log(f"  融合判定分布: {pd.Series(fused).value_counts().to_dict()}")
    log(f"  来源统计: {detail['判定来源'].value_counts().to_dict()}")
    log(f"  规则→融合发生变化的列（{len(diff)} 个）:")
    for c, a, b in diff:
        row = detail[detail["字段"] == c].iloc[0]
        log(f"    {c}: {a} -> {b} | 模型={row['模型判定']}({row['置信度']}) 来源={row['判定来源']}")
    pending = detail[detail["判定来源"] == "待人工确认"]
    log(f"  待人工确认 {len(pending)} 个: {pending['字段'].tolist()[:8]}")

    # ---------- 3. 无效作答：模型 vs 规则
    log("\n[3] 无效作答识别对比（19 道量表题口径）")
    q_cols = [c for c in clean.columns
              if str(c).startswith("(打分题)")
              or (str(c).startswith("(单选题)") and any(f"{k}、" in str(c) for k in (16, 17, 18, 19)))]
    log(f"  量表题列数: {len(q_cols)}")
    _, idx80 = stats_func.check_straight_line(clean, q_cols)
    _, idx100 = stats_func.check_straight_line(clean, q_cols, ratio=1.0)
    res = mi.score_careless(clean, q_cols)
    if res["prob"] is None:
        log("  模型不可用/不适用：", res["message"])
    else:
        m, r80, r100 = set(res["flag"]), set(idx80), set(idx100)
        log(f"  规则(80%)={len(r80)}  规则(全卷同一)={len(r100)}  模型={len(m)}")
        log(f"  模型∩规则80={len(m & r80)}  仅模型={len(m - r80)}  仅规则={len(r80 - m)}")
        log(f"  模型概率 top5: {np.round(np.sort(res['prob'])[::-1][:5], 3).tolist()}")
        log(f"  明细表前 3 行:\n{res['table'].head(3).to_string(index=False)}")

    # ---------- 4. 降级路径
    log("\n[4] 降级路径：模型目录指向不存在的路径")
    old = os.environ.get("QAGENT_MODEL_DIR")
    os.environ["QAGENT_MODEL_DIR"] = os.path.join(ROOT, "model_train_not_exist")
    mi._load_qtype.cache_clear()
    mi._load_careless.cache_clear()
    log("  题型:", mi.qtype_status())
    log("  无效作答:", mi.careless_status())
    degraded, deg_detail = cs.detect_column_types_fused(clean, scale_hint=scale_hint)
    log(f"  降级后融合结果与规则一致: {degraded == rule_types}")
    log(f"  降级来源统计: {deg_detail['判定来源'].value_counts().to_dict()}")
    if old is not None:
        os.environ["QAGENT_MODEL_DIR"] = old
    mi._load_qtype.cache_clear()
    mi._load_careless.cache_clear()
    log("  恢复后题型模型:", mi.qtype_status())


try:
    main()
except Exception:
    out.append("ERROR\n" + traceback.format_exc())
finally:
    with open(os.path.join(ROOT, "model_train", "smoke_test_out.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(out))
