"""进阶统计分析模块：按量表开发的学术标准流程补齐能力。

新增能力一览（均为问卷/量表研究报告中的常规做法）：
1. 项目分析 item_analysis        —— 临界比值 CR、高低 27% 分组、CITC、删除后 α
2. 平行分析 parallel_analysis    —— 用随机数据对照确定保留几个因子（比"特征值>1"更可靠）
3. 收敛效度 construct_validity   —— 组合信度 CR 与平均方差萃取 AVE
4. 区分效度 fornell_larcker      —— AVE 平方根 > 因子间相关（Fornell-Larcker 准则）
5. 交叉分析 chi2_cross           —— 卡方独立性检验 + Cramér's V + 标准化残差
6. 回归分析 linear_regression    —— 标准化 β、t/p、VIF 共线性、Durbin-Watson、F 检验
7. 正态性 normality_table        —— Shapiro-Wilk、偏度、峰度
8. 异常值 outlier_table          —— IQR 与 3σ 双重诊断
9. 相关性 corr_with_significance —— 相关系数 + 显著性星标
"""

import numpy as np
import pandas as pd
from scipy import stats


# ============================================================ 1. 项目分析
def item_analysis(df, q_cols, pct=0.27):
    """临界比值法（CR）+ 同质性检验。

    做法：按总分排序取高低各 27% 作为极端组，对每题做独立样本 t 检验，
    t 值即临界比值 CR；CR ≥ 3 且 p < .05 视为区分度良好。
    CITC（题项与其余题项总分相关）≥ .4 建议保留，< .2 建议删除。
    """
    if len(q_cols) < 2:
        raise ValueError("项目分析至少需要 2 道量表题。")
    data = df[q_cols].dropna()
    n = len(data)
    if n < 10:
        raise ValueError(f"有效样本仅 {n} 份，不足以做项目分析（建议 ≥ 30）。")

    total = data.sum(axis=1)
    rank = total.rank(method="first")
    cut = max(1, int(round(n * pct)))
    high_idx = rank[rank > n - cut].index
    low_idx = rank[rank <= cut].index

    rows = []
    for col in q_cols:
        high_vals = data.loc[high_idx, col].dropna()
        low_vals = data.loc[low_idx, col].dropna()
        if len(high_vals) < 2 or len(low_vals) < 2:
            continue
        t_stat, p_val = stats.ttest_ind(high_vals, low_vals, equal_var=True)
        # CITC：本题与"其余题目总分"的相关
        rest_total = data[[c for c in q_cols if c != col]].sum(axis=1)
        citc = data[col].corr(rest_total)
        # 删除本题后的 α
        rest_cols = [c for c in q_cols if c != col]
        alpha_drop = _cronbach_alpha(data[rest_cols]) if len(rest_cols) >= 2 else np.nan

        if pd.isna(citc):
            citc_txt = "不足"
            advice = "该题与其他题完全无共变，建议删除"
        elif t_stat >= 3 and p_val < 0.05 and citc >= 0.4:
            citc_txt = "优秀"
            advice = "区分度良好，保留"
        elif t_stat >= 3 and p_val < 0.05:
            citc_txt = "合格"
            advice = "区分度达标，可保留"
        elif citc >= 0.2:
            citc_txt = "偏弱"
            advice = "区分度一般，建议修订措辞"
        else:
            citc_txt = "不佳"
            advice = "区分度不足，建议删除"

        rows.append({
            "题项": col,
            "高分组均值": round(high_vals.mean(), 3),
            "低分组均值": round(low_vals.mean(), 3),
            "临界比值CR(t)": round(float(t_stat), 3),
            "p值": round(float(p_val), 5),
            "CITC": round(float(citc), 3) if not pd.isna(citc) else np.nan,
            "删除该题后α": round(float(alpha_drop), 3) if not pd.isna(alpha_drop) else "不适用",
            "区分度": citc_txt,
            "建议": advice,
        })
    return pd.DataFrame(rows)


def _cronbach_alpha(data):
    k = data.shape[1]
    if k < 2:
        return np.nan
    var_sum = data.var(ddof=1, axis=0).sum()
    total_var = data.sum(axis=1).var(ddof=1)
    if total_var == 0:
        return np.nan
    return k / (k - 1) * (1 - var_sum / total_var)


