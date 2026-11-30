# Step 03 - LLM Gateway

> Part of the [ERP multi-agent agentic RAG](../../README.md) project. See the [10-step Excalidraw map](../../erp-10-steps-explained.excalidraw).

**Zone:** CONTROL  
**Purpose:** Route, cache and budget every model call.

## Details (6 points)

1. route() sends simple tasks to the router model, complex tasks to the main model.
2. TTLCache keys exact and normalized prompts (CACHE_MAXSIZE / TTL).
3. Per-request and global token budgets raise BudgetExceededError.
4. Groq or OpenAI client selected by LLM_PROVIDER when USE_LIVE_LLM=1.
5. Provider errors fall back to the deterministic grounded offline responder.
6. build_prompt() injects retrieved context and tool output.

## Input / output

- in: prompt + context | out: LLMResponse
- Code: `gateway/llm_gateway.py::LLMGateway`

## Try it

```bash
uv run research check
```

## Links

- [Previous step](./02-edge-security.md)
- [Next step](./04-guardrails.md)
- [All 10 steps](./README.md)
