"""Step 08 — supervisor router and five ERP specialist agents."""

from __future__ import annotations

import re

from .tools import (
    erp_execute_read,
    erp_gl_account,
    erp_inventory_levels,
    erp_invoice_status,
    erp_order_lookup,
    erp_schema_lookup,
    erp_write_action,
)

SPECIALISTS = (
    "order_billing",
    "inventory_supply",
    "finance_gl",
    "config_workflow",
    "erp_executor",
)

_ROUTE_PATTERNS = [
    ("inventory_supply", re.compile(r"\b(stock|inventory|sku|shipment|warehouse|replen\w*|reorder)\b", re.I)),
    ("order_billing", re.compile(r"\b(invoice|invoices|billing|bill|payment|customer|order|orders|ord-\d+|inv-\d+)\b", re.I)),
    ("finance_gl", re.compile(r"\b(ledger|gl-\d+|tax|close|finance|reconcil\w*)\b", re.I)),
    ("config_workflow", re.compile(r"\b(approval|approve|workflow|config\w*|material master|schema)\b", re.I)),
]


def supervisor(state: dict) -> dict:
    """Deterministic low-latency router; swap for the gateway model if desired."""
    question = str(state.get("question", ""))
    domain = state.get("domain", "general")

    route = next(
        (name for name, pattern in _ROUTE_PATTERNS if pattern.search(question)),
        None,
    )
    if route is None and domain in {
        "finance_gl", "p2p", "inventory_supply", "order_billing", "config_workflow"
    }:
        route = {
            "finance_gl": "finance_gl",
            "inventory_supply": "inventory_supply",
            "order_billing": "order_billing",
            "config_workflow": "config_workflow",
            "p2p": "erp_executor",
        }[domain]
    route = route or "erp_executor"
    return {"route": route, "specialist": route}


def _first(pattern: str, text: str) -> str:
    match = re.search(pattern, text, re.IGNORECASE)
    return match.group(0) if match else ""


def make_specialist(name: str):
    """Build a LangGraph node for one ERP specialist."""

    def node(state: dict) -> dict:
        question = state.get("question", "")
        tenant = state.get("tenant_id", "acme")

        if name == "order_billing":
            invoice_id = _first(r"INV-\d+", question)
            order_id = _first(r"ORD-\d+", question)
            if invoice_id:
                output = erp_invoice_status.invoke({"invoice_id": invoice_id, "tenant_id": tenant})
            elif order_id:
                output = erp_order_lookup.invoke({"order_id": order_id, "tenant_id": tenant})
            else:
                output = erp_execute_read.invoke(
                    {"query": f"SELECT * FROM billing WHERE {question}", "tenant_id": tenant}
                )
        elif name == "inventory_supply":
            sku = _first(r"SKU-[A-Z0-9]+", question)
            output = erp_inventory_levels.invoke({"sku": sku or "SKU-A100", "tenant_id": tenant})
        elif name == "finance_gl":
            account = _first(r"GL-\d+", question)
            output = erp_gl_account.invoke({"account": account or "GL-4000", "tenant_id": tenant})
        elif name == "config_workflow":
            output = erp_schema_lookup.invoke({"domain": state.get("domain", "mdg")})
        else:
            if any(verb in question.lower() for verb in ("approve", "create", "post", "modify")):
                output = erp_write_action.invoke(
                    {"action": "requested", "payload": question, "tenant_id": tenant}
                )
            else:
                output = erp_execute_read.invoke({"query": question, "tenant_id": tenant})

        return {"route": name, "specialist": name, "tool_output": str(output)}

    node.__name__ = name
    node.__qualname__ = name
    return node
