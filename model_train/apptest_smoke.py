# -*- coding: utf-8 -*-
"""语法编译 + Streamlit AppTest 冒烟（无上传文件场景）。"""
import os, sys, io, py_compile, traceback

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = r"E:\Research0\PythonProj\questionnaire-agent版本3"
os.chdir(ROOT)
sys.path.insert(0, ROOT)
os.environ.setdefault("QAGENT_MODEL_DIR", os.path.join(ROOT, "model_train"))
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

out = []
def log(*a):
    line = " ".join(str(x) for x in a)
    out.append(line); print(line, flush=True)

files = ["questionnaire_app.py", "categorical_stats.py", "report_export.py",
         "model_inference.py", "stats_func.py", "data_prep.py", "plain_language.py"]
for f in files:
    try:
        py_compile.compile(os.path.join(ROOT, f), doraise=True)
        log("COMPILE OK", f)
    except Exception as e:
        log("COMPILE FAIL", f, e)

# AppTest：模拟无上传文件的首页渲染
try:
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(os.path.join(ROOT, "questionnaire_app.py"), default_timeout=180)
    at.run()
    log("APPTEST exception:", at.exception)
    log("APPTEST markdown blocks:", len(at.markdown))
except Exception:
    log("APPTEST FAILED\n" + traceback.format_exc())

with open(os.path.join(ROOT, "model_train", "apptest_out.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(out))
