"""执行规划中的统计工具，复用现有统计实现。"""

import numpy as np
import pandas as pd

import advanced_stats
import stats_func


class AnalysisExecutor:
    """逐步执行；不修改源数据，单步失败不会中断整个计划。"""

    def __init__(self, df):
        self.df = df

    def execute(self, plan, *, scale_columns=None, correlation_columns=None,
                dependent=None, independent_columns=None):
        outcomes = []
        handlers = {
            "quality_check": self._quality_check,
            "reliability": lambda: self._reliability(scale_columns),
            "correlation": lambda: self._correlation(correlation_columns),
            "regression": lambda: self._regression(dependent, independent_columns),
        }
        for step in plan:
            outcome = {**step, "metrics": {}, "tables": {}}
            try:
                handler = handlers.get(step["tool"])
                if handler is None:
                    raise ValueError(f"暂未接入工具：{step['tool']}")
                outcome.update(handler())
                outcome["status"] = "success"
            except ValueError as exc:
                outcome.update(status="skipped", summary=str(exc))
            except Exception as exc:
                outcome.update(status="error", summary=f"执行失败：{exc}")
            outcomes.append(outcome)
        return outcomes

    def _numeric_data(self, columns, minimum_columns=2, minimum_rows=3):
        columns = list(columns or [])
        if len(columns) < minimum_columns:
            raise ValueError(f"请至少选择 {minimum_columns} 个数值型变量。")
        if len(set(columns)) != len(columns):
            raise ValueError("变量不能重复选择。")
        for col in columns:
            if col not in self.df.columns:
                raise ValueError(f"数据中不存在变量：{col}")
            if (not pd.api.types.is_numeric_dtype(self.df[col])
                    or pd.api.types.is_bool_dtype(self.df[col])):
                raise ValueError(f"变量「{col}」必须是数值型。")
        data = self.df[columns].replace([np.inf, -np.inf], np.nan).dropna().copy()
        if len(data) < minimum_rows:
            raise ValueError(f"完整有效样本仅 {len(data)} 份，至少需要 {minimum_rows} 份。")
        constants = [col for col in columns if data[col].nunique() <= 1]
        if constants:
            raise ValueError("完整样本中以下变量没有变异：" + "、".join(map(str, constants)))
        return data

    def _quality_check(self):
        if self.df.empty:
            raise ValueError("数据集为空，请先上传包含样本和字段的数据。")
        missing = stats_func.check_missing(self.df)
        _, duplicate_rows = stats_func.check_duplicate_sample(self.df)
        numeric = [col for col in self.df.columns
                   if pd.api.types.is_numeric_dtype(self.df[col])
                   and not pd.api.types.is_bool_dtype(self.df[col])]
        clean_numeric = self.df[numeric].replace([np.inf, -np.inf], np.nan)
        nonfinite = int(self.df[numeric].isin([np.inf, -np.inf]).sum().sum())
        outliers = advanced_stats.outlier_table(clean_numeric, numeric)
        extra_duplicates = int(self.df.duplicated().sum())
        missing_cells = int(self.df.isna().sum().sum())
        return {
            "summary": (f"共 {len(self.df)} 份样本、{len(self.df.columns)} 个字段；"
                        f"缺失 {missing_cells} 个单元格，重复组涉及 {duplicate_rows} 份样本"
                        f"（多余重复 {extra_duplicates} 份），无穷值 {nonfinite} 个。"
                        "未自动删除样本或填补缺失值。"),
            "metrics": {"样本量": len(self.df), "缺失单元格": missing_cells,
                        "重复组样本数": duplicate_rows, "多余重复样本数": extra_duplicates,
                        "无穷值数量": nonfinite},
            "tables": {"缺失值检查": missing, "数值字段异常值检查": outliers},
        }

    def _reliability(self, columns):
        data = self._numeric_data(columns)
        if data.sum(axis=1).var() <= 0:
            raise ValueError("量表总分没有变异，Cronbach α 无定义。")
        result = stats_func.calc_reliability(data, list(data.columns))
        alpha = float(result["alpha"])
        if not np.isfinite(alpha):
            raise ValueError("所选题项无法得到有效的 Cronbach α。")
        verdict = ("极好" if alpha >= 0.9 else "良好" if alpha >= 0.8
                   else "可接受" if alpha >= 0.7 else "偏低")
        return {
            "summary": (f"Cronbach α = {alpha:.3f}，内部一致性{verdict}。"
                        f"使用 {len(data)} 份完整样本、{len(data.columns)} 道题项。"
                        "题项需属于同一量表，反向题应先完成反向计分。"),
            "metrics": {"Cronbach α": alpha, "有效样本量": len(data),
                        "排除不完整样本": len(self.df) - len(data)},
            "tables": {"题项信度明细": result["item_detail"]},
        }

    def _correlation(self, columns):
        data = self._numeric_data(columns)
        corr, pvalues, display = advanced_stats.corr_with_significance(data, list(data.columns))
        pairs = []
        for i, left in enumerate(data.columns):
            for right in data.columns[i + 1:]:
                pairs.append((left, right, float(corr.loc[left, right]),
                              float(pvalues.loc[left, right])))
        strongest = max(pairs, key=lambda pair: abs(pair[2]))
        left, right, r, p = strongest
        significant = sum(pair[3] < 0.05 for pair in pairs)
        return {
            "summary": (f"使用 {len(data)} 份完整样本进行 Pearson 相关分析。"
                        f"{len(pairs)} 对变量中 {significant} 对在未校正 p < 0.05 水平显著。"
                        f"绝对相关系数最大的是「{left}」与「{right}」：r = {r:.3f}，p = {p:.5f}。"
                        "相关关系不能据此解释为因果关系。"),
            "metrics": {"有效样本量": len(data), "排除不完整样本": len(self.df) - len(data)},
            "tables": {"相关系数（含显著性）": display, "p 值矩阵": pvalues},
        }

    def _regression(self, dependent, independent_columns):
        indeps = list(independent_columns or [])
        if dependent is None or not indeps:
            raise ValueError("请指定回归因变量，并至少选择一个自变量。")
        if dependent in indeps:
            raise ValueError("因变量不能同时作为自变量。")
        data = self._numeric_data([dependent] + indeps, minimum_rows=len(indeps) + 3)
        if data[dependent].nunique() <= 2:
            raise ValueError("本执行器仅接入线性回归；二分类因变量请使用原有 Logistic 回归页签。")
        design = np.column_stack([np.ones(len(data)), data[indeps].to_numpy(dtype=float)])
        if np.linalg.matrix_rank(design) < design.shape[1]:
            raise ValueError("自变量存在完全共线性，请移除重复或线性依赖的变量。")
        result = advanced_stats.linear_regression(data, dependent, indeps)
        if not np.isfinite(result["f_p"]):
            raise ValueError("模型检验无定义（可能完全拟合），无法给出有效的显著性结论。")
        coefficients = result["coef_df"]
        significant = coefficients.iloc[1:].loc[lambda table: table["p值"] < 0.05, "变量"].tolist()
        factors = ("显著关联的自变量：" + "、".join(map(str, significant)) + "。"
                   if significant else "本模型未发现 p < 0.05 的自变量。")
        return {
            "summary": (f"因变量：「{dependent}」。{result['summary']} {factors}"
                        f" {result['collinear']} {result['dw_note']}"
                        "该模型反映控制所选变量后的统计关联，不直接证明因果影响。"),
            "metrics": {"有效样本量": result["n"], "R²": result["r2"],
                        "调整 R²": result["adj_r2"], "模型 p 值": result["f_p"],
                        "排除不完整样本": len(self.df) - len(data)},
            "tables": {"回归系数": coefficients, "模型指标": result["model_df"]},
        }
