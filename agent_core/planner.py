"""根据研究目标规划分析任务，不执行统计分析。"""


class AnalysisPlanner:
    """基于关键词生成有序、无重复的分析计划。"""

    def create_plan(self, user_goal, df):
        """返回分析步骤；df 为未来数据感知规划保留，本阶段不修改数据。"""
        tasks = [("quality_check", "检查缺失、重复样本、异常值")]

        if any(word in user_goal for word in ("问卷", "量表", "满意度", "因素", "影响", "信度")):
            tasks.append(("reliability", "计算 Cronbach Alpha 信度"))

        if any(word in user_goal for word in ("影响", "关系", "因素", "相关")):
            tasks.append(("correlation", "分析变量相关关系"))

        # 同时支持“影响因素”和“影响满意度的因素”等自然表达。
        if (any(word in user_goal for word in ("影响因素", "预测", "原因", "回归"))
                or ("影响" in user_goal and "因素" in user_goal)):
            tasks.append(("regression", "建立回归模型寻找关键因素"))

        return [
            {"step": step, "tool": tool, "description": description}
            for step, (tool, description) in enumerate(tasks, start=1)
        ]
