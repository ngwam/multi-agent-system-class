# Step 06 - Pydantic Logfire Observability

> Part of the [ERP multi-agent agentic RAG](../../README.md) project. See the [10-step Excalidraw map](../../erp-10-steps-explained.excalidraw).

**Zone:** OBSERVE  
**Purpose:** Trace every hop and queue evaluation asynchronously.

## Details (6 points)

1. Tracer.span() wraps each step with a shared trace_id.
2. event() records durations, tokens and decisions into an in-process buffer.
3. ENABLE_LOGFIRE=1 exports OTel spans to Logfire.
4. queue_eval() appends an EvalRecord to data/eval_queue.jsonl.
5. /v1/trace/{trace_id} and Streamlit read the same buffer.
6. Step 06 -> Step 10 hand-off is async; answers never wait for judging.

## Input / output

- in: step events | out: TraceEvent[] + eval queue
- Code: `observability/tracing.py::Tracer`

## Try it

```bash
uv run research status
```

## Links

- [Previous step](./05-governance.md)
- [Next step](./07-hybrid-rag.md)
- [All 10 steps](./README.md)
