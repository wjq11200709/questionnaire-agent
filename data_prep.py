"""问卷数据预处理：跳过标记识别、文字型量表转分、多选题分隔符补全。

问卷系统导出的常见"坑"都在这里统一处理：
1. 跳过标记（(跳过) / 空 / N/A…）——必须当成缺失，否则会被当成一类有效答案；
2. 文字型量表（极其满意 / 非常同意…）——按"词族"有序映射为 1~5 分，
   而不是写死一张词典（原来那张表漏掉"极其满意/极其不满意"，会静默丢数据）；
3. 多选题分隔符——问卷星/腾讯问卷常用 ┋ │ / 等符号，原识别引擎只认中英文逗号。
4. 矩阵题列名——问卷星导出为"第 1 个子列带题号，后续子列只有子题名"，
   用 group_matrix_columns() 按题号把列分组，供 UI 以"题"为单位展示。
"""

import re
import unicodedata

import numpy as np
import pandas as pd


# ---------------------------------------------------------------- 缺失标记
NA_TOKENS = {
    "", "-", "--", "—", "－", "n/a", "na", "nan", "null", "none",
    "(跳过)", "（跳过）", "跳过", "已跳过", "skip", "(skip)",
    "未填", "未填写", "空白", "(空白)", "（空白）", "无回答", "不适用",
}
_NA_NORMALIZED = {t.strip().casefold() for t in NA_TOKENS}


def normalize_token(value):
    """把取值规整成可比形式：全角转半角 + 去空白 + 小写。"""
    text = unicodedata.normalize("NFKC", str(value)).strip()
    return text.casefold()


def is_missing_token(value):
    return normalize_token(value) in _NA_NORMALIZED


def clean_survey_frame(df, treat_skip_as_na=True):
    """把问卷里的跳过标记统一替换成真正的缺失值 NaN。"""
    if not treat_skip_as_na:
        return df.copy(), {}
    cleaned = df.copy()
    report = {}
    for col in cleaned.columns:
        if pd.api.types.is_numeric_dtype(cleaned[col]):
            continue
        mask = cleaned[col].notna() & cleaned[col].map(is_missing_token)
        cnt = int(mask.sum())
        if cnt:
            cleaned.loc[mask, col] = np.nan
            report[col] = cnt
    return cleaned, report


