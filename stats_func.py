import pandas as pd
import numpy as np
import pingouin as pg

def varimax(loadings, gamma=1, tol=1e-6, max_iter=1000):
    n_rows, n_cols = loadings.shape
    rotation = np.eye(n_cols)
    for _ in range(max_iter):
        loadings_rot = loadings @ rotation
        tmp = loadings_rot ** 3 - (gamma / n_rows) * loadings_rot @ np.diag(np.sum(loadings_rot**2, axis=0))
        u, s, vh = np.linalg.svd(loadings.T @ tmp)
        rotation = u @ vh
        if np.linalg.norm(loadings.T @ tmp - u @ np.diag(s) @ vh) < tol:
            break
    return loadings @ rotation

def check_missing(df):
    miss_count = df.isnull().sum()
    miss_rate = df.isnull().sum() / len(df) if len(df) else 0
    miss_df = pd.DataFrame({"缺失数量":miss_count, "缺失率":miss_rate.round(4)})
    return miss_df[miss_df["缺失数量"]>0]

def check_duplicate_sample(df):
    dup = df[df.duplicated(keep=False)]
    return dup, len(dup)

def check_straight_line(df, q_cols, threshold=None, ratio=0.8):
    """识别直线作答（straight-lining）。

    旧版固定"连续 6 题相同"在长量表上会误伤——15 题的量表里，正常受访者也很容易
    连续 6 题选同一个选项。这里改成按量表长度取比例：最长连续相同段 ≥ 题数的
    ratio（默认 80%）才算直线作答，至少 3 题。
    """
    import math
    n_items = len(q_cols)
    if n_items < 3:
        return df.iloc[0:0], []
    if threshold is None:
        threshold = max(3, math.ceil(n_items * ratio))
    straight_idx = []
    for idx, row in df[q_cols].iterrows():
        vals = row.dropna().tolist()
        max_streak, current = 1, 1
        for i in range(1, len(vals)):
            if vals[i] == vals[i-1]:
                current += 1
                max_streak = max(max_streak, current)
            else:
                current = 1
        if max_streak >= threshold:
            straight_idx.append(idx)
    return df.loc[straight_idx] if straight_idx else df.iloc[0:0], straight_idx

def desc_stats(df, q_cols):
    data = df[q_cols].dropna()
    desc = pd.DataFrame({
        "均值": data.mean(),
        "标准差": data.std(),
        "样本量": data.count()
    }).round(3)
    return desc

def _first(series):
    """兼容新旧 pandas：始终按位置取第 0 个值，避免 Series.__getitem__ 的弃用告警。"""
    return series.iloc[0]


def calc_correlation(df, q_cols):
    corr_mat = df[q_cols].corr().round(3)
    return corr_mat

def calc_reliability(df, q_cols):
    if len(q_cols) < 2:
        raise ValueError("Cronbach α 至少需要两道题项。")
    res = pg.cronbach_alpha(df[q_cols])
    alpha_val = res[0]
    item_stats = []
    for col in q_cols:
        sub_cols = [c for c in q_cols if c != col]
        # 两题量表删除任一题后只剩一题，Cronbach α 不再有定义。
        alpha_drop = (round(pg.cronbach_alpha(df[sub_cols])[0], 3)
                      if len(sub_cols) >= 2 else "不适用（仅剩1题）")
        citc = df[q_cols].corr()[col].drop(col).mean()
        item_stats.append({"题项":col, "CITC":round(citc,3), "删除该题后α":alpha_drop})
    item_df = pd.DataFrame(item_stats)
    return {"alpha":round(alpha_val,3), "item_detail":item_df}

