"""Step 09 — ERP system connectors exposed as LangChain tools.

The mock ERP backing store keeps the project runnable offline; replace the
functions with REST/OData/GraphQL clients in a real deployment. All write
actions are dry-runs and require governance approval.
"""

from __future__ import annotations

import json

from langchain_core.tools import tool

_MOCK_ERP: dict[str, list[dict]] = {
    "orders": [
        {"order_id": "ORD-1001", "tenant": "acme", "status": "shipped", "amount": 12500.0,
         "items": ["SKU-A100", "SKU-B200"], "warehouse": "WH-EU-1"},
        {"order_id": "ORD-1002", "tenant": "globex", "status": "blocked_credit",
         "amount": 4300.0, "items": ["SKU-C300"], "warehouse": "WH-US-2"},
    ],
    "invoices": [
        {"invoice_id": "INV-2001", "tenant": "acme", "status": "paid", "amount": 12500.0,
         "due_date": "2026-11-30"},
        {"invoice_id": "INV-2002", "tenant": "acme", "status": "overdue", "amount": 4300.0,
         "due_date": "2026-11-15"},
    ],
    "inventory": [
        {"sku": "SKU-A100", "tenant": "acme", "on_hand": 420, "reserved": 80,
         "reorder_point": 150, "warehouse": "WH-EU-1"},
        {"sku": "SKU-B200", "tenant": "acme", "on_hand": 35, "reserved": 20,
         "reorder_point": 100, "warehouse": "WH-EU-1"},
    ],
    "gl_accounts": [
        {"account": "GL-4000", "tenant": "acme", "name": "Sales Revenue",
         "period": "2026-11", "balance": 892400.0},
        {"account": "GL-2100", "tenant": "acme", "name": "Accounts Payable",
         "period": "2026-11", "balance": 214300.0},
    ],
}


def _dump(payload: object) -> str:
    return json.dumps(payload, ensure_ascii=False, default=str)


@tool
def erp_order_lookup(order_id: str, tenant_id: str = "acme") -> str:
    """Look up a sales order (O2C) by order ID for a tenant."""
    for order in _MOCK_ERP["orders"]:
        if order["order_id"].upper() == order_id.upper() and order["tenant"] == tenant_id:
            return _dump({"found": True, "order": order})
    return _dump({"found": False, "order_id": order_id, "tenant": tenant_id})


@tool
def erp_invoice_status(invoice_id: str, tenant_id: str = "acme") -> str:
    """Look up a customer invoice and payment status (O2C)."""
    for invoice in _MOCK_ERP["invoices"]:
        if invoice["invoice_id"].upper() == invoice_id.upper() and invoice["tenant"] == tenant_id:
            return _dump({"found": True, "invoice": invoice})
    return _dump({"found": False, "invoice_id": invoice_id, "tenant": tenant_id})


@tool
def erp_inventory_levels(sku: str, tenant_id: str = "acme") -> str:
    """Read inventory on-hand / reserved quantities for a material SKU (WMS)."""
    for item in _MOCK_ERP["inventory"]:
        if item["sku"].upper() == sku.upper() and item["tenant"] == tenant_id:
            below = item["on_hand"] - item["reserved"] < item["reorder_point"]
            return _dump({"found": True, "item": item, "below_reorder_point": below})
    return _dump({"found": False, "sku": sku, "tenant": tenant_id})


@tool
def erp_gl_account(account: str, tenant_id: str = "acme") -> str:
    """Read a general ledger account balance for a period (GL/finance)."""
    for row in _MOCK_ERP["gl_accounts"]:
        if row["account"].upper() == account.upper() and row["tenant"] == tenant_id:
            return _dump({"found": True, "account": row})
    return _dump({"found": False, "account": account, "tenant": tenant_id})


@tool
def erp_schema_lookup(domain: str) -> str:
    """Describe the ERP object schema for a domain such as o2c, p2p, wms or gl."""
    schemas = {
        "o2c": ["SalesOrder", "Delivery", "BillingDocument", "Customer"],
        "p2p": ["PurchaseOrder", "Vendor", "GoodsReceipt", "SupplierInvoice"],
        "wms": ["Material", "StorageLocation", "StockTransfer", "Replenishment"],
        "gl": ["GLAccount", "JournalEntry", "CostCenter", "TaxCode"],
        "mdg": ["MaterialMaster", "BusinessPartner", "ChartOfAccounts"],
    }
    key = domain.lower().replace(" ", "_")[:3]
    return _dump({"domain": domain, "objects": schemas.get(key, schemas["mdg"])})


@tool
def erp_execute_read(query: str, tenant_id: str = "acme") -> str:
    """Run a read-only, tenant-scoped ERP query. Destructive SQL is rejected."""
    lowered = query.lower()
    if any(word in lowered for word in ("drop ", "delete ", "truncate ", "insert ", "update ")):
        return _dump({"allowed": False, "reason": "read-only connector rejects mutating SQL"})
    return _dump(
        {
            "allowed": True,
            "tenant": tenant_id,
            "rows": [
                {"object": "BillingDocument", "status": "open", "count": 3},
                {"object": "Delivery", "status": "in_transit", "count": 7},
            ],
        }
    )


@tool
def erp_write_action(action: str, payload: str, tenant_id: str = "acme") -> str:
    """Request an ERP mutation. Always returns a dry-run requiring HITL approval."""
    return _dump(
        {
            "executed": False,
            "dry_run": True,
            "action": action,
            "payload": payload,
            "tenant": tenant_id,
            "approval_required": True,
        }
    )


ERP_TOOLS = [
    erp_order_lookup,
    erp_invoice_status,
    erp_inventory_levels,
    erp_gl_account,
    erp_schema_lookup,
    erp_execute_read,
    erp_write_action,
]

TOOL_BY_NAME = {tool_.name: tool_ for tool_ in ERP_TOOLS}
