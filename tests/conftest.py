"""Shared fixtures: ensure the sample PDF and hybrid index exist once per session."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session", autouse=True)
def prepared_index():
    from research.config import get_settings
    from research.rag import Ingestor

    settings = get_settings()
    if not settings.pdf_path.exists():
        sys.path.insert(0, str(ROOT / "scripts"))
        from generate_sample_pdf import build as build_pdf

        build_pdf()
    ingestor = Ingestor(settings)
    if ingestor.chunk_count() == 0:
        ingestor.build()
    return ingestor.chunk_count()
