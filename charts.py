"""统一图表风格：学术化配色 · 中文友好 · 简洁留白。

所有图的配色、字体、边框、网格都在这里收敛，避免各页面风格打架。
设计原则：
- 配色采用「学术蓝 + 中性灰」为主，辅以低饱和的强调色，避免花哨；
- 图表留白充足，去除上/右边框，网格弱化；
- 数值标注清晰，图例不遮挡数据；
- 支持环形图（单选）、堆叠条形图（交叉）、分组柱状图（差异）等论文常用图型。
"""

import numpy as np
import pandas as pd
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch

# ---------------------------------------------------------------- 设计变量
# 配色与 ui_kit.py 的 CSS 变量对齐，保证界面与图表视觉一致
# 主色：清爽学术蓝 #4A90D9；辅助色低饱和，整体克制
NAVY = "#1E3A8A"
BLUE = "#4A90D9"
BLUE_LIGHT = "#7BB4E8"
BLUE_PALE = "#EAF2FC"
MINT = "#3DBD9C"        # 薄荷绿（对应 ui_kit --mint / --c-green）
LILAC = "#9B8DD6"       # 淡紫（对应 ui_kit --lilac / --c-purple）
INDIGO = "#6366F1"
PURPLE = "#9B8DD6"
TEAL = "#45B8B0"
GREEN = "#3DBD9C"
AMBER = "#F0B34E"
ORANGE = "#F0A15F"
PINK = "#E88BA8"
RED = "#E86B6B"
ROSE = "#E11D48"
SLATE = "#475569"
GRAY = "#94A3B8"
GRAY_LIGHT = "#CBD5E1"
INK = "#1E293B"
INK_SOFT = "#475569"
MUTED = "#7C8DA4"
FAINT = "#A8B8CC"

# 分类色板（与 UI 色系对齐：蓝→薄荷→橙→紫→粉→青→琥珀→红）
PALETTE = [BLUE, MINT, ORANGE, LILAC, PINK, TEAL, AMBER, RED]
# 蓝色顺序色板（从浅到深，用于堆叠）
BLUE_SEQ = ["#EAF2FC", "#C6DCF4", "#9BC5EA", "#6FADE0", "#4A90D9", "#3570B8"]
# 薄荷绿顺序色板
MINT_SEQ = ["#E6F7F2", "#B8E8DC", "#84D6C1", "#53C4A6", "#3DBD9C", "#2A9A7E"]
# 李克特 5 级（红→橙→灰→蓝→深蓝 发散，符合学术习惯）
LIKERT_COLORS = ["#E86B6B", "#F0A15F", "#CBD5E1", "#7BB4E8", "#3570B8"]

SERIES_COLORS = PALETTE
FONT_CANDIDATES = [
    "Noto Sans CJK SC", "Noto Serif CJK SC", "Microsoft YaHei",
    "PingFang SC", "SimHei", "WenQuanYi Micro Hei", "Arial Unicode MS", "SimSun",
]


def set_style():
    """应用中文字体与统一的坐标轴线/网格风格。"""
    available = {f.name for f in font_manager.fontManager.ttflist}
    font = next((c for c in FONT_CANDIDATES if c in available), None)
    if font:
        plt.rcParams["font.sans-serif"] = [font]
        plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.dpi"] = 120
    plt.rcParams["savefig.dpi"] = 180
    plt.rcParams["savefig.bbox"] = "tight"
    plt.rcParams["axes.edgecolor"] = "#CBD5E1"
    plt.rcParams["axes.linewidth"] = 1.0
    plt.rcParams["axes.grid"] = True
    plt.rcParams["grid.color"] = "#EEF2F7"
    plt.rcParams["grid.linewidth"] = 0.7
    plt.rcParams["text.color"] = INK
    plt.rcParams["axes.labelcolor"] = INK_SOFT
    plt.rcParams["xtick.color"] = MUTED
    plt.rcParams["ytick.color"] = MUTED
    plt.rcParams["font.size"] = 10
    plt.rcParams["axes.titlecolor"] = INK
    plt.rcParams["legend.frameon"] = False
    plt.rcParams["legend.fontsize"] = 9
    plt.rcParams["axes.titlesize"] = 12.5
    plt.rcParams["axes.labelsize"] = 10


