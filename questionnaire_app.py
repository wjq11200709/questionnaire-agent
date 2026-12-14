"""问卷数据智能分析与质量诊断 Agent —— 主应用。

结构：
  数据上传 → 预处理（跳过标记 / 量表转分 / 多选拆分）→ 七个分析页签 → 报告导出
"""

import importlib
import hashlib
import traceback
from io import BytesIO

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

import stats_func
import chart_engine
import advanced_stats as adv
import charts
import ui_kit as ui
import categorical_stats
import data_prep
import report_export
from report_export import build_markdown, export_full_excel
from data_prep import prepare_survey_data
import plain_language as plain
import model_inference

# Streamlit 重跑脚本时会沿用已导入的模块；全部重新载入以确保改动生效。
importlib.reload(stats_func)
importlib.reload(chart_engine)
importlib.reload(adv)
importlib.reload(charts)
importlib.reload(ui)
importlib.reload(categorical_stats)
importlib.reload(data_prep)
importlib.reload(report_export)
importlib.reload(plain)
from agent_core.agent import ResearchAgent
from agent_core.llm_selector import LLMVariableSelector
# 显式导入（避免 wildcard import，让 IDE 能正确解析引用）
from stats_func import (
    check_missing, check_duplicate_sample, check_straight_line,
    desc_stats, calc_correlation, calc_reliability, calc_efa_kmo,
    harman_single_factor_test, auto_compare, batch_compare, export_excel,
)
from categorical_stats import (
    detect_column_types, detect_column_types_fused, detect_demographics, demographic_summary,
    single_choice_stats, group_multi_choice_cols, multi_choice_stats,
    multi_choice_stats_from_text, single_choice_mode, cross_table,
    DETECT_VERSION,
)
from advanced_stats import (
    item_analysis, parallel_analysis, construct_validity,
    fornell_larcker, chi2_cross, linear_regression,
    binary_logistic_regression, multinomial_logistic_regression,
    normality_table, outlier_table, corr_with_significance,
)

st.set_page_config(page_title="问卷统计分析平台", layout="wide", page_icon="📊",
                   initial_sidebar_state="expanded")
st.markdown(ui.CSS, unsafe_allow_html=True)

PLOT_STATE = {"_": None}

# 疑似 ID 列的名单（用于回归分析里剔除"序号"这类字段）
_ID_LIKE_NAMES = ("序号", "编号", "ID", "Id", "id", "index", "Index", "No", "no",
                  "样本编号", "sample_id", "SampleID", "uid", "UID")


def _is_id_like(col_name) -> bool:
    """判断列名是否像 ID/序号（用于回归排除）。"""
    name = str(col_name).strip()
    if name in _ID_LIKE_NAMES:
        return True
    # 以"序号/编号/ID"开头的列名也视作 ID 列
    return name.startswith(("序号", "编号", "ID", "Id", "id"))


def show(fig, ax=None, fig_num=None, source=None, note_text=None):
    """画图并立刻释放，避免长时间运行后堆积大量 figure。

    支持学术标注：fig_num 图号、source 数据来源、note_text 注释。
    """
    if fig_num or source or note_text:
        if ax is None:
            ax = fig.axes[0] if fig.axes else None
        if ax is not None:
            charts.fig_note(ax, fig_num=fig_num, source=source, note_text=note_text)
    st.pyplot(fig)
    plt.close(fig)


def safe_sheet_col(df, col, default=""):
    if df is not None and col in getattr(df, "columns", []):
        return df[col].iloc[0]
    return default


# ============================================================ 数据读取
@st.cache_data(show_spinner="正在读取并预处理数据…")
def load_data(raw_bytes, ext):
    buffer = BytesIO(raw_bytes)
    if ext == "xlsx":
        df_raw = pd.read_excel(buffer)
    else:
        try:
            df_raw = pd.read_csv(buffer, encoding="utf-8-sig")
        except UnicodeDecodeError:
            buffer.seek(0)
            try:
                df_raw = pd.read_csv(buffer, encoding="gb18030")
            except UnicodeDecodeError:
                buffer.seek(0)
                df_raw = pd.read_csv(buffer, encoding="latin1")
    clean, log_df, likert = prepare_survey_data(df_raw)
    return df_raw, clean, log_df, likert


def init_state():
    for key in ("results", "run_all"):
        if key not in st.session_state:
            st.session_state[key] = {} if key == "results" else False


init_state()
results = st.session_state["results"]


def save(**kwargs):
    results.update(kwargs)


def show_plain(section):
    if not st.session_state.get("show_plain_language", True):
        return
    items = plain.explanations(results, section)
    if items:
        st.markdown("### 通俗解读")
    for item in items:
        with st.container(border=True):
            st.markdown(f"**{item['title']}**")
            st.write(item["finding"])
            with st.expander("数值是什么意思？接下来怎么看？"):
                st.write(item["meaning"])
                st.write("下一步：" + item["next_step"])
                st.write("解读边界：" + item["caution"])


# ============================================================ 侧边栏
with st.sidebar:
    st.markdown(ui.brand(), unsafe_allow_html=True)

st.info("🤖 AI研究助手 · 执行器已接入。上传数据后，请打开最右侧的「AI研究助手」页签；"
        "如果页签被隐藏，请点击页签栏右侧箭头。")
st.checkbox("显示通俗解读", value=True, key="show_plain_language")
st.caption("通俗解读 v1.0 · 在原有统计结果旁说明数值含义与解读边界，无需本地模型。")
with st.expander("常用统计名词，点这里看解释"):
    for name, definition in plain.GLOSSARY.items():
        st.markdown(f"**{name}**：{definition}")
upload = st.file_uploader("上传问卷数据（CSV / Excel）", type=["csv", "xlsx"])

if upload is None:
    st.markdown('<div class="q-title">问卷数据智能分析与质量诊断 Agent</div>', unsafe_allow_html=True)
    st.markdown('<div class="q-subtitle">从上传到报告，一条链路完成清洗、信效度检验、差异分析与可视化</div>',
                unsafe_allow_html=True)
    st.markdown(ui.hero(
        "让问卷分析，从上传到报告，一步到位",
        "智能识别题型与跳过标记，自动完成数据清洗、项目分析、信度效度检验、"
        "交叉分析与回归建模，并支持本地大模型自然语言问答。",
        ["数据本地处理", "一键出报告", "大模型问答", "自动可视化", "平行分析定因子"],
    ), unsafe_allow_html=True)
    st.markdown(ui.feature_grid([
        ("sparkles", "智能清洗", "识别跳过标记、重复样本、直线作答与异常值，避免脏数据污染结论", "blue"),
        ("flask", "量表质量", "项目分析（临界比值 CR）、Cronbach's α 信度、KMO/EFA 效度与收敛区分效度", "indigo"),
        ("layers", "因子数判定", "平行分析 + 碎石图 + Kaiser 准则，三重证据确定保留几个因子", "teal"),
        ("git-compare", "差异与关系", "t 检验 / ANOVA / 非参数检验，含事后多重比较、效应量与卡方交叉分析", "amber"),
        ("activity", "回归建模", "标准化系数、显著性、VIF 共线性诊断与 Durbin-Watson 检验", "purple"),
        ("bot", "自然语言问答", "一句话描述需求，本地 Ollama 生成分析代码并核对真实列名后执行", "rose"),
    ]), unsafe_allow_html=True)

    # —— 首页「三步开始」：使用 ui.title_inline，左侧带 SVG 小火箭图标
    st.markdown(ui.title_inline("三步开始", ico="rocket"), unsafe_allow_html=True)
    st.markdown(ui.steps([
        (1, "上传 CSV 或 Excel 问卷数据（上方按钮）"),
        (2, "确认题型识别结果与量表题项，可一键修正"),
        (3, "点击「一键运行全部分析」，查看结论并下载报告"),
    ]), unsafe_allow_html=True)
    st.markdown(ui.footer(), unsafe_allow_html=True)
    st.stop()

# ============================================================ 已上传数据
ext = "xlsx" if upload.name.lower().endswith(".xlsx") else "csv"
df_raw, df, prep_log, likert_detail = load_data(upload.getvalue(), ext)
# 换数据后清除旧统计，避免把上一份问卷的结果和解读带入当前数据。
data_context = hashlib.sha256(upload.getvalue()).hexdigest()
if st.session_state.get("plain_data_context") != data_context:
    results.clear()
    st.session_state["run_all"] = False
    st.session_state["plain_data_context"] = data_context
scale_hint = [d["字段"] for d in likert_detail]

# ---------------- 题型识别：规则引擎 + 题型小模型融合（结果按数据缓存）
_type_key = (data_context, tuple(scale_hint))
if st.session_state.get("type_model_key") != _type_key:
    with st.spinner("正在识别题型（规则引擎 + 小模型，首次载入约 8 秒）…"):
        _fused_types, _type_detail = detect_column_types_fused(df, scale_hint=scale_hint)
    st.session_state["fused_types"] = _fused_types
    st.session_state["type_detail"] = _type_detail
    st.session_state["type_model_key"] = _type_key
