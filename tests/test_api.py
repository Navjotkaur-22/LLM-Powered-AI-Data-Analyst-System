import secrets
import time
import pytest
from fastapi.testclient import TestClient
from api import create_app

KEY = 'test-' + 'k'*40
OWNER = 'a'*64
HEADERS = {'Authorization':'Bearer '+KEY, 'X-Session-ID':OWNER}

@pytest.fixture
def client():
    def run(df, question):
        from execution import execute_analysis
        return execute_analysis(df, "result = df['sales'].sum()")
    with TestClient(create_app(KEY, run)) as c:
        yield c

def upload(client):
    r=client.post('/datasets?filename=sales.csv', headers=HEADERS, content=b'region,sales,units\nN,10,1\nS,20,2\n')
    assert r.status_code == 201, r.text
    return r.json()['dataset_id']

def test_complete_api_flow(client):
    key=upload(client)
    base='/datasets/'+key
    r=client.get(base, headers=HEADERS)
    assert r.json()['profile']['rows']==2
    assert client.post(base+'/query',headers=HEADERS,json={'question':'Total sales?'}).json()['answer']=='30'
    for kind,x,y in [('Histogram','sales',None),('Bar Chart','region',None),('Line Chart','sales',None),('Scatter Plot','sales','units'),('Correlation Heatmap',None,None)]:
        r=client.post(base+'/charts',headers=HEADERS,json={'kind':kind,'x':x,'y':y})
        assert r.status_code==200, r.text
        assert r.json()['figure']['data']
    r=client.get(base+'/report', headers=HEADERS)
    assert r.content.startswith(b'%PDF-')
    assert r.headers['cache-control']=='no-store'
    assert client.delete(base,headers=HEADERS).status_code==204
    assert client.get(base,headers=HEADERS).status_code==404

def test_auth_and_session_isolation(client):
    assert client.post('/datasets?filename=x.csv',content=b'x\n1').status_code==401
    key=upload(client)
    other={**HEADERS,'X-Session-ID':'b'*64}
    assert client.get('/datasets/'+key,headers=other).status_code==404
    assert client.delete('/datasets/'+key,headers=other).status_code==404
    assert client.get('/datasets/'+key,headers=HEADERS).status_code==200

@pytest.mark.parametrize('filename,content', [('x.csv',b''),('x.csv',b'a,b\n'),('x.exe',b'x\n1'),('x.xlsx',b'not excel')])
def test_invalid_upload(client,filename,content):
    assert client.post('/datasets',params={'filename':filename},headers=HEADERS,content=content).status_code==422

def test_expiry_and_capacity(client):
    key=upload(client)
    client.app.state.store.entries[key].expires=time.monotonic()-1
    assert client.get('/datasets/'+key,headers=HEADERS).status_code==404
    client.app.state.store.max_bytes=1
    assert client.post('/datasets?filename=x.csv',headers=HEADERS,content=b'x\n1').status_code==507

def test_bad_question_and_chart(client):
    base='/datasets/'+upload(client)
    for q in ['', '  ', 'x'*2001]:
        assert client.post(base+'/query',headers=HEADERS,json={'question':q}).status_code==422
    assert client.post(base+'/charts',headers=HEADERS,json={'kind':'Histogram','x':'unknown'}).status_code==422

def test_provider_error_is_redacted():
    def fail(*args): raise RuntimeError('secret-token')
    with TestClient(create_app(KEY,fail)) as c:
        key=upload(c)
        r=c.post('/datasets/'+key+'/query',headers=HEADERS,json={'question':'total?'})
        assert r.status_code==502
        assert 'secret-token' not in r.text

def test_rate_limit(client):
    base='/datasets/'+upload(client)
    for _ in range(20):
        assert client.post(base+'/query',headers=HEADERS,json={'question':'sum'}).status_code==200
    assert client.post(base+'/query',headers=HEADERS,json={'question':'sum'}).status_code==429

def test_startup_requires_secret():
    with pytest.raises(RuntimeError,match='API_KEY'):
        with TestClient(create_app('short')): pass

def test_upload_size_limit(client):
    assert client.post('/datasets?filename=x.csv',headers=HEADERS,content=b'x'*(20*1024*1024+1)).status_code==413

def test_missing_llm_key(monkeypatch):
    monkeypatch.delenv('OPENAI_API_KEY',raising=False)
    with TestClient(create_app(KEY)) as c:
        key=upload(c)
        assert c.post('/datasets/'+key+'/query',headers=HEADERS,json={'question':'total?'}).status_code==503
