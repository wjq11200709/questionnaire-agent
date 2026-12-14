# -*- coding: utf-8 -*-
"""验证权重包解压后能直接被 model_inference 加载。"""
import os, sys, zipfile, tempfile, shutil
ROOT = r"E:\Research0\PythonProj\questionnaire-agent版本3"
ZIP = r"C:\Users\wjq\WorkBuddy\2026-10-17-12-56-43\问卷Agent_发给组员\问卷Agent_模型权重包.zip"
sys.path.insert(0, ROOT)
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

tmp = tempfile.mkdtemp(prefix="wcheck_")
with zipfile.ZipFile(ZIP) as zf:
    bad = zf.testzip()
    zf.extractall(tmp)

os.environ["QAGENT_MODEL_DIR"] = os.path.join(tmp, "model_train")
import model_inference as mi
mi._load_qtype.cache_clear(); mi._load_careless.cache_clear()

lines = [f"testzip bad: {bad}", "qtype: " + mi.qtype_status(), "careless: " + mi.careless_status()]
preds = mi.predict_question_types(["(打分题)1、我对该课程的师资力量感到满意", "(单选题)2、您的性别是"])
lines.append("pred: " + str(preds))
import pandas as pd
df = pd.DataFrame({
    "(打分题)1、题": [5, 3, 3, 4],
    "(打分题)2、题": [5, 3, 3, 2],
    "(打分题)3、题": [5, 3, 3, 5],
    "(打分题)4、题": [5, 4, 3, 3],
})
res = mi.score_careless(df, list(df.columns))
lines.append("careless: " + res["message"] + " flags=" + str(res["flag"]))
lines.append("prob=" + str([round(float(x), 3) for x in (res["prob"] if res["prob"] is not None else [])]))
open(os.path.join(ROOT, "model_train", "zip_verify_out.txt"), "w", encoding="utf-8").write("\n".join(lines))
shutil.rmtree(tmp, ignore_errors=True)