auto_types = st.session_state["fused_types"]
type_detail = st.session_state["type_detail"]
model_note = model_inference.qtype_status()

# ---------------- 侧边栏：数据概览
with st.sidebar:
    st.markdown("### 数据概览")
    size_kb = upload.size / 1024
    size_txt = f"{size_kb:.1f} KB" if size_kb < 1024 else f"{size_kb/1024:.1f} MB"
    st.caption(f"{upload.name} · {size_txt}")

    n_rows, n_cols = df.shape
    n_dup = int(df.duplicated().sum())
    total_cells = df.size
    completeness = df.notna().sum().sum() / total_cells * 100 if total_cells else 0
    dup_rate = n_dup / n_rows * 100 if n_rows else 0
    quality = max(0.0, completeness - dup_rate)

    q_color = "#10B981" if quality >= 90 else ("#F59E0B" if quality >= 75 else "#DC2626")
    st.markdown(ui.overview_card("数据概览", [
        ("样本总量", f"{n_rows}"),
        ("字段数量", f"{n_cols}"),
        ("重复样本", f"{n_dup}"),
        ("数据完整度", f"{completeness:.1f}%"),
        ("质量评分", f"{quality:.0f} 分"),
    ]), unsafe_allow_html=True)
    st.caption(f"质量评分 = 完整度 − 重复率")

    auto_types = detect_column_types(df, scale_hint=scale_hint)
    st.divider()
    st.markdown("**题型自动识别**")
    from collections import Counter
    tc = Counter(auto_types.values())
    st.caption(f"量表题 {tc.get('scale', 0)}　·　单选题 {tc.get('single', 0)}")
    st.caption(f"多选题 {tc.get('multi', 0) + tc.get('multi_text', 0)}　·　开放题 {tc.get('open', 0)}")
    st.caption(f"识别引擎 v{DETECT_VERSION} · 规则 + 小模型融合")
    st.caption(f"模型：{model_note}")

# ---------------- 顶部标题 + KPI
st.markdown('<div class="q-title">问卷数据智能分析与质量诊断 Agent</div>', unsafe_allow_html=True)
st.markdown('<div class="q-subtitle">已完成预处理：跳过标记按缺失处理 · 文字型量表转为 1~5 分 · 多选题按分隔符拆分</div>',
            unsafe_allow_html=True)

st.markdown(ui.kpi_grid([
    ("样本量", f"{n_rows}", f"字段 {n_cols} 个", "blue", "users"),
    ("量表题", f"{len(scale_hint)}", "自动识别 + 可人工修正", "indigo", "layers"),
    ("完整度", f"{completeness:.1f}%", f"重复样本 {n_dup} 份", "green" if completeness >= 90 else "amber", "shield"),
    ("质量评分", f"{quality:.0f}", "完整度 − 重复率", "green" if quality >= 90 else ("amber" if quality >= 75 else "red"), "target"),
]), unsafe_allow_html=True)

# ---------------- 题项选择
with st.container():
    st.markdown(ui.section("分析设置", "确认参与分析的量表题项与分组变量", "①", ico="target"), unsafe_allow_html=True)
    col_all = list(df.columns)
    default_scale = [c for c in scale_hint if c in col_all]
    q_cols_raw = st.multiselect("量表题项（参与信效度分析，可多选）", col_all, default=default_scale)

    q_cols = []
    for c in q_cols_raw:
        if pd.api.types.is_numeric_dtype(df[c]):
            if df[c].nunique(dropna=True) > 1:
                q_cols.append(c)
            else:
                st.warning(f"⚠️【{c}】取值完全相同（方差为 0），已剔除")
        else:
            st.warning(f"⚠️【{c}】不是数值型，无法计算均值，已剔除")
    if q_cols:
        st.markdown(ui.note(f"当前有效量表题 <b>{len(q_cols)}</b> 道。"
                            f"（≥2 道可做信度，≥3 道可做效度与因子分析）", "info"), unsafe_allow_html=True)

    # 预选"像分组变量"的列（取值 2~8 类的文本列，如性别/学历/年龄段），省得用户自己找
    group_pool = [c for c in col_all
                  if not pd.api.types.is_numeric_dtype(df[c]) and 2 <= df[c].nunique(dropna=True) <= 8]
    group_options = ["无"] + col_all
    idx1 = group_options.index(group_pool[0]) if group_pool else 0
    idx2 = group_options.index(group_pool[1]) if len(group_pool) > 1 else idx1
    g1, g2 = st.columns(2)
    with g1:
        group1 = st.selectbox("分组变量 1（差异检验）", group_options, index=idx1)
    with g2:
        group2 = st.selectbox("分组变量 2（差异检验）", group_options, index=idx2)

    analysis_context = (tuple(q_cols), group1, group2)
    if st.session_state.get("plain_analysis_context") != analysis_context:
        results.clear()
        st.session_state["plain_analysis_context"] = analysis_context

    run_all = st.button("一键运行全部分析", type="primary", width="stretch")
    if run_all:
        st.session_state["run_all"] = True

st.divider()

tabs = st.tabs(ui.TAB_LABELS + ["🤖 AI研究助手"])


# ============================================================ Tab 1 数据质量
with tabs[0]:
    st.markdown(ui.section("数据清洗与质量诊断", "缺失、重复、直线作答、异常值与正态性", "②", ico="shield"),
                unsafe_allow_html=True)

    if st.button("运行数据质量诊断", key="btn_quality") or st.session_state.get("run_all"):
        with st.spinner("正在诊断数据质量…"):
            miss_df = check_missing(df)
            _, dup_cnt = check_duplicate_sample(df)
            if q_cols:
                _, straight_idx = check_straight_line(df, q_cols)          # 连续相同 ≥ 题数 80%
                _, strict_idx = check_straight_line(df, q_cols, ratio=1.0)  # 全卷同一选项
            else:
                straight_idx, strict_idx = [], []
            careless_res = model_inference.score_careless(df, q_cols) if q_cols else {
                "prob": None, "flag": [], "table": None, "message": "未选择题项，跳过模型判定。"}
            save(missing=miss_df, dup_cnt=dup_cnt,
                 straight_cnt=len(straight_idx), straight_strict=len(strict_idx),
                 straight_idx=straight_idx, careless=careless_res)
            if q_cols:
                save(outlier=adv.outlier_table(df, q_cols), normality=adv.normality_table(df, q_cols))

    show_plain("quality")
    miss_df = results.get("missing")
    st.markdown("**缺失情况**")
    if miss_df is not None:
        if miss_df.empty:
            st.markdown(ui.note("✅ 所有字段均无缺失。", "ok"), unsafe_allow_html=True)
        else:
            st.dataframe(miss_df)
            st.caption("先核对正常跳题与漏答，再按分析目的决定缺失处理；不要仅按固定缺失率自动剔除。")
    else:
        st.info("点击上方按钮运行诊断。")

    if results.get("dup_cnt") is not None:
        c1, c2, c3 = st.columns(3)
        c1.metric("重复样本", results["dup_cnt"])
        c2.metric("规则判定直线作答", results.get("straight_cnt", 0))
        c3.metric("其中全卷同一选项", results.get("straight_strict", 0))
        st.caption("规则判定：最长连续相同作答段 ≥ 量表题数的 80%"
                   "（固定“连续 6 题”在长量表上会把正常作答也误判为直线作答）。")

    careless_res = results.get("careless")
    if careless_res:
        if careless_res.get("prob") is None:
            st.caption(f"无效作答模型未参与：{careless_res.get('message', '不可用')}")
        else:
            model_flag = set(careless_res["flag"])
            rule_flag = set(results.get("straight_idx") or [])
            d1, d2, d3, d4 = st.columns(4)
            d1.metric("模型判定无效", len(model_flag))
            d2.metric("与规则重合", len(model_flag & rule_flag))
            d3.metric("仅模型发现", len(model_flag - rule_flag))
            d4.metric("仅规则发现", len(rule_flag - model_flag))
            st.caption(f"模型口径：{careless_res['message']}。"
                       f"模型综合最长连续相同、相邻题差异、偏离首题比例、标准差与 z 偏离六维特征，"
                       f"能识别“分块作答”“随机作答”等规则漏判情形；两者分歧的样本建议回看原始答卷。")
            if careless_res.get("table") is not None and len(model_flag):
                with st.expander("查看模型判定明细（无效概率最高的 20 份）"):
                    st.dataframe(careless_res["table"], width="stretch")
                    st.caption("行号按数据原始顺序（从 1 计），可与 Excel 中的行对应核查。")

    st.markdown("**预处理日志**")
    if prep_log.empty:
        st.caption("未发现需要特殊处理的跳过标记或文字型量表。")
    else:
        st.dataframe(prep_log)

    if results.get("outlier") is not None:
        st.markdown("**异常值诊断（IQR 与 3σ 双重标准）**")
        st.dataframe(results["outlier"])
    if results.get("normality") is not None:
        st.markdown("**正态性检验**")
        st.dataframe(results["normality"])
        st.caption("分布偏离正态不代表数据无效；差异检验会按原有程序检查条件并选择方法，仍需结合图形与样本情况判断。")

