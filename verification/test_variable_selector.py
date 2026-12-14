import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

project = Path('D:/Codex/Questionnaire-Agent/Questionnaire-Agent/Questionnaire-Agent')
sys.path.insert(0, str(project))
from agent_core.agent import ResearchAgent
from agent_core.variable_selector import VariableSelector


def sample():
    rng = np.random.default_rng(413)
    service = rng.normal(3, .5, 90)
    price = rng.normal(3, .5, 90)
    latent = .8*service + .4*price + rng.normal(0, .25, 90)
    data = pd.DataFrame({f'满意度{i}':latent + rng.normal(0, .15, 90) for i in range(1,4)})
    data['总体满意度'] = data.mean(axis=1)
    data['服务质量均分'] = service
    data['价格评价'] = price
    data['年龄'] = rng.integers(18, 60, 90)
    data['序号'] = np.arange(90)
    data['性别'] = rng.integers(0, 2, 90)
    data['常数'] = 1
    data['不明字段'] = rng.normal(size=90)
    return data


class SelectorTests(unittest.TestCase):
    def setUp(self):
        self.df = sample()
        self.selector = VariableSelector()

    def test_recommend_and_execute(self):
        before = self.df.copy(deep=True)
        agent = ResearchAgent(self.df)
        rec = agent.recommend_variables('帮我分析影响满意度的因素')
        self.assertEqual(rec['dependent'], '总体满意度')
        self.assertEqual(rec['scale_columns'], ['满意度1','满意度2','满意度3'])
        self.assertEqual(rec['independent_columns'], ['服务质量均分','价格评价'])
        self.assertEqual(rec['correlation_columns'], ['总体满意度','服务质量均分','价格评价'])
        result = agent.run('影响满意度的因素', execute=True, **{k:rec[k] for k in
                           ('scale_columns','correlation_columns','dependent','independent_columns')})
        self.assertEqual([s['status'] for s in result['results']], ['success']*4)
        pd.testing.assert_frame_equal(before, self.df)

    def test_ambiguous_target(self):
        rec = self.selector.recommend('分析满意度影响因素', self.df.drop(columns='总体满意度'))
        self.assertIsNone(rec['dependent'])
        self.assertEqual(len(rec['dependent_candidates']), 3)
        self.assertTrue(any('无法唯一确定因变量' in s for s in rec['issues']))

    def test_no_target_does_not_guess(self):
        rec = self.selector.recommend('研究影响因素', self.df)
        self.assertIsNone(rec['dependent'])
        self.assertEqual(rec['independent_columns'], [])

    def test_unknown_and_empty_data(self):
        for goal, data in [('',self.df), ('分析满意度',pd.DataFrame()),
                           ('分析收入影响因素',self.df)]:
            rec = self.selector.recommend(goal, data)
            self.assertIsNone(rec['dependent'])
            self.assertTrue(rec['issues'])

    def test_matrix_does_not_merge_different_concepts(self):
        data = self.df[['服务质量均分','价格评价']].copy()
        data.columns = ['13、使用效果—选项1提升编辑效率', '13、使用效果—选项2提升编辑质量']
        rec = self.selector.recommend('分析编辑效率影响因素', data)
        self.assertEqual(rec['scale_columns'], [])
        self.assertEqual(rec['dependent'], data.columns[0])
        self.assertEqual(rec['independent_columns'], [data.columns[1]])

    def test_reverse_item_not_autoselected(self):
        data = self.df.copy()
        data['满意度反向4'] = 6 - data['满意度1']
        rec = self.selector.recommend('分析满意度影响因素', data)
        self.assertNotIn('满意度反向4',rec['scale_columns'])
        self.assertTrue(any('反向题' in s for s in rec['issues']))

    def test_invalid_target_is_not_selected(self):
        for series in [pd.Series([1]*90), pd.Series([0,1]*45),
                       pd.Series(['好','坏']*45), pd.Series([np.inf]*90)]:
            data = self.df[['服务质量均分']].copy()
            data['满意度'] = series
            rec = self.selector.recommend('分析满意度影响因素',data)
            self.assertIsNone(rec['dependent'])

    def test_explicit_outcome_in_goal(self):
        rec = self.selector.recommend('分析服务质量对满意度的影响',self.df)
        self.assertEqual(rec['dependent'],'总体满意度')

    def test_repeated_recommendation_deterministic(self):
        self.assertEqual(self.selector.recommend('满意度影响因素',self.df),
                         self.selector.recommend('满意度影响因素',self.df))


if __name__ == '__main__':
    unittest.main(verbosity=2)