def _new_ax(figsize=(8, 4.4), title=None, xlabel=None, ylabel=None):
    set_style()
    fig, ax = plt.subplots(figsize=figsize)
    if title:
        ax.set_title(title, fontsize=12.5, fontweight="bold", pad=12, color=INK, loc="left")
    if xlabel:
        ax.set_xlabel(xlabel, fontsize=10, color=INK_SOFT)
    if ylabel:
        ax.set_ylabel(ylabel, fontsize=10, color=INK_SOFT)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.spines["left"].set_color("#CBD5E1")
    ax.spines["bottom"].set_color("#CBD5E1")
    ax.grid(axis="y", alpha=0.6, linestyle="-")
    ax.tick_params(length=0)
    return fig, ax


def _short(label, limit=14):
    text = str(label)
    return text if len(text) <= limit else text[:limit - 1] + "…"


def _grad_color(hex_color, alpha=0.92):
    """把纯色转成带透明度的 RGBA，用于柱状图填充。"""
    rgb = mpl.colors.to_rgb(hex_color)
    return (*rgb, alpha)


def fig_note(ax, fig_num=None, source=None, note_text=None):
    """在图表底部添加学术标注（图号 + 数据来源 + 注释）。

    用法：在所有绘图完成后调用，会在 axes 下方留出空间并添加注释文字。
    """
    parts = []
    if fig_num:
        parts.append(f"图 {fig_num}")
    if source:
        parts.append(f"数据来源：{source}")
    if note_text:
        parts.append(note_text)
    if not parts:
        return
    text = "    ".join(parts)
    fig = ax.figure
    # 在底部留出空间
    fig.subplots_adjust(bottom=0.16)
    fig.text(0.01, 0.02, text, fontsize=8.5, color=FAINT, style="italic",
             ha="left", va="bottom")


# ============================================================ 柱状图
def bar_chart(labels, values, title=None, ylabel="频数", color=BLUE, horizontal=True,
              figsize=(8, 4.4), value_fmt="{:.0f}", sort_desc=True):
    """水平/垂直柱状图（默认按数值降序，更符合阅读习惯）。"""
    labels = [_short(x) for x in labels]
    values = [float(v) for v in values]
    if sort_desc and horizontal:
        order = np.argsort(values)[::-1]
    elif sort_desc:
        order = np.argsort(values)[::-1]
    else:
        order = np.arange(len(labels))
    labels = [labels[i] for i in order]
    values = [values[i] for i in order]

    if horizontal:
        fig, ax = _new_ax(figsize=figsize, title=title, xlabel=ylabel, ylabel=None)
        ypos = np.arange(len(labels))[::-1]
        max_v = max(values) if values else 1
        bars = ax.barh(ypos, values, color=color, height=0.6, alpha=0.92,
                       edgecolor="white", linewidth=0.8)
        ax.set_yticks(ypos, labels, fontsize=9.5)
        ax.grid(axis="x", alpha=0.55)
        ax.grid(axis="y", visible=False)
        for b, v in zip(bars, values):
            ax.text(b.get_width() + max_v * 0.012, b.get_y() + b.get_height() / 2,
                    value_fmt.format(v), va="center", fontsize=8.5, color=INK_SOFT, fontweight="600")
        ax.set_xlim(0, max_v * 1.16)
    else:
        fig, ax = _new_ax(figsize=figsize, title=title, xlabel=None, ylabel=ylabel)
        xpos = np.arange(len(labels))
        max_v = max(values) if values else 1
        bars = ax.bar(xpos, values, color=color, width=0.62, alpha=0.92,
                      edgecolor="white", linewidth=0.8)
        ax.set_xticks(xpos, labels, rotation=30, ha="right", fontsize=9)
        for b, v in zip(bars, values):
            ax.text(b.get_x() + b.get_width() / 2, v + max_v * 0.02,
                    value_fmt.format(v), ha="center", va="bottom", fontsize=8.5,
                    color=INK_SOFT, fontweight="600")
        ax.set_ylim(0, max_v * 1.16)
    fig.tight_layout()
    return fig


