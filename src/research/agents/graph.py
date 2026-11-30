"""Step 08 — compiled LangGraph multi-agent mesh with governance/guardrail gates."""

from __future__ import annotations

from typing import Any

from langgraph.graph import END, StateGraph

from ..gateway import LLMGateway
from ..security import Guardrails
from .specialists import SPECIALISTS, make_specialist, supervisor
from .state import AgentState


def compose_answer(state: AgentState, gateway: LLMGateway) -> dict:
    context = str(state.get("context", ""))[:4000]
    question = str(state.get("question", ""))
    prompt = gateway.build_prompt(
        question,
        context,
        str(state.get("specialist", "erp_executor")),
        str(state.get("tool_output", "")),
    )
    if int(state.get("retry_count", 0)) > 0:
        prompt += (
            "\n\nRETRY: the previous answer was not sufficiently grounded. "
            "Use only the most relevant cited evidence and be concise."
        )
    response = gateway.complete(prompt, context=context, question=question)
    return {"draft": response.text}


def governance_gate(state: AgentState) -> dict:
    action = state.get("governance_action", "allow")
    if action == "block":
        return {
            "blocked": True,
            "final_answer": "Blocked by AI governance policy. No ERP action was taken.",
            "block_reason": "; ".join(state.get("governance_reasons", ["policy block"])),
        }
    if action == "hitl":
        return {
            "blocked": True,
            "final_answer": (
                "Human-in-the-loop approval is required before this ERP action can proceed. "
                "The request has been queued for an authorized approver."
            ),
            "block_reason": "; ".join(state.get("governance_reasons", ["HITL required"])),
        }
    return {}


def human_review_node(state: AgentState) -> dict:
    return {
        "blocked": True,
        "final_answer": (
            "Queued for human approval (SoD). A reviewer must confirm before any ERP write."
        ),
        "block_reason": "; ".join(state.get("governance_reasons", ["HITL required"])),
    }


def guardrail_check(state: AgentState, guardrails: Guardrails) -> dict:
    if state.get("blocked"):
        return {"guardrail_action": "block", "guardrail_reasons": ["governance gate blocked"]}
    result = guardrails.check_output(
        str(state.get("draft", "")),
        str(state.get("context", "")),
        str(state.get("question", "")),
    )
    retries = int(state.get("retry_count", 0))
    update: dict = {
        "guardrail_action": result.action,
        "guardrail_reasons": result.reasons,
        "messages": [],
    }
    if result.action == "retry":
        update["retry_count"] = retries + 1
        if retries + 1 >= 2:
            update["final_answer"] = (
                str(state.get("draft", ""))
                + "\n\n> note: low confidence after retry — verify with an ERP specialist."
            )
    else:
        update["final_answer"] = state.get("draft", "")
    return update


def gate_route(state: AgentState) -> str:
    action = state.get("governance_action", "allow")
    if action == "hitl":
        return "human_review"
    return "guardrail_check"


def after_guardrail(state: AgentState) -> str:
    if state.get("blocked"):
        return END
    if state.get("guardrail_action") == "retry" and int(state.get("retry_count", 0)) < 2:
        return str(state.get("route", "erp_executor"))
    return END


def build_agent_graph(gateway: LLMGateway, guardrails: Guardrails) -> Any:
    """Compile the supervisor + specialist mesh."""
    builder = StateGraph(AgentState)
    builder.add_node("supervisor", supervisor)
    for name in SPECIALISTS:
        builder.add_node(name, make_specialist(name))
    builder.add_node("compose", lambda state: compose_answer(state, gateway))
    builder.add_node("governance_gate", governance_gate)
    builder.add_node("human_review", human_review_node)
    builder.add_node("guardrail_check", lambda state: guardrail_check(state, guardrails))

    builder.set_entry_point("supervisor")
    builder.add_conditional_edges(
        "supervisor", lambda state: state["route"], {name: name for name in SPECIALISTS}
    )
    for name in SPECIALISTS:
        builder.add_edge(name, "compose")
    builder.add_edge("compose", "governance_gate")
    builder.add_conditional_edges(
        "governance_gate",
        gate_route,
        {
            "human_review": "human_review",
            "guardrail_check": "guardrail_check",
        },
    )
    builder.add_edge("human_review", "guardrail_check")
    builder.add_conditional_edges(
        "guardrail_check",
        after_guardrail,
        {**{name: name for name in SPECIALISTS}, END: END},
    )
    return builder.compile()
