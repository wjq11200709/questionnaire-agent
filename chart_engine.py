"""Validate a model's chart plan against real questionnaire columns and draw it."""

import json
import re
import unicodedata

import matplotlib.pyplot as plt
import pandas as pd


CHART_NAMES = {
    "bar": ("柱状图", "柱形图", "条形图", "柱图", "分布图", "bar chart"),
    "line": ("折线图", "趋势图", "line chart"),
    "scatter": ("散点图", "相关图", "scatter plot"),
    "pie": ("饼图", "饼状图", "pie chart"),
    "histogram": ("直方图", "histogram"),
    "box": ("箱线图", "盒须图", "box plot"),
    "area": ("面积图", "area chart"),
    "heatmap": ("热力图", "热图", "heatmap"),
}
_QUESTION_PREFIX = re.compile(r"^\s*\d+\s*[、.．)）:：-]\s*")
_BRACKETED = re.compile(r"[【\[「『]([^】\]」』]+)[】\]」』]")
_INSTRUCTION_WORDS = ("请帮我", "帮我", "统计", "绘制", "生成", "画一个", "画出", "画", "做一个", "做", "展示", "数据", "分布", "数量", "频数", "图表", "可视化", "图")


def _normalize(value):
    text = unicodedata.normalize("NFKC", str(value)).casefold()
    return "".join(char for char in text if char.isalnum())


def detect_chart_type(prompt):
    text = prompt.casefold()
    for chart_type, names in CHART_NAMES.items():
        if any(name in text for name in names):
            return chart_type
    return None


def _match_column(fragment, columns):
    wanted = _normalize(fragment)
    if not wanted:
        return None
    exact, partial = [], []
    for column in columns:
        full = _normalize(column)
        short = _normalize(_QUESTION_PREFIX.sub("", str(column)))
        if wanted == full or wanted == short:
            exact.append(column)
        elif len(wanted) >= 2 and (wanted in short or wanted in full):
            partial.append(column)
    matches = exact or partial
    return matches[0] if len(matches) == 1 else None


def requested_columns(prompt, columns):
    """Return locally verified column mentions and unresolved bracketed names."""
    brackets = _BRACKETED.findall(prompt)
    if brackets:
        found, missing = [], []
        for fragment in brackets:
            column = _match_column(fragment, columns)
            if column is None:
                missing.append(fragment)
            elif column not in found:
                found.append(column)
        return found[:2], missing

    text = prompt
    for names in CHART_NAMES.values():
        for name in names:
            text = re.sub(re.escape(name), "", text, flags=re.IGNORECASE)
    for word in _INSTRUCTION_WORDS:
        text = text.replace(word, "")
    text = text.strip(" 的：:，,。！!？?\"'“”")
    whole = _match_column(text, columns)
    if whole is not None:
        return [whole], []
    found = []
    for fragment in re.split(r"和|与|以及|、|,|，|对比|关系", text):
        column = _match_column(fragment, columns)
        if column is not None and column not in found:
            found.append(column)
    return found[:2], []


def build_plan_prompt(user_prompt, df):
    columns = list(df.columns)
    mentioned, _ = requested_columns(user_prompt, columns)
    listed = [(i, c) for i, c in enumerate(columns) if not mentioned or c in mentioned]
    catalog = "\n".join(
        f"{i}: {c} [类型={'数值' if pd.api.types.is_numeric_dtype(df[c]) else '文本'}]"
        for i, c in listed
    )
    return (
        "你是问卷图表规划器。只返回一个 JSON 对象，不要 Python 代码、解释或额外字段。\n"
        '输出示例：{"chart_type":"line","x_column_id":3,"y_column_id":null,"aggregation":"count"}\n'
        "chart_type 可选 bar、line、scatter、pie、histogram、box、area、heatmap；"
        "aggregation 可选 count、mean、sum。字段编号只能是下方真实编号。\n"
        "只能从下面列出的编号选择真实字段。用户只提到一个字段时，y_column_id 必须为 null；"
        "画折线图也不能擅自创造年份或时间字段。单个分类字段画折线图/散点图时，纵轴是各类别人数。\n"
        f"真实字段：\n{catalog}\n用户要求：{user_prompt}"
    )


