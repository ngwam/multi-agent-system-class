# ERP Multi-Agent Agentic RAG

A complete, runnable reference implementation of the architecture drawn in
`erp-multi-agent-rag-architecture.excalidraw`. It implements all ten numbered steps
end to end: client channels, edge/LLM security, LLM gateway, guardrails, governance,
Pydantic Logfire observability, fastest hybrid RAG, a LangGraph multi-agent mesh,
ERP systems/stores, and an offline/async evaluation loop.

The project runs **offline by default**: embeddings are deterministic feature hashes,
and the gateway produces grounded answers from retrieved context without any API key.
A live model can be enabled with **Groq** or **OpenAI** by changing environment
variables only — no source changes required.

---

## 1. Architecture diagram

The diagram below mirrors the five hand-drawn swimlanes in the Excalidraw file.
Solid arrows are the synchronous request path; dashed arrows are HITL blocks or
async trace/evaluation hand-offs.

```mermaid
flowchart TB
    subgraph L1["ZONE 1 - Fast real-time request path"]
        S1["<b>Step 01</b><br/>Client & ERP Support Channels<br/><small>ticket / chat / voice / webhook / email -> normalize envelope</small>"]
        S2["<b>Step 02</b><br/>Edge + LLM Security<br/><small>injection defense - PII redaction - tenant isolation - rate limit</small>"]
        S1 -->|"-> fast path"| S2
    end

    subgraph L2["ZONE 2 - Security, governance, gateway, guardrails"]
        S3["<b>Step 03</b><br/>LLM Gateway<br/><small>route - cache - token budget - failover</small>"]
        S4["<b>Step 04</b><br/>LLM Guardrails<br/><small>input + output - groundedness - SQL safety</small>"]
        S5["<b>Step 05</b><br/>AI Governance<br/><small>RBAC - SoD - audit - HITL gate</small>"]
        S3 -->|"-> fast path"| S4
        S4 -->|"-> fast path"| S5
    end

    subgraph L3["ZONE 3 - RAG + multi-agent ERP execution"]
        S7["<b>Step 07</b><br/>Fastest Hybrid RAG<br/><small>ChromaDB + BM25 -> RRF -> rerank -> context pack</small>"]
        S8["<b>Step 08</b><br/>Supervisor + 5 Specialists<br/><small>LangGraph agent mesh with retry</small>"]
        S9["<b>Step 09</b><br/>ERP Systems & Knowledge Stores<br/><small>read-only tools - dry-run writes</small>"]
        S7 -->|"-> fast path"| S8
        S8 -->|"-> fast path"| S9
    end

    subgraph L4["ZONE 4 - Pydantic Logfire observability"]
        S6["<b>Step 06</b><br/>Observability with Logfire<br/><small>OTel spans - latency - tokens - cost - eval queue</small>"]
    end

    subgraph L5["ZONE 5 - Offline / async evaluation loop"]
        S10["<b>Step 10</b><br/>Evaluation & Continuous Improvement<br/><small>LLM-as-a-Judge - DeepEval - JEV - Feedback Loop</small>"]
    end

    S2 -->|"-> fast path"| S3
    S5 -->|"-> fast path"| S7
    S9 -.->|"-> block / HITL"| S5
    S7 -.->|"-> async trace/eval"| S6
    S8 -.->|"-> async trace/eval"| S6
    S9 -.->|"-> async trace/eval"| S6
    S6 -.->|"-> async trace/eval"| S10
    S10 -.->|"-> async promote"| S3

    classDef fast fill:#e7f5ff,stroke:#1971c2,stroke-width:2px;
    classDef gate fill:#f8f0ff,stroke:#9c36b5,stroke-width:2px;
    classDef exec fill:#d3f9d8,stroke:#2f9e44,stroke-width:2px;
    classDef obs fill:#fff9db,stroke:#f08c00,stroke-width:2px;
    classDef eval fill:#ffe8cc,stroke:#e8590c,stroke-width:2px;
    class S1,S2 fast;
    class S3,S4,S5 gate;
    class S7,S8,S9 exec;
    class S6 obs;
    class S10 eval;
```

### How to read the diagram

- **Zone 1 (blue)** accepts a support request from any channel, normalizes it into a
  `SupportEnvelope`, and screens it at the edge. If screening fails, the flow stops here
  and returns a blocked result.
- **Zone 2 (purple)** is the policy and model-control layer. The gateway chooses and
  caches a model call, guardrails check input and output, and governance applies RBAC,
  Separation of Duties and the human-in-the-loop (HITL) gate. A `-> block/HITL` arrow
  returns high-risk work to this zone.
- **Zone 3 (green)** is the execution layer: hybrid retrieval feeds a LangGraph
  supervisor that dispatches to five specialists, which call tenant-scoped ERP tools.
