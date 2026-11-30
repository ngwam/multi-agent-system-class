"""Hybrid dense + BM25 retrieval with reranking and context packing (Step 07)."""

from __future__ import annotations

import pickle
from concurrent.futures import ThreadPoolExecutor

import chromadb
from cachetools import TTLCache
from rank_bm25 import BM25Okapi

from ..config import Settings, get_settings
from ..schemas import RetrievalHit, RetrievalResult
from ..utils import compact, jaccard, normalize_query, reciprocal_rank_fusion, term_coverage, tokenize
from .embeddings import HashingEmbeddingFunction


class IndexNotBuiltError(RuntimeError):
    """Raised when retrieval is attempted before ``research build``."""


class HybridRetriever:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.bm25_path = self.settings.data_dir / "bm25_index.pkl"
        self._client = chromadb.PersistentClient(path=str(self.settings.chroma_dir))
        self._collection = self._client.get_collection(
            name=self.settings.collection_name,
            embedding_function=HashingEmbeddingFunction(self.settings.embedding_dim),
        )
        if not self.bm25_path.exists():
            raise IndexNotBuiltError("BM25 index missing; run: uv run research build")
        with self.bm25_path.open("rb") as handle:
            payload = pickle.load(handle)
        self._ids: list[str] = payload["ids"]
        self._bm25 = BM25Okapi(payload["tokens"])
        self._cache: TTLCache[str, RetrievalResult] = TTLCache(
            maxsize=self.settings.cache_maxsize, ttl=self.settings.cache_ttl_seconds
        )

    # ------------------------------------------------------------------
    def _dense(self, query: str, top_k: int) -> tuple[list[str], dict[str, float]]:
        result = self._collection.query(
            query_texts=[query],
            n_results=min(top_k, max(1, self._collection.count())),
            include=["documents", "metadatas", "distances"],
        )
        ids = result["ids"][0]
        distances = result["distances"][0]
        return ids, {doc_id: float(1.0 - distance) for doc_id, distance in zip(ids, distances)}

    def _lexical(self, query: str, top_k: int) -> list[str]:
        scores = self._bm25.get_scores(tokenize(query))
        order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]
        return [self._ids[i] for i in order]

    # ------------------------------------------------------------------
    def retrieve(
        self,
        query: str,
        top_k: int | None = None,
        top_n: int | None = None,
    ) -> RetrievalResult:
        import time

        started = time.perf_counter()
        normalized = normalize_query(query)
        cache_key = f"{normalized}|{top_k or self.settings.top_k}|{top_n or self.settings.rerank_top_n}"
        if cache_key in self._cache:
            cached = self._cache[cache_key].model_copy(deep=True)
            cached.from_cache = True
            cached.latency_ms = round((time.perf_counter() - started) * 1000, 3)
            return cached

        k = top_k or self.settings.top_k
        n = top_n or self.settings.rerank_top_n

        # Parallel hybrid retrieval — the "fastest RAG" requirement.
        with ThreadPoolExecutor(max_workers=2) as pool:
            dense_future = pool.submit(self._dense, normalized, k)
            lexical_future = pool.submit(self._lexical, normalized, k)
            dense_ids, dense_scores = dense_future.result()
            lexical_ids = lexical_future.result()

        fused = reciprocal_rank_fusion([dense_ids, lexical_ids])
        ranked_ids = sorted(fused, key=fused.get, reverse=True)[: max(k, n)]

        records = self._collection.get(
            ids=ranked_ids, include=["documents", "metadatas"]
        )
        by_id = {
            doc_id: (document, metadata or {})
            for doc_id, document, metadata in zip(
                records["ids"], records["documents"], records["metadatas"]
            )
        }

        hits: list[RetrievalHit] = []
        for doc_id in ranked_ids:
            if doc_id not in by_id:
                continue
            text, metadata = by_id[doc_id]
            coverage = term_coverage(normalized, text)
            overlap = jaccard(normalized, text)
            dense_bonus = dense_scores.get(doc_id, 0.0)
            hits.append(
                RetrievalHit(
                    doc_id=doc_id,
                    source=str(metadata.get("source", "unknown")),
                    page=int(metadata.get("page", 0)),
                    section=str(metadata.get("section", "GENERAL")),
                    text=text,
                    dense_score=round(dense_bonus, 5),
                    bm25_score=round(fused[doc_id], 5),
                    fused_score=round(fused[doc_id], 5),
                    rerank_score=round(0.55 * coverage + 0.25 * overlap + 0.20 * dense_bonus, 5),
                )
            )

        hits.sort(key=lambda hit: hit.rerank_score, reverse=True)
        selected = hits[:n]
        context_lines = [
            f"[{idx}] {hit.source} p.{hit.page} — {hit.section}:\n{compact(hit.text, 900)}"
            for idx, hit in enumerate(selected, start=1)
        ]
        citations = [f"{hit.source} p.{hit.page} — {hit.section}" for hit in selected]

        result = RetrievalResult(
            query=query,
            normalized_query=normalized,
            context="\n\n".join(context_lines),
            hits=selected,
            citations=citations,
            latency_ms=round((time.perf_counter() - started) * 1000, 3),
        )
        self._cache[cache_key] = result.model_copy(deep=True)
        return result
