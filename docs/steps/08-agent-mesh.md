# Step 08 - LangGraph Multi-Agent Mesh

> Part of the [ERP multi-agent agentic RAG](../../README.md) project. See the [10-step Excalidraw map](../../erp-10-steps-explained.excalidraw).

**Zone:** EXECUTE  
**Purpose:** Supervisor dispatches to five ERP specialists.

## Details (6 points)

1. StateGraph supervisor routes to 5 specialists.
2. Routes: order_billing, inventory_supply, finance_gl, config_workflow, erp_executor.
3. Word-boundary patterns avoid 'reorder' matching 'order'.
4. Specialists pick ERP tools from IDs found in the question.
5. compose calls the gateway; governance_gate and guardrail_check close the loop.
6. One groundedness retry is built into the graph.

## Input / output

- in: context + decision | out: AgentState
- Code: `agents/graph.py, agents/specialists.py`

## Try it

```bash
uv run research query "SKU-B200 is below reorder point, what should we do?"
```

## Links

- [Previous step](./07-hybrid-rag.md)
- [Next step](./09-erp-tools.md)
- [All 10 steps](./README.md)
