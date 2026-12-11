import io
import ast
from pathlib import Path
import pandas as pd
import pytest
from data_loader import load_data
from analysis_engine import data_profile, generate_basic_insights
from report_generator import create_report

ROOT = Path(__file__).resolve().parents[1]

def test_demo_profile():
    with (ROOT / 'demo_dataset.csv').open('rb') as f:
        df = load_data(f)
    p = data_profile(df)
    assert (p['rows'], p['columns']) == (5000, 10)
    assert sum(p['missing_values'].values()) == 0

def test_missing_values():
    df = pd.DataFrame({'amount': [1.0, None], 'name': ['a', 'b']})
    assert data_profile(df)['missing_values']['amount'] == 1
    assert 'There are 1 missing values in the dataset.' in generate_basic_insights(df)

def test_excel_roundtrip():
    original = pd.DataFrame({'amount': [10, 20], 'region': ['N', 'S']})
    f = io.BytesIO()
    original.to_excel(f, index=False)
    f.seek(0)
    f.name = 'sample.xlsx'
    pd.testing.assert_frame_equal(load_data(f), original)

def test_empty_csv():
    f = io.BytesIO(b''); f.name = 'empty.csv'
    with pytest.raises(ValueError): load_data(f)

def test_pdf_created(tmp_path):
    path = Path(create_report(['Dataset contains 2 rows.'], str(tmp_path / 'report.pdf')))
    assert path.read_bytes().startswith(b'%PDF-')

def validator():
    from code_policy import validate_code
    return validate_code

@pytest.mark.parametrize('code', ['import os', 'result = open("x")'])
def test_known_unsafe_code_rejected(code):
    assert validator()(code)[0] is False

@pytest.mark.parametrize('code', ['while True: pass', 'result = df.to_string("/tmp/example.txt")'])
def test_security_boundary(code):
    # Validation only: never execute these payloads.
    assert validator()(code)[0] is False

def test_all_chart_types():
    from visualization import create_histogram, create_bar_chart, create_line_chart, create_scatter_plot, create_correlation_heatmap
    df = pd.DataFrame({'amount': [10, 20, 30], 'units': [1, 2, 4], 'region': ['N', 'S', 'N']})
    figures = [create_histogram(df, 'amount'), create_bar_chart(df, 'region'), create_line_chart(df, 'amount'), create_scatter_plot(df, 'units', 'amount'), create_correlation_heatmap(df)]
    assert all(len(fig.data) > 0 for fig in figures)

def test_streamlit_initial_render():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(ROOT / 'app.py')).run(timeout=30)
    assert not app.exception
    assert app.title[0].value == 'AI Data Analyst System'

def test_graph_with_mocked_llm(monkeypatch, tmp_path):
    import ai_agent
    import logger
    monkeypatch.setattr(logger, 'DB_PATH', tmp_path / 'queries.db')
    logger.init_db()
    class Response:
        def __init__(self, content): self.content = content
    class FakeLLM:
        def invoke(self, prompt):
            if 'Write Python pandas code' in prompt:
                return Response("result = df['amount'].sum()")
            return Response('The total amount is 30.')
    monkeypatch.setattr(ai_agent, '_get_llm', lambda: FakeLLM())
    response = ai_agent.run_llm_query(pd.DataFrame({'amount': [10, 20]}), 'What is the total amount?')
    assert response == '30\n\nExplanation:\nThe total amount is 30.'
    assert 'not machine learning' in ai_agent.run_llm_query(pd.DataFrame(), 'train model')


def test_header_only_rejected():
    f = io.BytesIO(b'a,b\n'); f.name = 'header.csv'
    with pytest.raises(ValueError, match='at least one'): load_data(f)

def test_uppercase_extension():
    f = io.BytesIO(b'a\n1\n'); f.name = 'DATA.CSV'
    assert load_data(f).iloc[0, 0] == 1

def test_pdf_returns_bytes():
    assert create_report(['Long text ' * 1000, '<tag> & text']).startswith(b'%PDF-')

def test_count_column_chart():
    from visualization import create_bar_chart, create_line_chart
    df = pd.DataFrame({'count': [1, 2, 1]})
    assert len(create_bar_chart(df, 'count').data) == 1
    assert len(create_line_chart(df, 'count').data) == 1

def test_metadata_only_audit(monkeypatch, tmp_path):
    import logger, sqlite3
    monkeypatch.setattr(logger, 'DB_PATH', tmp_path/'audit.db')
    logger.log_query('private-question', 'private-code', 'success', 'private-result')
    with sqlite3.connect(logger.DB_PATH) as conn:
        rows = conn.execute('select * from events').fetchall()
    assert rows[0][1] == 'success'
    assert 'private' not in str(rows)

def test_long_column_rejected():
    f=io.BytesIO(('x'*129+'\n1\n').encode()); f.name='long.csv'
    with pytest.raises(ValueError, match='Column names'): load_data(f)
