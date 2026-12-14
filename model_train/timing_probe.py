# -*- coding: utf-8 -*-
import os, sys, time
ROOT = r"E:\Research0\PythonProj\questionnaire-agent版本3"
sys.path.insert(0, ROOT)
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

t0 = time.time()
import pandas as pd
import model_inference as mi
import categorical_stats as cs
from data_prep import prepare_survey_data
t_import = time.time() - t0

raw = pd.read_excel(os.path.join(ROOT, "《在线英语学习网站各种因素对课程购买意愿的影响》.xlsx"))
clean, _, likert = prepare_survey_data(raw)
scale_hint = [d["字段"] for d in likert]

t1 = time.time()
fused, detail = cs.detect_column_types_fused(clean, scale_hint=scale_hint)
t_cold = time.time() - t1

t2 = time.time()
_ = mi.predict_question_types(list(clean.columns))
t_warm = time.time() - t2

lines = [f"import {t_import:.2f}s", f"fusion cold (含加载模型) {t_cold:.2f}s",
         f"fusion warm (仅推理 28 列) {t_warm:.2f}s",
         f"来源 {detail['判定来源'].value_counts().to_dict()}"]
open(os.path.join(ROOT, "model_train", "timing_out.txt"), "w", encoding="utf-8").write("\n".join(lines))
