import json
import hashlib
import hmac
import os
import secrets
import httpx
import pandas as pd
import plotly.io as pio
import streamlit as st
from dotenv import load_dotenv

load_dotenv()
st.set_page_config(page_title='AI Data Analyst System', layout='wide')
st.title('AI Data Analyst System')
password = os.getenv('DEMO_PASSWORD', '')
if password and not st.session_state.get('authenticated'):
    supplied = st.text_input('Demo password', type='password')
    if st.button('Sign in'):
        if hmac.compare_digest(supplied, password):
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error('Incorrect password.')
    st.stop()

st.session_state.setdefault('session_id', secrets.token_hex(32))
API_URL = os.getenv('API_URL', 'http://127.0.0.1:8000').rstrip('/')

def api(method, path, **kwargs):
    headers = {'Authorization': 'Bearer ' + os.getenv('API_KEY', ''),
               'X-Session-ID': st.session_state.session_id}
    try:
        response = httpx.request(method, API_URL + path, headers=headers, timeout=100, trust_env=False, **kwargs)
        response.raise_for_status()
        return response
    except httpx.HTTPStatusError as exc:
        try:
            message = exc.response.json().get('detail', 'Request failed.')
        except ValueError:
            message = 'Request failed.'
        if exc.response.status_code == 404:
            st.session_state.pop('digest', None)
            message = 'Dataset expired. Interact again to reload your selected file.'
        st.error(str(message))
        return None
    except httpx.RequestError:
        st.error('Backend unavailable. Start FastAPI and check API_URL.')
        return None

st.write('Upload a dataset, explore charts, and ask questions.')
st.caption('AI queries send column metadata and computed results to the configured OpenAI model. Use non-sensitive demo data.')
st.session_state.setdefault('upload_version', 0)
file = st.file_uploader('Upload CSV or Excel file', type=['csv', 'xlsx'], key=f"upload_{st.session_state.upload_version}")
if file is None and st.session_state.get('dataset_id'):
    api('DELETE', '/datasets/' + st.session_state.dataset_id)
    for key in ['dataset_id', 'summary', 'answer', 'pdf', 'digest', 'figure']:
        st.session_state.pop(key, None)
if file:
    digest = hashlib.sha256(file.getvalue()).hexdigest()
    if st.session_state.get('digest') != digest:
        if st.session_state.get('dataset_id'):
            api('DELETE', '/datasets/' + st.session_state.dataset_id)
        for key in ['dataset_id', 'summary', 'answer', 'pdf', 'digest', 'figure']:
            st.session_state.pop(key, None)
        response = api('POST', '/datasets', params={'filename': file.name}, content=file.getvalue(),
                       )
        if response is None:
            st.stop()
        data = response.json()
        st.session_state.update(dataset_id=data['dataset_id'], summary=data, digest=digest)
    base = '/datasets/' + st.session_state.dataset_id
    data = st.session_state.summary
    st.subheader('Dataset Preview')
    st.dataframe(pd.DataFrame(data['preview']))
    st.subheader('Data Profile')
    profile = data['profile']
    st.write(f"Rows: {profile['rows']} | Columns: {profile['columns']}")
    st.dataframe(pd.DataFrame({'Column': profile['column_names'],
                              'Data type': [profile['data_types'][c] for c in profile['column_names']],
                              'Missing values': [profile['missing_values'][c] for c in profile['column_names']]}))
    st.subheader('Dataset Summary')
    for insight in data['insights']:
        st.write('- ' + insight)
    st.subheader('Visualization')
    kind = st.selectbox('Select Chart Type', ['Histogram', 'Bar Chart', 'Line Chart', 'Scatter Plot', 'Correlation Heatmap'])
    x = y = None
    if kind != 'Correlation Heatmap':
        x = st.selectbox('Select column / X Axis', profile['column_names'])
    if kind == 'Scatter Plot':
        y = st.selectbox('Y Axis', profile['column_names'])
    if st.button('Generate Chart'):
        response = api('POST', base + '/charts', json={'kind': kind, 'x': x, 'y': y})
        if response is not None:
            figure = response.json()
            st.session_state.figure = figure
    if st.session_state.get('figure'):
        st.plotly_chart(pio.from_json(json.dumps(st.session_state.figure['figure'])))
        st.caption(st.session_state.figure['note'])
    st.subheader('Ask AI Analyst')
    question = st.text_input('Ask a question about your data', max_chars=2000)
    if st.button('Run Analysis', disabled=not question.strip()):
        with st.spinner('Analysing...'):
            response = api('POST', base + '/query', json={'question': question})
        st.session_state.pop('answer', None)
        if response is not None:
            st.session_state.answer = response.json()['answer']
    if 'answer' in st.session_state:
        st.write(st.session_state.answer)
    if st.button('Generate PDF Report'):
        response = api('GET', base + '/report')
        if response is not None:
            st.session_state.pdf = response.content
    if 'pdf' in st.session_state:
        st.download_button('Download Report', st.session_state.pdf, 'analysis_report.pdf', 'application/pdf')
    if st.button('Clear dataset'):
        api('DELETE', base)
        for key in ['dataset_id', 'summary', 'answer', 'pdf', 'digest', 'figure']:
            st.session_state.pop(key, None)
        st.session_state.upload_version += 1
        st.rerun()