- **Zone 4 (yellow)** observes every hop. Logfire spans and the in-process trace buffer
  are joined by a correlation/trace ID; each answered request appends an evaluation
  record to the async queue.
- **Zone 5 (orange)** runs offline: LLM-as-a-Judge scores the record, DeepEval adds
  CI-style metrics, JEV verifies judge consistency, and the feedback loop curates
  datasets. The `-> async promote` arrow closes the loop back to the gateway.

The original hand-drawn version is `erp-multi-agent-rag-architecture.excalidraw`
(66 elements, 5 zones, 13 bound arrows). Open it at <https://excalidraw.com> with
**Open → Load from file** (or drag it onto the canvas) and press **Shift + 1** to zoom
to fit. Select arrows to inspect `-> fast path`, `-> block/HITL`, `-> async trace/eval`
and `-> async promote` labels; select any card to see its bound Markdown-style text.

### 10-step explainer board and one file per step

`erp-10-steps-explained.excalidraw` is a second hand-drawn board that devotes one card to
each numbered step. Every card carries **six concrete points**, its input/output
contract, the implementing source file and a pointer to its detail file. Cards are
clickable links to the matching Markdown file. The flow snakes left-to-right on the top
row (Steps 01-05), drops at the right edge, then runs right-to-left on the bottom row
(Steps 06-10); a dashed `-> async promote` arrow closes the loop back to Step 01.

| Step | Detail file | Zone |
| --- | --- | --- |
| 01 | [Client & ERP Support Channels](docs/steps/01-client-channels.md) | INGRESS |
| 02 | [Edge & LLM Security](docs/steps/02-edge-security.md) | INGRESS |
| 03 | [LLM Gateway](docs/steps/03-llm-gateway.md) | CONTROL |
| 04 | [LLM Guardrails](docs/steps/04-guardrails.md) | CONTROL |
| 05 | [AI Governance](docs/steps/05-governance.md) | CONTROL |
| 06 | [Pydantic Logfire Observability](docs/steps/06-observability.md) | OBSERVE |
| 07 | [Fastest Hybrid RAG](docs/steps/07-hybrid-rag.md) | EXECUTE |
| 08 | [LangGraph Multi-Agent Mesh](docs/steps/08-agent-mesh.md) | EXECUTE |
| 09 | [ERP Systems & Knowledge Stores](docs/steps/09-erp-tools.md) | EXECUTE |
| 10 | [Evaluation & Feedback Loop](docs/steps/10-evaluation.md) | EVALUATE |

See the [step index](docs/steps/README.md) for the compact version. Both the board and
the files are regenerated from one data source with
`uv run python scripts/generate_step_docs.py`, so they cannot drift apart.

### Request sequence in code

```text
QueryRequest
  -> SupportEnvelope (Step 01)
  -> EdgeSecurity.screen (Step 02) -------- blocked -> PipelineResult(blocked=True)
  -> Guardrails.check_input (Step 04) ----- blocked -> PipelineResult(blocked=True)
  -> Governance.decide (Step 05) ---------- allow | hitl | block
  -> HybridRetriever.retrieve (Step 07)
  -> LangGraph.invoke (Steps 08 + 09 + Step 03 + output guardrails)
       supervisor -> specialist -> ERP tool -> compose -> governance_gate
                  -> guardrail_check -> retry or END
  -> Tracer.queue_eval (Step 06 -> Step 10)
  -> PipelineResult(answer, citations, timings, trace, evaluation_decision)
```

---

## 2. Architecture step details