# ============================================================ 2. 平行分析
def parallel_analysis(df, q_cols, n_iter=200, seed=20240, percentile=95):
    """平行分析：把真实特征值与"同等规模随机数据"的特征值分布对比。

    真实特征值超过随机分布 95 分位的因子才保留——这是目前因子保留数判定的推荐做法，
    比单靠 Kaiser 准则（特征值 > 1）更稳健。
    """
    data = df[q_cols].dropna()
    n, p = data.shape
    if p < 3 or n < 10:
        raise ValueError("平行分析至少需要 3 道量表题、10 份以上有效样本。")

    corr = np.corrcoef(data.to_numpy(dtype=float), rowvar=False)
    corr = np.nan_to_num(corr, nan=0.0)
    real_eig = np.linalg.eigvalsh(corr)[::-1]

    rng = np.random.default_rng(seed)
    rand_eigs = []
    for _ in range(n_iter):
        sim = rng.normal(size=(n, p))
        sim_corr = np.corrcoef(sim, rowvar=False)
        rand_eigs.append(np.linalg.eigvalsh(sim_corr)[::-1])
    rand_mat = np.vstack(rand_eigs)
    rand_mean = rand_mat.mean(axis=0)
    rand_thr = np.percentile(rand_mat, percentile, axis=0)

    n_pa = int((real_eig > rand_thr).sum())
    n_kaiser = int((real_eig > 1).sum())
    cum_var = np.cumsum(real_eig) / real_eig.sum()

    eig_df = pd.DataFrame({
        "因子": [f"因子{i+1}" for i in range(p)],
        "真实特征值": np.round(real_eig, 3),
        "随机数据均值": np.round(rand_mean, 3),
        f"随机{percentile}分位": np.round(rand_thr, 3),
        "累计方差解释率": np.round(cum_var, 4),
    })
    eig_df["平行分析保留"] = np.where(real_eig > rand_thr, "✅ 保留", "—")
    eig_df["Kaiser准则(>1)"] = np.where(real_eig > 1, "✅ 保留", "—")

    recommend = n_pa if n_pa >= 1 else (n_kaiser if n_kaiser >= 1 else 1)
    recommend = int(min(max(recommend, 1), p))
    return {
        "eig_df": eig_df,
        "n_parallel": n_pa,
        "n_kaiser": n_kaiser,
        "recommend": recommend,
        "real_eig": real_eig,
        "rand_mean": rand_mean,
        "rand_thr": rand_thr,
        "cum_var": cum_var,
        "n_iter": n_iter,
    }


# ==================================================== 3. 收敛效度 CR / AVE
def construct_validity(loading_df):
    """组合信度 CR 与平均方差萃取 AVE（按最大载荷把题项归到各因子）。

    标准：CR ≥ .7 且 AVE ≥ .5 → 收敛效度达标。
    """
    load = loading_df.drop(columns=[c for c in ["共同度"] if c in loading_df.columns], errors="ignore")
    factor_cols = [c for c in load.columns if str(c).startswith("因子")]
    if not factor_cols:
        raise ValueError("载荷矩阵中没有找到因子列。")

    rows = []
    assignment = {}
    for item, row in load.iterrows():
        values = row[factor_cols].astype(float)
        best = values.abs().idxmax()
        assignment[item] = best

    for f in factor_cols:
        items = [i for i, ff in assignment.items() if ff == f]
        if not items:
            continue
        lam = load.loc[items, f].astype(float).abs()
        err = 1 - lam ** 2
        sum_lam = lam.sum()
        cr = (sum_lam ** 2) / ((sum_lam ** 2) + err.sum()) if (sum_lam ** 2 + err.sum()) > 0 else np.nan
        ave = (lam ** 2).sum() / ((lam ** 2).sum() + err.sum()) if ((lam ** 2).sum() + err.sum()) > 0 else np.nan
        ok = (not pd.isna(cr)) and (not pd.isna(ave)) and cr >= 0.7 and ave >= 0.5
        rows.append({
            "因子": f,
            "题项数": len(items),
            "组合信度CR": round(float(cr), 3),
            "平均方差萃取AVE": round(float(ave), 3),
            "收敛效度": "✅ 达标" if ok else "⚠️ 未达标",
            "包含题项": "、".join(str(i)[:18] for i in items[:6]) + ("…" if len(items) > 6 else ""),
        })
    return pd.DataFrame(rows), assignment


