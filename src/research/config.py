"""Central configuration for the ERP multi-agent agentic RAG service."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Load settings from environment variables or a local ``.env`` file."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "ERP Multi-Agent Agentic RAG"
    environment: str = "dev"
    log_level: str = "INFO"

    # Storage paths
    data_dir: Path = PROJECT_ROOT / "data"
    pdf_path: Path = PROJECT_ROOT / "data" / "erp_application_manual.pdf"
    chroma_dir: Path = PROJECT_ROOT / "data" / "chroma"
    collection_name: str = "erp_knowledge_base"

    # Retrieval (Step 07)
    chunk_size: int = 900
    chunk_overlap: int = 120
    top_k: int = 12
    rerank_top_n: int = 4
    embedding_dim: int = 384

    # LLM gateway (Step 03) — offline by default
    use_live_llm: bool = False
    llm_provider: Literal["offline", "openai", "groq"] = "offline"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    openai_router_model: str = "gpt-4o-mini"
    openai_base_url: str | None = None
    groq_api_key: str | None = None
    groq_model: str = "llama-3.3-70b-versatile"
    groq_router_model: str = "llama-3.1-8b-instant"
    cache_maxsize: int = 512
    cache_ttl_seconds: int = 600
    request_token_budget: int = 8000
    global_token_budget: int = 2_000_000

    # Security / guardrails / governance (Steps 02, 04, 05)
    allowed_tenants: str = "acme,globex,initech"
    rate_limit_per_minute: int = 60
    hitl_risk_threshold: float = 0.75
    high_risk_domains: str = "finance_gl,p2p"

    # Observability (Step 06)
    enable_logfire: bool = False
    logfire_token: str | None = None
    logfire_service_name: str = "erp-agentic-rag"

    # Evaluation (Step 10)
    enable_deepeval: bool = False
    eval_auto_promote: bool = True

    # Servers
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    ui_port: int = 8501

    @property
    def active_llm_key(self) -> str | None:
        if self.llm_provider == "groq":
            return self.groq_api_key
        if self.llm_provider == "openai":
            return self.openai_api_key
        return None

    @property
    def live_llm_enabled(self) -> bool:
        """Live models are used only when explicitly enabled with a provider key."""
        return bool(self.use_live_llm and self.active_llm_key)

    @property
    def tenants(self) -> set[str]:
        return {t.strip() for t in self.allowed_tenants.split(",") if t.strip()}

    @property
    def high_risk(self) -> set[str]:
        return {d.strip() for d in self.high_risk_domains.split(",") if d.strip()}

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.chroma_dir.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
