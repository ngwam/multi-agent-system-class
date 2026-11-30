# Step 04 - LLM Guardrails

> Part of the [ERP multi-agent agentic RAG](../../README.md) project. See the [10-step Excalidraw map](../../erp-10-steps-explained.excalidraw).

**Zone:** CONTROL  
**Purpose:** Keep inputs and outputs grounded, private and safe.

## Details (6 points)

1. Input guard rejects instruction overrides and destructive SQL.
2. Output guard scores groundedness against retrieved context.
3. PII-leak and prompt-leak detectors inspect the draft answer.
4. Returns allow, retry or block with explicit reasons.
5. LangGraph retries once with a tighter groundedness prompt.
6. Blocked output is never presented as a grounded answer.

## Input / output

- in: draft answer | out: GuardrailResult
- Code: `security/guardrails.py::Guardrails`

## Try it

```bash
uv run research query "What is the status of invoice INV-2002?"
```

## Links

- [Previous step](./03-llm-gateway.md)
- [Next step](./05-governance.md)
- [All 10 steps](./README.md)