# ------------------------------------------------------- 文字型量表 → 分数
# 每个"词族"是一张 5 级有序量表：分数 → 该分数可能出现的说法。
# 这样 5 级 / 7 级 / 自定义措辞都能覆盖，新增问卷不需要改代码。
LEVEL_FAMILIES = [
    {
        "name": "满意度",
        5: ["极其满意", "非常满意", "十分满意", "特别满意", "极度满意", "极满意", "超满意"],
        4: ["比较满意", "较为满意", "还算满意", "挺满意", "满意", "较满意"],
        3: ["一般", "中立", "普通", "还行", "不确定", "无所谓", "中等"],
        2: ["不太满意", "不怎么满意", "有些不满意", "比较不满意", "较不满意", "不满意"],
        1: ["极其不满意", "非常不满意", "十分不满意", "特别不满意", "很不满意", "极不满意", "极度不满意"],
    },
    {
        "name": "同意度",
        5: ["极其同意", "非常同意", "十分同意", "特别同意", "极度同意", "完全同意", "强烈同意"],
        4: ["比较同意", "较为同意", "基本同意", "同意", "较同意", "还算同意"],
        3: ["一般", "中立", "不确定", "普通", "无所谓", "中等", "说不清"],
        2: ["不太同意", "不怎么同意", "比较不同意", "较不同意", "不同意", "基本不同意"],
        1: ["极其不同意", "非常不同意", "十分不同意", "特别不同意", "很不同意", "完全不同意", "强烈不同意"],
    },
    {
        "name": "符合度",
        5: ["极其符合", "非常符合", "十分符合", "特别符合", "完全符合", "高度符合"],
        4: ["比较符合", "较为符合", "基本符合", "符合", "较符合"],
        3: ["一般", "中立", "不确定", "普通", "中等"],
        2: ["不太符合", "比较不符合", "较不符合", "不符合", "基本不符合"],
        1: ["极其不符合", "非常不符合", "十分不符合", "完全不符合", "很不符合"],
    },
    {
        "name": "认同度",
        5: ["极其认同", "非常认同", "十分认同", "完全认同", "高度认同"],
        4: ["比较认同", "较为认同", "基本认同", "认同", "较认同"],
        3: ["一般", "中立", "不确定", "普通", "中等"],
        2: ["不太认同", "比较不认同", "较不认同", "不认同", "基本不认同"],
        1: ["极其不认同", "非常不认同", "十分不认同", "完全不认同", "很不认同"],
    },
    {
        "name": "意愿度",
        5: ["极其愿意", "非常愿意", "十分愿意", "特别愿意", "完全愿意", "很愿意"],
        4: ["比较愿意", "较为愿意", "愿意", "较愿意", "还算愿意"],
        3: ["一般", "不确定", "看情况", "无所谓", "中立"],
        2: ["不太愿意", "比较不愿意", "较不愿意", "不愿意", "不太想"],
        1: ["极其不愿意", "非常不愿意", "十分不愿意", "完全不愿意", "很不愿意", "绝不愿意"],
    },
    {
        "name": "频率",
        5: ["总是", "每次", "一直", "天天", "每天都", "几乎每次"],
        4: ["经常", "常常", "多数时候", "较多", "频繁", "大部分时间"],
        3: ["有时", "偶尔", "一般", "一半", "中等", "有时侯"],
        2: ["很少", "较少", "比较少", "偶尔一次", "极少"],
        1: ["从不", "从未", "没有", "完全不", "几乎不"],
    },
    {
        "name": "程度",
        5: ["极高", "非常高", "很高", "极大", "非常大", "最高", "很强", "非常强"],
        4: ["较高", "比较高", "偏高", "较强", "比较大", "较大"],
        3: ["一般", "中等", "普通", "适中", "一般水平"],
        2: ["较低", "比较低", "偏低", "较弱", "比较小", "较小"],
        1: ["极低", "非常低", "很低", "极小", "非常小", "最低", "很弱", "非常弱"],
    },
    {
        "name": "评价",
        5: ["极好", "非常好", "很好", "优秀", "极佳", "非常优秀"],
        4: ["比较好", "较好", "良好", "不错", "挺好"],
        3: ["一般", "普通", "中等", "还行"],
        2: ["比较差", "较差", "不太好", "不太好", "偏差"],
        1: ["极差", "非常差", "很差", "糟糕", "非常糟糕"],
    },
    {
        "name": "重要性",
        5: ["极其重要", "非常重要", "十分重要", "特别重要", "至关重要"],
        4: ["比较重要", "较为重要", "重要", "较重要"],
        3: ["一般", "不确定", "无所谓", "中等"],
        2: ["不太重要", "比较不重要", "较不重要", "不重要"],
        1: ["极其不重要", "非常不重要", "十分不重要", "完全不重要", "很不重要"],
    },
]


def _build_family_lookup(family):
    """把 {分数: [说法]} 摊平成 {规整后的说法: 分数}（长词优先，避免"满意"吃掉"非常满意"）。"""
    pairs = []
    for score, words in family.items():
        for word in words:
            pairs.append((normalize_token(word), score))
    pairs.sort(key=lambda kv: -len(kv[0]))
    return dict(pairs)


_FAMILY_LOOKUPS = [(f["name"], _build_family_lookup(f)) for f in LEVEL_FAMILIES]


def detect_scale_family(series, min_coverage=0.5):
    """判断一个文本列是否属于某个有序词族，返回 (词族名, 映射表, 覆盖率)。"""
    values = series.dropna().map(normalize_token)
    values = values[values != ""]
    if values.empty:
        return None, None, 0.0
    counts = values.value_counts()
    total = int(counts.sum())
    best = (None, None, 0.0)
    for name, lookup in _FAMILY_LOOKUPS:
        covered = sum(int(c) for v, c in counts.items() if v in lookup)
        coverage = covered / total
        if coverage > best[2]:
            best = (name, lookup, coverage)
    if best[2] < min_coverage:
        return None, None, best[2]
    return best


