"""报告导出：把页面上跑出来的结果一次性落盘。

1. export_full_excel  —— 多 Sheet Excel，每个分析模块一张表，方便交作业/答辩时贴图；
2. build_markdown     —— 自动生成带解读文字的分析报告（可下载 .md，也能直接打印成 PDF）。
"""

import datetime as _dt
import re

import numpy as np
import pandas as pd


INVALID_SHEET_CHARS = re.compile(r"[\\/*?:\[\]]")


def _safe_sheet(name, used):
    """Excel 表名：≤31 字符，且不能含 \\ / * ? : [ ]。"""
    clean = INVALID_SHEET_CHARS.sub("-", str(name)).strip()[:31] or "Sheet"
    base, i = clean, 1
    while clean in used:
        suffix = f"~{i}"
        clean = base[:31 - len(suffix)] + suffix
        i += 1
    used.add(clean)
    return clean


def _write(writer, df, sheet, used, index=False):
    if df is None:
        return
    if isinstance(df, pd.Series):
        df = df.to_frame("值")
    if df is None or df.empty:
        df = pd.DataFrame({"提示": ["本次分析未产出该结果"]})
    df.to_excel(writer, sheet_name=_safe_sheet(sheet, used), index=index)


def export_full_excel(results, out):
    """results: app 侧收集的分析结果字典。返回写入的 BytesIO。"""
    used = set()
    with pd.ExcelWriter(out, engine="openpyxl") as writer:
        meta = results.get("meta", {})
        meta_df = pd.DataFrame(
            [{"项目": k, "内容": v} for k, v in meta.items()] or [{"项目": "—", "内容": "—"}]
        )
        _write(writer, meta_df, "分析说明", used)

        _write(writer, results.get("prep_log"), "预处理日志", used)
        _write(writer, results.get("clean_data"), "清洗后数据", used)
        _write(writer, results.get("missing"), "缺失统计", used, index=True)
        _write(writer, results.get("outlier"), "异常值诊断", used)
        _write(writer, results.get("normality"), "正态性检验", used)
        _write(writer, (results.get("careless") or {}).get("table"), "无效作答模型", used)
        _write(writer, results.get("desc"), "描述统计", used, index=True)
        _write(writer, results.get("item_analysis"), "项目分析", used)
        _write(writer, results.get("reliability_detail"), "信度分析", used)
        _write(writer, results.get("efa_loading"), "因子载荷", used, index=True)
        _write(writer, results.get("efa_variance"), "方差解释", used)
        _write(writer, results.get("parallel"), "平行分析", used)
        _write(writer, results.get("construct"), "收敛效度CR-AVE", used)
        _write(writer, results.get("fornell"), "区分效度", used, index=True)
        _write(writer, results.get("harman"), "共同方法偏差", used)
        _write(writer, results.get("corr"), "相关矩阵", used, index=True)
        _write(writer, results.get("corr_star"), "相关显著性", used, index=True)

        for name, df in (results.get("group_tables") or {}).items():
            _write(writer, df, f"差异-{name}", used)
        for name, df in (results.get("posthoc_tables") or {}).items():
            _write(writer, df, f"事后-{name}", used)
        for name, payload in (results.get("chi2_tables") or {}).items():
            _write(writer, payload.get("table"), f"交叉-{name}", used, index=True)
            _write(writer, payload.get("std_resid"), f"残差-{name}", used, index=True)
        for name, payload in (results.get("regression_tables") or {}).items():
            # 回归结果是 {coef_df, model_df, ...} 这样的字典，拆成两张表写
            if isinstance(payload, dict):
                _write(writer, payload.get("coef_df"), f"回归-{name}", used)
                _write(writer, payload.get("model_df"), f"拟合-{name}", used)
            else:
                _write(writer, payload, f"回归-{name}", used)

        for name, payload in (results.get("logit_tables") or {}).items():
            # Logistic 回归结果 {"result": {...}, "n_cat": int}
            res = payload.get("result", {}) if isinstance(payload, dict) else {}
            if isinstance(res, dict):
                _write(writer, res.get("coef_df"), f"Logistic-{name}", used)
                _write(writer, res.get("model_df"), f"Logistic拟合-{name}", used)
                if res.get("confusion_matrix") is not None:
                    _write(writer, res.get("confusion_matrix"), f"混淆矩阵-{name}", used)

        for name, df in (results.get("single_tables") or {}).items():
            _write(writer, df, f"单选-{name}", used)
        for name, df in (results.get("multi_tables") or {}).items():
            _write(writer, df, f"多选-{name}", used)
    out.seek(0)
    return out


