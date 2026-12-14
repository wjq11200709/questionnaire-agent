# 第三方来源与许可说明

本文件记录本项目使用或参考的第三方代码、模型与数据，供课程审阅与后续维护时核对。

---

## 1. TirendazAcademy/PandasAI-Tutorials

- 仓库地址：https://github.com/TirendazAcademy/PandasAI-Tutorials
- 作者：Tirendaz Academy
- 本项目使用的部分：该仓库根目录下的两个文件
  - `questionnaire_app.py`（Streamlit + PandasAI 的问卷分析示例，111 行）
  - `stats_func.py`（11 个问卷统计函数）

**沿用的内容**

- Streamlit 页面骨架：文件上传 → 量表题多选 → 统计结果分块展示 → 导出 Excel，外加一个 PandasAI 自然语言问答页签；
- 统计函数的命名与调用接口：`check_missing`、`check_duplicate_sample`、`check_straight_line`、`desc_stats`、`calc_correlation`、`calc_reliability`、`calc_efa_kmo`、`harman_single_factor_test`、`auto_compare`、`batch_compare`、`export_excel`。

**在本项目中的改动**

- 11 个函数全部重写或大幅扩展，`stats_func.py` 与上游同名文件的文本相似度为 0.11，函数体相似度多在 0.1–0.5 之间；统计函数总数由 11 个扩展到 20 余个；
- 上游的「PandasAI + LiteLLM 直连问答」改为「规划器 — 执行器 — 校验器」结构：大模型只产出分析计划与变量建议，统计计算全部由确定性函数执行，执行前需用户确认；
- 新增智能预处理（文字量表转 1–5 分、多选拆分）、题型识别（规则 + 自训 BERT 融合）、无效作答识别模型、报告导出（Excel + Markdown）、H5 结果页等模块；
- 页面结构由「两个页签」扩展为完整的分步流程，新增题型确认、质量诊断、分析配置、报告导出四个工作区。

**许可状况**

该仓库未见 LICENSE 文件。按 GitHub 的默认规则，无许可声明即视为保留所有权利（All rights reserved），不自动授予复制、修改与再分发许可。

因此本项目：

- 不声明开源许可证，不用于任何商业分发；
- 仅作为课程作业与教学演示使用，未对外提供服务；
- 如原作者对上述使用方式有异议，请在 issue 中告知，我们会在确认后删除相关代码或替换实现。

若后续需要以开源方式发布，应先行联系原作者取得授权，或用独立的实现替换这两个文件中的上游代码。

---

## 2. 预训练模型

| 模型 | 提供方 | 许可 | 用途 |
|---|---|---|---|
| bert-base-chinese | Google Research | Apache-2.0 | 题型识别小模型的微调底座 |
| Qwen2.5 | 阿里巴巴通义千问 | Apache-2.0 | 本地推理，用于研究目标理解与变量推荐（经 Ollama 调用，不修改权重） |

两个自训模型（题型识别、无效作答识别）的权重由本项目训练产生，训练脚本与评估结果见 `model_train/`。

---

## 3. 主要第三方库

pandas、numpy、scipy、statsmodels、pingouin、streamlit、matplotlib、openpyxl、XlsxWriter、scikit-learn、joblib、torch、transformers。

以上均以运行时依赖的方式调用，未修改其源码。其中 pingouin 为 GPL-3.0，本项目仅调用其公开接口、不修改也不分发其代码，课程用途不受影响；若未来对外分发，需重新评估该依赖的许可影响。

---

## 4. 示例数据

`问卷源数据.xlsx`、`大学生理财产品选择情况.xlsx` 与在线英语学习网站问卷数据均为课程演示用，已去除姓名、手机号、IP 等可直接识别个人身份的信息，仅保留作答内容与题项得分。请勿将其用于本课程之外的用途。

---

## 5. 引用方式

如在本课程报告或其他文档中引用本项目的上游来源，建议格式：

> Tirendaz Academy. (2024). *PandasAI-Tutorials* [GitHub repository]. https://github.com/TirendazAcademy/PandasAI-Tutorials
