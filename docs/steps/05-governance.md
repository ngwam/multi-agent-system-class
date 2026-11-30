# Step 05 - AI Governance

> Part of the [ERP multi-agent agentic RAG](../../README.md) project. See the [10-step Excalidraw map](../../erp-10-steps-explained.excalidraw).

**Zone:** CONTROL  
**Purpose:** Apply RBAC, SoD and human approval policy.

## Details (6 points)

1. RBAC matrix maps role -> allowed ERP domains.
2. Region residency and HITL_RISK_THRESHOLD decide human review.
3. High-risk domains finance_gl/p2p plus write intent trigger SoD checks.
4. Decision allow/hitl/block is passed into the graph's governance_gate.
5. Every decision is appended to data/governance_audit.jsonl.
6. HITL answers are marked for approver action instead of execution.

## Input / output

- in: request + risk | out: GovernanceDecision
- Code: `governance/policy.py::Governance.decide`

## Try it

```bash
uv run research query "Approve journal entry GL-4000 in the finance ledger" --role finance_analyst
```

## Links

- [Previous step](./04-guardrails.md)
- [Next step](./06-observability.md)
- [All 10 steps](./README.md)
