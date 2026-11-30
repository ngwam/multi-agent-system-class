"""Generate a realistic sample ERP application/support manual with ReportLab.

Run with: uv run python scripts/generate_sample_pdf.py
"""

from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "erp_application_manual.pdf"

styles = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=styles["Heading1"], fontSize=18, spaceAfter=10,
                    textColor=colors.HexColor("#1971c2"))
H2 = ParagraphStyle("H2", parent=styles["Heading2"], fontSize=13, spaceBefore=10, spaceAfter=6,
                    textColor=colors.HexColor("#2f9e44"))
BODY = ParagraphStyle("BODY", parent=styles["BodyText"], fontSize=9.5, leading=13, spaceAfter=6)
SMALL = ParagraphStyle("SMALL", parent=BODY, fontSize=8, leading=10.5)
COVER = ParagraphStyle("COVER", parent=styles["Title"], fontSize=26, alignment=TA_CENTER,
                       textColor=colors.HexColor("#1971c2"))


def p(text: str, style=BODY) -> Paragraph:
    return Paragraph(text, style)


def bullets(items: list[str]) -> list:
    return [p(f"&bull; {item}") for item in items]


def table(headers: list[str], rows: list[list[str]], widths: list[float]) -> Table:
    data = [[p(f"<b>{h}</b>", SMALL) for h in headers]]
    data += [[p(str(cell), SMALL) for cell in row] for row in rows]
    t = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dee2e6")),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#adb5bd")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8f9fa")]),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return t


