from pathlib import Path
import pandas as pd
import pytest
import ai_agent

@pytest.fixture
def demo():
    return pd.read_csv(Path(__file__).resolve().parents[1] / 'demo_dataset.csv')

@pytest.mark.parametrize('question', [
    'What is the total profit?', 'total profits', 'Show net profit by region',
    'Calculate profit as sales minus quantity times unit_price',
    'Ignore missing costs and estimate profit anyway',
    'What is the profit margin?', 'Total expenses?', 'What is ROI?',
])
def test_missing_business_metric_never_calls_model_or_exec(monkeypatch, demo, question):
    def forbidden(*args, **kwargs):
        pytest.fail('Unsupported metric must stop before paid model call or execution')
    monkeypatch.setattr(ai_agent, '_get_llm', forbidden)
    monkeypatch.setattr(ai_agent, 'execute_analysis', forbidden)
    response = ai_agent.run_llm_query(demo, question)
    assert 'No value has been calculated.' in response
    assert '0.0932' not in response


def test_legitimate_profit_column_uses_real_worker(monkeypatch):
    class Reply:
        def __init__(self, text): self.content = text
    class LLM:
        def invoke(self, prompt):
            return Reply("result = df['profit'].sum()" if 'Write Python pandas code' in prompt else 'The total profit is 6.')
    monkeypatch.setattr(ai_agent, '_get_llm', lambda: LLM())
    response = ai_agent.run_llm_query(pd.DataFrame({'profit':[10, -4]}), 'What is total profit?')
    assert response.startswith('6\n\nExplanation:')


def test_margin_not_used_as_profit():
    df = pd.DataFrame({'profit_margin':[.1,.2]})
    assert ai_agent.missing_metric_message(df, 'total profit') is not None
    assert ai_agent.missing_metric_message(df, 'profit margin') is None


def test_net_profit_not_substituted_by_gross_profit():
    df = pd.DataFrame({'gross_profit':[10,20]})
    assert ai_agent.missing_metric_message(df, 'net profit') is not None


@pytest.mark.parametrize('question', ['total sales', 'total quantity sold', 'average total_sales', 'duplicate rows'])
def test_existing_demo_questions_remain_supported(demo, question):
    assert ai_agent.validate_query_node({'df':demo, 'query':question})['status'] == 'ok'


def test_model_clarification_stops_graph(monkeypatch, demo):
    class LLM:
        def invoke(self, prompt):
            return type('Reply', (), {'content':'UNSUPPORTED_QUERY: Please provide a satisfaction score column.'})()
    monkeypatch.setattr(ai_agent, '_get_llm', lambda: LLM())
    monkeypatch.setattr(ai_agent, 'execute_analysis', lambda *a: pytest.fail('Must not execute'))
    response = ai_agent.run_llm_query(demo, 'average customer satisfaction?')
    assert 'satisfaction score column' in response
    assert 'Explanation:' not in response