# ------------------------------------------------------------ Markdown 报告
def _md_table(df, index=False, max_rows=40):
    """把 DataFrame 输出为三线表（学术论文标准格式：顶线、表头线、底线，无竖线）。

    参考《问卷SPSS分析指南》的表格规范。优先使用 HTML 实现三线表，
    浏览器/Typora/Pandoc 打印时均能正确呈现；若 DataFrame 为空则返回占位文字。
    """
    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        return "_（本次分析未产出该结果）_\n"
    view = df.head(max_rows).copy()
    if index:
        view = view.reset_index()

    # 把所有单元格转成字符串，避免 NaN/inf 破坏 HTML
    def _fmt(v):
        if v is None:
            return ""
        try:
            if isinstance(v, float) and (np.isnan(v) or np.isinf(v)):
                return ""
        except (TypeError, ValueError):
            pass
        return str(v)

    cols = [_fmt(c) for c in view.columns]
    rows = [[_fmt(v) for v in row] for row in view.to_numpy()]

    # 三线表：顶线 border-top，表头下 border-bottom，底线 border-bottom on last row
    # 用内联样式保证 Markdown 渲染器和打印 PDF 都能正确显示
    header_html = "".join(f"<th>{c}</th>" for c in cols)
    body_html = ""
    for i, row in enumerate(rows):
        cells = "".join(f"<td>{c}</td>" for c in row)
        body_html += f"<tr>{cells}</tr>\n"

    html = (
        '<table style="border-collapse:collapse;border-top:2px solid #333;'
        'border-bottom:2px solid #333;width:100%;font-size:0.92em;">\n'
        f'<thead><tr style="border-bottom:1px solid #333;">{header_html}</tr></thead>\n'
        f'<tbody>\n{body_html}</tbody>\n'
        '</table>\n'
    )
    if len(df) > max_rows:
        html += f"\n> 表格仅展示前 {max_rows} 行，完整数据见 Excel 报告。\n"
    return html


def _first_row(df, col):
    if df is None or not isinstance(df, pd.DataFrame) or df.empty or col not in df.columns:
        return None
    return df[col].iloc[0]