# ============================================== 4. 区分效度 Fornell-Larcker
def fornell_larcker(df, q_cols, loading_df, assignment):
    """Fornell-Larcker 准则：每个因子 AVE 的平方根应大于它与其他因子的相关系数。"""
    load = loading_df.drop(columns=[c for c in ["共同度"] if c in loading_df.columns], errors="ignore")
    factor_cols = [c for c in load.columns if str(c).startswith("因子")]

    # 用因子内题项均值作为因子得分（简化但可解释）
    scores = {}
    for f in factor_cols:
        items = [i for i, ff in assignment.items() if ff == f]
        if items:
            scores[f] = df[items].mean(axis=1)
    if len(scores) < 2:
        return pd.DataFrame(), ""

    score_df = pd.DataFrame(scores).dropna()
    corr = score_df.corr()

    # AVE 平方根放在对角线
    matrix = corr.copy().astype(float)
    ave_sqrt = {}
    for f in factor_cols:
        items = [i for i, ff in assignment.items() if ff == f]
        if not items:
            ave_sqrt[f] = np.nan
            continue
        lam = load.loc[items, f].astype(float).abs()
        ave_sqrt[f] = float(np.sqrt((lam ** 2).sum() / len(items)))
    for f in matrix.index:
        matrix.loc[f, f] = ave_sqrt.get(f, np.nan)

    display = matrix.round(3).copy()
    display.index = [f"{f}\n(AVE平方根)" if False else f for f in display.index]

    violations = []
    for i, fi in enumerate(matrix.index):
        for j, fj in enumerate(matrix.columns):
            if i < j:
                a = ave_sqrt.get(fi, np.nan)
                b = ave_sqrt.get(fj, np.nan)
                r = corr.loc[fi, fj]
                if not np.isnan(a) and not np.isnan(b) and min(a, b) < r:
                    violations.append(f"{fi} 与 {fj}")
    note = ("✅ 所有因子的 AVE 平方根均大于因子间相关系数，区分效度良好。"
            if not violations else
            f"⚠️ {('、'.join(violations))} 的 AVE 平方根小于因子间相关，区分效度不足。")
    return display, note


# ============================================================ 5. 卡方检验
def chi2_cross(df, col1, col2, drop_na=True):
    """两个分类变量的独立性检验：卡方 + Cramér's V + 标准化残差。"""
    sub = df[[col1, col2]].dropna() if drop_na else df[[col1, col2]]
    table = pd.crosstab(sub[col1], sub[col2])
    if table.empty or table.shape[0] < 2 or table.shape[1] < 2:
        raise ValueError("两个变量都需要至少 2 个有效类别才能做卡方检验。")

    chi2, p, dof, expected = stats.chi2_contingency(table.to_numpy())
    n = int(table.to_numpy().sum())
    r, c = table.shape
    cramers_v = float(np.sqrt(chi2 / (n * min(r - 1, c - 1))))

    if cramers_v >= 0.3:
        strength = "强关联"
    elif cramers_v >= 0.1:
        strength = "中等关联"
    else:
        strength = "弱关联"

    exp_df = pd.DataFrame(expected, index=table.index, columns=table.columns)
    std_resid = (table - exp_df) / np.sqrt(exp_df)
    low_exp_ratio = float((exp_df.to_numpy() < 5).mean())

    if p < 0.05:
        if low_exp_ratio > 0.2:
            caution = "⚠️ 超过 20% 的单元格期望频数小于 5，卡方结果不稳定，建议合并类别或改用 Fisher 精确检验。"
        else:
            caution = ""
        conclusion = f"✅ 拒绝独立假设：{col1} 与 {col2} 显著相关（p={p:.4f}，Cramér's V={cramers_v:.3f}，{strength}）"
    else:
        caution = ""
        conclusion = f"未发现显著关联（p={p:.4f}），{col1} 与 {col2} 可视为独立。"

    return {
        "table": table,
        "expected": exp_df.round(2),
        "std_resid": std_resid.round(2),
        "chi2": round(float(chi2), 3),
        "p": round(float(p), 5),
        "dof": int(dof),
        "cramers_v": round(cramers_v, 3),
        "n": n,
        "strength": strength,
        "low_exp_ratio": round(low_exp_ratio, 3),
        "caution": caution,
        "conclusion": conclusion,
    }


