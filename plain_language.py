"""从已有统计结果生成通俗解读；不重新拟合模型，不调用语言模型。"""
import math

import pandas as pd


GLOSSARY = {
    "样本量 N": "实际参与这项计算的回答数量；缺失处理不同，各项分析的 N 可能不同。",
    "均值 / 标准差": "均值是平均得分；标准差描述回答有多分散。高分是否更好取决于题目和编码。",
    "IQR / 3σ / 偏度 / 峰度": "IQR 和 3σ 用分布范围标记极端值；偏度描述是否偏向一侧，峰度描述分布尾部等形态。它们不是判定回答真假的标准。",
    "p 值 / 星号": "在检验假设及其条件成立时，出现当前这样或更极端数据的概率。常用 .05 作参考，但它不是结论正确的概率，也不代表影响大小。",
    "Cronbach α / CITC": "α 描述同一量表题项的一致性；CITC 是某题与其余题总分的相关。不能只靠提高 α 删题。",
    "项目分析的 CR": "这里 CR 是临界比值，用高低总分组比较题目的区分能力；它与收敛效度表里的组合信度 CR 是不同指标。",
    "KMO / Bartlett": "帮助判断题项间的关系是否适合探索因子结构，不能单独证明问卷测得准确。",
    "因子 / 载荷 / CR / AVE": "因子是题项可能共同反映的维度；载荷反映题项与维度的联系。CR 看同一维度的一致性，AVE 看共同维度能解释多少题项差异；维度命名仍需题意支持。",
    "相关系数 r": "范围 -1 到 1，正负表示线性变化方向，绝对值越大线性联系越强。接近 0 也可能存在非线性关系。",
    "效应量 / Cramér's V": "描述差异或联系有多大。统计上显著也可能只有很小的实际意义，应结合研究场景判断。",
    "R² / 调整 R²": "R² 是模型对本批样本中结果差异的解释比例；调整 R² 考虑自变量数量。两者都不是新样本预测准确率。",
    "B / 标准化 β / VIF": "B 描述其他入模变量不变时 X 增加一单位，Y 的拟合值改变多少。β 方便在同一模型中比较尺度不同的变量；VIF 较高提示变量信息重叠、系数可能不稳定。",
    "OR / 95% 置信区间": "二项 Logistic 的 OR 描述优势（发生概率除以不发生概率）的倍数，并非概率的倍数。置信区间反映估计的不确定性，需确认结果类别与参照编码。",
}


def number(value):
    """缺失、无穷和不可解析值不能变成肯定结论。"""
    try:
        value = float(value)
        return value if math.isfinite(value) else None
    except (TypeError, ValueError):
        return None


def p_text(value):
    value = number(value)
    if value is None or not 0 <= value <= 1:
        return "p 值不可用，暂不能判断统计证据"
    # 上游部分表格会将很小的 p 值舍入为 0，不能解释成概率为零。
    label = "小于 .001（按当前表格精度）" if value < .001 else f"= {value:.3f}"
    finding = "有统计证据支持差异或联系" if value < .05 else "尚未获得足够统计证据支持差异或联系"
    return f"p {label}，{finding}"


def card(title, finding, meaning, next_step, caution):
    return dict(title=str(title), finding=str(finding), meaning=str(meaning),
                next_step=str(next_step), caution=str(caution))


def reliability(alpha):
    value = number(alpha)
    if value is None:
        finding = "本次 α 无有效数值，不能评价题项一致性。"
    elif value < 0:
        finding = f"α = {value:.3f}，出现负值；应优先检查反向题计分或题项是否属于不同概念。"
    elif value > 1:
        finding = f"α = {value:.3f} 超出通常范围，应核对计算输入。"
    else:
        finding = f"α = {value:.3f}，" + ("按常用 .70 参考线，题项一致性达到常见要求。" if value >= .7 else "低于常用 .70 参考线，题项一致性需要进一步检查。")
    return card("这些题是否在测同一个概念？", finding,
                "α 反映一组题的内部一致性；参考线不是所有研究都适用的硬标准。",
                "先确认题目属于同一量表、反向题已计分，再结合 CITC、题意和删除后 α 检查。",
                "α 高不等于问卷有效或只有一个维度；非常高也可能来自题目重复。")