# ============================================================ Tab 2 量表质量
with tabs[1]:
    st.markdown(ui.section("量表质量分析", "项目分析 → 信度 → 效度（平行分析 / 收敛效度 / 区分效度）", "③", ico="flask"),
                unsafe_allow_html=True)
    if len(q_cols) < 2:
        st.markdown(ui.note("至少需要 <b>2 道</b>有效量表题才能做信度分析，"
                            "效度（EFA/KMO）需要 <b>3 道</b>。请在上方选择更多题项。", "warn"),
                    unsafe_allow_html=True)
    else:
        if st.button("运行量表质量分析", key="btn_scale") or st.session_state.get("run_all"):
            with st.spinner("正在做项目分析、信度与效度检验…"):
                try:
                    save(item_analysis=adv.item_analysis(df, q_cols))
                except Exception as exc:
                    save(item_analysis=pd.DataFrame({"提示": [f"项目分析失败：{exc}"]}))
                try:
                    reli = calc_reliability(df, q_cols)
                    save(alpha=reli["alpha"], reliability_detail=reli["item_detail"])
                except Exception as exc:
                    save(reliability_detail=pd.DataFrame({"提示": [f"信度计算失败：{exc}"]}))
                if len(q_cols) >= 3:
                    try:
                        pa = adv.parallel_analysis(df, q_cols, n_iter=100)
                        save(parallel=pa["eig_df"], n_parallel=pa["n_parallel"],
                             n_kaiser=pa["n_kaiser"], n_factors=pa["recommend"], pa_obj=pa)
                    except Exception as exc:
                        save(parallel=pd.DataFrame({"提示": [f"平行分析失败：{exc}"]}))
                    try:
                        efa = calc_efa_kmo(df, q_cols, n_factors=results.get("n_factors"))
                        save(kmo=efa["KMO"], bartlett_p=efa["Bartlett_p"],
                             efa_loading=efa["loading_df"], efa_variance=efa["var_df"])
                        cv, assign = adv.construct_validity(efa["loading_df"])
                        save(construct=cv)
                        try:
                            fl, note = adv.fornell_larcker(df, q_cols, efa["loading_df"], assign)
                            save(fornell=fl, fornell_note=note)
                        except Exception:
                            pass
                    except Exception as exc:
                        save(efa_loading=pd.DataFrame({"提示": [f"效度检验失败：{exc}"]}))
                    try:
                        h_df, _ = harman_single_factor_test(df, q_cols)
                        save(harman=h_df)
                    except Exception:
                        pass

        show_plain("scale")

        # ---- 项目分析
        st.markdown("**① 项目分析（区分度）**")
        item = results.get("item_analysis")
        if item is not None:
            st.dataframe(item)
            weak = item[item["区分度"].astype(str).isin(["偏弱", "不佳"])] if "区分度" in item.columns else pd.DataFrame()
            if len(weak):
                st.markdown(ui.note(f"⚠️ <b>{len(weak)}</b> 道题区分度偏弱，建议修订或删除："
                                    f"{'、'.join(weak['题项'].astype(str).str[:16])}", "warn"),
                            unsafe_allow_html=True)
            else:
                st.markdown(ui.note("✅ 全部题项临界比值 CR ≥ 3 且 CITC ≥ .4，区分度良好。", "ok"),
                            unsafe_allow_html=True)
        else:
            st.info("点击上方按钮运行分析。")

        # ---- 信度
        st.markdown("**② 信度分析**")
        alpha = results.get("alpha")
        if alpha is not None:
            verdict = ("极好" if alpha >= 0.9 else "良好" if alpha >= 0.8
                       else "可接受" if alpha >= 0.7 else "偏低")
            kind = "ok" if alpha >= 0.8 else ("warn" if alpha >= 0.7 else "err")
            st.markdown(ui.note(f"Cronbach's α = <b>{alpha:.3f}</b>，信度{verdict}。"
                                f"题项数 {len(q_cols)}，有效样本 {len(df[q_cols].dropna())}。", kind),
                        unsafe_allow_html=True)
            st.dataframe(results.get("reliability_detail"))
        elif results.get("reliability_detail") is not None:
            st.dataframe(results["reliability_detail"])

        # ---- 效度
        st.markdown("**③ 效度分析**")
        if results.get("kmo") is not None:
            kmo = results["kmo"]
            if pd.isna(kmo):
                st.markdown(ui.note("KMO 无定义（题项间无共变），请检查是否存在常数题或重复题。", "err"),
                            unsafe_allow_html=True)
            else:
                kind = "ok" if kmo >= 0.8 else ("warn" if kmo >= 0.6 else "err")
                st.markdown(ui.note(f"KMO = <b>{kmo:.3f}</b>，Bartlett 球形检验 p = "
                                    f"<b>{results.get('bartlett_p')}</b>。", kind), unsafe_allow_html=True)
            pa_df = results.get("parallel")
            if pa_df is not None:
                st.markdown("**因子数确定：平行分析 + Kaiser 准则**")
                st.dataframe(pa_df)
                st.markdown(ui.note(f"平行分析建议保留 <b>{results.get('n_parallel')}</b> 个因子，"
                                    f"Kaiser 准则建议 <b>{results.get('n_kaiser')}</b> 个，"
                                    f"本次采用 <b>{results.get('n_factors')}</b> 个。", "info"),
                            unsafe_allow_html=True)
                if results.get("pa_obj"):
                    fig = charts.scree_plot(results["pa_obj"])
                    show(fig, fig_num="2", source="本研究问卷数据",
                         note_text="注：红线为 Kaiser 准则（特征值>1），蓝线为实测特征值")
            if results.get("efa_loading") is not None:
                st.markdown("**因子载荷矩阵（方差最大旋转）**")
                st.dataframe(results["efa_loading"].round(3))
                st.dataframe(results.get("efa_variance"))
            if results.get("construct") is not None:
                st.markdown("**收敛效度（组合信度 CR / 平均方差萃取 AVE）**")
                st.dataframe(results["construct"])
                st.caption("判准：CR ≥ .7 且 AVE ≥ .5。")
            if results.get("fornell") is not None:
                st.markdown("**区分效度（Fornell-Larcker）**")
                st.dataframe(results["fornell"])
                st.caption(results.get("fornell_note", ""))
        elif len(q_cols) >= 3:
            st.info("点击上方按钮运行效度检验。")
        else:
            st.caption("效度检验（EFA/KMO）至少需要 3 道量表题。")

        if results.get("harman") is not None:
            st.markdown("**④ 共同方法偏差（Harman 单因子）**")
            st.dataframe(results["harman"])
            st.caption("第一因子解释率仅提供初步线索；低于 40% 不能证明不存在共同方法偏差。")

# ============================================================ Tab 3 描述与相关
with tabs[2]:
    st.markdown(ui.section("描述统计与题项相关", "均值/标准差分布与带显著性标注的相关矩阵", "④", ico="bar"),
                unsafe_allow_html=True)
    if not q_cols:
        st.info("请先在上方选择量表题项。")
    else:
        if st.button("运行描述与相关分析", key="btn_desc") or st.session_state.get("run_all"):
            with st.spinner("正在计算描述统计与相关矩阵…"):
                save(desc=desc_stats(df, q_cols))
                if len(q_cols) >= 2:
                    corr, pmat, star = adv.corr_with_significance(df, q_cols)
                    save(corr=corr, corr_p=pmat, corr_star=star)

        show_plain("description")

        if results.get("desc") is not None:
            st.dataframe(results["desc"])
            try:
                fig = charts.likert_stack(df, q_cols)
                show(fig, fig_num="3", source="本研究问卷数据",
                     note_text=f"注：N={len(df)}，百分比为各选项在该题项中的占比")
            except Exception as exc:
                st.caption(f"分布图绘制失败：{exc}")

        if results.get("corr") is not None:
            st.markdown("**相关矩阵（含显著性）**")
            st.dataframe(results["corr_star"])
            st.caption("标注规则：* p<.05，** p<.01，*** p<.001。")
            fig = charts.heatmap(results["corr"], title="题项相关热力图",
                                cmap="RdBu_r", vmin=-1, vmax=1, cbar_label="相关系数")
            show(fig, fig_num="4", source="本研究问卷数据",
                 note_text="注：颜色越深表示相关越强（红=正相关，蓝=负相关）")
            corr = results["corr"]
            off_diag = corr.to_numpy(dtype=float)[~np.eye(len(corr), dtype=bool)]
            st.caption(f"题项间平均相关 = {np.nanmean(off_diag):.3f}"
                       f"（0.3~0.7 为佳；过高提示题项重复，过低提示不同质）")
        elif len(q_cols) >= 2:
            st.info("点击上方按钮运行相关分析。")