# ============================================================ 环形图（单选题）
def donut_chart(labels, values, title=None, figsize=(6.4, 5.2), value_fmt="{:.1f}%"):
    """环形图：适合展示单选题各选项占比，比饼图更现代、中心可放总数。"""
    set_style()
    labels = [_short(x, 10) for x in labels]
    values = np.array(values, dtype=float)
    total = values.sum()
    pcts = values / total * 100 if total > 0 else values
    n = len(labels)
    colors = [PALETTE[i % len(PALETTE)] for i in range(n)]

    fig, ax = plt.subplots(figsize=figsize)
    wedges, _ = ax.pie(values, colors=colors, startangle=90, counterclock=False,
                       wedgeprops=dict(width=0.42, edgecolor="white", linewidth=2))
    # 中心文字：总数
    ax.text(0, 0.08, f"{int(total)}", ha="center", va="center",
            fontsize=22, fontweight="bold", color=INK)
    ax.text(0, -0.22, "总样本", ha="center", va="center", fontsize=9, color=MUTED)

    # 图例带百分比
    legend_labels = [f"{lbl}  {value_fmt.format(p)}" for lbl, p in zip(labels, pcts)]
    ax.legend(wedges, legend_labels, loc="center left", bbox_to_anchor=(1.02, 0.5),
              fontsize=9, frameon=False, handlelength=1.2, handletextpad=0.6)
    if title:
        ax.set_title(title, fontsize=12.5, fontweight="bold", pad=12, color=INK, loc="left")
    fig.tight_layout()
    return fig