# ============================================================ 6. 回归分析
def linear_regression(df, dep, indeps):
    """多元线性回归：非标准化/标准化系数、t 检验、VIF、Durbin-Watson、F 检验。"""
    use = [dep] + list(indeps)
    data = df[use].dropna()
    n = len(data)
    k = len(indeps)
    if n < k + 3:
        raise ValueError(f"有效样本 {n} 份，不足以估计 {k} 个自变量（至少需要 {k + 3} 份）。")

    y = data[dep].to_numpy(dtype=float)
    X_raw = data[list(indeps)].to_numpy(dtype=float)
    X = np.column_stack([np.ones(n), X_raw])

    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    fitted = X @ beta
    resid = y - fitted
    rss = float(resid @ resid)
    tss = float(((y - y.mean()) ** 2).sum())
    ess = tss - rss
    dof = n - k - 1
    sigma2 = rss / dof
    xtx_inv = np.linalg.pinv(X.T @ X)
    se = np.sqrt(np.diag(xtx_inv) * sigma2)
    tvals = beta / se
    pvals = 2 * (1 - stats.t.cdf(np.abs(tvals), dof))

    r2 = 1 - rss / tss if tss > 0 else np.nan
    adj_r2 = 1 - (1 - r2) * (n - 1) / dof if tss > 0 and dof > 0 else np.nan
    f_stat = (ess / k) / (rss / dof) if rss > 0 and k > 0 else np.nan
    f_p = float(1 - stats.f.cdf(f_stat, k, dof)) if not np.isnan(f_stat) else np.nan
    dw = float(np.sum(np.diff(resid) ** 2) / np.sum(resid ** 2)) if np.sum(resid ** 2) > 0 else np.nan

    sd_y = y.std(ddof=1)
    std_beta = []
    vif = []
    for j in range(k):
        sd_x = X_raw[:, j].std(ddof=1)
        std_beta.append(beta[j + 1] * sd_x / sd_y if sd_y > 0 else np.nan)
        others = np.delete(X_raw, j, axis=1)
        if k > 1:
            A = np.column_stack([np.ones(n), others])
            b_j, *_ = np.linalg.lstsq(A, X_raw[:, j], rcond=None)
            pred = A @ b_j
            ss_res = float(((X_raw[:, j] - pred) ** 2).sum())
            ss_tot = float(((X_raw[:, j] - X_raw[:, j].mean()) ** 2).sum())
            r2_j = 1 - ss_res / ss_tot if ss_tot > 0 else 0.0
            vif.append(1 / (1 - r2_j) if r2_j < 0.999999 else np.inf)
        else:
            vif.append(1.0)

    coef_df = pd.DataFrame({
        "变量": ["(常数)"] + list(indeps),
        "非标准化系数B": np.round(beta, 4),
        "标准误SE": np.round(se, 4),
        "标准化系数β": [np.nan] + [round(v, 4) for v in std_beta],
        "t值": np.round(tvals, 3),
        "p值": np.round(pvals, 5),
        # VIF 整列统一用字符串：常数项没有 VIF，混进 float 会让表格无法序列化
        "VIF": ["—"] + [f"{v:.2f}" for v in vif],
    })
    coef_df["显著性"] = coef_df["p值"].map(
        lambda p: "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""
    )

    max_vif = max(vif) if vif else 1.0
    if max_vif >= 10:
        collinear = f"⚠️ 存在严重共线性（最大 VIF={max_vif:.2f} ≥ 10），建议剔除或合并变量。"
    elif max_vif >= 5:
        collinear = f"⚠️ 存在一定共线性（最大 VIF={max_vif:.2f} ≥ 5），结论需谨慎。"
    else:
        collinear = f"✅ 无明显共线性（最大 VIF={max_vif:.2f} < 5）。"

    if np.isnan(dw):
        dw_note = ""
    elif dw < 1.5 or dw > 2.5:
        dw_note = f"⚠️ Durbin-Watson={dw:.3f} 偏离 2，残差可能存在自相关（横截面问卷数据常见，仅供参考）。"
    else:
        dw_note = f"✅ Durbin-Watson={dw:.3f}，残差自相关不明显。"

    model_df = pd.DataFrame({
        "指标": ["样本量", "R²", "调整R²", "F值", "F检验p值", "Durbin-Watson", "残差标准误"],
        "数值": [n, round(float(r2), 4), round(float(adj_r2), 4), round(float(f_stat), 3),
                 round(float(f_p), 5), round(float(dw), 3), round(float(np.sqrt(sigma2)), 4)],
    })

    summary = (f"模型整体 {'显著' if f_p < 0.05 else '不显著'}"
               f"（F={f_stat:.3f}, p={f_p:.4f}），可解释因变量变异的 {r2 * 100:.1f}%。")
    return {
        "coef_df": coef_df,
        "model_df": model_df,
        "resid": resid,
        "fitted": fitted,
        "r2": float(r2),
        "adj_r2": float(adj_r2),
        "f_stat": float(f_stat),
        "f_p": float(f_p),
        "dw": float(dw),
        "max_vif": float(max_vif),
        "collinear": collinear,
        "dw_note": dw_note,
        "summary": summary,
        "n": n,
    }