# ============================================================ Tab 4 分类与交叉
with tabs[3]:
    st.markdown(ui.section("分类变量统计与交叉分析", "样本背景 · 单选/多选频次 · 卡方独立性检验", "⑤", ico="pie"),
                unsafe_allow_html=True)
    st.caption(f"识别引擎 v{DETECT_VERSION}｜规则引擎 + 题型小模型融合，自动识别后仍可人工修正")
    st.caption(f"{model_note}")

    type_cn = {"scale": "量表题", "single": "单选题", "multi": "多选选项", "multi_text": "多选题(文本)",
               "open": "开放题", "unknown": "待定", "ignore": "忽略"}
    cn_type = {v: k for k, v in type_cn.items()}

    tc = Counter(auto_types.values())
    st.markdown(ui.kpi_grid([
        ("单选题", tc.get("single", 0), "单选频次与占比", "blue", "list"),
        ("多选题", tc.get("multi", 0) + tc.get("multi_text", 0), "普及率与响应率", "teal", "grid"),
        ("量表题", tc.get("scale", 0), "参与信效度分析", "indigo", "layers"),
        ("其他", tc.get("open", 0) + tc.get("ignore", 0) + tc.get("unknown", 0), "开放题与忽略列", "amber", "data"),
    ]), unsafe_allow_html=True)

    # 保证两列按同一列名顺序对齐
    ordered_cols = list(auto_types.keys())

    st.markdown("**① 题型确认与修正**")
    detail_idx = (type_detail.set_index("字段")
                  if type_detail is not None and not type_detail.empty else None)

    def _detail_of(col, key, default="—"):
        if detail_idx is not None and col in detail_idx.index:
            value = detail_idx.loc[col, key]
            return value if value is not None else default
        return default

    edit_df = pd.DataFrame({
        "字段": ordered_cols,
        "规则判定": [type_cn.get(_detail_of(c, "规则判定"), "—") for c in ordered_cols],
        "模型判定": [type_cn.get(_detail_of(c, "模型判定"), "—") for c in ordered_cols],
        "模型置信度": pd.to_numeric(pd.Series(
            [_detail_of(c, "置信度", None) for c in ordered_cols]), errors="coerce"),
        "融合后": [type_cn.get(auto_types.get(c, "unknown"), "待定") for c in ordered_cols],
        "最终题型": [type_cn.get(auto_types.get(c, "unknown"), "待定") for c in ordered_cols],
    })
    edited = st.data_editor(
        edit_df,
        column_config={
            "字段": st.column_config.TextColumn("字段", disabled=True),
            "规则判定": st.column_config.TextColumn("规则判定", disabled=True, width="small"),
            "模型判定": st.column_config.TextColumn("模型判定", disabled=True, width="small"),
            "模型置信度": st.column_config.NumberColumn("置信度", disabled=True, format="%.2f", width="small"),
            "融合后": st.column_config.TextColumn("融合后", disabled=True, width="small"),
            "最终题型": st.column_config.SelectboxColumn(
                "最终题型（可修改）",
                options=["量表题", "单选题", "多选选项", "多选题(文本)", "开放题", "忽略", "待定"],
                width="medium"),
        },
        width="stretch",
        key=f"type_editor_{upload.name}",
    )
    if detail_idx is not None:
        src_cnt = type_detail["判定来源"].value_counts()
        st.caption("融合统计：" + "　·　".join(f"{k} {v}" for k, v in src_cnt.items()))
        pending = type_detail[type_detail["判定来源"] == "待人工确认"]
        if not pending.empty:
            items = "；".join(f"{r['字段']}（模型倾向 {type_cn.get(r['模型判定'], r['模型判定'])}，"
                              f"置信度 {r['置信度']:.2f}）" for _, r in pending.head(5).iterrows())
            st.warning(f"以下题目的规则与模型结论不一致且置信度不足，建议人工确认：{items}")
    final_types = {r["字段"]: cn_type.get(r["最终题型"], "unknown") for _, r in edited.iterrows()}
    single_cols = [c for c, t in final_types.items() if t == "single"]
    multi_cols = [c for c, t in final_types.items() if t == "multi"]
    multi_text_cols = [c for c, t in final_types.items() if t == "multi_text"]
    open_cols = [c for c, t in final_types.items() if t == "open"]

    charts.set_style()

    # ---------- 样本背景分析（非量表题）----------
    st.divider()
    st.markdown("**② 样本背景分析**")
    demo_cols_map = detect_demographics(df, col_types=final_types)
    demo_cols = list(demo_cols_map.keys())
    if demo_cols:
        demo_df = demographic_summary(df, demo_cols)
        st.caption("自动识别人口学背景变量，给出众数与占比（论文「样本背景」一节标准格式）")
        st.dataframe(demo_df, use_container_width=True)
        # 用环形图展示前若干个人口学变量
        chart_demo = demo_cols[:6]
        n = len(chart_demo)
        cols_per_row = min(3, n)
        fig_idx = 5
        for i in range(0, n, cols_per_row):
            row_cols = st.columns(cols_per_row)
            for j, col in enumerate(chart_demo[i:i + cols_per_row]):
                with row_cols[j]:
                    freq = single_choice_stats(df, col)
                    short_title = str(col) if len(str(col)) <= 16 else str(col)[:15] + "…"
                    fig = charts.donut_chart(freq["选项"], freq["频数"], title=short_title)
                    show(fig, fig_num=str(fig_idx), source="本研究问卷数据",
                         note_text=f"N={int(freq['频数'].sum())}")
                    fig_idx += 1
    else:
        st.caption("未自动识别人口学变量，可在「题型确认」中将相关列标为「单选题」后再查看。")

    # ---------- 单选题统计
    st.markdown("**③ 单选题统计**")
    single_tables = {}
    if single_cols:
        for col in single_cols:
            freq = single_choice_stats(df, col)
            single_tables[col] = freq
            st.markdown(f"**{col}**")
            a, b = st.columns([1, 1.1])
            with a:
                st.dataframe(freq, use_container_width=True)
            with b:
                n_opt = len(freq)
                # 选项 ≤ 8 用环形图，更直观；超过 8 个用条形图
                if n_opt <= 8:
                    fig = charts.donut_chart(freq["选项"], freq["频数"], title=None)
                    show(fig, source="本研究问卷数据",
                         note_text=f"N={int(freq['频数'].sum())}")
                else:
                    fig = charts.bar_chart(freq["选项"], freq["频数"], title=None, ylabel="频数")
                    show(fig, source="本研究问卷数据",
                         note_text=f"N={int(freq['频数'].sum())}")
    else:
        st.info("当前没有标记为「单选题」的列。")

    # ---------- 多选题统计
    st.markdown("**④ 多选题统计**")
    multi_tables = {}
    if multi_cols:
        groups = group_multi_choice_cols(df, multi_cols)
        for q_name, cols in groups.items():
            freq = multi_choice_stats(df, cols)
            multi_tables[str(q_name)] = freq
            st.markdown(f"**{q_name}**（{len(cols)} 个选项列）")
            a, b = st.columns([1, 1.1])
            with a:
                st.dataframe(freq, use_container_width=True)
            with b:
                show(charts.bar_chart(freq["选项"], freq["普及率(%)"], color=charts.TEAL,
                                      ylabel="普及率(%)", value_fmt="{:.1f}"))
    for col in multi_text_cols:
        freq = multi_choice_stats_from_text(df[col])
        multi_tables[col] = freq
        st.markdown(f"**{col}**（文本型多选）")
        a, b = st.columns([1, 1.1])
        with a:
            st.dataframe(freq, use_container_width=True)
        with b:
            show(charts.bar_chart(freq["选项"], freq["普及率(%)"], color=charts.TEAL,
                                  ylabel="普及率(%)", value_fmt="{:.1f}"))
    if not multi_cols and not multi_text_cols:
        st.info("当前没有多选题。0/1 编码列请标「多选选项」，用 ┋ 等符号拼接的文本列请标「多选题(文本)」。")
    if open_cols:
        st.markdown("**开放题（仅列出，不做自动统计）**")
        st.write("、".join(open_cols))

    save(single_tables=single_tables, multi_tables=multi_tables)

    # ---------- 卡方交叉分析
    st.divider()
    st.markdown("**⑤ 交叉分析：卡方独立性检验**")
    cat_pool = [c for c in col_all
                if not pd.api.types.is_numeric_dtype(df[c]) or df[c].nunique(dropna=True) <= 12]
    ca, cb, cc = st.columns([3, 3, 2])
    with ca:
        cx = st.selectbox("行变量", cat_pool, key="chi_row")
    with cb:
        cy = st.selectbox("列变量", [c for c in cat_pool if c != cx], key="chi_col")
    with cc:
        run_chi = st.button("运行卡方检验", key="btn_chi", width="stretch")

    if run_chi or st.session_state.get("run_all"):
        try:
            res = adv.chi2_cross(df, cx, cy)
            key = f"{cx} × {cy}"
            tables = results.get("chi2_tables") or {}
            tables[key] = res
            save(chi2_tables=tables)
        except Exception as exc:
            st.error(f"卡方检验失败：{exc}")

    for key, res in (results.get("chi2_tables") or {}).items():
        st.markdown(f"**{key}**")
        kind = "ok" if res["p"] < 0.05 else "info"
        st.markdown(ui.note(f"{res['conclusion']}　样本量 {res['n']}，自由度 {res['dof']}", kind),
                    unsafe_allow_html=True)
        if res["caution"]:
            st.markdown(ui.note(res["caution"], "warn"), unsafe_allow_html=True)
        # 交叉堆叠图（行百分比）
        fig = charts.cross_stacked_bar(res["table"], title="交叉分布（行内占比）")
        show(fig, fig_num=key, source="本研究问卷数据",
             note_text=f"χ²={res['chi2']:.2f}, p={res['p']:.4f}, N={res['n']}")
        a, b = st.columns(2)
        with a:
            st.caption("观测频数")
            st.dataframe(res["table"], use_container_width=True)
        with b:
            st.caption("期望频数")
            st.dataframe(res["expected"], use_container_width=True)
        st.caption("标准化残差热力图（|残差| > 1.96 的单元格显著偏离独立假设）")
        fig = charts.heatmap(res["std_resid"], title="标准化残差", cmap="RdBu_r",
                            vmin=-3, vmax=3, cbar_label="残差")
        show(fig, source="本研究问卷数据",
             note_text=f"注：|残差|>1.96 表示显著偏离（p<.05）")

    show_plain("categorical")