def convert_likert_columns(df, min_coverage=0.5):
    """自动把文字型量表列转换成 1~5 分数值列。

    返回 (新DataFrame, 转换明细列表)。只有"某一词族能覆盖过半有效答案"时才转换，
    避免把普通的单选题（如学历、地区）误转成量表。
    """
    converted = df.copy()
    details = []
    for col in converted.columns:
        if pd.api.types.is_numeric_dtype(converted[col]):
            continue
        name, lookup, coverage = detect_scale_family(converted[col], min_coverage)
        if lookup is None:
            continue
        mapped = converted[col].map(lambda v: lookup.get(normalize_token(v), np.nan))
        levels = sorted({int(v) for v in mapped.dropna()})
        if len(levels) < 2:
            continue
        # 线性压缩到 1~5，保证 7 级量表也能用同一把尺子比较
        if levels != [1, 2, 3, 4, 5]:
            low, high = levels[0], levels[-1]
            mapped = mapped.map(lambda v: np.nan if pd.isna(v) else round(1 + (v - low) * 4 / (high - low), 2))
        converted[col] = mapped
        unmapped = converted[col].isna().sum() - df[col].isna().sum()
        details.append({
            "字段": col,
            "词族": name,
            "覆盖率(%)": round(coverage * 100, 1),
            "识别档位": f"{levels[0]}~{levels[-1]} 级",
            "无法映射数": int(max(unmapped, 0)),
        })
    return converted, details


def try_numeric_convert(df):
    """纯数字的文本列（如"40"、"60"）转成数值，便于做描述统计。"""
    converted = df.copy()
    details = []
    for col in converted.columns:
        if pd.api.types.is_numeric_dtype(converted[col]):
            continue
        values = converted[col].dropna().astype(str).str.strip()
        if values.empty:
            continue
        numeric = pd.to_numeric(values, errors="coerce")
        if numeric.notna().mean() >= 0.9:
            converted[col] = pd.to_numeric(converted[col], errors="coerce")
            details.append(col)
    return converted, details


# ---------------------------------------------------------- 多选题分隔符
STRONG_SEP_PATTERN = re.compile(r"\s*[┋│｜|丨‖;；\n\r]+\s*")
WEAK_SEP_PATTERN = re.compile(r"\s*[/,，、]+\s*")
SEP_KINDS = {"strong": STRONG_SEP_PATTERN, "weak": WEAK_SEP_PATTERN}


def _split_with(pattern, text):
    parts = [p.strip() for p in pattern.split(text)]
    return [p for p in parts if p and not is_missing_token(p)]


def _over_split(all_parts, min_support=5, threshold=0.95):
    """共现率检验：若两个片段几乎总是同时出现，说明它们本来属于同一个答案。"""
    from collections import defaultdict
    idx_map = defaultdict(set)
    for i, parts in enumerate(all_parts):
        for p in set(parts):
            idx_map[p].add(i)
    items = sorted((p, idxs) for p, idxs in idx_map.items() if len(idxs) >= min_support)
    for i, (a, ia) in enumerate(items):
        for b, ib in items[i + 1:]:
            inter = len(ia & ib)
            if inter == 0:
                continue
            if inter / len(ia) > threshold and inter / len(ib) > threshold:
                return True
    return False