# ============================================================ 7. 正态性
def normality_table(df, q_cols, alpha=0.05):
    """Shapiro-Wilk 正态性检验 + 偏度/峰度。n>5000 时自动改用 Kolmogorov-Smirnov。"""
    rows = []
    for col in q_cols:
        values = pd.to_numeric(df[col], errors="coerce").dropna()
        n = len(values)
        if n < 3:
            rows.append({"题项": col, "样本量": n, "检验方法": "样本不足", "统计量": np.nan,
                         "p值": np.nan, "偏度": np.nan, "峰度": np.nan, "结论": "无法检验"})
            continue
        if values.nunique() <= 1 or values.std(ddof=1) == 0:
            rows.append({"题项": col, "样本量": n, "检验方法": "取值恒定", "统计量": np.nan,
                         "p值": np.nan, "偏度": np.nan, "峰度": np.nan, "结论": "所有样本取值相同"})
            continue
        skew = float(stats.skew(values))
        kurt = float(stats.kurtosis(values))
        if n <= 5000:
            stat, p = stats.shapiro(values)
            method = "Shapiro-Wilk"
        else:
            stat, p = stats.kstest((values - values.mean()) / values.std(ddof=1), "norm")
            method = "Kolmogorov-Smirnov"
        rows.append({
            "题项": col,
            "样本量": n,
            "检验方法": method,
            "统计量": round(float(stat), 4),
            "p值": round(float(p), 5),
            "偏度": round(skew, 3),
            "峰度": round(kurt, 3),
            "结论": "符合正态" if p > alpha else "显著偏离正态",
        })
    return pd.DataFrame(rows)


# ============================================================ 8. 异常值
def outlier_table(df, q_cols, iqr_k=1.5, extreme_k=3.0, z_thr=3.0):
    """IQR 法（含极端值 3×IQR）与 3σ 法双重诊断。"""
    rows = []
    for col in q_cols:
        values = pd.to_numeric(df[col], errors="coerce").dropna()
        if values.empty:
            continue
        q1, q3 = values.quantile(0.25), values.quantile(0.75)
        iqr = q3 - q1
        lower, upper = q1 - iqr_k * iqr, q3 + iqr_k * iqr
        elower, eupper = q1 - extreme_k * iqr, q3 + extreme_k * iqr
        mild = int(((values < lower) | (values > upper)).sum())
        extreme = int(((values < elower) | (values > eupper)).sum())
        z = np.abs((values - values.mean()) / values.std(ddof=1)) if values.std(ddof=1) > 0 else pd.Series([0] * len(values))
        rows.append({
            "题项": col,
            "下界": round(float(lower), 3),
            "上界": round(float(upper), 3),
            f"轻度异常数(|>{iqr_k}IQR)": mild,
            "轻度异常率(%)": round(mild / len(values) * 100, 2),
            f"极端异常数(|>{extreme_k}IQR)": extreme,
            f"3σ异常数(|z|>{z_thr})": int((z > z_thr).sum()),
            "诊断": "⚠️ 需关注" if mild / len(values) > 0.05 else "✅ 正常",
        })
    return pd.DataFrame(rows)


