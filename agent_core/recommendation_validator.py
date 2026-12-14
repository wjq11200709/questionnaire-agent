"""字段目录与变量推荐校验；只验证数据条件，不替代研究设计判断。"""

import re

import numpy as np
import pandas as pd

from .variable_selector import VariableSelector


LIST_ROLES = ("scale_columns", "correlation_columns", "independent_columns")
PAYLOAD_KEYS = {*LIST_ROLES, "dependent", "reliability_basis", "reasons", "issues"}


def build_field_catalog(df):
    if not df.columns.is_unique:
        raise ValueError("存在重复列名，请先为字段设置唯一名称。")
    labels, _ = VariableSelector()._item_labels(df.columns)
    fields = []
    for index, col in enumerate(df.columns, start=1):
        series = df[col]
        name = str(col).strip()
        numeric = pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series)
        values = series.replace([np.inf, -np.inf], np.nan).dropna() if numeric else series.dropna()
        fields.append({
            "id": f"col_{index:03d}", "original_name": str(col), "item_name": labels[col],
            "kind": "numeric" if numeric else "categorical_or_text",
            "valid_count": int(len(values)), "unique_count": int(values.nunique()),
            "minimum": float(values.min()) if numeric and len(values) else None,
            "maximum": float(values.max()) if numeric and len(values) else None,
            "is_identifier": (name.casefold() in VariableSelector.IDS
                              or name.startswith(("序号", "编号", "样本编号", "ID", "Id", "id"))),
            "possible_reverse_item": any(word in name.casefold() for word in ("反向", "reverse")),
        })
    return fields


