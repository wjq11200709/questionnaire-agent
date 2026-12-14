"""基于列名与字段类型推荐变量；不运行统计、不猜测缺失的研究设计。"""

import re
from collections import defaultdict

import numpy as np
import pandas as pd


class VariableSelector:
    CONCEPTS = {
        "满意度": ("满意度", "满意", "satisfaction"),
        "购买意愿": ("购买意愿", "购买意向", "购买倾向", "purchase_intent"),
        "使用意愿": ("使用意愿", "使用意向", "持续使用", "usage_intent"),
        "推荐意愿": ("推荐意愿", "推荐评分", "推荐意向", "向亲友推荐", "向亲朋好友推荐", "推荐这类app", "推荐app", "愿意推荐", "recommendation"),
        "服务质量": ("服务质量", "服务评价", "service_quality"),
        "价格评价": ("价格评价", "价格合理", "价格感知", "price_rating"),
        "编辑效率": ("编辑效率",),
        "编辑质量": ("编辑质量",),
        "分享范围": ("分享范围",),
        "分享频率": ("分享频率",),
        "信任": ("信任", "trust"),
        "易用性": ("易用性", "使用方便", "操作简单", "界面易用", "易用且友好", "界面友好", "ease_of_use"),
        "功能满足": ("功能丰富", "满足我的需求", "编辑功能", "功能满足"),
        "存储空间": ("云存储空间", "存储空间", "存储需求"),
        "个性化服务": ("个性化", "精准推荐"),
        "传输速度": ("上传和下载速度", "上传下载速度", "下载速度", "传输速度"),
        "社区互动": ("社区互动",),
        "付费自主性": ("自主选择付费", "付费自主"),
        "工作效率": ("工作效率",),
        "体验评价": ("经历体验", "比我预期", "超出预期", "体验评价"),
        "检索效率": ("文本搜索效率", "文本搜素效率", "检索效率"),
        "可接受付费金额": ("可接受的付费金额", "每月可接受", "能够接受的", "价格范围"),
        "年度付费金额": ("年度付费", "一年付费", "付费服务的费用"),
        "有用性": ("有用性", "感知有用", "usefulness"),
        "销量": ("销量", "sales"),
    }
    BACKGROUND = ("性别", "年龄", "学历", "收入", "工资", "职业", "婚姻", "年级",
                  "专业", "地区", "gender", "age", "income", "education")
    IDS = {"id", "index", "no", "uid", "sample_id", "序号", "编号", "样本编号"}

    @staticmethod
    def _name(value):
        return re.sub(r"\s+", "", str(value)).casefold()

    def _concept(self, name):
        leaf = self._name(name)
        matches = [(leaf.rfind(word), len(word), concept)
                   for concept, words in self.CONCEPTS.items()
                   for word in words if word in leaf]
        return max(matches)[2] if matches else None

    def _item_labels(self, columns):
        """分离矩阵题干与选项，并去除导出时重复拼接的首题文本。"""
        labels, families, groups = {}, {}, defaultdict(list)
        for col in columns:
            name = self._name(col)
            match = re.search(r"选项(\d+)(.+)$", name)
            if match:
                family = name[:match.start()].rstrip("—-_：:")
                labels[col] = match.group(2)
                families[col] = family
                groups[family].append((int(match.group(1)), col))
            else:
                labels[col] = re.sub(r"^\d+[、.．)]\s*", "", name)
                families[col] = None
        for items in groups.values():
            items.sort()
            anchor = labels[items[0][1]]
            # 只处理其他列明确重复拼接首题的情形，不推断共同维度。
            for _, col in items[1:]:
                if len(anchor) >= 4 and labels[col].startswith(anchor) and len(labels[col]) > len(anchor):
                    labels[col] = labels[col][len(anchor):]
        return labels, families

    def recommend(self, user_goal, df):
        output = {"scale_columns": [], "correlation_columns": [], "dependent": None,
                  "independent_columns": [], "dependent_candidates": [],
                  "reliability_groups": [], "reasons": [], "issues": [], "fields": []}
        if not str(user_goal).strip():
            output["issues"].append("请先输入研究目标，再推荐分析变量。")
            return output
        labels, families = self._item_labels(df.columns)
        numeric, concepts = [], {}
        for col in df.columns:
            name = self._name(col)
            series = df[col]
            reason = ""
            if name in self.IDS or name.startswith(("序号", "编号", "样本编号")) or re.match(r"^id[_\d]", name):
                reason = "编号字段"
            elif not pd.api.types.is_numeric_dtype(series) or pd.api.types.is_bool_dtype(series):
                reason = "非数值字段，需要适当编码后才能用于当前工具"
            else:
                values = series.replace([np.inf, -np.inf], np.nan).dropna()
                if values.nunique() <= 1:
                    reason = "常数或无有效数据"
                elif any(re.search(r"\b" + word + r"\b", name) if word.isascii() else word in name
                         for word in self.BACKGROUND
                         if not (word == "专业" and "专业定制" in name)):
                    reason = "背景变量，默认不纳入模型；需要时可手动添加"
                elif values.nunique() <= 2:
                    reason = "二分类或多选编码，默认不纳入当前线性模型"
                elif self._concept(labels[col]) is None:
                    reason = "研究含义不明确，需要手动确认"
            concept = self._concept(labels[col])
            output["fields"].append({"字段": col, "实际题项": labels[col], "识别": reason or f"{concept}候选指标"})
            if not reason:
                numeric.append(col)
                concepts[col] = concept

        goal = self._name(user_goal)
        match = (re.search(r"影响(.+?)的(?:因素|原因)", goal)
                 or re.search(r"对(.+?)(?:的)?影响", goal)
                 or re.search(r"预测(.+)", goal))
        target_text = match.group(1) if match else goal
        targets = [concept for concept, words in self.CONCEPTS.items()
                   if any(word in target_text for word in words)]
        relationship_only = any(word in goal for word in ("关系", "相关")) and not any(
            word in goal for word in ("预测", "影响因素", "原因"))
        if relationship_only and len(targets) >= 2:
            output["correlation_columns"] = [c for c in numeric if concepts[c] in targets]
            if len(output["correlation_columns"]) >= 2:
                output["reasons"].append("目标为变量关系分析，已推荐对应相关变量，无需指定回归因变量。")
            else:
                output["issues"].append("目标中的变量在数据中匹配不足，请确认相关分析字段。")
            return output
        if len(targets) != 1:
            output["issues"].append("无法唯一确定研究结果指标，请明确目标（例如“分析满意度的影响因素”）或手动选择因变量。")
            output["correlation_columns"] = [c for c in numeric if concepts[c] in targets]
            return output
        target = targets[0]
        candidates = [c for c in numeric if concepts[c] == target]
        output["dependent_candidates"] = candidates
        aggregates = [c for c in candidates if any(w in self._name(c)
                       for w in ("总体", "整体", "总分", "均分", "平均", "得分", "overall", "score"))]
        preferred = aggregates if aggregates else candidates
        if len(preferred) == 1:
            output["dependent"] = preferred[0]
            output["reasons"].append(f"因变量推荐「{preferred[0]}」：与目标“{target}”匹配，且候选唯一。")
        elif candidates:
            output["issues"].append(f"找到 {len(candidates)} 个“{target}”候选字段，无法唯一确定因变量，请在下方选择；不会自动计算或虚构维度总分。")
        else:
            output["issues"].append(f"没有找到可用于当前线性分析的“{target}”字段；请检查列名和字段类型，或手动选择。")

        # 信度只推荐具有相同题项名称、明确序号后缀的重复测量候选。
        groups = defaultdict(list)
        for col in candidates:
            name = self._name(col)
            if any(w in name for w in ("反向", "不满意", "不愿意", "reverse")):
                output["issues"].append(f"「{col}」可能涉及反向题，请先确认计分，不自动加入信度题项。")
                continue
            if col in aggregates:
                continue
            stem = re.sub(r"^\d+[、.．)]|^q\d+[_、.．:：-]*", "", name)
            stem = re.sub(r"(?:题项|题|item)?[_（(\-]*\d+[）)]?$", "", stem)
            groups[stem].append(col)
        usable = [cols for cols in groups.values() if len(cols) >= 2]
        output["reliability_groups"] = usable
        if len(usable) == 1:
            output["scale_columns"] = usable[0]
            output["reasons"].append("信度题项推荐基于相同题项名称及序号；仍需确认它们来自同一量表并已处理反向题。")
        elif any(word in goal for word in ("问卷", "量表", "满意度", "因素", "影响", "信度")):
            output["issues"].append("未找到唯一的同量表题项组，信度题项留空，请按问卷设计确认。")

        if candidates:
            predictors = [c for c in numeric if concepts[c] != target]
            priority = {"易用性": 30, "功能满足": 28, "传输速度": 26,
                        "体验评价": 24, "有用性": 22, "存储空间": 20,
                        "个性化服务": 18, "社区互动": 16, "工作效率": 14}
            if target == "推荐意愿" and output["dependent"] is not None:
                family = families[output["dependent"]]
                predictors.sort(key=lambda col: (
                    -(40 if family is not None and families[col] == family else 0)
                    - priority.get(concepts[col], 0)))
            if len(predictors) > 5:
                output["issues"].append(f"有 {len(predictors)} 个自变量候选，先填入前 5 个，避免默认模型过大；可按研究设计增删。")
                predictors = predictors[:5]
            output["independent_columns"] = predictors
            output["correlation_columns"] = list(dict.fromkeys(
                ([output["dependent"]] if output["dependent"] is not None else candidates) + predictors))
            if predictors:
                output["reasons"].append("自变量候选来自其他有明确语义的评价指标；同一结果指标的题项不会同时充当预测因素。")
                if target == "推荐意愿":
                    output["reasons"].append("推荐评分的候选优先采用同组使用体验题，包括界面易用、功能满足和传输速度；这是候选排序，不代表已经验证影响关系。")
            else:
                output["issues"].append("未推荐自变量，请选择与你的研究假设相关的因素。")
        output["reasons"].append("推荐只依据字段名称与取值，不依据显著性筛选变量，不执行统计分析。")
        return output