def calc_efa_kmo(df, q_cols, n_factors=None):
    data = df[q_cols].dropna()
    if data.shape[0] < 3 or data.shape[1] < 3:
        raise ValueError("EFA/KMO 至少需要 3 道有效量表题、且 3 份以上完整作答样本。")
    corr_matrix = np.corrcoef(data.to_numpy(dtype=float), rowvar=False)
    corr_matrix = np.nan_to_num(corr_matrix, nan=0.0)
    # 题目高度线性相关时矩阵会奇异，改用伪逆而不是直接崩掉
    try:
        inv_corr = np.linalg.inv(corr_matrix)
    except np.linalg.LinAlgError:
        inv_corr = np.linalg.pinv(corr_matrix)
    partial_corr = np.zeros_like(corr_matrix)
    for i in range(corr_matrix.shape[0]):
        for j in range(corr_matrix.shape[1]):
            partial_corr[i,j] = -inv_corr[i,j] / np.sqrt(inv_corr[i,i] * inv_corr[j,j])
    np.fill_diagonal(partial_corr, 0)
    sum_sq_corr = np.sum(corr_matrix**2) - np.sum(np.diag(corr_matrix)**2)
    sum_sq_partial = np.sum(partial_corr**2)
    denom = sum_sq_corr + sum_sq_partial
    # 分母为 0 说明题目之间毫无共变（或严重奇异），此时 KMO 无定义，返回 NaN 而不是 nan 污染下游
    kmo_all = sum_sq_corr / denom if denom > 0 else np.nan
    bart = pg.sphericity(data)
    # 相关矩阵为实对称矩阵；eigh 保证特征值和特征向量为实数。
    eigvals, eigvecs = np.linalg.eigh(corr_matrix)
    order = np.argsort(eigvals)[::-1]
    eigvals = eigvals[order]
    eigvecs = eigvecs[:, order]
    if n_factors is None:
        # 默认用 Kaiser 准则（特征值 > 1），至少保留 1 个因子
        n_factors = max(1, int((eigvals > 1).sum()))
    n_factors = int(min(max(n_factors, 1), len(q_cols)))
    loadings_unrot = eigvecs[:, :n_factors] * np.sqrt(np.clip(eigvals[:n_factors], 0, None))
    loadings = varimax(loadings_unrot)
    # 特征向量的符号是任意的，统一翻正（载荷和为负则整列取反），否则报告里会出现满屏负数
    for j in range(loadings.shape[1]):
        if loadings[:, j].sum() < 0:
            loadings[:, j] = -loadings[:, j]
    communalities = np.sum(loadings**2, axis=1)
    total_var = np.sum(eigvals)
    var_explained = np.sum(loadings**2, axis=0)/total_var
    cum_var = np.cumsum(var_explained)
    load_df = pd.DataFrame(loadings, index=data.columns, columns=[f"因子{i+1}" for i in range(n_factors)])
    load_df["共同度"] = communalities.round(3)
    var_df = pd.DataFrame({
        "因子":[f"因子{i+1}" for i in range(n_factors)],
        "特征值":eigvals[:n_factors].round(3),
        "方差解释率":var_explained.round(3),
        "累计方差解释率":cum_var.round(3)
    })
    return {
        "KMO": round(kmo_all,3),
        "Bartlett_p": round(bart[-1],4),
        "loading_df": load_df,
        "var_df": var_df,
        "eigvals_all": eigvals
    }

def harman_single_factor_test(df, q_cols):
    data = df[q_cols].dropna()
    corr_matrix = data.corr().values
    eig_sort = np.linalg.eigvalsh(corr_matrix)[::-1]
    total_eig = np.sum(eig_sort)
    first_factor_var = eig_sort[0] / total_eig
    harman_result = {
        "第一因子方差解释率": round(first_factor_var,4),
        "判断结论": "不存在严重共同方法偏差" if first_factor_var < 0.4 else "存在严重共同方法偏差"
    }
    harman_df = pd.DataFrame([harman_result])
    return harman_df, harman_result

def _safe_normality(values):
    """样本太小（<3）时 pingouin 会返回 NaN，这里直接判定为"无法确认正态"。"""
    if len(values) < 3:
        return np.nan
    try:
        return float(pg.normality(values)["pval"].iloc[0])
    except Exception:
        return np.nan


