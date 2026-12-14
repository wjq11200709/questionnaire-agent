# -*- coding: utf-8 -*-
"""
题型分类训练集生成器
5 类：scale(量表/打分) single(单选) multi(多选) multi_text(多选+其他) open(开放填写)
策略：模板 × 主题词 × 句式变体，合成约 4800 条；带括号题型的只占少数（模拟真实问卷前缀）。
输出 train.tsv / test.tsv（90/10 划分，固定随机种子）。
"""
import random, io, sys
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

random.seed(2026)

TOPICS_APP = ["该网站", "该平台", "该APP", "该课程平台", "该在线服务平台", "该学习网站", "该购物平台", "该软件"]
TOPICS_OBJ = ["课程", "视频内容", "客服服务", "售后服务", "物流配送", "页面设计", "功能布局", "会员制度", "优惠活动", "师资力量", "价格定位", "更新频率", "内容质量", "操作流程"]

SCALE_STEMS = [
    "我对{obj}感到满意",
    "我认为{app}的{obj}很好",
    "我觉得{app}能够提供优质的{obj}",
    "我愿意向他人推荐{app}的{obj}",
    "我经常使用{app}的{obj}",
    "我认为{app}的{obj}具有较高性价比",
    "{app}的{obj}让我感到放心",
    "总的来说我对{app}的{obj}体验良好",
    "我认为{app}的{obj}值得信赖",
    "我愿意继续使用{app}的{obj}",
    "{app}的{obj}符合我的预期",
    "我认为{app}在{obj}方面做得不错",
    "我对{app}的{obj}非常认可",
    "{app}的{obj}对我很有吸引力",
    "我认为{app}的{obj}易于使用",
    "我对{app}的{obj}总体持正面评价",
    "该{obj}的呈现方式很吸引人",
    "我可以在{app}上轻松找到我需要的{obj}",
    "我认为{app}的{obj}丰富多元",
    "我会因为{app}的{obj}而再次购买",
]
SCALE_PREFIX = ["(打分题)", "(量表题)", "(同意度)", "(李克特量表)", ""]

SINGLE_STEMS = [
    "您的性别是",
    "您的年龄段是",
    "您的学历是",
    "您的职业是",
    "您的月收入区间是",
    "您是否使用过{app}",
    "您是否愿意尝试{app}的付费{obj}",
    "您使用{app}的频率是",
    "您平均每天使用{app}的时长是",
    "您最常使用{app}的{obj}",
    "您第一次接触{app}是通过哪种方式",
    "您目前使用的设备是",
    "您更倾向于哪种付费方式",
    "您在{app}上单次消费的金额区间是",
    "您认为当前{obj}的价格水平如何",
    "您是否曾向客服反馈过问题",
    "您选择{app}最主要的原因是",
    "您是否推荐身边的朋友使用{app}",
    "您的常住地是",
    "您每月在{obj}上的花费是",
]
SINGLE_PREFIX = ["(单选题)", ""]

MULTI_STEMS = [
    "您通过以下哪些渠道了解{app}",
    "您使用过{app}的哪些功能",
    "您在选择{obj}时看重哪些方面",
    "您使用{app}的场景有哪些",
    "以下哪些因素会影响您购买{obj}的决定",
    "您通常在什么时间段使用{app}",
    "您曾遇到过以下哪些问题",
    "您希望{app}增加哪些{obj}",
    "您使用过哪些同类{obj}平台",
    "哪些原因会让您放弃使用{app}",
]
MULTI_PREFIX = ["(多选题)", ""]

MULTITEXT_STEMS = [
    "您认为{app}的{obj}还有哪些需要改进的地方",
    "您对{app}还有什么意见或建议",
    "除以上选项外您还希望获得哪些{obj}",
    "您认为{app}还应在哪些方面做出改进",
    "您在使用{app}过程中还遇到过哪些其他问题",
]
MULTITEXT_PREFIX = ["(多选题)", "(多选填空题)", ""]

OPEN_STEMS = [
    "请简要描述您使用{app}的感受",
    "您对{app}的{obj}有什么具体建议",
    "请写下您对{obj}最看重的三点及原因",
    "请描述一次您在{app}上的难忘经历",
    "您如何理解{obj}的重要性",
    "请补充说明您选择上述选项的原因",
    "您对{app}未来的{obj}有何期待",
]
OPEN_PREFIX = ["(填空题)", "(开放题)", ""]


def gen_class(cls, n):
    out = []
    for _ in range(n):
        app = random.choice(TOPICS_APP)
        obj = random.choice(TOPICS_OBJ)
        if cls == "scale":
            stem = random.choice(SCALE_STEMS).format(app=app, obj=obj)
            pre = random.choice(SCALE_PREFIX)
        elif cls == "single":
            stem = random.choice(SINGLE_STEMS).format(app=app, obj=obj)
            pre = random.choice(SINGLE_PREFIX)
        elif cls == "multi":
            stem = random.choice(MULTI_STEMS).format(app=app, obj=obj)
            pre = random.choice(MULTI_PREFIX)
        elif cls == "multi_text":
            stem = random.choice(MULTITEXT_STEMS).format(app=app, obj=obj)
            pre = random.choice(MULTITEXT_PREFIX)
        else:
            stem = random.choice(OPEN_STEMS).format(app=app, obj=obj)
            pre = random.choice(OPEN_PREFIX)
        # 编号前缀模拟真实问卷列名
        num = f"{random.randint(1,45)}、" if random.random() < 0.55 else ""
        text = f"{pre}{num}{stem}"
        # 轻噪声：随机空格/全角半角标点
        if random.random() < 0.08:
            text = text.replace("，", ",").replace("？", "?")
        out.append((text, cls))
    return out


rows = []
rows += gen_class("scale", 1500)
rows += gen_class("single", 1100)
rows += gen_class("multi", 900)
rows += gen_class("multi_text", 600)
rows += gen_class("open", 700)

random.shuffle(rows)
n_test = int(len(rows) * 0.1)
test, train = rows[:n_test], rows[n_test:]

with open(r"C:\Users\wjq\WorkBuddy\2026-10-17-12-56-43\model_train\train.tsv", "w", encoding="utf-8") as f:
    for t, c in train:
        f.write(f"{c}\t{t}\n")
with open(r"C:\Users\wjq\WorkBuddy\2026-10-17-12-56-43\model_train\test.tsv", "w", encoding="utf-8") as f:
    for t, c in test:
        f.write(f"{c}\t{t}\n")

from collections import Counter
print("total", len(rows), "| train", len(train), "| test", len(test))
print("train dist", Counter(c for _, c in train))