def regression(result, title="线性回归"):
    r2 = number(result.get("r2"))
    finding = (f"模型解释了本批有效样本中结果差异的约 {r2 * 100:.1f}%。" if r2 is not None and 0 <= r2 <= 1
               else "当前 R² 无法作常规比例解读，请检查模型是否退化。")
    finding += "整体检验：" + p_text(result.get("f_p")) + "。"
    details = []
    coef = result.get("coef_df")
    if isinstance(coef, pd.DataFrame) and {"变量", "非标准化系数B", "p值"}.issubset(coef.columns):
        for _, row in coef.iterrows():
            if str(row["变量"]) in ("(常数)", "（常数）", "const"):
                continue
            b = number(row["非标准化系数B"])
            if b is not None:
                details.append(f"「{row['变量']}」增加 1 单位，结果的拟合值约{'增加' if b >= 0 else '减少'} {abs(b):.4g} 单位；{p_text(row['p值'])}。")
    vif = number(result.get("max_vif"))
    caution = "这是观察数据中的条件关联，不能直接证明因果；解释比例不是预测准确率。高分含义取决于原始编码。"
    if vif is not None and vif >= 5:
        caution += f"最高 VIF = {vif:.2f}，提示自变量信息可能重叠，应谨慎解释单个系数。"
    return card(title, finding, "其他入模变量保持不变时：\n" + ("\n".join(details) if details else "系数不可用，暂不解释变量方向。"),
                "结合系数大小、置信区间和残差检查判断实际意义；若要预测新用户，还需独立验证。", caution)


