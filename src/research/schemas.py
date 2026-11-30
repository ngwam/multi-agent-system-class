"""Pydantic contracts shared by every step of the architecture."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class Channel(str, Enum):
    TICKET = "ticket"
    CHAT = "chat"
    VOICE = "voice"
    WEBHOOK = "webhook"
    EMAIL = "email"
    ERP_UI = "erp_ui"


class Intent(str, Enum):
    ORDER_BILLING = "order_billing"
    INVENTORY_SUPPLY = "inventory_supply"
    FINANCE_GL = "finance_gl"
    CONFIG_WORKFLOW = "config_workflow"
    ERP_TOOL = "erp_tool"
    GENERAL = "general"


# ---------------------------------------------------------------------------
# Step 01 — normalized channel envelope
# ---------------------------------------------------------------------------
class SupportEnvelope(BaseModel):
    trace_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:16])
    channel: Channel = Channel.CHAT
    tenant_id: str = "acme"
    user_id: str = "support_user"
    role: str = "support_agent"
    region: str = "eu-central"
    intent: Intent = Intent.GENERAL
    domain: str = "general"
    message: str
    received_at: str = Field(default_factory=_utc_now)
    metadata: dict[str, Any] = Field(default_factory=dict)


class QueryRequest(BaseModel):
    """Public FastAPI request body (Step 01 input)."""

    message: str
    channel: Channel = Channel.CHAT
    tenant_id: str = "acme"
    user_id: str = "support_user"
    role: str = "support_agent"
    region: str = "eu-central"
    metadata: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Step 02 — edge / LLM security
# ---------------------------------------------------------------------------
class SecurityResult(BaseModel):
    clean_message: str
    pii_redacted: bool = False
    injection_detected: bool = False
    rate_limited: bool = False
    tenant_valid: bool = True
    intent_valid: bool = True
    risk_score: float = 0.0
    flags: list[str] = Field(default_factory=list)
    blocked: bool = False
    block_reason: str | None = None
    latency_ms: float = 0.0


# ---------------------------------------------------------------------------
# Step 03 — LLM gateway
# ---------------------------------------------------------------------------
class LLMResponse(BaseModel):
    text: str
    model: str
    cached: bool = False
    fallback_used: bool = False
    latency_ms: float = 0.0
    tokens_est: int = 0
    cost_est_usd: float = 0.0


# ---------------------------------------------------------------------------
# Step 04 — guardrails
# ---------------------------------------------------------------------------
class GuardrailResult(BaseModel):
    stage: Literal["input", "output"]
    passed: bool
    reasons: list[str] = Field(default_factory=list)
    groundedness: float = 0.0
    sql_safe: bool = True
    pii_leak: bool = False
    action: Literal["allow", "retry", "block"] = "allow"
    latency_ms: float = 0.0


# ---------------------------------------------------------------------------
# Step 05 — governance
# ---------------------------------------------------------------------------
class GovernanceDecision(BaseModel):
    action: Literal["allow", "hitl", "block"]
    reasons: list[str] = Field(default_factory=list)
    required_role: str | None = None
    approver: str | None = None
    audit_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    policy_version: str = "policy-v1"
    latency_ms: float = 0.0


# ---------------------------------------------------------------------------
# Step 07 — hybrid RAG
# ---------------------------------------------------------------------------
class RetrievalHit(BaseModel):
    doc_id: str
    source: str
    page: int
    section: str
    text: str
    dense_score: float = 0.0
    bm25_score: float = 0.0
    fused_score: float = 0.0
    rerank_score: float = 0.0


class RetrievalResult(BaseModel):
    query: str
    normalized_query: str
    context: str
    hits: list[RetrievalHit] = Field(default_factory=list)
    citations: list[str] = Field(default_factory=list)
    latency_ms: float = 0.0
    from_cache: bool = False


# ---------------------------------------------------------------------------
# Step 06 — observability
# ---------------------------------------------------------------------------
class TraceEvent(BaseModel):
    trace_id: str
    step: str
    name: str
    duration_ms: float = 0.0
    attributes: dict[str, Any] = Field(default_factory=dict)
    timestamp: str = Field(default_factory=_utc_now)


# ---------------------------------------------------------------------------
# Step 10 — evaluation
# ---------------------------------------------------------------------------
class EvalScores(BaseModel):
    faithfulness: float = 0.0
    relevance: float = 0.0
    policy_adherence: float = 0.0
    resolution_accuracy: float = 0.0
    judge_confidence: float = 0.0


class EvalRecord(BaseModel):
    trace_id: str
    question: str
    answer: str
    context: str
    scores: EvalScores
    judge_model: str = "heuristic-judge-v1"
    created_at: str = Field(default_factory=_utc_now)


class EvalReport(BaseModel):
    trace_id: str
    records_evaluated: int
    average_score: float
    jev_consistent: bool
    deepeval_status: str
    decision: Literal["promote", "block", "review"]
    reasons: list[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=_utc_now)


# ---------------------------------------------------------------------------
# End-to-end result
# ---------------------------------------------------------------------------
class PipelineResult(BaseModel):
    trace_id: str
    answer: str
    citations: list[str] = Field(default_factory=list)
    domain: str = "general"
    specialist: str = "general"
    blocked: bool = False
    block_reason: str | None = None
    governance_action: str = "allow"
    guardrail_action: str = "allow"
    evaluation_decision: str | None = None
    timings_ms: dict[str, float] = Field(default_factory=dict)
    trace: list[TraceEvent] = Field(default_factory=list)
    created_at: str = Field(default_factory=_utc_now)


class HealthResponse(BaseModel):
    status: str
    app: str
    environment: str
    live_llm: bool
    indexed_chunks: int


class IngestResponse(BaseModel):
    chunks: int
    collection: str
    pdf_path: str
    rebuilt: bool
