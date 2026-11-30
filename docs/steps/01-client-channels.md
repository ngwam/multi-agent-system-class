# Step 01 - Client & ERP Support Channels

> Part of the [ERP multi-agent agentic RAG](../../README.md) project. See the [10-step Excalidraw map](../../erp-10-steps-explained.excalidraw).

**Zone:** INGRESS  
**Purpose:** Normalize any support channel into one typed envelope.

## Details (6 points)

1. Channels: ticket, chat, voice, webhook and email arrive at the gateway.
2. SupportEnvelope binds trace_id, tenant_id, role, region and channel.
3. infer_intent uses word-boundary regex rules for 5 ERP domains + general.
4. Sources: ERP UI, Service Desk, Slack/Teams, email and API clients.
5. Output envelope feeds Step 02; malformed payloads fail Pydantic validation.
6. ~5-15 ms; no model call happens in this step.

## Input / output

- in: raw channel payload | out: SupportEnvelope
- Code: `schemas.py::SupportEnvelope, pipeline.py::infer_intent`

## Try it

```bash
uv run research query "What is the status of order ORD-1001?"
```

## Links

- Previous step: none (entry point)
- [Next step](./02-edge-security.md)
- [All 10 steps](./README.md)
