# Checkpoint 02 — API and execution isolation

## Verified locally

Final test result: **54 passed**, no skips or expected failures.

- Python 3.12 environment; `pip check` passed.
- Pytest covers deterministic analytics, CSV/XLSX, PDFs, all chart types, mocked LangGraph, initial UI and Streamlit-to-API interactions.
- Real Linux workers perform sum, grouping, filtering, correlation and descriptive statistics.
- Actual seccomp probes reject file reads, file writes, sockets and process creation.
- Worker timeout, memory exhaustion, output truncation and credential-environment exclusion tested.
- API ownership, expiry, capacity, upload size, malformed data, provider failure redaction, rate limit and missing configuration tested.
- Live Uvicorn HTTP smoke check: health, authenticated upload and PDF passed.
- Docker Compose and GitHub Actions YAML parse successfully. This does NOT establish container/CI success.

## Deliberate changes

The original Streamlit presentation, pandas profiling, Plotly charts, ReportLab reporting and LangGraph orchestration remain. Streamlit now calls FastAPI. Generated code executes only in the restricted Linux child, with a limited expression grammar. Unsupported generated operations fail rather than using an unsafe fallback.

Raw query/result logging was removed. Data remains in memory with session ownership and absolute TTL. This is a single-process private-demo architecture. No persistent S3 claim is made.

## Pending gates

1. Run `docker compose up --build -d` on a Docker-enabled machine. Confirm libseccomp works under its container security profile.
2. Run a live OpenAI known-answer evaluation using the owner's local credentials. Unit/API tests use fake model responses; no paid provider requests were made.
3. Decide private S3 persistence policy and implement/test it.
4. Set up AWS account, estimate costs, agree budget, deploy with TLS/IAM and verify. No paid resource has been created.
5. Push to the intended GitHub repository and run CI after repository access is available.
6. Resume bullets may describe implemented local API, testing and execution controls; do not claim AWS deployment or successful CI yet.

## Limitations

Seccomp plus AST checks and process limits are defense in depth, not independently audited sandbox security. Upload parsing remains in the API. Only one backend worker is supported; session state is not replicated. Health endpoint is liveness-only. Access uses private-demo shared server credentials/session tokens, not individual accounts. No adversarial load test, vulnerability audit, Docker build or cloud verification has been completed.
