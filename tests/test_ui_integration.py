import io
import httpx
import streamlit as st
from streamlit.testing.v1 import AppTest
from fastapi.testclient import TestClient
from api import create_app
from pathlib import Path

def test_ui_api_flow_without_repeat_query(monkeypatch):
    key = 'k'*40
    calls = []
    def run(df, question):
        calls.append(question)
        from execution import execute_analysis
        return execute_analysis(df, "result = df['sales'].sum()")
    monkeypatch.setenv('API_KEY', key)
    monkeypatch.setenv('DEMO_PASSWORD', '')
    file = io.BytesIO(b'region,sales,units\nN,10,1\nS,20,2\n')
    file.name = 'sales.csv'
    monkeypatch.setattr(st, 'file_uploader', lambda *a, **k: file)
    with TestClient(create_app(key, run)) as client:
        def request(method, url, **kwargs):
            kwargs.pop('timeout', None)
            kwargs.pop('trust_env', None)
            return client.request(method, url.replace('http://127.0.0.1:8000',''), **kwargs)
        monkeypatch.setattr(httpx, 'request', request)
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'app.py')).run()
        assert not app.exception
        app.text_input[0].set_value('Total sales?').run()
        next(b for b in app.button if b.label == 'Run Analysis').click().run(timeout=20)
        assert not app.exception
        assert calls == ['Total sales?']
        next(b for b in app.button if b.label == 'Generate Chart').click().run()
        next(b for b in app.button if b.label == 'Generate PDF Report').click().run()
        assert not app.exception
        assert app.session_state['pdf'].startswith(b'%PDF-')
        assert calls == ['Total sales?']
        # Changing the upload resets prior results and deletes its API dataset.
        old_id = app.session_state['dataset_id']
        new_file = io.BytesIO(b'region,sales,units\nS,99,1\n')
        new_file.name = 'new.csv'
        monkeypatch.setattr(st, 'file_uploader', lambda *a, **k: new_file)
        app.run()
        assert not app.exception
        assert app.session_state['dataset_id'] != old_id
        assert old_id not in client.app.state.store.entries
        assert 'answer' not in app.session_state
        assert 'figure' not in app.session_state