class RecommendationValidator:
    def __init__(self, df):
        self.df = df
        self.catalog = build_field_catalog(df)
        self.id_to_column = {field["id"]: col for field, col in zip(self.catalog, df.columns)}
        self.metadata = {col: field for col, field in zip(df.columns, self.catalog)}

    def validate_payload(self, payload):
        """严格检查模型结构与编号，禁止模型创造字段或混用原始名称。"""
        if not isinstance(payload, dict) or set(payload) != PAYLOAD_KEYS:
            raise ValueError("模型 JSON 字段不符合约定格式。")
        for key in (*LIST_ROLES, "reasons", "issues"):
            if not isinstance(payload[key], list) or not all(isinstance(v, str) for v in payload[key]):
                raise ValueError(f"模型字段 {key} 必须是字符串列表。")
        if payload["dependent"] is not None and not isinstance(payload["dependent"], str):
            raise ValueError("模型因变量必须是字段编号或 null。")
        if not isinstance(payload["reliability_basis"], str):
            raise ValueError("模型必须提供字符串形式的量表分组依据。")
        ids = [value for key in LIST_ROLES for value in payload[key]]
        if payload["dependent"] is not None:
            ids.append(payload["dependent"])
        unknown = [value for value in ids if value not in self.id_to_column]
        if unknown:
            raise ValueError("模型引用了不存在的字段编号：" + "、".join(dict.fromkeys(unknown)))
        selection = {key: [self.id_to_column[value] for value in payload[key]] for key in LIST_ROLES}
        selection["dependent"] = self.id_to_column.get(payload["dependent"])
        validation = self.validate_columns(selection)
        if selection["scale_columns"] and not payload["reliability_basis"].strip():
            validation["checks"].append({"status": "error", "check": "量表依据", "message": "模型未说明量表分组依据，不自动采用信度题项。"})
            validation["valid"] = False
        result = {**selection, "dependent_candidates": [selection["dependent"]] if selection["dependent"] is not None else [],
                  "reliability_groups": [selection["scale_columns"]] if selection["scale_columns"] else [],
                  "reasons": payload["reasons"], "issues": payload["issues"],
                  "reliability_basis": payload["reliability_basis"],
                  "fields": self.display_fields(), "validation": validation}
        return result

    def display_fields(self):
        return [{"编号": f["id"], "字段": f["original_name"], "实际题项": f["item_name"],
                 "类型": f["kind"], "有效样本": f["valid_count"], "不同取值": f["unique_count"],
                 "最小值": f["minimum"], "最大值": f["maximum"]} for f in self.catalog]

    def validate_columns(self, selection, tools=None):
        checks = []

        def add(status, label, message):
            checks.append({"status": status, "check": label, "message": message})

        active = set(tools) if tools is not None else {"reliability", "correlation", "regression"}
        role_tools = {"scale_columns": "reliability", "correlation_columns": "correlation",
                      "independent_columns": "regression"}
        values = {}
        for role in LIST_ROLES:
            columns = selection.get(role, [])
            if not isinstance(columns, list):
                add("error", role, "变量选择必须是列表。")
                columns = []
            if role_tools[role] not in active:
                columns = []
            values[role] = columns
            if len(set(columns)) != len(columns):
                add("error", role, "存在重复选择的变量。")
        dependent = selection.get("dependent") if "regression" in active else None
        selected = [col for cols in values.values() for col in cols]
        if dependent is not None:
            selected.append(dependent)
        for col in dict.fromkeys(selected):
            meta = self.metadata.get(col)
            if meta is None:
                add("error", "字段存在性", f"数据中不存在变量：{col}")
            elif meta["is_identifier"]:
                add("error", "字段类型", f"「{col}」是编号字段，不能作为分析指标。")
            elif meta["kind"] != "numeric":
                add("error", "字段类型", f"「{col}」不是数值字段，当前执行器不支持直接使用。")
            elif meta["unique_count"] <= 1:
                add("error", "字段变异", f"「{col}」是常数或无有效取值。")
        if any(check["status"] == "error" for check in checks):
            return {"valid": False, "checks": checks}
        if selected:
            add("passed", "字段检查", "所选字段存在且为有变异的数值变量，不包含编号。")
        for role, minimum in (("scale_columns", 2), ("correlation_columns", 2)):
            cols = values[role]
            if not cols:
                continue
            if len(cols) < minimum:
                add("error", role, "至少需要两个题项或变量。")
                continue
            data = self.df[cols].replace([np.inf, -np.inf], np.nan).dropna()
            if len(data) < 3 or any(data[c].nunique() <= 1 for c in cols):
                add("error", role, "完整样本不足3份，或完整样本中存在常数变量。")
            else:
                add("passed", role, f"完整样本 {len(data)} 份，满足基本计算条件。")
        if values["scale_columns"]:
            add("warning", "量表含义", "程序无法证明题项属于同一量表；请确认量表依据、反向计分和取值含义。")
            if any(self.metadata[c]["possible_reverse_item"] for c in values["scale_columns"]):
                add("warning", "反向题", "存在疑似反向题，请确认已经完成反向计分；本功能不会自动反向计分。")
        indeps = values["independent_columns"]
        if dependent is not None and dependent in indeps:
            add("error", "回归变量", "因变量不能同时作为自变量。")
        elif dependent is not None and self.metadata[dependent]["unique_count"] <= 2:
            add("error", "回归类型", "二分类因变量应使用原有 Logistic 页签，当前只自动执行线性回归。")
        elif dependent is not None and indeps:
            data = self.df[[dependent] + indeps].replace([np.inf, -np.inf], np.nan).dropna()
            if len(data) < len(indeps) + 3:
                add("error", "回归样本量", f"完整样本仅 {len(data)} 份，至少需要 {len(indeps)+3} 份。")
            elif any(data[c].nunique() <= 1 for c in data.columns):
                add("error", "回归变异", "完整样本中存在常数变量。")
            else:
                design = np.column_stack([np.ones(len(data)), data[indeps].to_numpy(dtype=float)])
                if np.linalg.matrix_rank(design) < design.shape[1]:
                    add("error", "回归共线性", "自变量完全共线，请删减重复或线性依赖字段。")
                else:
                    add("passed", "回归条件", f"完整样本 {len(data)} 份，无完全共线性；仍需确认因变量和模型假设。")
        elif "regression" in active:
            add("warning", "回归配置", "因变量或自变量未选齐，回归步骤将跳过。")
        if not selected:
            add("warning", "变量配置", "没有选定分析变量；质量检查以外的步骤可能跳过。")
        return {"valid": not any(c["status"] == "error" for c in checks), "checks": checks}
