LLM-Powered AI Data Analyst System
A Python portfolio application with a Streamlit interface, FastAPI backend, pandas analytics, Plotly charts, PDF reports, and a LangGraph workflow that generates, validates, executes and explains analysis.

Status: Docker-tested local application; GitHub Actions passed for commit 75fea0b3. Public hosting and AWS deployment are pending.

The frontend and API have been run together on Docker Desktop. Selected live LLM answers were checked against the demo dataset; this is not a comprehensive accuracy evaluation.

Run it locally: follow the Docker instructions below. This repository does not currently provide a hosted interactive demo.
Architecture
```mermaid
flowchart TD
    U[User] --> S[Streamlit]
    S -->|Authenticated API requests| A[FastAPI]
    A --> D[Session-owned datasets]
    A --> C[Profiling, charts and PDF]
    A --> G[LangGraph orchestration]
    G --> L[OpenAI]
    G --> W[Restricted Linux worker]
    W -->|Bounded result| G
```
Streamlit no longer imports or executes the analytics agent. API credentials stay server-side. Datasets are in memory, scoped to a random session token, with a 30-minute absolute expiry, 20-dataset cap and 64 MB aggregate dataframe-memory budget. Restarting the backend clears datasets. Run one API worker; this implementation does not share session state across replicas.
Features
- CSV/XLSX upload, schema preview, missing-value counts and deterministic summary.
- Histogram, category frequency bar chart, value frequency line chart, scatter plot and numeric correlation heatmap.
- Natural-language questions through the existing LangGraph workflow; two model calls per successful question, one for code and one for explanation.
- Restricted pandas code in a separate Linux process; strict AST allowlist plus mandatory default-deny seccomp syscall filter.
- Missing-metric checks reject unsupported profit/cost questions before model execution when required columns are absent; model clarification can stop execution. This targeted guard does not guarantee arbitrary answer correctness.
- PDF summaries generated in memory with wrapping and pagination.
- Explicit query submission; chart/report interactions do not repeat a paid query.
- API authentication, session ownership checks, dataset deletion/expiry, query concurrency/rate limits, request IDs and metadata-only audit events.
Frequency charts show at most 100 categories; scatter uses the first 5,000 rows. A line chart shows sorted value frequencies, not a sales-over-time analysis. Reports currently contain dataset summaries, not charts or conversational answers.
Windows: local Docker setup
Use Linux containers in Docker Desktop. Clone this repository and open its directory in VS Code.

In the VS Code PowerShell terminal, from the directory containing compose.yaml:
docker --version
docker compose version
Copy-Item .env.example .env
py -c "import secrets; print(secrets.token_urlsafe(48))"
Open .env locally. Put the generated value into API_KEY, choose a DEMO_PASSWORD, and put your OpenAI key into OPENAI_API_KEY when ready to verify live questions. Never paste secrets into chat or commit .env.
docker compose up --build -d
docker compose ps
docker compose logs --tail=50 api
Open http://localhost:8501 and sign in using your demo password. Upload demo_dataset.csv. Verify all charts, PDF download and one known-answer question. Without an OpenAI key, uploads/charts/reports work and AI queries return a configuration message.

Stop the application:
docker compose down
Compose publishes the frontend to loopback only; the API is not published. Do not change this to a public binding before TLS, cloud access controls and deployment checks are in place. Local dataset and audit state is ephemeral in this Compose setup.
Linux development and tests
Python 3.12 and libseccomp2 are required for the execution worker.
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
.venv/bin/python -m pytest -q
cp .env.example .env
# Configure API_KEY and optional OpenAI credentials locally.
.venv/bin/python -m uvicorn api:app --host 127.0.0.1 --port 8000 --workers 1
# In a second terminal:
.venv/bin/python -m streamlit run app.py
requirements.txt freezes the tested Python 3.12 environment, including test tools. It is not a cross-platform hash-verified lock. Native Windows can run the UI, but query execution deliberately refuses to run without the Linux restriction mechanism.
API contract
All dataset endpoints require Authorization: Bearer <API_KEY> and X-Session-ID: <64 hex characters>. The session token is a private bearer capability, not a user account. This is a private-demo authentication design, not enterprise IAM.
Method	Route	Purpose
GET	/health	Liveness only; does not verify LLM or sandbox
POST	/datasets?filename=data.csv	Raw file bytes, not multipart; returns ID, profile, preview, insights
GET	/datasets/{id}	Dataset profile and preview
DELETE	/datasets/{id}	Delete session-owned dataset
POST	/datasets/{id}/charts	JSON: kind, optional x and y
POST	/datasets/{id}/query	JSON: question
GET	/datasets/{id}/report	PDF summary bytes


Errors include 401 invalid API key, 404 missing/expired/other-session dataset, 413 oversized body, 422 invalid data/request, 429 query limit/busy, 503 missing LLM credentials and 502 provider failure. Policy/execution errors in the existing LangGraph path are currently returned as an explanatory answer, not a separate HTTP error.
Execution and privacy boundary
The worker receives dataset JSON and validated code via stdin, with an explicit minimal environment and closed inherited file descriptors. It imports pandas before installing seccomp, then executes generated code with restricted builtins. No file-open, socket, process creation or exec syscalls are allowed during generated execution. If seccomp cannot load, execution fails closed. Limits: 1 GiB virtual address space, 5 CPU seconds, 10-second wall deadline, 32 MB serialized input, 100 displayed result rows and 12,000 result characters. The process is killed on timeout.

This is defense in depth, not a claim of complete adversarial sandbox security. Allowlists can reject valid pandas programs; unsupported operations are reported rather than executed unsafely. Kernel/library vulnerabilities, hostile file parsing and internet-scale abuse require further assessment. Upload parsing occurs in the API, with file/row/column limits and an XLSX expansion-size check; it is not in the generated-code sandbox.

Column names/types and bounded computed results go to OpenAI. Computed results can contain row-level data. Use non-sensitive demo datasets. Audit events retain only timestamps/status for seven days (cleanup on writes), not questions, generated code or results. No original .env or query-history database is included.
Verification and remaining work
See UPGRADE_STATUS.md for the validation record. GitHub Actions runs pytest, checks dependencies, builds the Docker image and exercises the restricted worker inside Docker.

Verified manually on the demo data: uploads, charts, selected sales/quantity answers, PDF summary download, and refusal to invent profit when cost/profit data is missing. The PDF currently reports dataset structure and missing values; it does not include charts or AI answers.

The metric regression test file extends the previously passing suite; confirm the new commit's CI result after adding it.

Planned work (not implemented): private S3 persistence for a defined retention use case, AWS EC2 deployment with HTTPS and least-privilege access, cost controls and deployment verification. Broader model evaluation and security/load testing remain pending.

Author: Navjot Kaur — Certified Data Scientist