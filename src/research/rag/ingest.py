"""PDF -> chunk -> ChromaDB + BM25 index builder (Steps 07 and 09)."""

from __future__ import annotations

import pickle
import re
from pathlib import Path

import chromadb
from pydantic import BaseModel

from ..config import Settings, get_settings
from ..utils import split_text, tokenize
from .embeddings import HashingEmbeddingFunction

_SECTION_RE = re.compile(
    r"\b(O2C|Order-to-Cash|P2P|Procure-to-Pay|WMS|Warehouse|GL|General Ledger|"
    r"MDG|Master Data|Workflow|Troubleshooting|Appendix|Tax|Inventory)\b",
    re.IGNORECASE,
)


class DocumentChunk(BaseModel):
    id: str
    text: str
    source: str
    page: int
    section: str


class Ingestor:
    """Extracts the sample ERP manual and builds the hybrid search index."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.bm25_path: Path = self.settings.data_dir / "bm25_index.pkl"

    # ------------------------------------------------------------------
    def load_pdf(self, pdf_path: Path | None = None) -> list[DocumentChunk]:
        from pypdf import PdfReader

        path = Path(pdf_path or self.settings.pdf_path)
        if not path.exists():
            raise FileNotFoundError(
                f"Sample ERP PDF not found at {path}. Run: uv run research build"
            )

        reader = PdfReader(str(path))
        stem = path.stem
        chunks: list[DocumentChunk] = []
        for page_no, page in enumerate(reader.pages, start=1):
            raw = page.extract_text() or ""
            for idx, piece in enumerate(
                split_text(raw, self.settings.chunk_size, self.settings.chunk_overlap)
            ):
                match = _SECTION_RE.search(piece)
                section = match.group(0).upper() if match else f"PAGE {page_no:02d}"
                chunks.append(
                    DocumentChunk(
                        id=f"{stem}-p{page_no:03d}-c{idx:02d}",
                        text=piece,
                        source=path.name,
                        page=page_no,
                        section=section,
                    )
                )
        return chunks

    # ------------------------------------------------------------------
    def build(self, pdf_path: Path | None = None) -> int:
        self.settings.ensure_dirs()
        chunks = self.load_pdf(pdf_path)
        if not chunks:
            raise ValueError("No text could be extracted from the PDF")

        client = chromadb.PersistentClient(path=str(self.settings.chroma_dir))
        try:
            client.delete_collection(self.settings.collection_name)
        except Exception:
            pass
        collection = client.create_collection(
            name=self.settings.collection_name,
            embedding_function=HashingEmbeddingFunction(self.settings.embedding_dim),
            metadata={"hnsw:space": "cosine", "source": "erp_application_manual"},
        )

        batch = 64
        for start in range(0, len(chunks), batch):
            part = chunks[start : start + batch]
            collection.add(
                ids=[chunk.id for chunk in part],
                documents=[chunk.text for chunk in part],
                metadatas=[
                    {
                        "source": chunk.source,
                        "page": chunk.page,
                        "section": chunk.section,
                    }
                    for chunk in part
                ],
            )

        # Lexical index for the BM25 half of hybrid retrieval.
        with self.bm25_path.open("wb") as handle:
            pickle.dump(
                {"ids": [chunk.id for chunk in chunks], "tokens": [tokenize(c.text) for c in chunks]},
                handle,
            )
        return len(chunks)

    # ------------------------------------------------------------------
    def chunk_count(self) -> int:
        if not self.bm25_path.exists():
            return 0
        with self.bm25_path.open("rb") as handle:
            return len(pickle.load(handle)["ids"])