# ================================================== 9. 相关矩阵 + 显著性
def corr_with_significance(df, q_cols, method="pearson"):
    """相关系数矩阵 + p 值矩阵 + 显著性星标矩阵（* p<.05, ** p<.01, *** p<.001）。"""
    data = df[q_cols].dropna()
    n = len(data)
    corr = data.corr(method=method)
    cols = list(corr.columns)
    p_mat = pd.DataFrame(np.nan, index=cols, columns=cols)
    star_mat = pd.DataFrame("", index=cols, columns=cols)

    for i, a in enumerate(cols):
        for j, b in enumerate(cols):
            if i == j:
                p_mat.loc[a, b] = 0.0
                star_mat.loc[a, b] = ""
                continue
            x = data[a]
            y = data[b]
            if x.std(ddof=1) == 0 or y.std(ddof=1) == 0:
                p_mat.loc[a, b] = np.nan
                star_mat.loc[a, b] = ""
                continue
            r = corr.loc[a, b]
            dfree = n - 2
            if dfree <= 0 or abs(r) >= 1:
                p_val = 0.0
            else:
                t = r * np.sqrt(dfree / (1 - r ** 2))
                p_val = float(2 * (1 - stats.t.cdf(abs(t), dfree)))
            p_mat.loc[a, b] = round(p_val, 5)
            star_mat.loc[a, b] = "***" if p_val < 0.001 else "**" if p_val < 0.01 else "*" if p_val < 0.05 else ""

    show = corr.round(3).astype(str)
    for a in cols:
        for b in cols:
            if a != b and star_mat.loc[a, b]:
                show.loc[a, b] = f"{corr.loc[a, b]:.3f}{star_mat.loc[a, b]}"
    return corr.round(3), p_mat, show


# ============================================================ 10. Logistic 回归（非量表题）
def _sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -500, 500)))


def binary_logistic_regression(df, dep, indeps):
    """二项 Logistic 回归：因变量为二分类（0/1 或是/否）。

    返回系数表（B、SE、Wald、p、OR、95%CI）、模型拟合表、预测结果。
    优先用 statsmodels，不可用时回退到 scipy.optimize 最小化对数似然。
    """
    import warnings
    warnings.filterwarnings("ignore")

    use = [dep] + list(indeps)
    data = df[use].dropna().copy()
    n = len(data)
    k = len(indeps)
    if n < k + 5:
        raise ValueError(f"有效样本 {n} 份，不足以估计 {k} 个自变量（至少需要 {k + 5} 份）。")

    # 把因变量二值化：取值最多的两类编码为 0/1
    y_raw = data[dep]
    if pd.api.types.is_numeric_dtype(y_raw):
        uniq = sorted(y_raw.dropna().unique())
        if len(uniq) != 2:
            raise ValueError(f"二项回归要求因变量恰好 2 个类别，当前有 {len(uniq)} 个。")
        y = (y_raw == uniq[1]).astype(int).to_numpy()
        y_labels = {0: str(uniq[0]), 1: str(uniq[1])}
    else:
        counts = y_raw.value_counts()
        if len(counts) != 2:
            raise ValueError(f"二项回归要求因变量恰好 2 个类别，当前有 {len(counts)} 个。")
        labels = list(counts.index)
        y = (y_raw == labels[1]).astype(int).to_numpy()
        y_labels = {0: str(labels[0]), 1: str(labels[1])}

    X_raw = data[list(indeps)]
    # 对分类自变量做独热编码
    X_encoded = pd.get_dummies(X_raw, drop_first=True, dummy_na=False)
    feature_names = list(X_encoded.columns)
    X = np.column_stack([np.ones(n), X_encoded.to_numpy(dtype=float)])
    p_features = X.shape[1]

    # ---- 用 statsmodels 拟合（推荐，能给出标准误与 Wald 检验）----
    try:
        import statsmodels.api as sm
        model = sm.Logit(y, X).fit(disp=0, maxiter=200)
        beta = model.params
        se = model.bse
        wald = (beta / se) ** 2
        pvals = model.pvalues
        ll = model.llf
        ll0 = model.llnull
    except Exception:
        # ---- 回退：scipy 最小化负对数似然 ----
        from scipy.optimize import minimize

        def neg_log_likelihood(b):
            z = X @ b
            p = _sigmoid(z)
            p = np.clip(p, 1e-12, 1 - 1e-12)
            return -np.sum(y * np.log(p) + (1 - y) * np.log(1 - p))

        res = minimize(neg_log_likelihood, np.zeros(p_features), method="BFGS",
                       options={"maxiter": 500})
        beta = res.x
        # 用 Fisher 信息矩阵估计标准误
        p = _sigmoid(X @ beta)
        W = p * (1 - p)
        cov = np.linalg.pinv((X.T * W) @ X)
        se = np.sqrt(np.diag(cov))
        wald = (beta / se) ** 2
        pvals = 1 - stats.chi2.cdf(wald, 1)
        ll = -res.fun
        p0 = y.mean()
        ll0 = np.sum(y * np.log(p0) + (1 - y) * np.log(1 - p0))

    # 伪 R²（McFadden）、似然比检验
    r2_mcfadden = 1 - ll / ll0 if ll0 != 0 else np.nan
    lr_stat = 2 * (ll - ll0)
    lr_p = float(1 - stats.chi2.cdf(lr_stat, k)) if k > 0 else np.nan
    # 模型卡方显著性
    ldf = p_features - 1

    # 系数表
    rows = []
    names = ["(常数)"] + feature_names
    for i, name in enumerate(names):
        b = float(beta[i])
        or_val = float(np.exp(b))
        ci_lo = float(np.exp(b - 1.96 * se[i]))
        ci_hi = float(np.exp(b + 1.96 * se[i]))
        p = float(pvals[i])
        rows.append({
            "变量": name,
            "B": round(b, 4),
            "SE": round(float(se[i]), 4),
            "Wald": round(float(wald[i]), 3),
            "p值": round(p, 5),
            "OR(优势比)": round(or_val, 4),
            "OR_95%CI下界": round(ci_lo, 4),
            "OR_95%CI上界": round(ci_hi, 4),
            "显著性": "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else "",
        })
    coef_df = pd.DataFrame(rows)

    # 预测准确率
    pred_prob = _sigmoid(X @ beta)
    pred = (pred_prob >= 0.5).astype(int)
    accuracy = float((pred == y).mean())
    # 混淆矩阵
    tp = int(((pred == 1) & (y == 1)).sum())
    tn = int(((pred == 0) & (y == 0)).sum())
    fp = int(((pred == 1) & (y == 0)).sum())
    fn = int(((pred == 0) & (y == 1)).sum())

    model_df = pd.DataFrame({
        "指标": ["样本量", "因变量类别0", "因变量类别1", "McFadden伪R²",
                 "似然比χ²", "似然比p值", "预测准确率", "AIC", "BIC"],
        "数值": [n, y_labels[0], y_labels[1], round(float(r2_mcfadden), 4),
                 round(float(lr_stat), 3), round(float(lr_p), 5),
                 f"{accuracy:.1%}", round(float(2 * p_features - 2 * ll), 2),
                 round(float(p_features * np.log(n) - 2 * ll), 2)],
    })

    cm_df = pd.DataFrame({
        "": ["预测=0", "预测=1"],
        f"实际={y_labels[0]}": [tn, fp],
        f"实际={y_labels[1]}": [fn, tp],
    })

    conclusion = (
        f"模型整体{'显著' if lr_p < 0.05 else '不显著'}（似然比 χ²={lr_stat:.3f}, p={lr_p:.4f}），"
        f"McFadden 伪 R²={r2_mcfadden:.3f}，预测准确率 {accuracy:.1%}。"
    )
    return {
        "coef_df": coef_df,
        "model_df": model_df,
        "confusion_matrix": cm_df,
        "summary": conclusion,
        "r2_mcfadden": float(r2_mcfadden),
        "lr_stat": float(lr_stat),
        "lr_p": float(lr_p),
        "accuracy": accuracy,
        "n": n,
        "y_labels": y_labels,
    }