def auto_compare(df, dep_var, group_var):
    data = df[[dep_var, group_var]].dropna()
    if data.empty:
        return {"检验": "样本不足", "p": np.nan, "解释": f"{dep_var}: 无有效数据，无法检验", "posthoc": None}
    # 只有 1 份样本的分组无法参与检验，先剔除，否则 pingouin 会返回全 NaN
    counts = data[group_var].value_counts()
    keep = counts[counts >= 2].index
    data = data[data[group_var].isin(keep)]
    groups = list(pd.unique(data[group_var]))
    n_group = len(groups)
    if n_group < 2:
        return {"检验": "分组不足", "p": np.nan, "解释": f"{dep_var}: 有效分组少于 2 组，无法检验", "posthoc": None}

    group_data = [data[data[group_var]==g][dep_var] for g in groups]
    norm_p = [_safe_normality(g) for g in group_data]
    # 任何一组无法确认正态（NaN）时，就退到非参数检验，避免把 NaN 当结论
    all_norm = bool(norm_p) and all((not np.isnan(p)) and p > 0.05 for p in norm_p)
    try:
        levene_p = float(pg.homoscedasticity(data, dv=dep_var, group=group_var)["pval"].iloc[0])
    except Exception:
        levene_p = np.nan
    equal_var = (not np.isnan(levene_p)) and levene_p > 0.05
    explain_text = ""
    posthoc_df = None
    result = {}
    if n_group == 2:
        if all_norm:
            if equal_var:
                test_res = pg.ttest(group_data[0], group_data[1])
                test_name = "独立样本t检验"
            else:
                test_res = pg.ttest(group_data[0], group_data[1], correction="welch")
                test_name = "Welch t检验"
            p = _first(test_res["p_val"])
            eff = _first(test_res["cohen_d"])
            result["检验"] = test_name
            result["p"] = round(p,4)
            result["cohen_d"] = round(eff,3)
            explain_text = f"{dep_var}: {test_name}，p={p:.4f}，Cohen's d={eff:.3f}"
        else:
            test_res = pg.mwu(group_data[0], group_data[1])
            test_name = "Mann-Whitney U非参数检验"
            p = _first(test_res["p_val"])
            eff = _first(test_res["CLES"])
            result["检验"] = test_name
            result["p"] = round(p,4)
            result["CLES"] = round(eff,3)
            explain_text = f"{dep_var}: {test_name}，p={p:.4f}, CLES={eff:.3f}"
    elif n_group>2:
        if all_norm and equal_var:
            test_res = pg.anova(data, dv=dep_var, between=group_var)
            test_name = "单因素方差分析ANOVA"
            p = _first(test_res["p_unc"])
            eff = _first(test_res["np2"])
            result["检验"] = test_name
            result["p"] = round(p,4)
            result["np2"] = round(eff,3)
            posthoc_df = pg.pairwise_tukey(data, dv=dep_var, between=group_var)
            explain_text = f"{dep_var}: ANOVA，p={p:.4f}, ηp²={eff:.3f}"
        else:
            test_res = pg.kruskal(data, dv=dep_var, between=group_var)
            test_name = "Kruskal-Wallis H检验"
            p = _first(test_res["p_unc"])
            result["检验"] = test_name
            result["p"] = round(p,4)
            posthoc_df = pg.pairwise_tests(data=data, dv=dep_var, between=group_var, parametric=False, padjust="bonf")
            explain_text = f"{dep_var}: Kruskal-Wallis H检验，p={p:.4f}"
    if p is None or (isinstance(p, float) and np.isnan(p)):
        explain_text = f"{dep_var}: {test_name}，样本量不足，未能得出有效 p 值"
    result["解释"] = explain_text.strip()
    result["posthoc"] = posthoc_df
    return result

def batch_compare(df, dep_list, group_var):
    batch_summary = []
    posthoc_dict = {}
    for dv in dep_list:
        res = auto_compare(df, dv, group_var)
        batch_summary.append({"因变量":dv, "检验方法":res["检验"], "p值":res["p"], "文本结论":res["解释"]})
        posthoc_dict[dv] = res["posthoc"]
    batch_df = pd.DataFrame(batch_summary)
    return batch_df, posthoc_dict

def export_excel(df, q_cols, save_path):
    from openpyxl import Workbook
    with pd.ExcelWriter(save_path, engine="openpyxl") as writer:
        check_missing(df).to_excel(writer, sheet_name="缺失值统计")
        desc_stats(df,q_cols).to_excel(writer, sheet_name="描述统计")
        calc_correlation(df,q_cols).to_excel(writer, sheet_name="题项相关矩阵")
        reli = calc_reliability(df,q_cols)
        reli["item_detail"].to_excel(writer, sheet_name="信度分析", index=False)
        efa = calc_efa_kmo(df,q_cols)
        efa["loading_df"].to_excel(writer, sheet_name="因子载荷矩阵")
        efa["var_df"].to_excel(writer, sheet_name="因子方差解释", index=False)
        harman_df,_ = harman_single_factor_test(df,q_cols)
        harman_df.to_excel(writer, sheet_name="Harman共同方法偏差", index=False)
        batch_gender, post_gender = batch_compare(df,q_cols,"gender")
        batch_grade, post_grade = batch_compare(df,q_cols,"grade")
        batch_gender.to_excel(writer, sheet_name="性别差异汇总", index=False)
        batch_grade.to_excel(writer, sheet_name="年级差异汇总", index=False)
        for dv in q_cols:
            if post_gender[dv] is not None:
                post_gender[dv].to_excel(writer, sheet_name=f"性别_{dv}_事后",index=False)
            if post_grade[dv] is not None:
                post_grade[dv].to_excel(writer, sheet_name=f"年级_{dv}_事后",index=False)
    return save_path