| Step | What happens | Key code | Output |
| --- | --- | --- | --- |
| **01 Client & ERP channels** | Channel payload is normalized into one envelope with trace ID, tenant, role, region, intent and domain. Intent/domain are inferred with word-boundary regex rules. | `schemas.py::SupportEnvelope`, `pipeline.py::infer_intent` | `SupportEnvelope` |
| **02 Edge + LLM security** | Prompt-injection phrases are blocked, PII is redacted by regex, tenant is checked against `ALLOWED_TENANTS`, and a 60-second token bucket enforces the per-user rate limit. A weighted risk score is produced. | `security/edge.py::EdgeSecurity.screen` | `SecurityResult` |
| **03 LLM gateway** | Routes simple tasks to a small/router model and complex tasks to a main model; exact/normalized prompt cache via `TTLCache`; per-request and global token budgets; automatic fallback to the deterministic offline responder on provider errors. | `gateway/llm_gateway.py::LLMGateway.complete` | `LLMResponse` |
| **04 Guardrails** | Input guard rejects instruction overrides and destructive SQL. Output guard scores groundedness against retrieved context, detects PII leakage and prompt leakage, and returns `allow`, `retry` or `block`. | `security/guardrails.py::Guardrails` | `GuardrailResult` |
| **05 Governance** | Policy-as-code checks role permissions per domain, data residency, risk threshold, high-risk domains and write intent. Returns `allow`, `hitl` or `block`, and appends every decision to `data/governance_audit.jsonl`. | `governance/policy.py::Governance.decide` | `GovernanceDecision` |
| **06 Logfire observability** | Wraps each step in a span, records events and durations into an in-process trace buffer, and optionally exports to Pydantic Logfire/OpenTelemetry when `ENABLE_LOGFIRE=1`. Also appends evaluation records to `data/eval_queue.jsonl`. | `observability/tracing.py::Tracer` | `TraceEvent[]`, eval queue |
| **07 Fastest RAG** | Normalizes/expands the query, runs dense ChromaDB search and BM25 lexical search in parallel, fuses ranks with Reciprocal Rank Fusion, reranks by term coverage + Jaccard + dense score, and packs the top chunks with `[n] source p.N — section` citations. Results are TTL-cached. | `rag/ingest.py`, `rag/retrieval.py::HybridRetriever.retrieve` | `RetrievalResult` |
| **08 Multi-agent mesh** | LangGraph `StateGraph`: a supervisor dispatches to Order & Billing, Inventory & Supply, Finance/GL/Tax, Config/Workflow Diagnostics or ERP Tool/SQL Execution. Then `compose` calls the gateway, `governance_gate` enforces the policy decision, and `guardrail_check` allows, retries once, or blocks. | `agents/graph.py::build_agent_graph`, `agents/specialists.py` | `AgentState` / final answer |
| **09 ERP systems & stores** | Seven LangChain tools expose read-only order, invoice, inventory, GL, schema and SQL-style queries plus a write tool that always returns a dry-run requiring approval. Backed by an in-memory mock ERP plus the PDF/vector/lexical stores. | `agents/tools.py`, `rag/` | JSON tool output |
| **10 Evaluation loop** | Heuristic LLM-as-a-Judge (or gateway-judge when live), optional DeepEval metric status, JEV consistency/calibration meta-check, a `promote`/`block`/`review` decision, and a feedback JSONL for dataset curation. | `evaluation/loop.py::EvaluationLoop` | `EvalRecord`, `EvalReport` |

---

## 3. Technology stack

All dependencies are declared in `pyproject.toml` and pinned in `uv.lock`.
Python is pinned to 3.12 by `.python-version` (3.15 lacks prebuilt wheels for some
native dependencies, so 3.12 is used).

| Library | Version floor | Role |
| --- | --- | --- |
| `langchain` / `langchain-core` | 1.5+ | Tool interfaces and message models |
| `langgraph` | 1.2+ | Supervisor/specialist state machine |
| `chromadb` | 1.5+ | Persistent vector store with custom embeddings |
| `rank-bm25` | 0.2+ | Lexical half of hybrid retrieval |
| `fastapi` / `uvicorn` | 0.165+ / 0.55+ | HTTP service |
| `streamlit` | 1.67+ | Chat UI |
| `pydantic` / `pydantic-settings` | 2.14+ / 2.16+ | Contracts and configuration |
| `logfire` | 6.0+ | OpenTelemetry tracing (Step 06) |
| `reportlab` / `pypdf` | 5.1+ / 7.2+ | Generate and parse the sample ERP manual |
| `cachetools` / `httpx` | 8.0+ / 0.29+ | TTL caches and HTTP client |
| `langchain-openai` / `langchain-groq` | 1.8+ / 1.2+ | Optional live model providers |
| `deepeval` | 4.3+ | Optional evaluation extra (`uv sync --extra evaluation`) |
| `psutil` | 7.2+ | Process/PID tracking, port checks and service termination |
| `pytest` | 9.2+ | Test suite |

---

## 4. Quickstart (all commands use `uv`)

```bash
uv sync --extra evaluation                          # install runtime + optional DeepEval
uv run python scripts/generate_sample_pdf.py         # create data/erp_application_manual.pdf
uv run research check                               # print configuration status
uv run research build                               # PDF -> chunks -> ChromaDB + BM25
uv run research query "What is the status of order ORD-1001?"
uv run research query "SKU-B200 is below reorder point, what should we do?"
uv run research eval                                # Step 10 report
uv run research start                               # start ALL services in the background
uv run research status                              # show PIDs, ports and logs
uv run research stop                                # stop ALL services and release ports
uv run research restart                             # stop everything, then start again
uv run pytest -q                                    # 18 tests
```

Always use `uv run ...` so the locked Python 3.12 environment and dependencies are used.
The index is built automatically on first query if it is missing, but running
`uv run research build` explicitly is clearer.

For literal `research start` / `research stop` / `research restart` commands, use the
thin wrappers at the repository root (they call `uv run research` for you and keep the
lockfile environment):