def detect_multi_separator(series, min_ratio=0.2, max_options=20):
    """判断文本列是不是"一格多答案"的多选题，返回分隔符类型（strong / weak / None）。"""
    values = series.dropna().astype(str).str.strip()
    values = values[~values.map(is_missing_token)]
    if values.empty:
        return None

    strong_hit = values.map(lambda v: len(_split_with(STRONG_SEP_PATTERN, v)) > 1)
    if strong_hit.mean() >= min_ratio:
        return "strong"

    weak_parts = [_split_with(WEAK_SEP_PATTERN, v) for v in values]
    weak_hit = sum(1 for p in weak_parts if len(p) > 1) / len(weak_parts)
    if weak_hit < min_ratio:
        return None
    unique_parts = {p for parts in weak_parts for p in parts}
    if len(unique_parts) > max_options:
        return None
    if _over_split(weak_parts):
        return None
    all_parts = [p for parts in weak_parts for p in parts]
    short_ratio = sum(1 for p in all_parts if len(p) <= 1) / max(len(all_parts), 1)
    if short_ratio > 0.05:
        return None
    return "weak"


def split_multi_answer(value, kind=None):
    """把一个单元格里的多选答案拆成选项列表。kind=None 时按强分隔符拆分。"""
    if pd.isna(value):
        return []
    text = str(value).strip()
    if not text or is_missing_token(text):
        return []
    if kind is None:
        parts = _split_with(STRONG_SEP_PATTERN, text)
        return parts if len(parts) > 1 else _split_with(WEAK_SEP_PATTERN, text)
    return _split_with(SEP_KINDS[kind], text)


def looks_like_multi_text(series, threshold=0.3):
    """文本列是不是文本型多选题（保留旧接口，内部改用两级判定）。"""
    return 1.0 if detect_multi_separator(series, min_ratio=threshold) else 0.0


# ------------------------------------------------ 矩阵题列名按题号分组
# 问卷星/腾讯问卷把矩阵题导出为：
#   "13、请您对...打分—提升编辑效率"（第 1 个子列，带题号）
#   "提升编辑质量" / "扩大分享范围" / ...（后续子列，只有子题名）
# 这个函数把同一道题下的所有子列归入同一组，供 UI 以"题"为单位展示。
_QUESTION_NUMBER_RE = re.compile(r"^\s*(\d+)\s*[、.．)]")


def group_matrix_columns(columns):
    """把列名按题号分组，识别矩阵题。

    规则：
      - 列名以 `N、` / `N.` / `N．` 开头 → 新题号，开启一个新组；
      - 列名不以题号开头 → 归到上一个题号所在的组；
      - 开头就是无题号列时，单独成组。

    返回：[{"header": "13", "title": "13、请您对...打分—提升编辑效率",
           "columns": ["13、请您对...—提升编辑效率", "提升编辑质量", ...]}, ...]
    """
    groups = []
    for col in columns:
        name = str(col)
        m = _QUESTION_NUMBER_RE.match(name)
        if m:
            groups.append({
                "header": m.group(1),
                "title": name,
                "columns": [col],
            })
        else:
            if groups:
                groups[-1]["columns"].append(col)
            else:
                groups.append({"header": None, "title": name, "columns": [col]})
    return groups


def prepare_survey_data(df, convert_likert=True, convert_numeric=True):
    """一次跑完所有预处理，返回 (清洗后的DataFrame, 处理日志DataFrame, 量表列明细)。"""
    cleaned, skip_report = clean_survey_frame(df)
    logs = []
    for col, cnt in skip_report.items():
        logs.append({"步骤": "缺失标记识别", "字段": col, "说明": f"将 {cnt} 个跳过标记视为缺失"})

    numeric_cols = []
    if convert_numeric:
        cleaned, numeric_cols = try_numeric_convert(cleaned)
        for col in numeric_cols:
            logs.append({"步骤": "数值化", "字段": col, "说明": "纯数字文本列已转为数值"})

    likert_details = []
    if convert_likert:
        cleaned, likert_details = convert_likert_columns(cleaned)
        for d in likert_details:
            logs.append({
                "步骤": "量表转分",
                "字段": d["字段"],
                "说明": f"{d['词族']}量表（{d['识别档位']}）→ 1~5 分，覆盖 {d['覆盖率(%)']}%",
            })

    log_df = pd.DataFrame(logs, columns=["步骤", "字段", "说明"])
    return cleaned, log_df, likert_details