def _parse_model_plan(raw):
    if not raw:
        return {}
    if isinstance(raw, dict):
        return raw
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end < start:
        return {}
    try:
        value = json.loads(raw[start:end + 1])
        return value if isinstance(value, dict) else {}
    except ValueError:
        return {}


def _model_column(value, columns):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int) or (isinstance(value, str) and value.isdigit()):
        index = int(value)
        return columns[index] if 0 <= index < len(columns) else None
    if isinstance(value, str):
        return _match_column(value, columns)
    return None


def make_chart_plan(prompt, df, model_response=None):
    """Use the model's intent, while enforcing real column names and explicit mentions."""
    columns = list(df.columns)
    mentioned, missing = requested_columns(prompt, columns)
    if missing:
        raise ValueError(f"找不到字段：{'、'.join(missing)}。请从上方列名列表中复制字段名。")
    model_plan = _parse_model_plan(model_response)
    chart_type = detect_chart_type(prompt) or model_plan.get("chart_type")
    if chart_type not in CHART_NAMES:
        raise ValueError("未识别出支持的图表类型。可使用柱状图、折线图、散点图、饼图、直方图、箱线图、面积图或热力图。")
    if mentioned:
        x = mentioned[0]
        y = mentioned[1] if len(mentioned) > 1 else None
    else:
        x = _model_column(model_plan.get("x_column_id"), columns)
        y = _model_column(model_plan.get("y_column_id"), columns)
    if x is None:
        raise ValueError("无法确认要使用的数据列。请把字段名写在【】中，例如：统计【您的学历为】画一个折线图。")
    if x == y:
        y = None
    if "平均" in prompt or "均值" in prompt:
        aggregation = "mean"
    elif "总和" in prompt or "求和" in prompt:
        aggregation = "sum"
    elif "人数" in prompt or "频数" in prompt or "数量" in prompt:
        aggregation = "count"
    else:
        aggregation = model_plan.get("aggregation")
        if aggregation not in ("count", "mean", "sum"):
            aggregation = "count" if y is None else "mean"
    return {"chart_type": chart_type, "x_column": x, "y_column": y, "aggregation": aggregation}


def build_chart_code(plan):
    return (
        "from chart_engine import render_chart\n"
        f"plan = {plan!r}\n"
        "fig = render_chart(df, plan)\n"
        "st.pyplot(fig)\n"
        "plt.close(fig)"
    )


def _category_counts(series, preserve_order=False):
    counts = series.dropna().astype(str).value_counts(sort=not preserve_order)
    if counts.empty:
        raise ValueError("选中的字段没有可绘制的有效答案。")
    return counts


def _plot_series(ax, values, chart_type, ylabel):
    labels = [str(value) for value in values.index]
    positions = range(len(labels))
    if chart_type == "pie":
        ax.pie(values.to_numpy(), labels=labels, autopct="%1.1f%%", startangle=90)
        ax.axis("equal")
        return
    if chart_type == "bar":
        bars = ax.bar(positions, values.to_numpy(), color="#4C8BF5")
        ax.bar_label(bars, padding=3)
    elif chart_type == "line":
        ax.plot(positions, values.to_numpy(), marker="o", color="#4C8BF5")
    elif chart_type == "scatter":
        ax.scatter(positions, values.to_numpy(), s=75, color="#4C8BF5")
    elif chart_type == "area":
        ax.fill_between(positions, values.to_numpy(), alpha=0.35, color="#4C8BF5")
        ax.plot(positions, values.to_numpy(), color="#4C8BF5")
    ax.set_xticks(list(positions), labels, rotation=25, ha="right")
    ax.set_ylabel(ylabel)