# ============================================================ Tab 5 差异与回归
with tabs[4]:
    st.markdown(ui.section("分组差异检验与回归分析", "t 检验 / ANOVA / 非参数检验 + 事后比较 + 多元回归", "⑥", ico="git-compare"),
                unsafe_allow_html=True)

    # ---------- 差异检验
    st.markdown("**① 分组差异检验**")
    if not q_cols:
        st.info("请先在上方选择量表题项。")
    else:
        run_diff = st.button("运行差异检验", key="btn_diff")
        if run_diff or st.session_state.get("run_all"):
            with st.spinner("正在做分组差异检验…"):
                g_tables, p_tables = {}, {}
                for gcol in (group1, group2):
                    if gcol == "无" or gcol not in df.columns:
                        continue
                    try:
                        bdf, post = batch_compare(df, q_cols, gcol)
                    except Exception as exc:
                        bdf = pd.DataFrame({"提示": [f"检验失败：{exc}"]})
                        post = {}
                    g_tables[gcol] = bdf
                    for dv, pdf in (post or {}).items():
                        if pdf is not None and not getattr(pdf, "empty", True):
                            p_tables[f"{gcol}｜{str(dv)[:14]}"] = pdf
                if g_tables:
                    save(group_tables=g_tables, posthoc_tables=p_tables)
                else:
                    st.info("未选择分组变量，可回到上方选择「分组变量 1/2」。")

        g_tables = results.get("group_tables") or {}
        if g_tables:
            cols_ui = st.columns(len(g_tables))
            for col_ui, (name, tb) in zip(cols_ui, g_tables.items()):
                with col_ui:
                    st.markdown(f"**{name}**")
                    st.dataframe(tb, use_container_width=True)
                    if "p值" in tb.columns:
                        sig = pd.to_numeric(tb["p值"], errors="coerce")
                        st.caption(f"显著题项 {(sig < 0.05).sum()} / {len(tb)}")
            st.caption("程序按正态性与方差齐性自动选择：独立样本 t 检验 / Welch t 检验 / ANOVA / "
                       "Mann-Whitney U / Kruskal-Wallis H，并给出 Cohen's d、ηp² 等效应量。")

            # 分组均值对比图：每个分组变量一张图
            for gcol in g_tables:
                if gcol not in df.columns:
                    continue
                means = {}
                for gval, sub in df.groupby(gcol):
                    means[str(gval)] = {
                        str(col): float(pd.to_numeric(sub[col], errors="coerce").mean())
                        for col in q_cols if col in sub.columns
                    }
                if any(means.values()):
                    fig = charts.group_means_bar(
                        means, title=f"各分组在量表题上的均值对比（{gcol}）")
                    show(fig, source="本研究问卷数据",
                         note_text="注：误差线为标准误；不同颜色代表不同分组")

            post = results.get("posthoc_tables") or {}
            if post:
                st.markdown("**事后多重比较**（仅 ANOVA / Kruskal-Wallis 显著时才有意义）")
                pick = st.selectbox("选择要查看的事后检验", list(post.keys()))
                st.dataframe(post[pick], use_container_width=True)
                st.caption("Tukey HSD（参数）或 Bonferroni 校正后的两两比较；p-adj < .05 表示两组差异显著。")
            else:
                st.caption("本次分组为两组比较，无需事后检验（两组比较直接看主检验即可）。")
        else:
            st.info("点击上方按钮运行差异检验。")

    st.divider()

    # ---------- 回归分析
    st.markdown("**② 多元线性回归**")

    # 数值列筛选：排除取值 ≤ 2 的列（二元/选项列）和 ID 类列（序号/编号/ID）
    def _is_valid_numeric(col_name) -> bool:
        if not pd.api.types.is_numeric_dtype(df[col_name]):
            return False
        if df[col_name].nunique(dropna=True) <= 2:
            return False
        if _is_id_like(col_name):
            return False
        return True

    num_cols = [c for c in col_all if _is_valid_numeric(c)]

    # 优先把"量表题项"放在最前面，方便用户优先选到真正的题目
    num_cols.sort(key=lambda c: (c not in q_cols, str(c)))

    if len(num_cols) < 2:
        st.info("数值型字段不足，无法做回归分析。")
    else:
        dep_options = ["（量表总分·均值）"] + num_cols
        ra, rb = st.columns([2, 3])
        with ra:
            dep = st.selectbox("因变量", dep_options, key="reg_dep")
        with rb:
            # 默认只勾选"量表题项"里前 3 个作为自变量（如果 q_cols 足够，就不用全部数值列）
            default_indeps = [c for c in num_cols if c in q_cols and c != dep][:3]
            if not default_indeps:
                default_indeps = [c for c in num_cols if c != dep][:3]
            indeps = st.multiselect("自变量（可多选）", [c for c in num_cols if c != dep],
                                    default=default_indeps, key="reg_indep")
        run_reg = st.button("运行回归分析", key="btn_reg", width="stretch")

        if run_reg and dep and indeps:
            try:
                work = df.copy()
                if dep == "（量表总分·均值）":
                    if not q_cols:
                        st.warning("未选择量表题项，无法构造总分。")
                        work = None
                    else:
                        work["（量表总分·均值）"] = work[q_cols].mean(axis=1)
                if work is not None:
                    reg = adv.linear_regression(work, dep, indeps)
                    tables = results.get("regression_tables") or {}
                    tables[f"{dep} ~ {len(indeps)} 个自变量"] = reg
                    save(regression_tables=tables)
            except Exception as exc:
                st.error(f"回归分析失败：{exc}")

        for name, reg in (results.get("regression_tables") or {}).items():
            st.markdown(f"**{name}**")
            st.markdown(ui.note(reg["summary"], "info" if reg["f_p"] < 0.05 else "warn"),
                        unsafe_allow_html=True)
            c1, c2 = st.columns([3, 2])
            with c1:
                st.dataframe(reg["coef_df"])
            with c2:
                st.dataframe(reg["model_df"])
            st.markdown(ui.note(reg["collinear"], "ok" if reg["max_vif"] < 5 else "warn"),
                        unsafe_allow_html=True)
            st.caption(reg["dw_note"])
            fig = charts.residual_plot(reg["resid"], reg["fitted"])
            show(fig, source="本研究问卷数据",
                 note_text="注：残差应随机分布在 0 线两侧，无明显趋势即为同方差")

    st.divider()

    # ---------- Logistic 回归（非量表题）----------
    st.markdown("**③ Logistic 回归（非量表题）**")
    st.caption("针对非量表分类因变量：二分类用二项 Logistic 回归，≥3 类用多项 Logistic 回归。"
               "自变量可为分类变量（自动独热编码）或数值变量。")

    # 候选因变量：非数值型或取值 ≤ 12 类的列（排除 ID 列与已选量表题）
    dep_pool_logit = [c for c in col_all
                      if not _is_id_like(c)
                      and (not pd.api.types.is_numeric_dtype(df[c])
                           or df[c].nunique(dropna=True) <= 12)]
    # 候选自变量：所有非 ID 列
    indep_pool_logit = [c for c in col_all if not _is_id_like(c)]

    if not dep_pool_logit:
        st.info("没有合适的分类因变量（需要取值 ≤ 12 类的列）。")
    else:
        la, lb = st.columns([2, 3])
        with la:
            logit_dep = st.selectbox("因变量（分类）", dep_pool_logit, key="logit_dep")
        with lb:
            default_logit_indeps = [c for c in indep_pool_logit if c != logit_dep][:3]
            logit_indeps = st.multiselect("自变量（可多选）",
                                          [c for c in indep_pool_logit if c != logit_dep],
                                          default=default_logit_indeps, key="logit_indep")
        run_logit = st.button("运行 Logistic 回归", key="btn_logit", width="stretch")

        if run_logit and logit_dep and logit_indeps:
            with st.spinner("正在拟合 Logistic 回归…"):
                try:
                    n_cat = df[logit_dep].nunique(dropna=True)
                    if n_cat == 2:
                        logit_res = adv.binary_logistic_regression(df, logit_dep, logit_indeps)
                        logit_key = f"二项回归：{logit_dep}"
                    elif n_cat >= 3:
                        logit_res = adv.multinomial_logistic_regression(df, logit_dep, logit_indeps)
                        logit_key = f"多项回归：{logit_dep}"
                    else:
                        st.error(f"因变量 {logit_dep} 只有 {n_cat} 个有效类别，无法做 Logistic 回归。")
                        logit_res = None
                        logit_key = None
                    if logit_res is not None:
                        tables = results.get("logit_tables") or {}
                        tables[logit_key] = {"result": logit_res, "n_cat": n_cat}
                        save(logit_tables=tables)
                except Exception as exc:
                    st.error(f"Logistic 回归失败：{exc}")

        for key, payload in (results.get("logit_tables") or {}).items():
            res = payload["result"]
            n_cat = payload["n_cat"]
            st.markdown(f"**{key}**")
            st.markdown(ui.note(res["summary"], "info" if res["lr_p"] < 0.05 else "warn"),
                        unsafe_allow_html=True)
            c1, c2 = st.columns([3, 2])
            with c1:
                st.dataframe(res["coef_df"], use_container_width=True)
            with c2:
                st.dataframe(res["model_df"], use_container_width=True)
            if n_cat == 2 and "confusion_matrix" in res:
                st.markdown("**混淆矩阵与预测准确率**")
                st.dataframe(res["confusion_matrix"], use_container_width=True)
            st.caption("二项 Logistic 的 OR 是优势的倍数，不能当作概率倍数；需核对结果类别与参照组。"
                       "当前多类别实现是逐类别二分类拟合，请勿将其 OR 当作标准多项模型的相对风险比。")

    show_plain("models")

