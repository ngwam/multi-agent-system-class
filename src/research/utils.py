"""Small deterministic helpers used across the architecture (no heavy deps)."""

from __future__ import annotations

import hashlib
import re
import time
from collections import Counter
from typing import Iterable

_TOKEN_RE = re.compile(r"[a-z0-9_]+")
_SYNONYMS = {
    "invoice": "invoice billing o2c",
    "bill": "invoice billing o2c",
    "payment": "payment cash application o2c",
    "customer": "customer order o2c",
    "order": "sales order o2c",
    "stock": "inventory stock wms",
    "inventory": "inventory stock wms",
    "sku": "material sku inventory wms",
    "shipment": "delivery shipment wms",
    "ledger": "general ledger gl finance",
    "gl": "general ledger gl finance",
    "tax": "tax gl finance",
    "approval": "approval workflow",
    "workflow": "approval workflow",
    "material": "material master mdg",
    "vendor": "vendor p2p procurement",
    "purchase": "purchase order p2p procurement",
}


def now_ms() -> int:
    return time.perf_counter_ns() // 1_000_000


def elapsed_ms(start: int) -> float:
    return round((time.perf_counter_ns() - start * 1_000_000) / 1_000_000, 3)


def tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(str(text).lower())


def normalize_query(text: str) -> str:
    terms = tokenize(text)
    expanded = [term for term in terms]
    for term in terms:
        expansion = _SYNONYMS.get(term)
        if expansion:
            expanded.extend(expansion.split())
    # de-duplicate while preserving order
    return " ".join(dict.fromkeys(expanded))


def stable_hash_embedding(text: str, dim: int = 384) -> list[float]:
    """Deterministic feature-hashing embedding.

    Keeps the demo fully offline while still producing meaningful dense
    vectors. Word unigrams plus word bigrams are folded into ``dim`` buckets
    with a sign hash, then L2-normalized.
    """
    vector = [0.0] * dim
    tokens = tokenize(text)
    if not tokens:
        vector[0] = 1.0
        return vector

    features = list(tokens) + [f"{a}_{b}" for a, b in zip(tokens, tokens[1:])]
    for feature in features:
        digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
        index = int.from_bytes(digest[:4], "little") % dim
        sign = 1.0 if digest[4] & 1 else -1.0
        vector[index] += sign

    norm = sum(value * value for value in vector) ** 0.5
    if norm == 0:
        vector[0] = 1.0
        return vector
    return [round(value / norm, 6) for value in vector]


def split_text(text: str, chunk_size: int = 1400, overlap: int = 180) -> list[str]:
    """Paragraph-aware chunker with overlap, stable across runs."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs:
        candidate = f"{current}\n\n{paragraph}".strip() if current else paragraph
        if len(candidate) <= chunk_size:
            current = candidate
            continue
        if current:
            chunks.append(current)
            tail = current[-overlap:] if overlap else ""
            current = f"{tail}\n\n{paragraph}".strip()
        else:
            # A single oversized paragraph: split on sentence boundaries.
            sentences = re.split(r"(?<=[.!?])\s+", paragraph)
            buffer = ""
            for sentence in sentences:
                candidate = f"{buffer} {sentence}".strip()
                if len(candidate) <= chunk_size:
                    buffer = candidate
                else:
                    if buffer:
                        chunks.append(buffer)
                    buffer = sentence[-overlap:] if overlap else ""
            current = buffer
    if current:
        chunks.append(current)
    return chunks


_PII_PATTERNS = [
    (re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"), "[EMAIL_REDACTED]"),
    (re.compile(r"\b(?:\+?\d[\d\s().-]{8,}\d)\b"), "[PHONE_REDACTED]"),
    (re.compile(r"\b(?:\d[ -]*?){13,19}\b"), "[CARD_REDACTED]"),
    (re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{10,30}\b"), "[IBAN_REDACTED]"),
]


def redact_pii(text: str) -> tuple[str, bool]:
    cleaned = text
    changed = False
    for pattern, replacement in _PII_PATTERNS:
        cleaned, count = pattern.subn(replacement, cleaned)
        changed = changed or count > 0
    return cleaned, changed


def term_coverage(query: str, document: str) -> float:
    query_terms = set(tokenize(query))
    if not query_terms:
        return 0.0
    doc_terms = set(tokenize(document))
    return round(len(query_terms & doc_terms) / len(query_terms), 4)


def jaccard(a: str, b: str) -> float:
    set_a, set_b = set(tokenize(a)), set(tokenize(b))
    if not set_a or not set_b:
        return 0.0
    return round(len(set_a & set_b) / len(set_a | set_b), 4)


def top_terms(text: str, limit: int = 8) -> list[str]:
    counts = Counter(tokenize(text))
    return [word for word, _ in counts.most_common(limit)]


def compact(text: str, max_chars: int = 900) -> str:
    """Collapse whitespace and cap length for context packing."""
    cleaned = re.sub(r"\s+", " ", text).strip()
    if len(cleaned) <= max_chars:
        return cleaned
    return cleaned[:max_chars].rsplit(" ", 1)[0] + " ..."


def reciprocal_rank_fusion(rankings: Iterable[list[str]], k: int = 60) -> dict[str, float]:
    """Fuse multiple ranked ID lists into a single score map."""
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, doc_id in enumerate(ranking, start=1):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank)
    return scores