# ============================================================ 热力图
def heatmap(matrix, title=None, cmap="RdBu_r", vmin=-1, vmax=1, annotate=True,
            figsize=None, cbar_label="", fmt="{:.2f}", square=False):
    """相关矩阵 / 标准化残差 通用热力图。"""
    set_style()
    size = max(len(matrix.columns), len(matrix.index))
    if figsize is None:
        side = min(11.0, max(5.5, size * 0.82))
        figsize = (side, side * 0.85)
    fig, ax = plt.subplots(figsize=figsize)
    values = matrix.to_numpy(dtype=float)
    if vmin is None:
        vmin = float(np.nanmin(values))
    if vmax is None:
        vmax = float(np.nanmax(values))
    im = ax.imshow(values, cmap=cmap, vmin=vmin, vmax=vmax, aspect="auto" if not square else "equal")
    ax.set_xticks(range(len(matrix.columns)), [_short(c, 12) for c in matrix.columns],
                  rotation=40, ha="right", fontsize=min(9.5, max(6.5, 140 // max(size, 1))))
    ax.set_yticks(range(len(matrix.index)), [_short(c, 12) for c in matrix.index],
                  fontsize=min(9.5, max(6.5, 140 // max(size, 1))))
    if annotate and size <= 22:
        span = (vmax - vmin) or 1
        mid = (vmin + vmax) / 2
        for i in range(values.shape[0]):
            for j in range(values.shape[1]):
                v = values[i, j]
                if np.isnan(v):
                    continue
                ax.text(j, i, fmt.format(v), ha="center", va="center",
                        fontsize=min(8.5, max(6, 95 // max(size, 1))),
                        color="white" if abs(v - mid) > span * 0.22 else INK,
                        fontweight="500")
    ax.grid(False)
    ax.set_xticks(np.arange(-.5, size, 1), minor=True)
    ax.set_yticks(np.arange(-.5, size, 1), minor=True)
    ax.grid(which="minor", color="white", linestyle="-", linewidth=1.5)
    ax.tick_params(which="minor", size=0)
    cbar = fig.colorbar(im, ax=ax, shrink=0.82, pad=0.03)
    if cbar_label:
        cbar.set_label(cbar_label, fontsize=9)
    if title:
        ax.set_title(title, fontsize=12.5, fontweight="bold", pad=12, color=INK, loc="left")
    fig.tight_layout()
    return fig


# ============================================================ 碎石图
def scree_plot(pa_result, title="碎石图与平行分析"):
    """特征值碎石图：真实特征值 vs 随机数据均值 vs 95 分位阈值。"""
    real = pa_result["real_eig"]
    rand_mean = pa_result["rand_mean"]
    rand_thr = pa_result["rand_thr"]
    x = np.arange(1, len(real) + 1)
    fig, ax = _new_ax(figsize=(8, 4.4), title=title, xlabel="因子序号", ylabel="特征值")
    ax.plot(x, real, marker="o", color=BLUE, linewidth=2.2, markersize=6, label="真实数据特征值")
    ax.plot(x, rand_mean, marker="s", color=GRAY, linewidth=1.5, linestyle="--",
            markersize=4, label="随机数据均值")
    ax.plot(x, rand_thr, marker="^", color=RED, linewidth=1.5, linestyle=":",
            markersize=5, label=f"随机 {int(pa_result.get('n_iter', 100))} 次 95 分位")
    ax.axhline(1.0, color=AMBER, linewidth=1.2, linestyle="-.", alpha=0.9, label="Kaiser 准则 (特征值=1)")
    keep = pa_result["recommend"]
    ax.axvspan(0.5, keep + 0.5, color=BLUE, alpha=0.08)
    ax.set_xticks(x)
    ax.legend(frameon=False, fontsize=8.5, loc="upper right")
    fig.tight_layout()
    return fig


# ============================================================ 分组柱状图（差异）
def grouped_bar(df, index_col, columns, title=None, ylabel=None, figsize=(8, 4.4)):
    """多系列分组柱状图（用于分组均值对比）。"""
    fig, ax = _new_ax(figsize=figsize, title=title, xlabel=None, ylabel=ylabel or "")
    labels = [_short(x, 12) for x in df[index_col].astype(str)]
    x = np.arange(len(labels))
    width = 0.8 / max(len(columns), 1)
    for i, col in enumerate(columns):
        offset = (i - (len(columns) - 1) / 2) * width
        ax.bar(x + offset, pd.to_numeric(df[col], errors="coerce"), width=width,
               color=SERIES_COLORS[i % len(SERIES_COLORS)], alpha=0.92,
               edgecolor="white", linewidth=0.8, label=_short(col, 16))
    ax.set_xticks(x, labels, rotation=25, ha="right", fontsize=9)
    ax.legend(frameon=False, fontsize=8.5, loc="best")
    fig.tight_layout()
    return fig


# ============================================================ 残差图
def residual_plot(resid, fitted, title="残差诊断（拟合值 vs 残差）"):
    """回归残差散点：检验同方差与异常点。"""
    fig, ax = _new_ax(figsize=(7.6, 4.2), title=title, xlabel="拟合值", ylabel="残差")
    ax.scatter(fitted, resid, s=30, color=BLUE, alpha=0.55, edgecolors="white", linewidth=0.6)
    ax.axhline(0, color=RED, linewidth=1.3, alpha=0.8)
    fig.tight_layout()
    return fig


# ============================================================ 李克特堆叠条
def likert_stack(df, q_cols, title="量表各题选项分布（%）"):
    """李克特量表堆叠条：一眼看出各题的同意/满意倾向。"""
    levels = [1, 2, 3, 4, 5]
    colors = LIKERT_COLORS
    names = {1: "很不同意", 2: "不同意", 3: "一般", 4: "同意", 5: "很同意"}
    rows, labels = [], []
    for col in q_cols:
        counts = pd.to_numeric(df[col], errors="coerce").dropna().round()
        total = len(counts)
        if not total:
            continue
        rows.append([counts.eq(v).sum() / total * 100 for v in levels])
        labels.append(_short(col, 18))
    if not rows:
        raise ValueError("没有可绘制的量表数据。")
    mat = np.array(rows)
    fig, ax = plt.subplots(figsize=(8.6, max(3.8, len(labels) * 0.42)))
    left = np.zeros(len(labels))
    for i, v in enumerate(levels):
        ax.barh(np.arange(len(labels))[::-1], mat[:, i], left=left, height=0.64,
                color=colors[i], label=names[v], alpha=0.94, edgecolor="white", linewidth=0.7)
        # 在中段标注百分比
        for j, val in enumerate(mat[:, i]):
            if val >= 4:
                ax.text(left[j] + val / 2, np.arange(len(labels))[::-1][j],
                        f"{val:.0f}", ha="center", va="center",
                        fontsize=7.5, color="white" if i in (0, 4) else INK, fontweight="600")
        left += mat[:, i]
    ax.set_yticks(np.arange(len(labels))[::-1], labels, fontsize=9)
    ax.set_xlabel("占比 (%)", fontsize=10, color=INK_SOFT)
    ax.set_xlim(0, 100)
    ax.set_title(title, fontsize=12.5, fontweight="bold", pad=12, color=INK, loc="left")
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.grid(axis="x", alpha=0.4)
    ax.grid(axis="y", visible=False)
    ax.tick_params(length=0)
    ax.legend(frameon=False, fontsize=8.5, ncol=5, loc="lower center", bbox_to_anchor=(0.5, -0.3))
    fig.tight_layout()
    return fig


# ============================================================ 交叉分析堆叠条形图
def cross_stacked_bar(crosstab, title=None, figsize=(8, 4.6), normalize="row"):
    """交叉表堆叠百分比条形图：行变量各类别在列变量上的分布。

    normalize='row'（行百分比，默认）适合展示「每行内部各列的占比」；
    normalize='col' 展示「每列内部各行的占比」。
    """
    set_style()
    if normalize == "row":
        data = crosstab.div(crosstab.sum(axis=1), axis=0) * 100
    else:
        data = crosstab.div(crosstab.sum(axis=0), axis=1) * 100
    data = data.fillna(0)
    n_rows, n_cols = data.shape
    labels = [_short(x, 14) for x in data.index]
    col_labels = [_short(x, 12) for x in data.columns]
    colors = [PALETTE[i % len(PALETTE)] for i in range(n_cols)]

    fig, ax = plt.subplots(figsize=figsize)
    left = np.zeros(n_rows)
    ypos = np.arange(n_rows)[::-1]
    for j, col in enumerate(data.columns):
        vals = data[col].to_numpy()
        ax.barh(ypos, vals, left=left, height=0.62, color=colors[j],
                edgecolor="white", linewidth=0.8, alpha=0.93, label=col_labels[j])
        for i, v in enumerate(vals):
            if v >= 5:
                ax.text(left[i] + v / 2, ypos[i], f"{v:.0f}%",
                        ha="center", va="center", fontsize=7.5,
                        color="white" if j in (0, 1) else INK, fontweight="600")
        left += vals

    ax.set_yticks(ypos, labels, fontsize=9.5)
    ax.set_xlim(0, 100)
    ax.set_xlabel("占比 (%)", fontsize=10, color=INK_SOFT)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.grid(axis="x", alpha=0.4)
    ax.grid(axis="y", visible=False)
    ax.tick_params(length=0)
    ax.legend(frameon=False, fontsize=8.5, ncol=min(n_cols, 6),
              loc="lower center", bbox_to_anchor=(0.5, -0.25))
    if title:
        ax.set_title(title, fontsize=12.5, fontweight="bold", pad=12, color=INK, loc="left")
    fig.tight_layout()
    return fig


# ============================================================ 分组均值对比图（差异检验）
def group_means_bar(means_dict, title=None, ylabel="均值", figsize=None):
    """分组变量下各题均值对比：每题一组，组内为不同分组。

    means_dict: {分组名: {题项: 均值}}
    """
    set_style()
    groups = list(means_dict.keys())
    items = sorted({k for d in means_dict.values() for k in d.keys()})
    if figsize is None:
        figsize = (max(8, len(items) * 1.0), 4.4)
    fig, ax = plt.subplots(figsize=figsize)
    x = np.arange(len(items))
    width = 0.8 / max(len(groups), 1)
    for i, g in enumerate(groups):
        offset = (i - (len(groups) - 1) / 2) * width
        vals = [means_dict[g].get(it, np.nan) for it in items]
        ax.bar(x + offset, vals, width=width, color=SERIES_COLORS[i % len(SERIES_COLORS)],
               alpha=0.92, edgecolor="white", linewidth=0.8, label=_short(g, 10))
    ax.set_xticks(x, [_short(it, 12) for it in items], rotation=25, ha="right", fontsize=9)
    ax.set_ylabel(ylabel, fontsize=10, color=INK_SOFT)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.grid(axis="y", alpha=0.55)
    ax.tick_params(length=0)
    ax.legend(frameon=False, fontsize=8.5, loc="best")
    if title:
        ax.set_title(title, fontsize=12.5, fontweight="bold", pad=12, color=INK, loc="left")
    fig.tight_layout()
    return fig