```bat
research start        REM Windows CMD, from this folder (PowerShell: .\research start)
research status
research stop
```

```bash
./research.sh start   # macOS / Linux / Git Bash
./research.sh status
./research.sh stop
```

### Enable a live LLM (optional)

```bash
# Groq (uses the GROQ_API_KEY in your .env)
USE_LIVE_LLM=1 LLM_PROVIDER=groq GROQ_MODEL=llama-3.3-70b-versatile uv run research serve

# OpenAI
USE_LIVE_LLM=1 LLM_PROVIDER=openai OPENAI_API_KEY=sk-... uv run research serve
```

Without these variables the gateway uses the deterministic grounded responder, so all
tests and demos work without network access or API keys.

---

## 5. Configuration reference

Copy `.env.example` to `.env` and edit. All settings can also be supplied as environment
variables; Pydantic Settings reads both.

| Variable | Default | Purpose |
| --- | --- | --- |
| `APP_NAME`, `ENVIRONMENT`, `LOG_LEVEL` | `ERP Multi-Agent Agentic RAG`, `dev`, `INFO` | Service identity |
| `DATA_DIR` | `data` | Root for generated artifacts |
| `PDF_PATH` | `data/erp_application_manual.pdf` | Knowledge source PDF |
| `CHROMA_DIR`, `COLLECTION_NAME` | `data/chroma`, `erp_knowledge_base` | Vector store location/name |
| `CHUNK_SIZE`, `CHUNK_OVERLAP` | `900`, `120` | Paragraph-aware PDF chunking (Step 07) |
| `TOP_K`, `RERANK_TOP_N` | `12`, `4` | Candidate count and final context size |
| `EMBEDDING_DIM` | `384` | Deterministic hashing embedding dimension |
| `USE_LIVE_LLM` | `0` | Enable provider calls in the gateway |
| `LLM_PROVIDER` | `offline` | `offline`, `openai` or `groq` |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_ROUTER_MODEL` | unset, `gpt-4o-mini`, `gpt-4o-mini` | OpenAI gateway config |
| `OPENAI_BASE_URL` | unset | Optional OpenAI-compatible endpoint |
| `GROQ_API_KEY`, `GROQ_MODEL`, `GROQ_ROUTER_MODEL` | unset, `llama-3.3-70b-versatile`, `llama-3.1-8b-instant` | Groq gateway config |
| `CACHE_MAXSIZE`, `CACHE_TTL_SECONDS` | `512`, `600` | Gateway and retrieval cache sizing |
| `REQUEST_TOKEN_BUDGET`, `GLOBAL_TOKEN_BUDGET` | `8000`, `2000000` | Gateway budget enforcement |
| `ALLOWED_TENANTS` | `acme,globex,initech` | Tenant isolation (Step 02) |
| `RATE_LIMIT_PER_MINUTE` | `60` | Per user/tenant edge rate limit |
| `HITL_RISK_THRESHOLD` | `0.75` | Risk score that triggers human approval |
| `HIGH_RISK_DOMAINS` | `finance_gl,p2p` | Domains that always require approval for writes |
| `ENABLE_LOGFIRE`, `LOGFIRE_TOKEN` | `0`, unset | Export traces to Logfire |
| `LOGFIRE_SERVICE_NAME` | `erp-agentic-rag` | Service name in traces |
| `ENABLE_DEEPEVAL` | `0` | Report DeepEval metric availability (Step 10) |
| `EVAL_AUTO_PROMOTE` | `1` | Automatically promote when JEV passes |
| `API_HOST`, `API_PORT` | `127.0.0.1`, `8000` | FastAPI bind address |
| `UI_PORT` | `8501` | Streamlit port |

---

## 6. File-by-file reference

### Repository root

| File | Purpose | How it is used |
| --- | --- | --- |
| `pyproject.toml` | Project metadata, dependency list, optional `evaluation` extra, `research` console script, Python `>=3.12,<3.13`, pytest settings. | Consumed by `uv sync`, `uv add`, `uv run`. |
| `uv.lock` | Fully resolved, reproducible dependency graph. | Committed so every machine installs identical versions. |
| `.python-version` | Pins CPython 3.12.16. | Read by `uv` when creating `.venv`. |
| `.env.example` | Documented template for every setting. | Copy to `.env` before changing configuration. |
| `.env` | Local secrets (e.g. `GROQ_API_KEY`). **Gitignored.** | Read automatically by `pydantic-settings`. |
| `.gitignore` | Excludes `.venv`, `.env`, `data/`, caches. | Keeps generated artifacts out of version control. |
| `README.md` | This document. | Start here. |
| `research.bat` | Windows one-line wrapper around `uv run research %*`. | In CMD from this folder, run `research start`, `research stop`, `research restart`, `research status`. In PowerShell use `.\research start`. |
| `research.sh` | POSIX wrapper around `uv run research "$@"`; resolves its own directory first. | `./research.sh start`, `./research.sh stop`, `./research.sh restart`, `./research.sh status`. |
| `erp-multi-agent-rag-architecture.excalidraw` | Hand-drawn 5-lane architecture diagram (66 elements, bound labels, 13 arrows). | Open in Excalidraw; `Shift + 1` to fit. |
| `erp-agentic-rag-architecture.excalidraw` | Earlier diagram variant kept for reference. | Optional alternative view. |
| `scripts/generate_sample_pdf.py` | Builds the 8-page "Acme ERP Cloud Support & Operations Manual" with ReportLab (O2C, P2P, WMS, GL/Tax, MDG, approvals, troubleshooting, appendices). | `uv run python scripts/generate_sample_pdf.py`. The PDF becomes the RAG knowledge source. |
| `scripts/generate_step_docs.py` | Single data source for the 10-step explainer: writes the board and all per-step Markdown files. Asserts 10 steps and >=5 points each. | `uv run python scripts/generate_step_docs.py` after changing step content. |
| `erp-10-steps-explained.excalidraw` | 10-card hand-drawn explainer board, 44 elements, 10 bound arrows, one card link per step. | Open in Excalidraw (`Shift + 1` to fit); click a card to open its detail file. |
| `docs/steps/README.md` | Index of the 10 step documents with zone and one-line purpose. | Start here for the written walkthrough. |
| `docs/steps/01-...10-*.md` | Ten separate step files, each with 6 points, I/O contract, source references, a runnable command and prev/next links. | Read one file per step; linked from the board and the section 1 table. |

### `src/research/` — core

| File | Purpose | How it is used |
| --- | --- | --- |
| `__init__.py` | Package marker; exposes `__version__` and `main`. | `uv run research ...` resolves `research:main`. |
| `cli.py` | Argparse CLI with `build`, `query`, `serve`, `ui`, `eval`, `check`, `start`, `stop`, `restart`, `status` subcommands. | Single entry point for all local operations. `serve`/`ui` run one service in the foreground; `start`/`stop`/`restart`/`status` delegate to `ServiceManager`. |
| `config.py` | `Settings` model and cached `get_settings()`. Defines every env var, tenant/high-risk sets, and `live_llm_enabled`. | Imported by every component; call `settings.ensure_dirs()` before writing artifacts. |
| `schemas.py` | Pydantic contracts: `Channel`, `Intent`, `SupportEnvelope`, `QueryRequest`, `SecurityResult`, `LLMResponse`, `GuardrailResult`, `GovernanceDecision`, `RetrievalHit/Result`, `TraceEvent`, `EvalScores/Record/Report`, `PipelineResult`, `HealthResponse`, `IngestResponse`. | Validate and serialize data between steps and across API/UI boundaries. |
| `utils.py` | `stable_hash_embedding`, `normalize_query` (synonym expansion), `split_text`, `redact_pii`, `term_coverage`, `jaccard`, `compact`, `reciprocal_rank_fusion`, timing helpers. | Shared deterministic helpers used by RAG, security, guardrails and evaluation. |
| `pipeline.py` | `ERPPipeline` orchestrates all ten steps; `infer_intent` maps a message to domain/intent; `_finish` queues evaluation and assembles `PipelineResult`. | The single object used by the CLI, FastAPI and Streamlit. `run()` accepts `QueryRequest`, `SupportEnvelope` or `dict`. |
| `services.py` | `ServiceManager` definition table for `api` (uvicorn :8000), `ui` (Streamlit :8501) and `worker` (eval loop); PID files in `data/run`, logs in `data/logs`. Handles already-running detection, port-holder cleanup, graceful terminate then `taskkill /T /F` on Windows, and HTTP health polling. | Powers `research start|stop|restart|status`. Use `--service api|ui|worker` to target one service and `--no-wait` to skip health checks. |
| `worker.py` | Third managed service: polls `data/eval_queue.jsonl`, runs `EvaluationLoop.run()`, appends reports to `data/eval_reports.jsonl`, and stores its line offset in `data/run/worker_state.json`. | Launched automatically by `research start` as `python -m research.worker --interval 60`; also runnable directly. |

### `src/research/security/` — Steps 02 and 04

| File | Purpose | How it is used |
| --- | --- | --- |
| `__init__.py` | Re-exports `EdgeSecurity` and `Guardrails`. | `from research.security import EdgeSecurity, Guardrails`. |
| `edge.py` | `EdgeSecurity.screen()` performs injection detection, PII redaction, tenant validation, rate limiting and risk scoring. | First gate inside `ERPPipeline.run`; blocked requests short-circuit. |
| `guardrails.py` | `Guardrails.check_input()` and `check_output()` return `allow`/`retry`/`block`, groundedness, SQL safety and PII-leak flags. | Input check in the pipeline; output check as a LangGraph node with one retry. |

### `src/research/gateway/` — Step 03

| File | Purpose | How it is used |
| --- | --- | --- |
| `__init__.py` | Re-exports `LLMGateway` and `BudgetExceededError`. | Public gateway API. |
| `llm_gateway.py` | `LLMGateway` handles model routing, exact-prompt TTL cache, token budgets, Groq/OpenAI clients with offline fallback, and `build_prompt()`. | Called by `compose_answer` in the agent graph; also used by the evaluator as a judge. |

### `src/research/governance/` — Step 05

| File | Purpose | How it is used |
| --- | --- | --- |
| `__init__.py` | Re-exports `Governance`. | Public governance API. |
| `policy.py` | Role-domain permission matrix, region residency, risk threshold, write/SoD detection, `allow`/`hitl`/`block` decision and JSONL audit log. | Called before retrieval; its decision is passed into the graph's `governance_gate`. Audit written to `data/governance_audit.jsonl`. |

### `src/research/observability/` — Step 06

| File | Purpose | How it is used |
| --- | --- | --- |
| `__init__.py` | Re-exports `Tracer`. | Public tracing API. |
| `tracing.py` | `Tracer.span()` context manager, `event()`, `for_trace()` and `queue_eval()`. Configures Logfire only when enabled; otherwise records locally. | Wraps pipeline steps; the UI and `/v1/trace/{id}` read `for_trace()`. Eval records go to `data/eval_queue.jsonl`. |

### `src/research/rag/` — Steps 07 and 09 stores

| File | Purpose | How it is used |
| --- | --- | --- |
| `__init__.py` | Re-exports `Ingestor`, `HybridRetriever`, `HashingEmbeddingFunction`, `IndexNotBuiltError`. | Public RAG API. |
| `embeddings.py` | `HashingEmbeddingFunction` implements ChromaDB's embedding protocol with deterministic word/bigram hashing; `name()` identifies it. | Passed to every collection create/get so queries and documents share the same vector space. |
| `ingest.py` | `Ingestor.load_pdf()` extracts text with pypdf, chunks it, tags source/page/section; `build()` writes the Chroma collection and pickles BM25 tokens to `data/bm25_index.pkl`. | `uv run research build` or automatic build on first query. |
| `retrieval.py` | `HybridRetriever` runs dense + BM25 searches in a two-worker pool, fuses with RRF, reranks, packs context with citations, and caches results. | `ERPPipeline.retriever.retrieve(message)`; returns `RetrievalResult`. |

### `src/research/agents/` — Steps 08 and 09

| File | Purpose | How it is used |
| --- | --- | --- |
| `__init__.py` | Re-exports `build_agent_graph`, `SPECIALISTS`, `ERP_TOOLS`. | Public agent API. |
| `state.py` | `AgentState` TypedDict with message reduction, question, context, route, tool output, draft, retry count, governance/guardrail decisions and final answer. | The state contract passed through every LangGraph node. |
| `tools.py` | Seven `@tool` functions: `erp_order_lookup`, `erp_invoice_status`, `erp_inventory_levels`, `erp_gl_account`, `erp_schema_lookup`, `erp_execute_read`, `erp_write_action` (dry-run). Mock ERP rows included. | Invoked inside specialist nodes via `.invoke({...})`. Replace with real REST/OData/GraphQL clients for production. |
| `specialists.py` | `supervisor()` regex router and `make_specialist(name)` node factory for the five specialists. | Registered as LangGraph nodes; each selects the right tool from IDs found in the question. |
| `graph.py` | `build_agent_graph()` compiles the `StateGraph`: supervisor → specialist → compose → governance_gate → human_review/guardrail_check → END, with a single groundedness retry loop. | Compiled once in `ERPPipeline.__init__` and invoked per request. |

### `src/research/evaluation/` — Step 10

| File | Purpose | How it is used |
| --- | --- | --- |
| `__init__.py` | Re-exports `EvaluationLoop`. | Public evaluation API. |
| `loop.py` | `llm_as_judge()` scores faithfulness/relevance/policy/resolution; `deepeval_status()` reports optional metrics; `jev_verify()` checks judge consistency; `feedback()` appends curated ratings; `run()` returns an `EvalReport`. | Called by `ERPPipeline._finish` for each request and by `uv run research eval` / `GET /v1/eval` over the queued records. |

### `src/research/api/` and `src/research/ui/`

| File | Purpose | How it is used |
| --- | --- | --- |
| `api/__init__.py` | Re-exports the FastAPI `app`. | `uvicorn research.api.app:app`. |
| `api/app.py` | Lifespan creates an `ERPPipeline`; endpoints `/health`, `/v1/query`, `/v1/ingest`, `/v1/eval`, `/v1/trace/{trace_id}`, `/v1/feedback`. | `uv run research serve`; see section 8. |
| `ui/__init__.py` | Streamlit package marker. | — |
| `ui/streamlit_app.py` | Sidebar for tenant/role/region/channel, index rebuild button, eval trigger, chat history, answer rendering with citations, timings, governance badges and trace events. | `uv run research ui`; uses absolute imports so it works when launched by Streamlit. |

### `tests/`

| File | Purpose | How it is used |
| --- | --- | --- |
| `conftest.py` | Session fixture that generates the PDF and builds the index once if missing. | Runs automatically before the test suite. |
| `test_security.py` | Injection block, PII redaction, tenant isolation, destructive SQL block, output groundedness/PII. | `uv run pytest -q`. |
| `test_rag.py` | Index has chunks, hybrid retrieval returns grounded hits, cache is used on repeat queries. | `uv run pytest -q`. |
| `test_pipeline.py` | End-to-end answer with citations and full trace, invoice tool path, edge block short-circuit, governance HITL. | `uv run pytest -q`. |
| `test_api.py` | FastAPI health, query, trace and eval endpoints via `TestClient`. | `uv run pytest -q`. |
| `test_services.py` | Service definitions/status, idempotent stop, stale PID cleanup, PID metadata round-trip, CLI lifecycle argument parsing. Ports are mocked so tests never bind real ports. | `uv run pytest -q`. |

### Generated data (gitignored)

| Path | Purpose |
| --- | --- |
| `data/erp_application_manual.pdf` | Source manual produced by the ReportLab script. |
| `data/chroma/` | Persistent ChromaDB vector store. |
| `data/bm25_index.pkl` | Pickled BM25 token index for lexical retrieval. |
| `data/governance_audit.jsonl` | Append-only governance decisions (Step 05). |
| `data/eval_queue.jsonl` | Async evaluation records (Step 06 → Step 10). |
| `data/eval_reports.jsonl` | Reports appended by the managed evaluation worker. |
| `data/feedback.jsonl` | User ratings curated for future dataset updates. |
| `data/run/*.json` | One PID/command/log metadata file per managed service plus `worker_state.json`. |
| `data/logs/*.log` | stdout/stderr of the API, UI and worker services. |

---

## 7. CLI reference

```bash
uv run research check                      # print app, Python, provider, paths, artifact status
uv run research build                      # regenerate PDF -> ChromaDB + BM25 index
uv run research query "<text>" [--tenant acme] [--role support_agent] [--channel chat]
uv run research serve                      # start FastAPI in FOREGROUND (API_HOST:API_PORT)
uv run research ui                         # start Streamlit in FOREGROUND (UI_PORT)
uv run research eval                       # run Step 10 on queued records and print the report
uv run research start                      # start api + ui + worker in the BACKGROUND
uv run research start --service api        # start only FastAPI
uv run research start --no-wait            # skip HTTP health checks
uv run research status                     # list service PIDs, ports and log paths
uv run research stop                       # stop all services and free 8000 / 8501
uv run research stop --service ui          # stop only Streamlit
uv run research restart                    # stop all, then start all
uv run research restart --service api      # restart only FastAPI
```

Every command prints structured JSON where appropriate, which makes it easy to pipe
results into `jq` or another tool.

### Service lifecycle (`research start|stop|restart|status`)

`research start` launches three detached processes and returns their PIDs, then polls
`http://127.0.0.1:8000/health` and `http://127.0.0.1:8501/_stcore/health` until both are
healthy (30 s timeout). The third process is the Step 10 evaluation worker, which drains
`data/eval_queue.jsonl` into `data/eval_reports.jsonl` every 60 seconds.

```bash
uv run research start
# [
#   {"service":"api","status":"starting","pid":20256},
#   {"service":"ui","status":"starting","pid":20180},
#   {"service":"worker","status":"starting","pid":27812},
#   {"service":"api","status":"healthy"},
#   {"service":"ui","status":"healthy"},
#   {"service":"worker","status":"healthy"}
# ]
```

- `research status` reports `running`/`stopped`, PID, port and log path for each service,
  and also lists any process currently listening on the API/UI ports.
- `research stop` terminates each tracked PID (graceful first, forced on Windows with
  `taskkill /T /F` so child processes die too), deletes the PID files, and then re-checks
  ports 8000/8501. Any remaining listener that belongs to this project is killed so ports
  are actually released; foreign processes are reported as `port-still-held` and left alone.
- `research restart` is exactly `stop` followed by `start` (health checks included).
- Re-running `research start` is safe: already-running services return `already-running`.
- Windows CMD/PowerShell users can omit `uv run` by using the wrapper scripts described
  in section 4 (`research.bat` / `research.sh`).

---

## 8. API reference

Base URL: `http://127.0.0.1:8000`

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/health` | Status, app name, environment, live-LLM flag and indexed chunk count. |
| `POST` | `/v1/query` | Run the full 10-step pipeline. Body: `message`, `channel`, `tenant_id`, `user_id`, `role`, `region`, optional `metadata`. |
| `POST` | `/v1/ingest` | Rebuild the PDF index and reset the retriever cache. |
| `GET` | `/v1/eval` | Run the evaluation loop over the most recent queued records. |
| `GET` | `/v1/trace/{trace_id}` | Return all `TraceEvent` objects for a trace, including Step 06 → Step 10 hand-offs. |
| `POST` | `/v1/feedback?trace_id=...&rating=5&comment=...` | Append a rating to `data/feedback.jsonl`. |

```bash
curl -s http://127.0.0.1:8000/health
curl -s -X POST http://127.0.0.1:8000/v1/query \
  -H 'content-type: application/json' \
  -d '{"message":"What is the status of order ORD-1001?","tenant_id":"acme"}'
curl -s -X POST http://127.0.0.1:8000/v1/query \
  -H 'content-type: application/json' \
  -d '{"message":"Approve journal entry GL-4000 in the finance ledger","role":"finance_analyst"}'
curl -s -X POST http://127.0.0.1:8000/v1/ingest
curl -s http://127.0.0.1:8000/v1/eval
curl -s http://127.0.0.1:8000/v1/trace/<trace_id>
```

Example `PipelineResult` fields: `trace_id`, `answer`, `citations`, `domain`,
`specialist`, `blocked`, `block_reason`, `governance_action`, `guardrail_action`,
`evaluation_decision`, `timings_ms`, `trace`, `created_at`.

---

## 9. Testing and verification

```bash
uv run pytest -q
```

All 18 tests pass. They verify:

- JSON-schema contracts and reciprocal container/text bindings (via the earlier
  Excalidraw validation) and, for the application, Pydantic validation of every step output.
- Security: injection blocking, PII redaction, tenant isolation, destructive-SQL guard.
- RAG: non-empty index, grounded hybrid hits with citations, TTL cache reuse.
- Pipeline: end-to-end answer with trace events for Steps 01/02/05/07/08 and the
  Step 06 → Step 10 hand-off; invoice tool path; edge block short-circuit; HITL gate.
- API: health, query, trace and eval endpoints.
- Service manager: definitions/status, idempotent stop, stale PID cleanup, metadata
  round-trip, and CLI lifecycle argument parsing (real ports are mocked in tests).

Manual smoke checks already performed: FastAPI `/health` and `/v1/query` over HTTP,
Streamlit `/_stcore/health`, Groq client instantiation with `LLM_PROVIDER=groq`, and a
full `research start → status → stop` cycle through the wrapper scripts (all three
services reported `healthy`, then `stopped`, with ports 8000/8501 released).

---

## 10. Customizing for production

- **Real embeddings / real ERP:** replace `HashingEmbeddingFunction` with an OpenAI or
  Hugging Face embedding function, and replace the mock functions in `agents/tools.py`
  with tenant-scoped REST/OData/GraphQL clients. No other layer needs to change.
- **Supervisor model:** `supervisor()` is intentionally deterministic for latency.
  Replace it with a gateway call if semantic routing is worth the extra hop.
- **DeepEval:** install with `uv sync --extra evaluation` and set `ENABLE_DEEPEVAL=1`.
  Model-scored metrics additionally require `USE_LIVE_LLM=1` and a provider key.
- **Logfire:** set `ENABLE_LOGFIRE=1` (and optionally `LOGFIRE_TOKEN`) to export spans;
  without it, traces remain in-process and are still visible in the UI/API.
- **Governance:** extend `_ROLE_PERMISSIONS` and thresholds in `governance/policy.py`;
  every decision is written to the JSONL audit file for review.

### Troubleshooting

| Symptom | Resolution |
| --- | --- |
| `IndexNotBuiltError` or 0 indexed chunks | Run `uv run python scripts/generate_sample_pdf.py` then `uv run research build`. |
| Answer says "Blocked by edge security" | Check the message for injection phrases, unknown `tenant_id`, or rate limiting. |
| `governance_action = hitl` | Expected for high-risk domains, write intent, or risk ≥ threshold; an approver must act. |
| `guardrail_action = retry`/`block` | Low groundedness or PII/SQL leakage; tighten the knowledge base or rephrase the question. |
| `live_llm = false` in `/health` | Set both `USE_LIVE_LLM=1` and the matching provider key (`GROQ_API_KEY` or `OPENAI_API_KEY`). |