def explanations(results, section):
    """只解释已计算的结果。缺失的分析不生成推测性结论。"""
    out = []
    if section == "quality" and results.get("missing") is not None:
        missing = results["missing"]
        dup = f"重复记录标记 {results['dup_cnt']} 条" if results.get("dup_cnt") is not None else "未运行重复检查"
        straight = f"疑似直线作答 {results['straight_cnt']} 条" if results.get("straight_cnt") is not None else "未运行直线作答检查"
        out.append(card("这些数据可以直接用吗？",
                        f"有 {len(missing)} 个字段出现缺失；{dup}，{straight}。",
                        "缺失可能来自未回答或正常跳题。重复、连续相同回答都是核查线索，并不能直接认定无效。",
                        "核对问卷跳题规则，结合答题时长、原始记录和题意决定是否排除，并记录理由。",
                        "不要仅凭缺失率、重复或直线作答标记自动删数据；不同标记可能出现在同一份回答中，不能相加当作无效人数。"))
        normal = results.get("normality")
        if isinstance(normal, pd.DataFrame) and "p值" in normal:
            p = pd.to_numeric(normal["p值"], errors="coerce")
            valid = p.between(0, 1)
            out.append(card("回答分布是否接近钟形？", f"{int(valid.sum())} 项有有效正态性检验，其中 {int((valid & (p < .05)).sum())} 项显示偏离正态的统计证据。",
                            "正态性描述分布形状；没有显著偏离不等于已证明正态。异常值表用于寻找值得核查的极端回答。",
                            "结合分布图、样本量和具体检验条件阅读；不要单凭一项 p 值选择所有分析方法。",
                            "量表分数范围有限，极端得分也可能是真实回答，不应自动删除。"))
    if section == "scale":
        item = results.get("item_analysis")
        if isinstance(item, pd.DataFrame) and "CITC" in item:
            citc = pd.to_numeric(item["CITC"], errors="coerce")
            out.append(card("哪些题值得优先检查？", f"项目分析包含 {len(item)} 道题，其中 {int((citc < .4).sum())} 道题的 CITC 低于常用 .40 参考线；另有 {int(citc.isna().sum())} 道无法得到有效 CITC。",
                            "CITC 较低表示这道题与其余题总分的变化较不一致；临界比值 CR 则比较高低总分组在该题上的差异。",
                            "检查题意、反向计分和维度归属；删除后 α 只能作为线索，修改前应保留研究依据。",
                            "低 CITC 不自动等于坏题；跨维度的题混算也会产生低一致性。"))
        if results.get("alpha") is not None:
            out.append(reliability(results["alpha"]))
        if results.get("kmo") is not None:
            kmo = number(results["kmo"])
            level = ("达到常用 .60 参考线" if kmo >= .6 else "低于常用 .60 参考线") if kmo is not None else "无有效数值"
            out.append(card("题目可能分成哪些维度？", f"KMO {f'= {kmo:.3f}，' if kmo is not None else ''}{level}；Bartlett 检验：{p_text(results.get('bartlett_p'))}。",
                            f"因子分析在寻找一起变化的题目。本次采用因子数：{results.get('n_factors', '未确定')}；载荷绝对值越大，题目与相应因子的联系越紧密。",
                            "查看每个因子下的题目是否有共同含义，再命名维度；同时参考平行分析、CR、AVE 和因子间相关。",
                            "KMO/Bartlett 只帮助判断是否适合探索结构，不能单独证明效度。CR/AVE 参考线与 Harman 单因子结果也不能替代完整的效度或偏差验证。"))
    if section == "description":
        desc = results.get("desc")
        if isinstance(desc, pd.DataFrame) and "均值" in desc:
            means = pd.to_numeric(desc["均值"], errors="coerce").dropna()
            if not means.empty:
                top = means.idxmax()
                out.append(card("哪些题平均得分较高？", f"当前题项中，「{top}」的平均分最高，为 {means.loc[top]:.3f}。",
                                "均值描述平均水平，标准差描述意见是否集中；标准差较大表示回答更分散。",
                                "只有计分范围和方向一致的题目才适合直接比较高低。请查看原选项定义与分布。",
                                "最高分不一定代表最满意或最重要；不同量纲、反向题及不同含义的题目不能这样排名作价值判断。"))
        corr = results.get("corr")
        if isinstance(corr, pd.DataFrame):
            pairs = [(a, b, number(corr.loc[a, b])) for i, a in enumerate(corr.index) for b in corr.columns[i + 1:]]
            pairs = [x for x in pairs if x[2] is not None and abs(x[2]) <= 1]
            if pairs:
                a, b, r = max(pairs, key=lambda x: abs(x[2]))
                pmat = results.get("corr_p")
                p = pmat.loc[a, b] if isinstance(pmat, pd.DataFrame) and a in pmat.index and b in pmat else None
                direction = "同向" if r > 0 else "反向" if r < 0 else "没有显示线性"
                out.append(card("哪些题一起变化？", f"绝对相关系数最大的一对为「{a}」与「{b}」：r = {r:.3f}，{direction}变化；{p_text(p)}。",
                                "正相关表示一题得分较高时另一题也倾向较高；负相关则方向相反。绝对值大小反映线性联系程度。",
                                "先核对计分方向和散点分布，再结合研究目标判断联系有无实际意义。",
                                "相关不代表因果；这里只选出最大的一对，并非已验证的关键因素。大量两两检验还会增加偶然显著的机会。"))
    if section == "categorical":
        for kind in ("single_tables", "multi_tables"):
            for name, table in (results.get(kind) or {}).items():
                if not isinstance(table, pd.DataFrame) or table.empty or not {"频数", "选项"}.issubset(table.columns):
                    continue
                counts = pd.to_numeric(table["频数"], errors="coerce").dropna()
                if counts.empty:
                    continue
                row = table.loc[counts.idxmax()]
                multi = kind == "multi_tables"
                out.append(card(f"「{name}」大家选了什么？", f"选择次数最多的选项之一是「{row['选项']}」，有 {int(row['频数'])} 次选择。",
                                "多选题中一个人可以选多个选项，选项人数之和可能超过答题人数。响应率是该选项占全部选择次数的比例，不能当作人数占比。" if multi else "频数是选择人数，占比是在该题有效回答中的比例。",
                                "多选普及率请核对分母：文本拆分题使用非空有效答题人数，二元拆列题使用数据总行数。" if multi else "结合实际有效回答人数和各选项占比阅读，遇到并列最高应一起考虑。",
                                "描述的是本批受访者；没有代表性抽样依据时，不能直接推广到所有用户。"))
        for name, res in (results.get("chi2_tables") or {}).items():
            v = number(res.get("cramers_v"))
            low = number(res.get("low_exp_ratio"))
            out.append(card(f"「{name}」的分类是否有关联？", p_text(res.get("p")) + (f"；Cramér's V = {v:.3f}。" if v is not None else "。"),
                            "卡方检验比较不同组的选项分布是否有差异；V 描述联系程度，通常越接近 0 联系越弱。",
                            "查看行内百分比判断具体差别在哪，再结合 V 和实际场景评估意义。",
                            ("超过 20% 的格子期望人数低于 5，常规卡方近似可能不可靠，应考虑合并有理论依据的类别或其他方法。" if low is not None and low > .2 else "") + "不显著不能证明两者完全独立，显著也不能证明因果。"))
    if section == "models":
        for name, table in (results.get("group_tables") or {}).items():
            if isinstance(table, pd.DataFrame) and "p值" in table:
                p = pd.to_numeric(table["p值"], errors="coerce")
                valid = p.between(0, 1)
                out.append(card(f"不同「{name}」的人回答是否不同？", f"{int(valid.sum())} 项有效检验中，{int((valid & (p < .05)).sum())} 项达到常用 .05 显著性参考线。",
                                "检验在判断组间差异是否有统计证据；实际差多少需看各组分布、均值和效应量。",
                                "三组及以上总体检验显著后，仍需看事后两两比较，才能指出哪些组不同。",
                                "不能仅靠 p 值判断差异重要；非参数检验关注秩或分布，不宜直接解释成均值差。多题检验还需考虑多重比较。"))
        for name, res in (results.get("regression_tables") or {}).items():
            out.append(regression(res, f"「{name}」能解释多少差异？"))
        for name, payload in (results.get("logit_tables") or {}).items():
            res = payload["result"]
            if payload.get("n_cat") != 2:
                out.append(card(name, "当前多类别计算采用逐类别二分类拟合。",
                                "它不是联合估计的标准多项 Logistic 模型，各行的比较范围需要按实际编码核对。",
                                "先核对各类别的比较方式；需要标准多项模型结论时，应另行验证模型实现。",
                                "不要将本表的 OR 直接当作标准多项模型的相对风险比，也不要将其汇总指标解读为标准联合模型的拟合优度。"))
            else:
                labels = res.get("y_labels", {})
                effects = []
                coef = res.get("coef_df")
                if isinstance(coef, pd.DataFrame) and {"变量", "OR"}.issubset(coef.columns):
                    for _, row in coef.iterrows():
                        if str(row["变量"]) in ("(常数)", "（常数）", "const"):
                            continue
                        ratio = number(row["OR"])
                        lo, hi = number(row.get("OR_95%CI下界")), number(row.get("OR_95%CI上界"))
                        if ratio is None or ratio <= 0:
                            continue
                        interval = f"95% 区间 {lo:.4g}～{hi:.4g}" if lo is not None and hi is not None else "区间不可用，不能判断估计精度"
                        effects.append(f"「{row['变量']}」编码值增加 1 单位、其余入模变量不变时，目标类别的优势约变为原来的 {ratio:.4g} 倍（{interval}）；分类编码列需核对参照组。")
                out.append(card(name, f"正在比较结果类别「{labels.get(1, '1')}」相对于「{labels.get(0, '0')}」；整体检验：{p_text(res.get('lr_p'))}。",
                                "OR > 1 表示结果类别的优势上升，OR < 1 表示下降。例如 OR = 2 指优势翻倍，不是发生概率翻倍。95% 区间包含 1 时，方向证据不足。\n" + "\n".join(effects),
                                "查看自变量单位、分类参照组、OR 置信区间；预测用途还需独立验证。",
                                "页面准确率来自拟合所用样本，不能代表新样本效果；伪 R² 不能当作线性回归的解释比例。"))
    return out


SECTIONS = (("quality", "数据质量"), ("scale", "量表质量"),
            ("description", "描述与相关"), ("categorical", "分类与交叉"), ("models", "差异与回归"))


def build_plain_report(results):
    lines = ["# 问卷分析通俗解读", "", "只解释已生成的统计结果；未运行的分析不作结论。", ""]
    meta = results.get("meta") or {}
    if meta:
        lines.extend([f"数据文件：{meta.get('文件名', '未记录')}；上传样本量：{meta.get('样本量', '未记录')}；生成时间：{meta.get('生成时间', '未记录')}。", ""])
    for section, title in SECTIONS:
        items = explanations(results, section)
        if not items:
            continue
        lines.extend([f"## {title}", ""])
        for item in items:
            lines.extend([f"### {item['title']}", "", item["finding"], "",
                          "数值含义：" + item["meaning"], "", "下一步：" + item["next_step"], "",
                          "解读边界：" + item["caution"], ""])
    lines.extend(["## 常用术语", ""])
    for name, definition in GLOSSARY.items():
        lines.extend([f"- **{name}**：{definition}", ""])
    return "\n".join(lines)
