# -*- coding: utf-8 -*-
"""完整链路演练：给 app 喂真实 xlsx，并模拟点击"运行数据质量诊断"，验证两个模型在页面里真的跑通。

做法：monkeypatch st.file_uploader / st.button，然后 runpy 执行主脚本。
裸跑（无 Streamlit 服务）时组件是空实现，但业务代码全部执行，能暴露集成期错误。
"""
import os, sys, io, runpy, traceback

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = r"E:\Research0\PythonProj\questionnaire-agent版本3"
os.chdir(ROOT)
sys.path.insert(0, ROOT)
os.environ.setdefault("QAGENT_MODEL_DIR", os.path.join(ROOT, "model_train"))
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

XLSX = os.path.join(ROOT, "《在线英语学习网站各种因素对课程购买意愿的影响》.xlsx")
with open(XLSX, "rb") as f:
    DATA = f.read()

out = []
def log(*a):
    line = " ".join(str(x) for x in a)
    out.append(line); print(line, flush=True)

import streamlit as st

class FakeUpload:
    name = os.path.basename(XLSX)
    size = len(DATA)
    type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    def getvalue(self):
        return DATA

st.file_uploader = lambda *a, **k: FakeUpload()
_orig_button = st.button
def fake_button(label=None, *a, **k):
    text = str(label or "")
    if "运行数据质量诊断" in text:
        return True
    return False
st.button = fake_button

try:
    runpy.run_path(os.path.join(ROOT, "questionnaire_app.py"), run_name="__main__")
    log("APP SCRIPT RAN OK")
except SystemExit:
    log("APP SCRIPT EXITED (st.stop)")
except Exception:
    log("APP SCRIPT ERROR\n" + traceback.format_exc())

# 页面里生成的结果：从全局 res 里看不太可靠，改为独立复核融合函数
import pandas as pd
from data_prep import prepare_survey_data
import categorical_stats as cs
import model_inference as mi

raw = pd.read_excel(XLSX)
clean, _, likert = prepare_survey_data(raw)
scale_hint = [d["字段"] for d in likert]
fused, detail = cs.detect_column_types_fused(clean, scale_hint=scale_hint)
log("\n融合结果列数:", len(fused), "| 来源:", detail["判定来源"].value_counts().to_dict())
q_cols = [c for c in fused if fused[c] == "scale"]
res = mi.score_careless(clean, q_cols)
log("量表题（融合后）:", len(q_cols))
log("无效作答模型:", res["message"], "| 判定数:", len(res["flag"]))

with open(os.path.join(ROOT, "model_train", "app_run_out.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(out))
