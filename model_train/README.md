# 模型训练产物说明

## 两个小模型
- `qtype_bert/` ：题型识别小模型（bert-base-chinese 微调，**5 类**：scale / single / multi / multi_text / open，测试集 acc=1.0）
  加载：`BertForSequenceClassification.from_pretrained("model_train/qtype_bert", local_files_only=True)`
  应用内统一走 `model_inference.predict_question_types()`，不要各自加载。
- `careless_model.joblib` ：无效作答识别模型（6 维作答特征 + HistGradientBoosting，留出集 AUC=0.9957 / F1=0.9596）
  加载：`joblib.load("model_train/careless_model.joblib")`，应用内用 `model_inference.score_careless()`。

## 主项目接入方式（v3.1）
- 题型识别：`categorical_stats.detect_column_types_fused(df, scale_hint)`（新增）
  规则引擎负责结构证据（0/1 多选列、分隔符多选、管理员列、预处理已确认的文字量表），
  小模型负责题面语义；一致即采用，分歧且模型置信度 ≥0.70 由模型覆盖，低置信保留规则并标"待人工确认"。
  仅规则：`detect_column_types()` 保持原样，可随时回退。
- 无效作答：质量诊断页在原有"80% 连续相同"规则旁并列模型判定，四项指标（模型/重合/仅模型/仅规则）；
  Excel 报告新增"无效作答模型"工作表，Markdown 报告数据概况里加一行模型判定数。
- 依赖：`transformers`（含 tokenizers）+ `torch`。项目 `.venv` 缺失这些包，用项目根目录
  `启动_带小模型.bat` 启动（指向 `C:\Users\wjq\.venv-bert-qt`，该环境继承 anaconda 的 streamlit/pandas/torch）。
  若用无 transformers 的 Python 启动，`model_inference` 会自动降级为纯规则引擎，页面标注原因，不会报错。
- 覆盖路径：`QAGENT_MODEL_DIR` 环境变量可指向别处的权重目录。

## 训练与评估脚本
- `extract_questions.py` / `real_questions.json` ：从真实问卷提取题面与题型
- `gen_dataset.py` / `train.tsv` / `test.tsv` ：4800 条合成训练数据（9:1 划分，固定种子 2026）
- `train_bert.py` ：题型识别模型训练脚本
- `compare_eval.py` / `summarize.py` ：91 道真实题面上的规则法对比评估
- `train_careless.py` / `train_careless2.py` ：无效作答模型训练脚本（特征工程 + HGB，与 App 口径对齐）
- `careless_report.json` / `compare_report.json` / `train_report.txt` ：评估报告
- `smoke_test.py` / `apptest_smoke.py` / `app_fullrun.py` ：接入后的自检（推理、编译、整链路）
  跑法：`C:\Users\wjq\.venv-bert-qt\Scripts\python.exe model_train\smoke_test.py`

## 预训练底座（未随附，体积 400MB）
重新训练时需先下载 bert-base-chinese 到 `model_train/bert-base-chinese/`：
    python download_bert.py
（脚本内置镜像与重试逻辑）
