"""Single-process private-demo API. Sessions and datasets expire in memory."""
import hmac
import io
import json
import os
import re
import secrets
import threading
import time
from uuid import uuid4
from contextlib import asynccontextmanager
from dataclasses import dataclass

from dotenv import load_dotenv
from fastapi import FastAPI, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
from analysis_engine import data_profile, generate_basic_insights
from data_loader import load_data, MAX_FILE_BYTES
from report_generator import create_report
from visualization import (create_histogram, create_bar_chart, create_line_chart,
                           create_scatter_plot, create_correlation_heatmap)

@dataclass
class Entry:
    owner: str
    df: object
    expires: float
    size: int

class DatasetStore:
    def __init__(self, ttl=1800, max_bytes=64*1024*1024):
        self.ttl = ttl
        self.max_bytes = max_bytes
        self.entries = {}
        self.lock = threading.RLock()

    def cleanup(self):
        now = time.monotonic()
        for key in list(self.entries):
            if self.entries[key].expires <= now:
                del self.entries[key]

    def add(self, owner, df):
        size = int(df.memory_usage(deep=True).sum())
        with self.lock:
            self.cleanup()
            if len(self.entries) >= 20 or size + sum(e.size for e in self.entries.values()) > self.max_bytes:
                raise HTTPException(507, 'Dataset storage is full. Delete a dataset and retry.')
            key = str(uuid4())
            self.entries[key] = Entry(owner, df, time.monotonic() + self.ttl, size)
            return key

    def get(self, owner, key):
        with self.lock:
            self.cleanup()
            entry = self.entries.get(key)
            if entry is None or not hmac.compare_digest(entry.owner, owner):
                raise HTTPException(404, 'Dataset not found or expired.')
            return entry.df

    def delete(self, owner, key):
        with self.lock:
            self.get(owner, key)
            del self.entries[key]

class Query(BaseModel):
    question: str = Field(min_length=1, max_length=2000)

class Chart(BaseModel):
    kind: str
    x: str | None = None
    y: str | None = None


def create_app(api_key=None, query_runner=None):
    load_dotenv()
    expected_key = api_key if api_key is not None else os.getenv('API_KEY', '')
    store = DatasetStore()
    slots = threading.BoundedSemaphore(2)
    rate_lock = threading.Lock()
    calls = []  # Global private-demo cap, bounded to 20 timestamps.

    @asynccontextmanager
    async def lifespan(app):
        if len(expected_key) < 32:
            raise RuntimeError('Set API_KEY to a random value of at least 32 characters.')
        yield
        store.entries.clear()

    app = FastAPI(title='AI Data Analyst API', version='0.2.0', lifespan=lifespan)
    app.state.store = store

    def owner(authorization: str = Header(default=''), x_session_id: str = Header(default='')):
        if len(expected_key) < 32 or not hmac.compare_digest(authorization, 'Bearer ' + expected_key):
            raise HTTPException(401, 'Invalid API credentials.')
        if not re.fullmatch(r'[a-f0-9]{64}', x_session_id):
            raise HTTPException(400, 'Invalid session identifier.')
        return x_session_id

    @app.middleware('http')
    async def request_id(request, call_next):
        response = await call_next(request)
        response.headers['X-Request-ID'] = str(uuid4())
        response.headers['Cache-Control'] = 'no-store'
        return response

    @app.get('/health')
    def health():
        return {'status': 'ok'}

    @app.post('/datasets', status_code=201)
    async def upload(request: Request, filename: str, session: str = Depends(owner)):
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > MAX_FILE_BYTES:
                raise HTTPException(413, 'File exceeds 20 MB limit.')
            body.extend(chunk)
        f = io.BytesIO(body)
        f.name = filename
        try:
            df = await run_in_threadpool(load_data, f)
        except Exception:
            raise HTTPException(422, 'Invalid, empty, unsupported or oversized dataset.') from None
        key = store.add(session, df)
        return {'dataset_id': key, **summary(df)}

    def summary(df):
        return {'profile': data_profile(df), 'insights': generate_basic_insights(df),
                'preview': json.loads(df.head(20).to_json(orient='records'))}

    @app.get('/datasets/{key}')
    def profile(key: str, session: str = Depends(owner)):
        return summary(store.get(session, key))

    @app.delete('/datasets/{key}', status_code=204)
    def delete(key: str, session: str = Depends(owner)):
        store.delete(session, key)
        return Response(status_code=204)

    @app.post('/datasets/{key}/charts')
    def chart(key: str, spec: Chart, session: str = Depends(owner)):
        df = store.get(session, key)
        for column in (spec.x, spec.y):
            if column is not None and column not in df.columns:
                raise HTTPException(422, 'Unknown column.')
        try:
            if spec.kind == 'Correlation Heatmap':
                fig = create_correlation_heatmap(df)
            elif spec.kind == 'Scatter Plot' and spec.x and spec.y:
                fig = create_scatter_plot(df.head(5000), spec.x, spec.y)
            elif spec.kind in {'Histogram', 'Bar Chart', 'Line Chart'} and spec.x:
                fn = {'Histogram': create_histogram, 'Bar Chart': create_bar_chart, 'Line Chart': create_line_chart}[spec.kind]
                fig = fn(df, spec.x)
            else:
                raise ValueError('Select chart columns.')
        except (ValueError, TypeError, IndexError):
            raise HTTPException(422, 'This chart is not supported for the selected columns.') from None
        return {'figure': json.loads(fig.to_json()),
                'note': 'Scatter shows first 5,000 rows. Frequency charts show at most 100 distinct values.'}

    @app.post('/datasets/{key}/query')
    def query(key: str, payload: Query, session: str = Depends(owner)):
        df = store.get(session, key)
        question = payload.question.strip()
        if not question:
            raise HTTPException(422, 'Question cannot be blank.')
        with rate_lock:
            now = time.monotonic()
            calls[:] = [t for t in calls if now-t < 60]
            if len(calls) >= 20:
                raise HTTPException(429, 'Query limit reached. Retry after one minute.')
            calls.append(now)
        if not slots.acquire(blocking=False):
            raise HTTPException(429, 'Analysis capacity is busy. Retry shortly.')
        try:
            if query_runner is None:
                if not os.getenv('OPENAI_API_KEY'):
                    raise HTTPException(503, 'LLM credentials have not been configured.')
                from ai_agent import run_llm_query
                answer = run_llm_query(df, question)
            else:
                answer = query_runner(df, question)
            return {'answer': answer}
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(502, 'AI provider or analysis failed. Please retry.') from None
        finally:
            slots.release()

    @app.get('/datasets/{key}/report')
    def report(key: str, session: str = Depends(owner)):
        df = store.get(session, key)
        return Response(create_report(generate_basic_insights(df)), media_type='application/pdf',
                        headers={'Content-Disposition': 'attachment; filename="analysis_report.pdf"'})

    return app

app = create_app()
