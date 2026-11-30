# 10-step explainer index

Each file documents one architecture step with at least five concrete points,
its input/output contract, the source code that implements it and a runnable
command. Open [erp-10-steps-explained.excalidraw](../../erp-10-steps-explained.excalidraw)
for the hand-drawn board (press `Shift + 1` to zoom to fit).

| Step | File | Zone | Purpose |
| --- | --- | --- | --- |
| 01 | [Client & ERP Support Channels](./01-client-channels.md) | INGRESS | Normalize any support channel into one typed envelope. |
| 02 | [Edge & LLM Security](./02-edge-security.md) | INGRESS | Screen the request before any model or tool call. |
| 03 | [LLM Gateway](./03-llm-gateway.md) | CONTROL | Route, cache and budget every model call. |
| 04 | [LLM Guardrails](./04-guardrails.md) | CONTROL | Keep inputs and outputs grounded, private and safe. |
| 05 | [AI Governance](./05-governance.md) | CONTROL | Apply RBAC, SoD and human approval policy. |
| 06 | [Pydantic Logfire Observability](./06-observability.md) | OBSERVE | Trace every hop and queue evaluation asynchronously. |
| 07 | [Fastest Hybrid RAG](./07-hybrid-rag.md) | EXECUTE | Dense + lexical retrieval, fused and reranked. |
| 08 | [LangGraph Multi-Agent Mesh](./08-agent-mesh.md) | EXECUTE | Supervisor dispatches to five ERP specialists. |
| 09 | [ERP Systems & Knowledge Stores](./09-erp-tools.md) | EXECUTE | Read-only ERP tools plus dry-run writes. |
| 10 | [Evaluation & Feedback Loop](./10-evaluation.md) | EVALUATE | Judge, verify and curate for the next iteration. |
