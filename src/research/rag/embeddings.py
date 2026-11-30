"""Offline, deterministic embedding function for ChromaDB (Step 07)."""

from __future__ import annotations

import chromadb
from chromadb.api.types import Documents, Embeddings

from ..utils import stable_hash_embedding


class HashingEmbeddingFunction(chromadb.EmbeddingFunction):
    """Feature-hashing embeddings: no model download, no API key, reproducible.

    Swap this for ``OpenAIEmbeddingFunction`` (or any Chroma embedding
    function) in production without changing the retrieval code.
    """

    def __init__(self, dim: int = 384) -> None:
        self.dim = dim

    def name(self) -> str:
        return "stable-hashing-embeddings"

    def __call__(self, input: Documents) -> Embeddings:
        return [stable_hash_embedding(str(document), self.dim) for document in input]
