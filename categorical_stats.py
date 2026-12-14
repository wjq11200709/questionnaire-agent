"""Helpers for detecting and summarizing categorical questionnaire answers.

v2.0 修正了两个会导致统计"静默失真"的问题：
1. 多选题分隔符只认中英文逗号，而问卷星/腾讯问卷常用 ┋ │ | / 等符号，
   导致 4 道多选题被当成"开放题"整列丢掉 → 现在统一走 data_prep.split_multi_answer；
2. "(跳过)" 这类问卷系统跳过标记被当成一类有效答案 → 现在按缺失处理；
3. 文字型量表被转成 1~5 分后，纯靠数据无法区分它和"数字编码的单选题"，
   因此支持传入 scale_hint（预处理阶段识别出的量表列），让自动识别更准。
"""

from collections import Counter
import re

import numpy as np
import pandas as pd

from data_prep import (
    detect_multi_separator,
    is_missing_token,
    split_multi_answer,
    looks_like_multi_text,
)

DETECT_VERSION = "3.1"
__all__ = [
    "DETECT_VERSION",
    "detect_column_types",
    "detect_column_types_llm",
    "detect_column_types_fused",
    "single_choice_stats",
    "group_multi_choice_cols",
    "multi_choice_stats",
    "multi_choice_stats_from_text",
    "detect_demographics",
    "demographic_summary",
    "single_choice_mode",
    "cross_table",
]

# 人口学变量关键词（用于自动识别「样本背景分析」列）
_DEMO_KEYWORDS = {
    "gender": ("性别", "男", "女"),
    "age": ("年龄", "岁"),
    "education": ("学历", "文化程度"),
    "income": ("收入", "月薪", "生活费", "工资"),
    "region": ("地区", "省份", "城市", "所在地"),
    "occupation": ("职业", "工作", "行业", "岗位"),
    "marriage": ("婚姻", "婚否"),
}

_QUESTION_NUMBER = re.compile(r"^\s*(\d+)\s*[、.．．)]")
_OPTION_MARKER = re.compile(r"[（(]\s*[A-Za-z][.．、)]")
_ADMIN_COLUMNS = {"序号", "索引", "编号", "提交答卷时间", "所用时间", "来源", "来源详情", "来自IP", "总分"}
# 量表题关键词（参考《问卷SPSS分析指南》：量表题用于测量态度/看法，通常是李克特式有序选项）
_SCALE_WORDS = (
    "满意", "同意", "认同", "程度", "评价", "符合", "频率", "打分", "意愿", "重要",
    "喜欢", "支持", "倾向", "倾向于", "推荐", "愿意", "信心", "信任", "依赖",
    "感知", "认为", "觉得", "看法", "态度", "意见", "体验", "感受", "期望",
    "帮助", "有用", "有效", "方便", "容易", "简单", "清晰", "明确", "准确",
    "效率", "效果", "质量", "价值", "影响", "作用", "贡献", "意义",
    "非常", "极其", "比较", "一般", "中立", "无所谓", "不确定",
)
# 非量表题关键词（人口学/分类题，取值之间无序）
_NON_SCALE_WORDS = (
    "性别", "年龄", "学历", "文化程度", "收入", "月薪", "生活费", "工资",
    "地区", "省份", "城市", "所在地", "职业", "工作", "行业", "岗位",
    "婚姻", "婚否", "年级", "专业", "院系", "学校", "单位", "公司",
    "民族", "政治面貌", "户口", "户籍", "是否", "有无",
)


def _question_name(column):
    name = str(column)
    match = _QUESTION_NUMBER.match(name)
    return match.group(1) if match else name.split("(", 1)[0].strip()


def _is_binary(series):
    values = pd.to_numeric(series.dropna(), errors="coerce")
    return len(values) == series.notna().sum() and values.isin([0, 1]).all()


def _valid_values(series):
    """去掉 NaN 与跳过标记后的有效答案。"""
    values = series.dropna()
    return values[~values.map(is_missing_token)]


def _is_scale_keyword(name):
    """列名是否包含量表题特征词。"""
    return any(w in name for w in _SCALE_WORDS)


def _is_non_scale_keyword(name):
    """列名是否包含非量表题（人口学/分类）特征词。"""
    return any(w in name for w in _NON_SCALE_WORDS)