# ============================================================ Tab 6 智能问答
with tabs[5]:
    import re
    import difflib
    import requests

    st.markdown(ui.section("自然语言数据分析", "本地 Ollama 生成分析代码，程序核对真实列名后执行", "⑦", ico="bot"),
                unsafe_allow_html=True)

    def ollama_models():
        try:
            resp = requests.get("http://localhost:11434/api/tags", timeout=5)
            resp.raise_for_status()
            models = resp.json().get("models", [])
            return [m["name"] for m in models if isinstance(m, dict) and m.get("name")], None
        except (requests.RequestException, ValueError, AttributeError) as exc:
            return [], f"无法读取本地 Ollama 模型列表：{exc}"

    def ollama_generate(model_name, prompt, structured=False):
        payload = {"model": model_name, "prompt": prompt, "stream": False}
        if structured:
            payload["format"] = "json"
            payload["options"] = {"temperature": 0, "num_predict": 256}
        try:
            resp = requests.post("http://localhost:11434/api/generate", json=payload, timeout=180)
            try:
                data = resp.json()
            except ValueError:
                return {"ok": False, "content": f"Ollama 返回 HTTP {resp.status_code}，但响应不是 JSON。"}
            if not isinstance(data, dict):
                return {"ok": False, "content": "Ollama 返回了无法识别的响应。"}
            if not resp.ok or data.get("error"):
                return {"ok": False, "content": f"Ollama 返回 HTTP {resp.status_code}：{data.get('error') or resp.reason}"}
            content = data.get("response")
            if not isinstance(content, str) or not content.strip():
                return {"ok": False, "content": "Ollama 没有返回生成的内容，请检查所选模型。"}
            return {"ok": True, "content": content}
        except requests.Timeout:
            return {"ok": False, "content": "等待 Ollama 响应超时，请确认模型已加载后重试。"}
        except requests.RequestException as exc:
            return {"ok": False, "content": f"无法连接到本地 Ollama：{exc}"}

    def replace_df_colname(code_str, real_cols):
        pattern = re.compile(r"df\[(['\"])(.*?)\1\]")

        def match_func(m):
            candidates = difflib.get_close_matches(m.group(2), real_cols, n=1, cutoff=0.4)
            return f"df[{candidates[0]!r}]" if candidates else m.group(0)

        return pattern.sub(match_func, code_str)

    def fix_plot_code(code_str):
        pat = re.compile(r"(\w+)\s*=\s*df\[(.*?)\]\.value_counts\(\)\.plot\(kind=['\"]bar['\"]\)")

        def repl(m):
            var, col = m.groups()
            return (f"plt.figure()\ndata = df[{col}].value_counts()\nplt.bar(data.index, data.values)\n"
                    f"plt.title('分布柱状图')\nplt.xlabel('类别')\nplt.ylabel('频数')\n{var}=data")

        return pat.sub(repl, code_str)

    def remove_fake_data(code_str):
        code_str = re.sub(r"from io import StringIO\n", "", code_str)
        code_str = re.sub(r"df\s*=\s*pd\.read_csv\(StringIO\(.*?\)\)\n", "", code_str, flags=re.S)
        code_str = re.sub(r"df\s*=\s*pd\.DataFrame\(\{.*?\}\)[^\n]*\n", "", code_str, flags=re.S)
        return code_str

    def clean_other_lib(code_str):
        code_str = re.sub(r"import seaborn as sns\n", "", code_str)
        code_str = re.sub(r"import plotly.*?\n", "", code_str)
        pat = re.compile(r"sns\.countplot\(data=df,\s*x=['\"](.*?)['\"]\)")
        return pat.sub(lambda m: f"data=df['{m.group(1)}'].value_counts()\nplt.bar(data.index,data.values)",
                       code_str)

    charts.set_style()
    st.info("💡 描述字段和图表类型即可生成图表，例如“统计【您的学历为】画一个柱状图”。"
            "模型识别需求，程序核对真实列名并绘图。")
    available, model_error = ollama_models()
    if model_error:
        st.warning(model_error)
    elif not available:
        st.warning("已连接到 Ollama，但没有安装本地模型。明确写出字段名的常见图表仍可绘制；"
                   "复杂需求请先运行 `ollama pull qwen2.5`。")
    preferred = next((m for m in available if m == "qwen2.5" or m.startswith("qwen2.5:")), None)
    model_name = st.selectbox("选择本地模型", available,
                              index=available.index(preferred) if preferred else 0,
                              disabled=not available)
    real_columns = list(df.columns)
    with st.expander("📋 查看数据集所有列名", expanded=False):
        st.write(real_columns)

    user_prompt = st.text_input("请描述你的分析需求", placeholder="例如：计算各题均值，画直方图")
    submit_btn = st.button("生成并运行代码")
    chart_type = chart_engine.detect_chart_type(user_prompt)
    ready = submit_btn and bool(user_prompt.strip()) and bool(available)
    is_chart = bool(chart_type) or any(w in user_prompt.casefold() for w in ("图", "可视化", "plot", "chart"))

    robot_slot = st.empty()
    with robot_slot.container():
        st.markdown(ui.BOT_THINKING if ready else ui.BOT_IDLE, unsafe_allow_html=True)

    if submit_btn and not user_prompt.strip():
        st.warning("请先输入分析需求。")
    elif submit_btn and is_chart:
        model_response = None
        if available:
            with st.spinner("请模型识别图表和真实数据列…"):
                ret = ollama_generate(model_name, chart_engine.build_plan_prompt(user_prompt, df), structured=True)
            if ret["ok"]:
                model_response = ret["content"]
            else:
                st.warning(f"模型规划未完成，正在尝试按字段名绘图。{ret['content']}")
        try:
            plan = chart_engine.make_chart_plan(user_prompt, df, model_response)
            fig = chart_engine.render_chart(df, plan)
        except ValueError as err:
            st.error(f"无法生成图表：{err}")
        else:
            fields = "、".join(c for c in (plan["x_column"], plan["y_column"]) if c is not None)
            st.success(f"已核对真实数据列：{fields}")
            if plan["chart_type"] == "line" and plan["y_column"] is None:
                st.caption("此折线图连接各类别的人数，不表示随时间变化。")
            st.markdown("### ✅ 生成代码")
            st.code(chart_engine.build_chart_code(plan), language="python")
            st.markdown("### 📊运行结果")
            show(fig)
    elif submit_btn and model_error:
        st.error(model_error)
    elif submit_btn and not available:
        st.error("当前 Ollama 没有可用的本地模型。请先下载模型：`ollama pull qwen2.5`，完成后刷新本页。")

    if ready and not is_chart:
        with st.spinner("调用本地大模型生成代码…"):
            prompt_text = f"""数据集信息：
列名列表：{real_columns}
数据前10行：
{df.head(10).to_string()}

硬性编码规则：
1. 绝对禁止构造任何模拟数据！不允许写df=pd.DataFrame(...)，不允许pd.read_csv/StringIO，只能直接使用变量df
2. 绘图只能使用matplotlib，禁止seaborn/plotly
3. 新建画布必须plt.figure()
4. 绘图结束最后一行必须 st.pyplot(plt)，不能plt.show()
5. 代码只import pandas,matplotlib.pyplot
6. 生成代码放在```python ```代码块中，不要额外解释文字
7. 代码不要定义新的df，df就是上传好的真实数据，直接使用！
用户需求：{user_prompt}
"""
            ret = ollama_generate(model_name, prompt_text)
            if not ret["ok"]:
                st.error(ret["content"])
                run_code = ""
            else:
                text = ret["content"]
                code_match = re.search(r"```python(.*?)```", text, re.S)
                run_code = code_match.group(1).strip() if code_match else text
                run_code = remove_fake_data(run_code)
                run_code = clean_other_lib(run_code)
                run_code = replace_df_colname(run_code, real_columns)
                run_code = fix_plot_code(run_code)

        if run_code.strip():
            st.markdown("### ✅ 生成代码")
            st.code(run_code, language="python")
            try:
                compiled = compile(run_code, "<generated_code>", "exec")
            except SyntaxError as err:
                st.error(f"模型生成的代码有语法错误（第 {err.lineno} 行：{err.msg}）。"
                         "可尝试输入“统计【字段名】画一个柱状图”直接绘图。")
            else:
                st.markdown("### 📊运行结果")
                try:
                    exec(compiled, {"df": df, "st": st, "plt": plt, "pd": pd})
                except Exception:
                    st.error(f"代码执行报错：\n{traceback.format_exc()}")