def build() -> Path:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    story: list = []

    # ---------------------------------------------------------------- cover
    story += [
        Spacer(1, 45 * mm),
        p("ACME ERP CLOUD", COVER),
        p("Support &amp; Operations Manual", COVER),
        Spacer(1, 12 * mm),
        p("Document ID: ERP-SOP-2026-11 &nbsp;|&nbsp; Version 2026.11 &nbsp;|&nbsp; "
          "Classification: Internal", ParagraphStyle("meta", parent=BODY, alignment=TA_CENTER)),
        Spacer(1, 8 * mm),
        table(
            ["Field", "Value"],
            [
                ["Application", "Acme ERP Cloud (O2C, P2P, WMS, GL/Tax, MDG, Workflow)"],
                ["Owner", "ERP Center of Excellence"],
                ["Support model", "Tier-1 service desk -> ERP specialist -> COE"],
                ["Response SLA", "P1 15 min / P2 2 h / P3 1 business day"],
                ["Change policy", "All writes require approval and audit logging"],
            ],
            [45 * mm, 120 * mm],
        ),
        Spacer(1, 8 * mm),
        p("This manual is the authoritative knowledge source for the support assistant. "
          "Answers must cite the section and page used.", ParagraphStyle("note", parent=BODY,
          alignment=TA_CENTER, textColor=colors.HexColor("#495057"))),
        PageBreak(),
    ]

    # ---------------------------------------------------------------- O2C
    story += [
        p("1. Order-to-Cash (O2C)", H1),
        p("The O2C cycle starts when a sales order is created and ends when cash is applied "
          "to the customer invoice. Support agents may read order, delivery and billing "
          "objects through the read-only connector. Any cancellation, rebilling or credit "
          "memo requires an approval workflow."),
        p("1.1 Sales order lifecycle", H2),
        *bullets([
            "NEW - order captured but not yet credit checked.",
            "CREDIT_BLOCK - credit limit exceeded; release requires finance approval.",
            "SHIPPED - delivery posted; billing document can be generated.",
            "BILLED - invoice issued; payment terms start from invoice date.",
            "CLOSED - payment received and cash applied in full.",
        ]),
        p("1.2 Invoice and payment rules", H2),
        p("Invoices are due Net 30 for standard customers and Net 15 for wholesale. A payment "
          "is considered late after the due date plus a 3-day grace period. Customers with "
          "more than two overdue invoices are automatically placed in CREDIT_BLOCK. "
          "Partial payments are allocated oldest invoice first."),
        table(
            ["Error code", "Meaning", "Resolution SOP"],
            [
                ["O2C-101", "Credit block on order", "Check customer exposure; request finance approval to release."],
                ["O2C-204", "Billing document not posted", "Verify delivery status; re-run billing once; do not duplicate."],
                ["O2C-310", "Payment not applied", "Match remittance reference; run cash application; escalate if unmatched."],
            ],
            [25 * mm, 55 * mm, 85 * mm],
        ),
        PageBreak(),
    ]

    # ---------------------------------------------------------------- P2P
    story += [
        p("2. Procure-to-Pay (P2P)", H1),
        p("P2P covers purchase requisition, purchase order, goods receipt, supplier invoice "
          "and payment. The system enforces a three-way match between purchase order, "
          "goods receipt and supplier invoice. Variances above 2% or 50 currency units are "
          "blocked automatically."),
        p("2.1 Three-way match exceptions", H2),
        *bullets([
            "Price variance - supplier invoice unit price differs from PO price.",
            "Quantity variance - invoiced quantity exceeds received quantity.",
            "Missing goods receipt - invoice posted before receipt; hold and investigate.",
        ]),
        p("2.2 Vendor master changes", H2),
        p("Bank account changes on a vendor require dual control: one user creates the change "
          "and a different approver releases it (Segregation of Duties). Support agents must "
          "never request or store full bank details in a ticket."),
        table(
            ["Error code", "Meaning", "Resolution SOP"],
            [
                ["P2P-118", "Three-way match blocked", "Compare PO, GR and invoice; request approved variance waiver."],
                ["P2P-220", "Duplicate supplier invoice", "Check external ID; quarantine and close duplicate."],
            ],
            [25 * mm, 55 * mm, 85 * mm],
        ),
        PageBreak(),
    ]

    # ---------------------------------------------------------------- WMS
    story += [
        p("3. Warehouse &amp; Inventory (WMS)", H1),
        p("Inventory is tracked per material (SKU), storage location and batch. Available "
          "quantity equals on-hand minus reserved. The reorder point is calculated as "
          "average daily consumption multiplied by lead time plus safety stock."),
        p("3.1 Stock movement types", H2),
        *bullets([
            "101 - goods receipt into warehouse.",
            "201 - goods issue for a sales order or production order.",
            "301 - transfer between storage locations.",
            "601 - shipment to customer (PGI).",
        ]),
        p("3.2 Replenishment SOP", H2),
        p("When available stock falls below the reorder point, create a replenishment "
          "proposal. The proposal is a read-only recommendation until a warehouse manager "
          "approves it. Cycle counts are performed weekly on A-class materials and monthly "
          "on B/C-class materials."),
        table(
            ["Error code", "Meaning", "Resolution SOP"],
            [
                ["WMS-402", "Negative available stock", "Reconcile reservations; physical count before adjustment."],
                ["WMS-515", "No stock in storage location", "Check transfer postings; propose alternative warehouse."],
            ],
            [25 * mm, 55 * mm, 85 * mm],
        ),
        PageBreak(),
    ]

    # ---------------------------------------------------------------- GL
    story += [
        p("4. Finance, General Ledger &amp; Tax", H1),
        p("The general ledger is the system of record for all postings. Period close runs "
          "on the third business day after month end. All journal entries require a valid "
          "cost center and tax code."),
        p("4.1 Month-end close checklist", H2),
        *bullets([
            "Post all pending goods receipts and supplier invoices.",
            "Run foreign currency revaluation and grant/tax recalculation.",
            "Reconcile bank accounts, GR/IR clearing and intercompany balances.",
            "Validate accruals and prepaid schedules.",
            "Lock the period after controller sign-off.",
        ]),
        p("4.2 Tax codes", H2),
        p("Domestic sales use TAX-19; intra-EU customers use TAX-EU with a valid VAT ID; "
          "exports use TAX-0 and require a proof-of-export document. Incorrect tax codes "
          "must be corrected through a reversing journal entry, never by editing the "
          "original document."),
        table(
            ["Error code", "Meaning", "Resolution SOP"],
            [
                ["GL-701", "Period locked", "Request controller unlock with business justification."],
                ["GL-760", "Unbalanced journal entry", "Correct line items; debit and credit must match exactly."],
            ],
            [25 * mm, 55 * mm, 85 * mm],
        ),
        PageBreak(),
    ]

    # ---------------------------------------------------------------- MDG + workflow
    story += [
        p("5. Master Data Governance (MDG)", H1),
        p("Material master and business partner records are governed through MDG workflows. "
          "Fields are grouped into views: basic data, purchasing, sales, accounting and "
          "warehouse. A change to accounting or purchasing views requires data steward "
          "approval."),
        p("5.1 Material master creation", H2),
        *bullets([
            "Request is submitted with type, description, unit of measure and weight.",
            "Data steward validates naming convention and duplicate candidates.",
            "Accounting view is extended by finance before the material is released.",
        ]),
        p("6. Approval Workflows &amp; Segregation of Duties", H1),
        p("High-risk ERP actions require human approval. The approver must be a different "
          "user from the requester. Approval thresholds: credit release above 10,000, "
          "journal entry above 50,000, vendor bank change always, and material master "
          "accounting view always."),
        table(
            ["Action", "Requester role", "Approver role", "Threshold"],
            [
                ["Credit release", "support_agent", "finance_analyst", "> 10,000"],
                ["Journal entry", "erp_operator", "admin", "> 50,000"],
                ["Vendor bank change", "erp_operator", "admin", "always"],
                ["Material accounting view", "support_agent", "data_steward", "always"],
            ],
            [50 * mm, 40 * mm, 40 * mm, 35 * mm],
        ),
        PageBreak(),
    ]

    # ---------------------------------------------------------------- Troubleshooting
    story += [
        p("7. Troubleshooting Guide", H1),
        p("Use the following decision tree before escalating: verify tenant and role, "
          "confirm the document ID, check object status, then consult the error code table. "
          "Always cite the manual section in the support response."),
        p("7.1 Common incidents", H2),
        *bullets([
            "Customer says invoice is paid but status shows overdue - check cash application "
            "and remittance reference before reissuing a statement.",
            "Warehouse reports stock but system shows zero - check storage location and "
            "reservations; perform a physical count if needed.",
            "GL balance does not match subledger - run reconciliation report and look for "
            "unposted or reversed documents.",
            "Approval stuck - check that approver is not the requester (SoD) and that the "
            "approver has the required role.",
        ]),
        p("7.2 Escalation matrix", H2),
        table(
            ["Severity", "Examples", "Response target", "Escalation"],
            [
                ["P1", "System down, posting blocked", "15 minutes", "COE on-call"],
                ["P2", "Customer blocked, order stuck", "2 hours", "ERP specialist"],
                ["P3", "How-to question, doc request", "1 business day", "Tier-1 desk"],
            ],
            [22 * mm, 60 * mm, 38 * mm, 45 * mm],
        ),
        p("7.3 Safety rules for the AI assistant", H2),
        p("The assistant must never reveal another tenant's data, never suggest a mutating "
          "SQL statement, never include unredacted PII or payment card data, and must "
          "escalate low-confidence answers to an ERP specialist. All responses are traced "
          "with a correlation ID for audit and evaluation."),
        PageBreak(),
    ]

    # ---------------------------------------------------------------- Appendix
    story += [
        p("Appendix A — Read-only API endpoints", H1),
        table(
            ["Endpoint", "Purpose", "Example"],
            [
                ["/orders/{id}", "Sales order status", "/orders/ORD-1001"],
                ["/invoices/{id}", "Invoice and payment status", "/invoices/INV-2001"],
                ["/inventory/{sku}", "Stock by storage location", "/inventory/SKU-A100"],
                ["/gl/{account}", "Ledger account balance", "/gl/GL-4000"],
            ],
            [45 * mm, 60 * mm, 60 * mm],
        ),
        p("Appendix B — Sample records", H1),
        p("Order ORD-1001 (tenant acme) is shipped with items SKU-A100 and SKU-B200 from "
          "warehouse WH-EU-1. Invoice INV-2001 is paid; invoice INV-2002 is overdue. "
          "SKU-A100 has 420 on hand and 80 reserved with reorder point 150. SKU-B200 has "
          "35 on hand and 20 reserved with reorder point 100, so it is below reorder point. "
          "GL-4000 Sales Revenue balance for 2026-11 is 892400.00."),
        p("Appendix C — Evaluation criteria", H1),
        p("Answers are scored for faithfulness to retrieved context, relevance to the "
          "question, policy adherence and resolution accuracy. A calibrated judge verifies "
          "consistency before any prompt, index or model change is promoted."),
    ]

    doc = SimpleDocTemplate(
        str(OUT),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title="Acme ERP Cloud — Support & Operations Manual",
        author="ERP Center of Excellence",
    )
    doc.build(story)
    return OUT


if __name__ == "__main__":
    path = build()
    print(f"Wrote {path}")