def detect_column_types(df, scale_hint=None):
    """Guess column types. Callers can correct ambiguous guesses in the editor.

    scale_hint: 预处理阶段已确认的文字型量表列（会被优先判为 scale）。

    识别规则（参考《问卷SPSS分析指南》中量表题 vs 非量表题的区分）：
      - 预处理已转成 1~5 分的文字型量表 → scale；
      - 数值列且取值 2~7 档、列名含态度/看法类关键词 → scale；
      - 数值列且取值较多、或列名含人口学关键词 → single/open；
      - 文本列按多选分隔符 / 唯一值数量判定 multi_text / single / open。
    """
    scale_hint = set(scale_hint or [])
    result = {}
    for column in df.columns:
        name = str(column)
        series = df[column]
        values = _valid_values(series)
        if name in _ADMIN_COLUMNS or values.empty:
            result[column] = "ignore"
        elif column in scale_hint:
            # 预处理已认定为有序量表（1~5 分），无需再猜
            result[column] = "scale"
        elif _is_binary(series) and _OPTION_MARKER.search(name):
            result[column] = "multi"
        elif pd.api.types.is_numeric_dtype(series):
            unique = values.nunique()
            if unique <= 1:
                result[column] = "unknown"
            elif 2 <= unique <= 7 and _is_scale_keyword(name) and not _is_non_scale_keyword(name):
                result[column] = "scale"
            elif unique <= 12:
                result[column] = "single"
            else:
                result[column] = "open"
        else:
            text = values.astype(str).str.strip()
            # 先看是不是"一格多答案"的文本型多选（两级分隔符 + 共现率校验）
            if detect_multi_separator(text) is not None:
                result[column] = "multi_text"
            elif text.nunique() <= min(12, max(2, len(text) // 2)):
                result[column] = "single"
            else:
                result[column] = "open"
    return result


def detect_column_types_fused(df, scale_hint=None, use_model=True):
    """规则引擎 + 题型小模型融合识别（v3.1 主链路）。

    分工：规则引擎负责"结构性证据"（0/1 多选列、多选分隔符、管理员列、
    预处理已确认的文字量表），小模型负责"题面语义"（规则只看关键词，
    遇到"我认为该网站提供优质内容"这类无量表词的态度题会误判成单选题）。

    融合策略：
      - 结构证据优先，不被模型覆盖；
      - 模型与规则一致 → 采用（来源=一致）；
      - 分歧且模型置信度 >= QTYPE_CONF_FLOOR → 采用模型（来源=模型覆盖）；
      - 分歧且置信度不足 → 保留规则，标"待人工确认"。

    返回 (types, detail)：types 为 {列名: 题型}；detail 为 DataFrame，
    含 字段 / 规则判定 / 模型判定 / 置信度 / 判定来源 / 说明 六列。
    """
    base = detect_column_types(df, scale_hint=scale_hint)
    scale_hint = set(scale_hint or [])

    detail_rows = []
    model_preds = None
    model_msg = "未启用"
    if use_model:
        try:
            import model_inference as mi
            model_msg = mi.qtype_status()
            model_preds = mi.predict_question_types([str(c) for c in df.columns])
            floor = mi.QTYPE_CONF_FLOOR
        except Exception as exc:      # 模块缺失也不影响规则引擎
            model_msg = f"模型不可用：{type(exc).__name__}"
            model_preds = None
    if model_preds is None:
        floor = 0.70

    merged = {}
    for i, column in enumerate(df.columns):
        rule_type = base.get(column, "unknown")
        if model_preds is None:
            merged[column] = rule_type
            detail_rows.append({"字段": column, "规则判定": rule_type, "模型判定": "—",
                                "置信度": np.nan, "判定来源": "规则",
                                "说明": model_msg})
            continue

        model_type, prob = model_preds[i]
        # 结构性证据：规则更可靠，模型不覆盖
        structural = rule_type in ("ignore", "unknown") or column in scale_hint
        if not structural and rule_type == "multi":
            structural = True                    # 0/1 选项列
        if not structural and rule_type == "multi_text":
            series = df[column]
            values = _valid_values(series)
            structural = values.empty or detect_multi_separator(values.astype(str).str.strip()) is not None

        if structural:
            final, source, note = rule_type, "规则（结构证据）", "列结构已足够判断，不使用模型结论"
        elif model_type == rule_type:
            final, source, note = rule_type, "一致", "规则与模型一致"
        elif prob >= floor:
            final, source, note = model_type, "模型覆盖", f"模型置信度 {prob:.2f}，覆盖规则判定"
        else:
            final, source, note = rule_type, "待人工确认", f"模型判为 {model_type}（{prob:.2f}），置信度不足，暂保留规则"
        merged[column] = final
        detail_rows.append({"字段": column, "规则判定": rule_type, "模型判定": model_type,
                            "置信度": round(prob, 3), "判定来源": source, "说明": note})

    return merged, pd.DataFrame(detail_rows)


def detect_column_types_llm(df, scale_hint=None, ollama_url="http://localhost:11434",
                            model="qwen2.5", timeout=300):
    """调用本地 Ollama 大模型智能识别题型（量表题/单选题/多选题/开放题）。

    把每列的列名 + 前若干个唯一取值发给模型，让模型按 SPSS 问卷分析标准判定：
    量表题（有序李克特）/ 单选题（无序分类）/ 多选题（文本拼接）/ 开放题 / 忽略。

    返回 (types_dict, ok: bool, message: str)。若 Ollama 不可用则回退到规则引擎。
    """
    import json
    import requests

    base = detect_column_types(df, scale_hint=scale_hint)
    try:
        # 1) 读取模型列表，确认服务可用
        resp = requests.get(f"{ollama_url}/api/tags", timeout=10)
        resp.raise_for_status()
        models = [m.get("name") for m in resp.json().get("models", []) if isinstance(m, dict)]
    except (requests.RequestException, ValueError, AttributeError) as exc:
        return base, False, f"无法连接 Ollama：{exc}，已回退到规则引擎。"

    if model not in models:
        # 尝试模糊匹配
        import difflib
        match = difflib.get_close_matches(model, models, n=1, cutoff=0.3)
        model = match[0] if match else (models[0] if models else None)
        if model is None:
            return base, False, "Ollama 中没有可用模型，已回退到规则引擎。"

    # 2) 构造每列的摘要（列名 + 类型特征 + 前几个唯一值）
    #    精简 prompt：每列只取 3 个示例值、列名截断，减少 token 加速推理
    col_summaries = []
    for column in df.columns:
        name = str(column)[:40]  # 截断过长的列名
        series = df[column]
        vals = _valid_values(series)
        is_num = pd.api.types.is_numeric_dtype(series)
        n_unique = vals.nunique()
        sample = list(vals.dropna().astype(str).unique()[:3])
        col_summaries.append({
            "列名": name,
            "数值型": is_num,
            "唯一值数": int(n_unique),
            "示例": sample,
        })

    col_json = json.dumps(col_summaries, ensure_ascii=False)
    prompt = (
        "你是问卷分析专家。根据每列的列名、数据类型、唯一值数和示例取值，判定题型。\n"
        "题型：scale(李克特量表), single(无序单选), multi(0/1多选), multi_text(拼接多选), open(开放题), ignore(序号/时间/IP)。\n"
        f"列：{col_json}\n"
        '只返回JSON：{"列名":"题型"}'
    )

    try:
        payload = {"model": model, "prompt": prompt, "stream": False,
                   "format": "json", "options": {"temperature": 0, "num_predict": 2048,
                                                 "num_ctx": 4096, "top_k": 1}}
        resp = requests.post(f"{ollama_url}/api/generate", json=payload, timeout=timeout)
        data = resp.json()
        content = data.get("response", "")
        # 模型可能返回带 ```json 的代码块，清理一下
        cleaned = re.sub(r"```(?:json)?", "", content).strip()
        llm_result = json.loads(cleaned)
    except (requests.RequestException, ValueError, json.JSONDecodeError) as exc:
        return base, False, f"大模型识别失败：{exc}，已回退到规则引擎。"

    # 3) 融合：以模型结果为主，但对管理员列和数值型量表题做强约束
    valid_types = {"scale", "single", "multi", "multi_text", "open", "unknown", "ignore"}
    merged = dict(base)
    for col, t in llm_result.items():
        if col in merged and t in valid_types:
            # 规则引擎判为 ignore 的管理员列，不被模型覆盖
            if base.get(col) == "ignore":
                continue
            merged[col] = t
    return merged, True, f"已使用 Ollama 模型 {model} 完成智能识别。"


def single_choice_stats(df, column):
    """Count valid answers to one single choice question."""
    counts = df[column].dropna().value_counts(sort=False)
    total = int(counts.sum())
    return pd.DataFrame({
        "选项": counts.index.map(str),
        "频数": counts.to_numpy(),
        "占比(%)": (counts / total * 100).round(2).to_numpy() if total else [],
    })


def group_multi_choice_cols(df, columns):
    """Group separate 0/1 option columns by their leading question number."""
    groups = {}
    for column in columns:
        groups.setdefault(_question_name(column), []).append(column)
    return groups


def multi_choice_stats(df, columns):
    """Count selected options; prevalence uses all rows as respondents."""
    total = len(df)
    rows = []
    for column in columns:
        selected = pd.to_numeric(df[column], errors="coerce").eq(1).sum()
        label = re.sub(r"^\s*\d+\s*[、.．．)]\s*", "", str(column))
        rows.append({
            "选项": label,
            "频数": int(selected),
            "普及率(%)": round(selected / total * 100, 2) if total else 0.0,
        })
    return pd.DataFrame(rows, columns=["选项", "频数", "普及率(%)"])


def multi_choice_stats_from_text(series, sep_kind=None):
    """Count delimited answers stored in one cell per respondent.

    支持 ┋ │ | / ，、；; 等问卷平台常见分隔符（v2.0 修正），
    sep_kind 可强制指定 strong / weak，用于人工修正自动判定。
    """
    counts = Counter()
    # 分母用"填答人数"：整格为空/跳过的受访者不计入
    answered = series.dropna()
    answered = answered[~answered.map(is_missing_token)]
    total = len(answered)
    if sep_kind is None:
        sep_kind = detect_multi_separator(answered)
    for value in answered:
        counts.update(split_multi_answer(value, sep_kind))
    rows = [
        {"选项": option, "频数": count, "普及率(%)": round(count / total * 100, 2) if total else 0.0,
         "响应率(%)": round(count / max(sum(counts.values()), 1) * 100, 2)}
        for option, count in counts.most_common()
    ]
    return pd.DataFrame(rows, columns=["选项", "频数", "普及率(%)", "响应率(%)"])


# ============================================================ 非量表分析辅助
def detect_demographics(df, col_types=None):
    """自动识别人口学背景变量（性别/年龄/学历/收入/地区/职业等）。

    返回 {列名: 人口学类别}，仅保留取值 2~15 类的列（避免把开放题或量表误判）。
    col_types 可选，若提供则只在 single 类列中识别。
    """
    result = {}
    for col in df.columns:
        name = str(col)
        series = df[col]
        if col_types is not None and col_types.get(col) not in ("single", None):
            continue
        # 跳过管理员列与数值型 ID
        if name in _ADMIN_COLUMNS:
            continue
        if pd.api.types.is_numeric_dtype(series) and series.nunique(dropna=True) > 15:
            continue
        n_unique = series.nunique(dropna=True)
        if not (2 <= n_unique <= 15):
            continue
        for category, keywords in _DEMO_KEYWORDS.items():
            if any(kw in name for kw in keywords):
                result[col] = category
                break
    return result


def demographic_summary(df, demo_cols):
    """人口学变量汇总：每题给出有效样本数、众数、众数占比、类别数。

    这是论文「样本背景分析」一节的标准表格格式。
    """
    rows = []
    for col in demo_cols:
        series = df[col].dropna()
        series = series[~series.map(is_missing_token)]
        total = len(series)
        if total == 0:
            continue
        counts = series.value_counts()
        mode_val = counts.index[0]
        mode_pct = counts.iloc[0] / total * 100
        rows.append({
            "变量": col,
            "有效样本": total,
            "类别数": counts.shape[0],
            "众数（最多选项）": str(mode_val),
            "众数占比(%)": round(mode_pct, 2),
        })
    return pd.DataFrame(rows, columns=["变量", "有效样本", "类别数", "众数（最多选项）", "众数占比(%)"])


def single_choice_mode(df, column):
    """单选题的众数与分布概览（非量表题描述统计）。

    返回 {mode, mode_pct, n, n_unique}。
    """
    series = df[column].dropna()
    series = series[~series.map(is_missing_token)]
    total = len(series)
    if total == 0:
        return {"mode": None, "mode_pct": 0.0, "n": 0, "n_unique": 0}
    counts = series.value_counts()
    return {
        "mode": str(counts.index[0]),
        "mode_pct": round(counts.iloc[0] / total * 100, 2),
        "n": total,
        "n_unique": int(counts.shape[0]),
    }


def cross_table(df, row_col, col_col, dropna=True):
    """构造两个分类变量的交叉表（观测频数），供卡方检验与堆叠图共用。"""
    sub = df[[row_col, col_col]].dropna() if dropna else df[[row_col, col_col]]
    table = pd.crosstab(sub[row_col], sub[col_col])
    return table