def render_chart(df, plan):
    """Render only validated, known chart operations; never execute model code."""
    chart_type = plan["chart_type"]
    x, y = plan["x_column"], plan.get("y_column")
    if chart_type not in CHART_NAMES or x not in df or (y is not None and y not in df):
        raise ValueError("图表方案引用了不存在的数据列或不支持的图表类型。")
    fig, ax = plt.subplots(figsize=(8, 4.8))
    try:
        if chart_type == "heatmap":
            if y is None:
                raise ValueError("热力图需要两个字段，请明确写出两个真实列名。")
            table = pd.crosstab(df[x], df[y])
            if table.empty:
                raise ValueError("这两个字段没有可绘制的共同有效数据。")
            im = ax.imshow(table.to_numpy(), cmap="Blues", aspect="auto")
            ax.set_xticks(range(len(table.columns)), table.columns.astype(str), rotation=35, ha="right")
            ax.set_yticks(range(len(table.index)), table.index.astype(str))
            fig.colorbar(im, ax=ax, label="人数")
        elif chart_type == "histogram":
            numeric = pd.to_numeric(df[y if y is not None else x], errors="coerce").dropna()
            if numeric.empty:
                raise ValueError("直方图需要数值字段；当前字段是文本分类，请改用柱状图。")
            ax.hist(numeric, bins="auto", color="#4C8BF5", edgecolor="white")
            ax.set_ylabel("人数")
        elif chart_type == "box":
            numeric_col = y if y is not None else x
            numeric = pd.to_numeric(df[numeric_col], errors="coerce")
            if not numeric.notna().any():
                raise ValueError("箱线图需要数值字段，请指定一个数值列。")
            if y is None:
                ax.boxplot(numeric.dropna(), tick_labels=[str(x)])
            else:
                groups = [(str(label), numeric[df[x] == label].dropna()) for label in df[x].dropna().unique()]
                groups = [(label, values) for label, values in groups if not values.empty]
                ax.boxplot([values for _, values in groups], tick_labels=[label for label, _ in groups])
            ax.set_ylabel(str(numeric_col))
        elif y is None:
            counts = _category_counts(df[x], preserve_order=chart_type in ("line", "area"))
            _plot_series(ax, counts, chart_type, "人数")
        elif chart_type == "scatter":
            pair = df[[x, y]].dropna()
            x_numeric = pd.to_numeric(pair[x], errors="coerce")
            y_numeric = pd.to_numeric(pair[y], errors="coerce")
            valid = x_numeric.notna() & y_numeric.notna()
            if valid.sum() < 2:
                raise ValueError("两个字段无法组成数值散点图。可以只指定一个分类字段，绘制各类别人数散点图。")
            ax.scatter(x_numeric[valid], y_numeric[valid], alpha=0.65, color="#4C8BF5")
            ax.set_xlabel(str(x))
            ax.set_ylabel(str(y))
        else:
            pair = df[[x, y]].dropna()
            numeric_y = pd.to_numeric(pair[y], errors="coerce")
            if numeric_y.notna().any():
                pair = pair.assign(_chart_y=numeric_y).dropna(subset=["_chart_y"])
                grouped = pair.groupby(x, sort=chart_type in ("line", "area"))["_chart_y"]
                aggregation = plan.get("aggregation", "mean")
                values = grouped.sum() if aggregation == "sum" else grouped.count() if aggregation == "count" else grouped.mean()
                if values.empty:
                    raise ValueError("选中的字段没有可绘制的共同有效数据。")
                _plot_series(ax, values, chart_type, "人数" if aggregation == "count" else str(y))
            elif chart_type == "pie":
                raise ValueError("两个文本字段无法直接画饼图，请只指定一个分类字段。")
            else:
                table = pd.crosstab(pair[x], pair[y])
                if table.empty:
                    raise ValueError("选中的字段没有可绘制的共同有效数据。")
                method = "bar" if chart_type == "bar" else "line" if chart_type == "line" else "area"
                getattr(table.plot, method)(ax=ax)
                ax.set_ylabel("人数")
        ax.set_title(str(x) if y is None else f"{x} × {y}")
        if chart_type != "pie":
            ax.grid(axis="y", alpha=0.18)
        fig.tight_layout()
        return fig
    except Exception:
        plt.close(fig)
        raise