def multinomial_logistic_regression(df, dep, indeps):
    """多项 Logistic 回归：因变量为 3 类及以上无序分类。

    以第一类为参照组，对其余各类分别拟合 logit 模型。
    返回 {coef_df, model_df, summary, n, y_labels}。
    """
    import warnings
    warnings.filterwarnings("ignore")

    use = [dep] + list(indeps)
    data = df[use].dropna().copy()
    n = len(data)
    k = len(indeps)
    if n < k * 3 + 10:
        raise ValueError(f"有效样本 {n} 份，不足以做 {k} 个自变量的多项回归（建议 ≥ {k * 3 + 10} 份）。")

    y_raw = data[dep]
    counts = y_raw.value_counts()
    if len(counts) < 3:
        raise ValueError(f"多项回归要求因变量 ≥ 3 个类别，当前只有 {len(counts)} 个。")
    labels = list(counts.index)
    ref_label = labels[0]
    other_labels = labels[1:]

    X_raw = data[list(indeps)]
    X_encoded = pd.get_dummies(X_raw, drop_first=True, dummy_na=False)
    feature_names = list(X_encoded.columns)
    X = np.column_stack([np.ones(n), X_encoded.to_numpy(dtype=float)])

    all_rows = []
    ll_total = 0.0
    ll0_total = 0.0

    try:
        import statsmodels.api as sm
        for target in other_labels:
            y_bin = (y_raw == target).astype(int).to_numpy()
            model = sm.Logit(y_bin, X).fit(disp=0, maxiter=200)
            beta = model.params
            se = model.bse
            wald = (beta / se) ** 2
            pvals = model.pvalues
            ll_total += model.llf
            ll0_total += model.llnull
            names = ["(常数)"] + feature_names
            for i, name in enumerate(names):
                b = float(beta[i])
                or_val = float(np.exp(b))
                ci_lo = float(np.exp(b - 1.96 * se[i]))
                ci_hi = float(np.exp(b + 1.96 * se[i]))
                p = float(pvals[i])
                all_rows.append({
                    "对比组": f"{target} vs {ref_label}",
                    "变量": name,
                    "B": round(b, 4),
                    "SE": round(float(se[i]), 4),
                    "Wald": round(float(wald[i]), 3),
                    "p值": round(p, 5),
                    "OR(相对风险比)": round(or_val, 4),
                    "OR_95%CI下界": round(ci_lo, 4),
                    "OR_95%CI上界": round(ci_hi, 4),
                    "显著性": "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else "",
                })
    except Exception:
        # 回退：逐类做 scipy 二项 logit
        from scipy.optimize import minimize
        for target in other_labels:
            y_bin = (y_raw == target).astype(int).to_numpy()

            def nll(b, yb=y_bin):
                z = X @ b
                p = _sigmoid(z)
                p = np.clip(p, 1e-12, 1 - 1e-12)
                return -np.sum(yb * np.log(p) + (1 - yb) * np.log(1 - p))

            res = minimize(nll, np.zeros(X.shape[1]), method="BFGS", options={"maxiter": 500})
            beta = res.x
            p = _sigmoid(X @ beta)
            W = p * (1 - p)
            cov = np.linalg.pinv((X.T * W) @ X)
            se = np.sqrt(np.diag(cov))
            wald = (beta / se) ** 2
            pvals = 1 - stats.chi2.cdf(wald, 1)
            ll_total += -res.fun
            p0 = y_bin.mean()
            ll0_total += np.sum(y_bin * np.log(p0) + (1 - y_bin) * np.log(1 - p0))
            names = ["(常数)"] + feature_names
            for i, name in enumerate(names):
                b = float(beta[i])
                or_val = float(np.exp(b))
                ci_lo = float(np.exp(b - 1.96 * se[i]))
                ci_hi = float(np.exp(b + 1.96 * se[i]))
                p = float(pvals[i])
                all_rows.append({
                    "对比组": f"{target} vs {ref_label}",
                    "变量": name,
                    "B": round(b, 4),
                    "SE": round(float(se[i]), 4),
                    "Wald": round(float(wald[i]), 3),
                    "p值": round(p, 5),
                    "OR(相对风险比)": round(or_val, 4),
                    "OR_95%CI下界": round(ci_lo, 4),
                    "OR_95%CI上界": round(ci_hi, 4),
                    "显著性": "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else "",
                })

    coef_df = pd.DataFrame(all_rows)

    # 整体似然比检验
    lr_stat = 2 * (ll_total - ll0_total)
    total_params = (len(other_labels)) * (len(feature_names) + 1)
    lr_df = total_params - len(other_labels)
    lr_p = float(1 - stats.chi2.cdf(lr_stat, max(lr_df, 1))) if lr_df > 0 else np.nan

    # 伪 R²（McFadden）
    r2_mcfadden = 1 - ll_total / ll0_total if ll0_total != 0 else np.nan

    model_df = pd.DataFrame({
        "指标": ["样本量", "参照组", "对比组数", "McFadden伪R²", "似然比χ²", "似然比p值"],
        "数值": [n, str(ref_label), len(other_labels), round(float(r2_mcfadden), 4),
                 round(float(lr_stat), 3), round(float(lr_p), 5) if not np.isnan(lr_p) else "—"],
    })

    conclusion = (
        f"以「{ref_label}」为参照组，对 {len(other_labels)} 个类别分别建模。"
        f"模型整体{'显著' if lr_p < 0.05 else '不显著'}（似然比 χ²={lr_stat:.3f}, p={lr_p:.4f}），"
        f"McFadden 伪 R²={r2_mcfadden:.3f}。"
    )
    return {
        "coef_df": coef_df,
        "model_df": model_df,
        "summary": conclusion,
        "r2_mcfadden": float(r2_mcfadden),
        "lr_stat": float(lr_stat),
        "lr_p": float(lr_p),
        "n": n,
        "ref_label": str(ref_label),
    }
