# Step 10 - Evaluation & Feedback Loop

> Part of the [ERP multi-agent agentic RAG](../../README.md) project. See the [10-step Excalidraw map](../../erp-10-steps-explained.excalidraw).

**Zone:** EVALUATE  
**Purpose:** Judge, verify and curate for the next iteration.

## Details (6 points)

1. LLM-as-Judge scores faithfulness, relevance, policy and resolution.
2. DeepEval metrics status is reported when ENABLE_DEEPEVAL=1.
3. JEV verifies judge consistency and calibration via score spread.
4. Decision promote / review / block is written to the EvalReport.
5. feedback() appends ratings to data/feedback.jsonl for dataset curation.
6. worker.py drains the queue every 60s into data/eval_reports.jsonl.

## Input / output

- in: EvalRecord | out: EvalReport + feedback
- Code: `evaluation/loop.py, worker.py`

## Try it

```bash
uv run research eval && uv run research status
```

## Links

- [Previous step](./09-erp-tools.md)
- Next step: none (feedback loops to the gateway)
- [All 10 steps](./README.md)
