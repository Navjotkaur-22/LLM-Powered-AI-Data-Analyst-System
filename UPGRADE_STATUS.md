Validation and upgrade status
Updated: 11 December 2026
Verified
- Previous automated baseline: 54 tests passed in the authoring Linux environment, with no skips or expected failures.
- GitHub Actions for commit 75fea0b3 passed: dependency check, pytest, Docker image build and an actual restricted-worker calculation inside Docker.
- User's Docker Desktop run: API healthy, frontend accessible at localhost:8501; uploads and charts worked.
- Selected live sales/quantity questions matched known demo answers. This was a manual sample, not a comprehensive LLM benchmark.
- PDF downloaded and displayed the expected 5,000 rows, 10 columns, no missing values and 5 numeric columns.
- After updating ai_agent.py and rebuilding, the missing-profit question correctly returned no calculation instead of an invented profit value.
Regression coverage added
tests/test_metric_grounding.py adds 16 cases covering absent financial metrics, profit versus margin, net versus gross profit, existing supported questions, clarification, and a legitimate profit calculation through the real worker with a mocked model. The expanded suite previously passed 70 tests in the authoring environment. The new GitHub commit must pass CI before recording remote verification of this expanded suite.
Architecture and limits
Streamlit calls FastAPI. The original pandas, Plotly, PDF and LangGraph components remain. Generated code runs in a separate Linux process with AST restrictions, seccomp and resource limits. These are defense-in-depth controls, not an independently audited security guarantee.

Datasets are session-owned, in-memory and expire after an absolute TTL. Only one API worker is supported. Authentication uses shared private-demo credentials and session tokens, not individual user accounts. Upload parsing remains in the API. The health endpoint checks liveness only. Docker runtime/audit state is ephemeral.

Profit validation is a targeted semantic guard, not complete validation of arbitrary metrics, definitions or languages. PDF reports contain dataset summaries only.
Pending
- Broader known-answer LLM evaluation, failure and cost testing.
- Private S3 storage with an explicit retention policy: not implemented.
- AWS EC2 deployment, HTTPS, least-privilege access and cost controls: not deployed.
- Public demo URL: not available.
- Adversarial security assessment and load testing: not completed.
Portfolio claims may describe implemented API integration, local Docker execution, automated tests and the successful CI run. Do not claim a live AWS deployment or production-scale reliability.