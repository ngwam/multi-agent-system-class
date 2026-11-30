"""Step 05 — AI governance layer (policy-as-code, RBAC/SoD, audit, HITL)."""

from __future__ import annotations

import json
from pathlib import Path

from ..config import Settings, get_settings
from ..schemas import GovernanceDecision, SecurityResult, SupportEnvelope
from ..utils import elapsed_ms, now_ms

_ALLOWED_REGIONS = {"eu-central", "eu-west", "us-east", "ap-southeast"}

_ROLE_PERMISSIONS: dict[str, set[str]] = {
    "support_agent": {"general", "order_billing", "inventory_supply", "config_workflow"},
    "finance_analyst": {"general", "finance_gl", "order_billing", "p2p"},
    "erp_operator": {
        "general", "order_billing", "inventory_supply", "finance_gl", "p2p", "config_workflow"
    },
    "admin": {
        "general", "order_billing", "inventory_supply", "finance_gl", "p2p", "config_workflow"
    },
}

_WRITE_VERBS = ("approve", "post ", "create ", "modify ", "cancel ", "delete ", "reissue ")


class Governance:
    """Decides allow / HITL / block and writes an immutable audit trail."""

    POLICY_VERSION = "policy-v1"

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.audit_path: Path = self.settings.data_dir / "governance_audit.jsonl"

    def _audit(self, record: dict) -> None:
        self.settings.ensure_dirs()
        with self.audit_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    def decide(
        self,
        envelope: SupportEnvelope,
        security: SecurityResult,
        tool_actions: list[str] | None = None,
    ) -> GovernanceDecision:
        started = now_ms()
        reasons: list[str] = []
        role = envelope.role
        domain = envelope.domain
        allowed_domains = _ROLE_PERMISSIONS.get(role, _ROLE_PERMISSIONS["support_agent"])

        if domain not in allowed_domains:
            reasons.append(f"role '{role}' lacks permission for domain '{domain}'")
        if envelope.region not in _ALLOWED_REGIONS:
            reasons.append(f"data residency violation for region '{envelope.region}'")
        if security.risk_score >= self.settings.hitl_risk_threshold:
            reasons.append(
                f"risk score {security.risk_score} >= HITL threshold "
                f"{self.settings.hitl_risk_threshold}"
            )

        actions = tool_actions or []
        write_requested = any(verb in " ".join(actions).lower() for verb in _WRITE_VERBS)
        if write_requested:
            reasons.append("ERP mutation requested -> Separation of Duties approval required")
        if domain in self.settings.high_risk:
            reasons.append(f"domain '{domain}' is high-risk policy zone")

        if any("lacks permission" in reason or "residency violation" in reason for reason in reasons):
            action = "block"
        elif reasons:
            action = "hitl"
        else:
            action = "allow"
            reasons = ["policy checks passed"]

        required_role = "admin" if action == "hitl" else None
        approver = "human-approver" if action == "hitl" else None

        decision = GovernanceDecision(
            action=action,
            reasons=reasons,
            required_role=required_role,
            approver=approver,
            policy_version=self.POLICY_VERSION,
            latency_ms=elapsed_ms(started),
        )
        self._audit(
            {
                "audit_id": decision.audit_id,
                "trace_id": envelope.trace_id,
                "tenant_id": envelope.tenant_id,
                "role": role,
                "domain": domain,
                "region": envelope.region,
                "risk_score": security.risk_score,
                "write_requested": write_requested,
                "action": action,
                "reasons": reasons,
                "policy_version": self.POLICY_VERSION,
            }
        )
        return decision
