"""研究 Agent 主控制器。"""

from .planner import AnalysisPlanner
from .executor import AnalysisExecutor
from .variable_selector import VariableSelector
from .llm_selector import LLMVariableSelector, LLMRecommendationError
from .recommendation_validator import RecommendationValidator


class ResearchAgent:
    """接收研究目标，规划任务并按需执行统计分析。"""

    def __init__(self, df):
        self.df = df
        self.planner = AnalysisPlanner()
        self.executor = AnalysisExecutor(df)
        self.variable_selector = VariableSelector()
        self.llm_selector = LLMVariableSelector()

    def recommend_variables(self, user_goal, *, mode="rules", model=None):
        """返回可修改的变量建议，不执行分析。"""
        validator = RecommendationValidator(self.df)
        if mode == "rules":
            result = self.variable_selector.recommend(user_goal, self.df)
            result.update(source="rules", model=None,
                          validation=validator.validate_columns(result))
            return result
        if mode != "ollama":
            raise ValueError("不支持的推荐方式。")
        try:
            payload = self.llm_selector.recommend(user_goal, self.df, model)
            result = validator.validate_payload(payload)
            result.update(source="ollama", model=model)
            return result
        except (LLMRecommendationError, ValueError) as exc:
            return {"source": "ollama_error", "model": model, "scale_columns": [],
                    "correlation_columns": [], "dependent": None, "independent_columns": [],
                    "dependent_candidates": [], "reliability_groups": [], "reasons": [],
                    "issues": [str(exc), "本次没有自动改用规则推荐；可在推荐方式中明确选择规则推荐后重试。"],
                    "fields": validator.display_fields(),
                    "validation": {"valid": False, "checks": []}}

    def validate_selection(self, selection, user_goal):
        tools = {step["tool"] for step in self.planner.create_plan(user_goal, self.df)}
        return RecommendationValidator(self.df).validate_columns(selection, tools=tools)

    def run(self, user_goal, *, execute=False, scale_columns=None,
            correlation_columns=None, dependent=None, independent_columns=None):
        """默认保持仅规划接口；execute=True 时执行计划并返回逐步结果。"""
        plan = self.planner.create_plan(user_goal, self.df)
        result = {"goal": user_goal, "plan": plan}
        if execute:
            result["results"] = self.executor.execute(
                plan, scale_columns=scale_columns,
                correlation_columns=correlation_columns, dependent=dependent,
                independent_columns=independent_columns,
            )
        return result