# ============================================================ Tab 7 报告导出
with tabs[6]:
    st.markdown(ui.section("报告导出", "多 Sheet Excel + 自动生成的分析报告（可打印为 PDF）", "⑧", ico="download"),
                unsafe_allow_html=True)

    meta = {
        "文件名": upload.name,
        "生成时间": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M"),
        "样本量": n_rows,
        "字段数": n_cols,
        "量表题数": len(q_cols),
        "数据完整度": f"{completeness:.1f}%",
        "重复样本": n_dup,
        "直线作答": f"{results.get('straight_cnt', 0)}"
                    f"（其中全卷同一选项 {results.get('straight_strict', 0)}）",
        "模型判定无效": (f"{len(results['careless']['flag'])}"
                         if results.get("careless") and results["careless"].get("prob") is not None
                         else "未启用"),
        "Cronbach α": round(results["alpha"], 3) if results.get("alpha") is not None else "未计算",
        "KMO": round(results["kmo"], 3) if results.get("kmo") is not None else "未计算",
        "因子数": results.get("n_factors", "未计算"),
    }
    save(meta=meta, clean_data=df, prep_log=prep_log)

    has_result = any(results.get(k) is not None for k in
                     ("desc", "item_analysis", "alpha", "kmo", "corr", "group_tables",
                      "chi2_tables", "regression_tables", "logit_tables",
                      "single_tables", "multi_tables"))
    if not has_result:
        st.markdown(ui.note("尚未运行任何分析。回到上方点击 <b>一键运行全部分析</b>，"
                            "或进入各页签单独运行后再导出。", "warn"), unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    with c1:
        try:
            buffer = BytesIO()
            export_full_excel(results, buffer)
            st.download_button(
                "下载完整 Excel 报告",
                buffer.getvalue(),
                file_name=f"问卷分析报告_{pd.Timestamp.now().strftime('%m%d_%H%M')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                width="stretch", type="primary",
            )
            st.caption("包含：预处理日志、清洗后数据、质量诊断、描述统计、项目分析、信度、"
                       "效度、平行分析、相关矩阵、差异检验、事后比较、卡方、回归与分类统计。")
        except Exception as exc:
            st.error(f"Excel 生成失败：{exc}\n{traceback.format_exc()}")

    with c2:
        try:
            md_text = build_markdown(results)
            st.download_button(
                "下载分析报告（Markdown）",
                md_text.encode("utf-8"),
                file_name=f"问卷分析报告_{pd.Timestamp.now().strftime('%m%d_%H%M')}.md",
                mime="text/markdown",
                width="stretch",
            )
            st.caption("带解读文字的成文报告，可直接放进论文附录，或用浏览器打印为 PDF。")
        except Exception as exc:
            st.error(f"报告生成失败：{exc}")

    st.download_button(
        "下载通俗解读报告（Markdown）",
        plain.build_plain_report(results).encode("utf-8"),
        file_name="问卷通俗解读报告.md", mime="text/markdown", key="download_plain_report",
    )
    st.caption("解释当前已生成的结果，包含数值含义、下一步建议与常用术语；未运行的分析不作结论。")

    with st.expander("预览分析报告（部分）", expanded=False):
        try:
            st.markdown(build_markdown(results)[:4000])
        except Exception as exc:
            st.error(f"预览失败：{exc}")

    st.markdown("**方法学说明（可直接用于论文的“数据分析方法”一节）**")
    st.markdown("""
1. **数据清洗**：跳过标记按缺失处理；重复样本与直线作答单独标注（直线作答按"最长连续相同作答段 ≥ 量表题数的 80%"判定，
   其中全卷同一选项者列为严格疑似无效问卷）；异常值采用 IQR 与 3σ 双重标准。
2. **项目分析**：按总分高低各 27% 分组做独立样本 t 检验得到临界比值 CR，配合 CITC 与删除后 α 判断题项取舍。
3. **信度**：Cronbach's α，判准 α ≥ .7 可接受、≥ .8 良好。
4. **效度**：KMO 与 Bartlett 球形检验判断适用性；因子数由平行分析（随机数据 95 分位对照）与 Kaiser 准则共同确定；
   因子载荷经方差最大旋转；收敛效度用 CR ≥ .7、AVE ≥ .5 判准；区分效度采用 Fornell-Larcker 准则。
5. **共同方法偏差**：Harman 单因子检验仅作初步筛查，不能据此证明不存在共同方法偏差。
6. **差异检验**：按正态性（Shapiro-Wilk）与方差齐性（Levene）自动选择 t 检验 / Welch / ANOVA /
   Mann-Whitney U / Kruskal-Wallis H，多组比较附 Tukey HSD 或 Bonferroni 校正的事后检验，并报告效应量。
7. **交叉分析**：卡方独立性检验 + Cramér's V 效应量 + 标准化残差定位具体差异单元格。
8. **回归分析**：最小二乘估计，报告标准化系数、t 检验、VIF 共线性诊断与 Durbin-Watson 自相关检验。
9. **Logistic 回归（非量表题）**：二分类因变量用二项 Logistic 回归，≥3 类无序因变量用多项 Logistic 回归；
   报告回归系数 B、标准误、Wald 检验、优势比 OR 及其 95% 置信区间，模型整体显著性用似然比 χ² 检验。
10. **题型识别**：规则引擎识别结构性证据（0/1 多选、分隔符多选、管理员列），
    题型小模型（BERT 微调）判断题面语义，两者一致直接采用、分歧且模型置信度≥0.70 时由模型覆盖、低置信保留规则并提示人工确认；
    文字型量表按有序词族映射为 1~5 分，转换逻辑与原始设置一致。
""")

# 「一键运行全部分析」只在本轮生效，避免之后每次交互都把所有模块重算一遍
if st.session_state.get("run_all"):
    st.session_state["run_all"] = False
# ============================================================ Tab 8 AI研究助手
with tabs[7]:
    st.subheader("🤖 AI研究助手")
    st.caption("变量推荐 v2.0 · Ollama 理解题项 + 程序校验，也可使用规则推荐。确认配置后再执行统计。")

    user_goal = st.text_input(
        "请输入你的研究目标",
        placeholder="例如：帮我分析影响满意度的因素",
        key="agent_user_goal",
    )

    agent = ResearchAgent(df)
    plan = agent.run(user_goal)["plan"]
    tools = {step["tool"] for step in plan}
    agent_numeric = [c for c in col_all if pd.api.types.is_numeric_dtype(df[c])
                     and not pd.api.types.is_bool_dtype(df[c])
                     and not _is_id_like(c) and df[c].nunique(dropna=True) > 1]

    @st.cache_data(ttl=20, show_spinner=False)
    def agent_local_models():
        return LLMVariableSelector.list_models()

    if st.button("刷新模型列表", key="btn_agent_refresh_models"):
        agent_local_models.clear()
    local_models, local_model_error = agent_local_models()
    recommendation_mode = st.radio(
        "推荐方式", ["Ollama 模型推荐", "规则推荐"],
        index=0 if local_models else 1, key="agent_recommendation_mode",
    )
    selected_model = None
    if recommendation_mode == "Ollama 模型推荐":
        selected_model = st.selectbox("用于变量推荐的本地模型", local_models,
                                      disabled=not local_models, key="agent_recommendation_model")
        st.caption("只向本机 Ollama 发送目标、字段编号、列名、类型、有效样本量和数值范围，不发送逐行回答。")
        if local_model_error:
            st.warning(local_model_error)
        elif not local_models:
            st.warning("未发现可用的本地模型。请启动 Ollama 并加载本地模型，刷新列表；也可选择规则推荐。")
    elif local_model_error:
        st.caption("本机 Ollama 当前不可用，规则推荐仍可使用。需要模型推荐时，请启动 Ollama 后刷新列表。")
    elif not local_models:
        st.caption("当前没有检测到可用的本地模型，可先使用规则推荐；启动 Ollama 并加载本地模型后刷新列表。")

    def agent_check_table(checks):
        labels = {"passed": "通过", "warning": "需确认", "error": "错误"}
        return pd.DataFrame([{"校验项": c["check"], "状态": labels.get(c["status"], c["status"]),
                              "说明": c["message"]} for c in checks])
    dataset_id = hashlib.sha256(upload.getvalue()).hexdigest()
    recommendation_context = (dataset_id, user_goal, recommendation_mode, selected_model)
    selection_keys = ("agent_scale_columns", "agent_correlation_columns",
                      "agent_dependent", "agent_independent_columns")
    if (st.session_state.get("agent_selection_dataset") != dataset_id
            or (st.session_state.get("agent_variable_recommendation") is not None
                and st.session_state.get("agent_recommendation_context") != recommendation_context)):
        for key in selection_keys:
            st.session_state.pop(key, None)
        st.session_state.pop("agent_variable_recommendation", None)
        st.session_state.pop("agent_execution_result", None)
    st.session_state["agent_selection_dataset"] = dataset_id

    if st.button("推荐分析变量", key="btn_agent_recommend"):
        if not user_goal.strip():
            st.warning("请先输入研究目标，再推荐分析变量。")
        else:
            with st.spinner("正在生成变量建议并校验…"):
                recommendation = agent.recommend_variables(
                    user_goal, mode="ollama" if recommendation_mode == "Ollama 模型推荐" else "rules",
                    model=selected_model,
                )
            st.session_state["agent_variable_recommendation"] = recommendation
            st.session_state["agent_recommendation_context"] = recommendation_context
            # 必须在下面的变量控件创建前设置状态，避免 Streamlit 状态写入冲突。
            if recommendation["validation"]["valid"]:
                st.session_state["agent_scale_columns"] = [c for c in recommendation["scale_columns"] if c in agent_numeric]
                st.session_state["agent_correlation_columns"] = [c for c in recommendation["correlation_columns"] if c in agent_numeric]
                st.session_state["agent_dependent"] = recommendation["dependent"]
                st.session_state["agent_independent_columns"] = [c for c in recommendation["independent_columns"] if c in agent_numeric]
            st.session_state.pop("agent_execution_result", None)
    recommendation = st.session_state.get("agent_variable_recommendation")
    if recommendation:
        st.markdown("**变量推荐说明**")
        source_name = {"rules": "规则推荐", "ollama": "Ollama 模型推荐", "ollama_error": "Ollama 推荐失败"}
        st.write("建议来源：" + source_name.get(recommendation.get("source"), "未知"))
        if recommendation.get("model"):
            st.write("模型：" + recommendation["model"])
        for reason in recommendation["reasons"]:
            st.write(reason)
        for issue in recommendation["issues"]:
            st.warning(issue)
        if recommendation.get("reliability_basis"):
            st.write("模型提供的量表依据（需人工核对）：" + recommendation["reliability_basis"])
        validation = recommendation["validation"]
        if validation["checks"]:
            with st.expander("推荐生成时的程序校验", expanded=not validation["valid"]):
                st.dataframe(agent_check_table(validation["checks"]), width="stretch")
        if not validation["valid"]:
            st.error("推荐未通过校验，未自动填入；下方保留现有配置。请修改变量，或选择规则推荐后重新生成。")
        if recommendation["dependent_candidates"] and recommendation["dependent"] is None:
            st.write("因变量候选：" + "；".join(map(str, recommendation["dependent_candidates"])))
        filled = []
        if "reliability" in tools and recommendation["scale_columns"]:
            filled.append("信度题项")
        if "correlation" in tools and recommendation["correlation_columns"]:
            filled.append("相关变量")
        if "regression" in tools and recommendation["dependent"] is not None:
            filled.append("回归因变量")
        if "regression" in tools and recommendation["independent_columns"]:
            filled.append("回归自变量")
        if filled and validation["valid"]:
            st.caption("已填入：" + "、".join(filled) + "。可自由修改，推荐本身不会执行分析。")
        else:
            st.info("本次未识别到可填入的分析变量。请查看字段识别依据，明确目标或手动选择；尚未执行分析。")
        with st.expander("查看字段识别依据", expanded=False):
            st.dataframe(pd.DataFrame(recommendation["fields"]), width="stretch")
    agent_scale, agent_corr, agent_indep = [], [], []
    agent_dep = None
    if "reliability" in tools:
        st.session_state.setdefault("agent_scale_columns", [c for c in q_cols if c in agent_numeric])
        agent_scale = st.multiselect(
            "信度分析题项（同一量表）", agent_numeric,
            key="agent_scale_columns",
        )
        st.caption("仅选择同一量表的题项；反向题需先计分。不要将年龄、收入等背景变量混入量表。")
    if "correlation" in tools:
        st.session_state.setdefault("agent_correlation_columns", [c for c in q_cols if c in agent_numeric])
        agent_corr = st.multiselect(
            "相关分析变量", agent_numeric,
            key="agent_correlation_columns",
        )
    if "regression" in tools:
        st.markdown("**回归模型设置**")
        dependent_pool = [c for c in agent_numeric if df[c].nunique(dropna=True) > 2]
        agent_dep = st.selectbox(
            "回归因变量（要解释或预测的指标）", [None] + dependent_pool,
            format_func=lambda value: "请先选择因变量" if value is None else str(value),
            key="agent_dependent",
        )
        agent_indep = st.multiselect(
            "回归自变量（可能的影响因素）", [c for c in agent_numeric if c != agent_dep],
            key="agent_independent_columns",
        )
        st.caption("目前自动执行线性回归；分类因变量的 Logistic 回归仍在原有页签中运行。")

    context = (hashlib.sha256(upload.getvalue()).hexdigest(), user_goal,
               tuple(agent_scale), tuple(agent_corr), agent_dep, tuple(agent_indep))
    if st.session_state.get("agent_result_context") != context:
        st.session_state.pop("agent_execution_result", None)

    current_selection = {"scale_columns": agent_scale, "correlation_columns": agent_corr,
                         "dependent": agent_dep, "independent_columns": agent_indep}
    current_validation = agent.validate_selection(current_selection, user_goal)
    if current_validation["checks"]:
        with st.expander("当前配置校验（修改变量后自动更新）", expanded=not current_validation["valid"]):
            st.dataframe(agent_check_table(current_validation["checks"]), width="stretch")
    st.caption("程序只检查字段和计算条件，不能证明量表或研究假设成立。请核对题项含义、编码和反向计分；点击开始智能分析表示确认当前配置。")
    if st.button("开始智能分析", key="btn_agent_plan"):
        if user_goal.strip():
            if not current_validation["valid"]:
                st.error("当前变量配置存在错误，请先按校验提示修改，再执行分析。")
            else:
                with st.spinner("正在执行分析计划…"):
                    st.session_state["agent_execution_result"] = agent.run(
                        user_goal, execute=True, scale_columns=agent_scale,
                        correlation_columns=agent_corr, dependent=agent_dep,
                        independent_columns=agent_indep,
                    )
                    st.session_state["agent_result_context"] = context
        else:
            st.warning("请先输入研究目标。")

    result = st.session_state.get("agent_execution_result")
    if result:
        st.subheader("分析结果")
        step_names = {"quality_check": "数据质量检查", "reliability": "信度分析",
                      "correlation": "相关分析", "regression": "回归分析"}
        for outcome in result["results"]:
            title = step_names.get(outcome["tool"], outcome["tool"])
            st.markdown(f"**{outcome['step']}. {title}**")
            if outcome["status"] == "success":
                st.write(outcome["summary"])
                for label, value in outcome["metrics"].items():
                    st.write(f"{label}：{value:.4g}" if isinstance(value, float) else f"{label}：{value}")
                for label, table in outcome["tables"].items():
                    st.markdown(f"**{label}**")
                    if table.empty:
                        st.caption("本项未发现记录。")
                    else:
                        st.dataframe(table, width="stretch")
            elif outcome["status"] == "skipped":
                st.warning(f"未执行：{outcome['summary']}")
            else:
                st.error(outcome["summary"])
        with st.expander("查看分析计划（JSON）", expanded=False):
            st.json({"goal": result["goal"], "plan": result["plan"]})

st.markdown(ui.footer(
    "问卷数据智能分析与质量诊断 Agent · 本地运行 · 数据不会离开你的电脑<br>"
    "支持 CSV / Excel · 大模型问答需本地 Ollama 服务 · 报告可导出 Excel 与 Markdown"
), unsafe_allow_html=True)