def build_markdown(results):
    """生成一份可直接交作业/放进附录的分析报告。"""
    meta = results.get("meta", {})
    now = _dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [
        f"# {meta.get('文件名', '问卷数据')} · 统计分析报告",
        "",
        f"> 生成时间：{now}　|　分析平台：问卷数据智能分析与质量诊断 Agent　|　"
        f"数据处理：本地完成，未上传云端",
        "",
        "## 一、数据概况",
        "",
        f"- 样本量：**{meta.get('样本量', '—')}** 份",
        f"- 字段数：**{meta.get('字段数', '—')}** 个",
        f"- 有效量表题：**{meta.get('量表题数', '—')}** 道",
        f"- 数据完整度：**{meta.get('数据完整度', '—')}**",
        f"- 重复样本：**{meta.get('重复样本', '—')}** 份",
        f"- 直线作答：**{meta.get('直线作答', '—')}** 份",
        f"- 无效作答（模型判定）：**{meta.get('模型判定无效', '—')}** 份",
        "",
    ]

    prep = results.get("prep_log")
    if prep is not None and not prep.empty:
        lines += [
            "### 1.1 预处理说明",
            "",
            "问卷原始数据中的跳过标记已统一按缺失处理；文字型量表已按有序词族映射为 1~5 分；"
            "多选题已按平台分隔符拆分。",
            "",
            _md_table(prep, max_rows=25),
        ]

    outlier = results.get("outlier")
    if outlier is not None and not outlier.empty:
        flagged = outlier[outlier["诊断"].astype(str).str.contains("需关注")]
        lines += [
            "### 1.2 数据质量：异常值",
            "",
            f"共 {len(outlier)} 道量表题完成 IQR 与 3σ 双重诊断，"
            f"其中 **{len(flagged)}** 道题轻度异常比例超过 5%，需关注。",
            "",
            _md_table(outlier),
        ]

    norm = results.get("normality")
    if norm is not None and not norm.empty:
        non_normal = norm[norm["结论"].astype(str).str.contains("偏离")]
        lines += [
            "### 1.3 正态性检验",
            "",
            f"{len(norm)} 道题中 **{len(non_normal)}** 道显著偏离正态分布（Shapiro-Wilk / K-S），"
            "因此后续差异检验以非参数方法（Mann-Whitney U / Kruskal-Wallis）为准。",
            "",
            _md_table(norm),
        ]

    lines += ["## 二、描述统计", "", _md_table(results.get("desc"), index=True)]

    item = results.get("item_analysis")
    if item is not None and not item.empty:
        weak = item[item["区分度"].astype(str).isin(["偏弱", "不佳"])]
        lines += [
            "## 三、项目分析（区分度）",
            "",
            "采用临界比值法（CR）：按总分取高低各 27% 分组做独立样本 t 检验，"
            "CR ≥ 3 且 p < .05 视为区分度达标；CITC ≥ .4 建议保留。",
            "",
            f"共 {len(item)} 道题，其中 **{len(weak)}** 道区分度偏弱或不足。",
            "",
            _md_table(item),
        ]

    if results.get("alpha") is not None:
        alpha = results["alpha"]
        verdict = ("信度极好" if alpha >= 0.9 else "信度良好" if alpha >= 0.8
                   else "信度可接受" if alpha >= 0.7 else "信度偏低")
        lines += [
            "## 四、信度分析",
            "",
            f"量表整体 Cronbach's α = **{alpha:.3f}**（{verdict}）。",
            "",
            _md_table(results.get("reliability_detail")),
        ]

    kmo = results.get("kmo")
    if kmo is not None:
        kmo_txt = ("非常适合" if kmo >= 0.9 else "很适合" if kmo >= 0.8
                   else "尚可" if kmo >= 0.7 else "勉强" if kmo >= 0.6 else "不适合")
        lines += [
            "## 五、效度分析",
            "",
            f"- KMO = **{kmo:.3f}**（{kmo_txt}做因子分析）",
            f"- Bartlett 球形检验 p = **{results.get('bartlett_p', '—')}**",
            "",
            "### 5.1 因子载荷矩阵",
            "",
            _md_table(results.get("efa_loading"), index=True),
            "### 5.2 方差解释率",
            "",
            _md_table(results.get("efa_variance")),
        ]
        pa = results.get("parallel")
        if pa is not None and not pa.empty:
            lines += [
                "### 5.3 因子数确定：平行分析",
                "",
                f"平行分析建议保留 **{results.get('n_parallel', '—')}** 个因子，"
                f"Kaiser 准则（特征值 > 1）建议 **{results.get('n_kaiser', '—')}** 个，"
                f"本次采用 **{results.get('n_factors', '—')}** 个因子。",
                "",
                _md_table(pa),
            ]
        cv = results.get("construct")
        if cv is not None and not cv.empty:
            lines += ["### 5.4 收敛效度（CR / AVE）", "", _md_table(cv)]
        fl = results.get("fornell")
        if fl is not None and not fl.empty:
            lines += [
                "### 5.5 区分效度（Fornell-Larcker）",
                "",
                "对角线为 AVE 平方根，需大于该因子与其他因子的相关系数。",
                "",
                results.get("fornell_note", ""),
                "",
                _md_table(fl, index=True),
            ]

    harman = results.get("harman")
    if harman is not None and not harman.empty:
        val = _first_row(harman, "第一因子方差解释率")
        concl = _first_row(harman, "判断结论")
        lines += [
            "## 六、共同方法偏差（Harman 单因子）",
            "",
            f"未旋转的第一个因子解释方差 **{val:.1%}**，{concl}。",
            "",
            _md_table(harman),
        ]

    corr_star = results.get("corr_star")
    if corr_star is not None and not corr_star.empty:
        lines += [
            "## 七、题项相关矩阵",
            "",
            "标注规则：\\* p<.05，\\*\\* p<.01，\\*\\*\\* p<.001。",
            "",
            _md_table(corr_star, index=True),
        ]

    groups = results.get("group_tables") or {}
    if groups:
        lines += ["## 八、分组差异检验", ""]
        for name, df in groups.items():
            lines += [f"### 分组变量：{name}", "", _md_table(df)]
        post = results.get("posthoc_tables") or {}
        if post:
            lines += ["### 事后检验（多重比较）", ""]
            for name, df in post.items():
                lines += [f"**{name}**", "", _md_table(df)]

    chi2 = results.get("chi2_tables") or {}
    if chi2:
        lines += ["## 九、交叉分析（卡方检验）", ""]
        for name, payload in chi2.items():
            lines += [
                f"### {name}",
                "",
                f"- χ² = {payload.get('chi2')}，df = {payload.get('dof')}，"
                f"p = {payload.get('p')}，Cramér's V = {payload.get('cramers_v')}",
                f"- {payload.get('conclusion', '')}",
                "",
                "**列联表（观测频数）**",
                "",
                _md_table(payload.get("table"), index=True),
                "**标准化残差**（|残差| > 1.96 的单元格是该组合显著偏离独立假设的地方）",
                "",
                _md_table(payload.get("std_resid"), index=True),
            ]

    regs = results.get("regression_tables") or {}
    if regs:
        lines += ["## 十、回归分析", ""]
        for name, payload in regs.items():
            lines += [
                f"### {name}",
                "",
                payload.get("summary", ""),
                "",
                payload.get("collinear", ""),
                "",
                payload.get("dw_note", ""),
                "",
                "**模型拟合**",
                "",
                _md_table(payload.get("model_df")),
                "**系数**",
                "",
                _md_table(payload.get("coef_df")),
            ]

    logits = results.get("logit_tables") or {}
    if logits:
        lines += ["## 十一、Logistic 回归（非量表题）", ""]
        for name, payload in logits.items():
            res = payload.get("result", {}) if isinstance(payload, dict) else {}
            n_cat = payload.get("n_cat", 0) if isinstance(payload, dict) else 0
            kind = "二项" if n_cat == 2 else "多项"
            lines += [
                f"### {name}（{kind}Logistic 回归）",
                "",
                res.get("summary", ""),
                "",
                "**模型拟合**",
                "",
                _md_table(res.get("model_df")),
                "**系数**",
                "",
                _md_table(res.get("coef_df")),
            ]
            if n_cat == 2 and res.get("confusion_matrix") is not None:
                lines += ["**混淆矩阵**", "", _md_table(res.get("confusion_matrix"))]

    single = results.get("single_tables") or {}
    multi = results.get("multi_tables") or {}
    if single or multi:
        lines += ["## 十二、分类变量统计", ""]
        for name, df in single.items():
            lines += [f"### {name}（单选题）", "", _md_table(df)]
        for name, df in multi.items():
            lines += [
                f"### {name}（多选题）",
                "",
                "普及率 = 选中人数 / 填答人数；响应率 = 选中次数 / 全部选中次数。",
                "",
                _md_table(df),
            ]

    lines += [
        "---",
        "",
        "## 附：方法说明",
        "",
        "1. 缺失与跳过标记统一按缺失处理，统计量基于有效样本计算；",
        "2. 正态性采用 Shapiro-Wilk（n ≤ 5000）或 Kolmogorov-Smirnov（n > 5000）；",
        "3. 差异检验按正态性与方差齐性自动选择 t 检验 / Welch / ANOVA / 非参数方法；",
        "4. 因子数由平行分析（随机数据 95 分位对照）与 Kaiser 准则共同确定；",
        "5. 收敛效度判准 CR ≥ .7 且 AVE ≥ .5，区分效度采用 Fornell-Larcker 准则。",
        "",
        f"_报告由问卷数据智能分析与质量诊断 Agent 自动生成 · {now}_",
    ]
    return "\n".join(lines)
