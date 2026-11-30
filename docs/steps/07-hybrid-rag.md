# Step 07 - Fastest Hybrid RAG

> Part of the [ERP multi-agent agentic RAG](../../README.md) project. See the [10-step Excalidraw map](../../erp-10-steps-explained.excalidraw).

**Zone:** EXECUTE  
**Purpose:** Dense + lexical retrieval, fused and reranked.

## Details (6 points)

1. pypdf extracts text; paragraph-aware chunks use 900/120 size/overlap.
2. HashingEmbeddingFunction writes 384-dim vectors to ChromaDB.
3. BM25 lexical tokens are pickled to data/bm25_index.pkl.
4. Dense + BM25 run in parallel, fused with Reciprocal Rank Fusion.
5. Rerank by term coverage + Jaccard + dense score; keep top 4.
6. Context pack adds [n] source p.N citations and is TTL-cached.

## Input / output

- in: query | out: RetrievalResult
- Code: `rag/ingest.py, rag/retrieval.py::HybridRetriever`

## Try it

```bash
uv run research build
```

## Links

- [Previous step](./06-observability.md)
- [Next step](./08-agent-mesh.md)
- [All 10 steps](./README.md)
