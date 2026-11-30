# Step 09 - ERP Systems & Knowledge Stores

> Part of the [ERP multi-agent agentic RAG](../../README.md) project. See the [10-step Excalidraw map](../../erp-10-steps-explained.excalidraw).

**Zone:** EXECUTE  
**Purpose:** Read-only ERP tools plus dry-run writes.

## Details (6 points)

1. Seven tools: order, invoice, inventory, GL, schema, execute_read, write_action.
2. Tenant-scoped mock ERP rows keep the demo deterministic.
3. Read tools are safe; write_action returns a dry-run requiring approval.
4. PDF, ChromaDB and BM25 stores back the retrieval half.
5. Tool JSON lands in AgentState['tool_output'] for the composer.
6. Swap mocks for REST/OData/GraphQL clients in production.

## Input / output

- in: tool call | out: JSON tool output
- Code: `agents/tools.py, rag/`

## Try it

```bash
uv run research query "INV-2002 is overdue for acme" --tenant acme
```

## Links

- [Previous step](./08-agent-mesh.md)
- [Next step](./10-evaluation.md)
- [All 10 steps](./README.md)
