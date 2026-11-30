"""Step 07 hybrid retrieval tests."""

from research.rag import HybridRetriever


def test_index_has_chunks(prepared_index):
    assert prepared_index > 0


def test_hybrid_retrieval_returns_grounded_context():
    retriever = HybridRetriever()
    result = retriever.retrieve("What is the status of invoice INV-2002?")
    assert result.hits
    assert result.context
    assert result.citations
    assert any("invoice" in hit.text.lower() or "O2C" in hit.section for hit in result.hits)
    assert all(hit.rerank_score >= 0 for hit in result.hits)


def test_retrieval_cache_is_used():
    retriever = HybridRetriever()
    first = retriever.retrieve("How does the reorder point work in WMS?")
    second = retriever.retrieve("How does the reorder point work in WMS?")
    assert second.from_cache is True
    assert first.context == second.context
