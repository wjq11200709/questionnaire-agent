import sys
from io import BytesIO
from unittest.mock import patch

import requests
from streamlit.testing.v1 import AppTest
from test_variable_selector import sample, project

sys.path.insert(0, str(project))


class Upload(BytesIO):
    name = 'recommendation.csv'

    @property
    def size(self):
        return len(self.getvalue())


upload = Upload(sample().to_csv(index=False).encode('utf-8-sig'))
with patch('streamlit.file_uploader', return_value=upload), patch(
    'requests.get', side_effect=requests.ConnectionError('offline')
):
    at = AppTest.from_file(str(project/'questionnaire_app.py'),default_timeout=60).run()
    assert not at.exception, at.exception
    at.button(key='btn_agent_recommend').click().run()
    assert any('请先输入研究目标' in w.value for w in at.warning)
    at.text_input(key='agent_user_goal').set_value('帮我分析影响满意度的因素').run()
    at.button(key='btn_agent_recommend').click().run()
    assert not at.exception, at.exception
    assert at.selectbox(key='agent_dependent').value == '总体满意度'
    assert at.multiselect(key='agent_scale_columns').value == ['满意度1','满意度2','满意度3']
    assert at.multiselect(key='agent_independent_columns').value == ['服务质量均分','价格评价']
    assert 'agent_execution_result' not in at.session_state
    at.button(key='btn_agent_plan').click().run()
    assert not at.exception, at.exception
    assert [s['status'] for s in at.session_state['agent_execution_result']['results']] == ['success']*4
    at.multiselect(key='agent_independent_columns').set_value(['服务质量均分']).run()
    assert 'agent_execution_result' not in at.session_state
    at.button(key='btn_agent_plan').click().run()
    assert at.session_state['agent_execution_result']['results'][3]['status'] == 'success'
    at.text_input(key='agent_user_goal').set_value('分析购买意愿影响因素').run()
    assert 'agent_variable_recommendation' not in at.session_state
    assert 'agent_execution_result' not in at.session_state
    at.button(key='btn_agent_recommend').click().run()
    assert at.selectbox(key='agent_dependent').value is None
    assert any('没有找到' in w.value for w in at.warning)
    assert not at.exception, at.exception
    at.text_input(key='agent_user_goal').set_value('分析满意度影响因素').run()
    at.button(key='btn_agent_recommend').click().run()
    at.button(key='btn_agent_recommend').click().run()
    assert at.multiselect(key='agent_scale_columns').value == ['满意度1','满意度2','满意度3']
    upload.seek(0)
    upload.truncate()
    upload.write(sample().drop(columns='总体满意度').to_csv(index=False).encode('utf-8-sig'))
    at.run()
    assert 'agent_variable_recommendation' not in at.session_state
    assert at.selectbox(key='agent_dependent').value is None
    at.button(key='btn_agent_recommend').click().run()
    assert at.selectbox(key='agent_dependent').value is None
    assert any('无法唯一确定因变量' in w.value for w in at.warning)
    assert not at.exception, at.exception
    print('PASS: recommendation autofill, no automatic execution, manual override, real execution, goal invalidation')
