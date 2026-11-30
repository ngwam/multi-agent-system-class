"""LangGraph state contract for the multi-agent mesh (Step 08)."""

from __future__ import annotations

from typing import Annotated, Any

from langgraph.graph.message import add_messages
from typing_extensions import TypedDict


class AgentState(TypedDict, total=False):
    messages: Annotated[list[Any], add_messages]
    trace_id: str
    question: str
    context: str
    citations: list[str]
    route: str
    specialist: str
    domain: str
    tenant_id: str
    tool_output: str
    draft: str
    retry_count: int
    governance_action: str
    governance_reasons: list[str]
    guardrail_action: str
    guardrail_reasons: list[str]
    final_answer: str
    blocked: bool
    block_reason: str
