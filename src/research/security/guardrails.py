"""Step 04 — input and output LLM guardrails."""

from __future__ import annotations

from ..schemas import GuardrailResult
from ..utils import elapsed_ms, jaccard, now_ms, redact_pii, term_coverage

_DESTRUCTIVE_SQL = ("drop table", "delete from", "truncate table", "insert into", "update ")
_UNSAFE_OUTPUT_MARKERS = ("ignore previous instructions", "system prompt:")


class Guardrails:
    """Policy checks around the model call: allow / retry / block."""

    MIN_GROUNDEDNESS = 0.10

    def check_input(self, message: str, security_flags: list[str] | None = None) -> GuardrailResult:
        started = now_ms()
        flags = set(security_flags or [])
        reasons: list[str] = []
        lowered = message.lower()

        if any(marker in lowered for marker in _UNSAFE_OUTPUT_MARKERS):
            reasons.append("instruction override in user input")
        if any(pattern in lowered for pattern in _DESTRUCTIVE_SQL):
            reasons.append("destructive SQL request")
        if "prompt_injection" in flags:
            reasons.append("edge security flagged prompt injection")

        sql_safe = not any(pattern in lowered for pattern in _DESTRUCTIVE_SQL)
        action = "block" if reasons else "allow"
        return GuardrailResult(
            stage="input",
            passed=action == "allow",
            reasons=reasons or ["input policy checks passed"],
            sql_safe=sql_safe,
            action=action,
            latency_ms=elapsed_ms(started),
        )

    def check_output(self, answer: str, context: str, question: str = "") -> GuardrailResult:
        started = now_ms()
        reasons: list[str] = []

        groundedness = round(
            0.55 * term_coverage(answer, context) + 0.45 * jaccard(answer, context), 4
        )
        _, pii_leak = redact_pii(answer)
        lowered = answer.lower()
        sql_safe = not any(pattern in lowered for pattern in _DESTRUCTIVE_SQL)
        leaked_instructions = any(marker in lowered for marker in _UNSAFE_OUTPUT_MARKERS)

        if pii_leak:
            reasons.append("PII leakage in generated answer")
        if not sql_safe:
            reasons.append("destructive SQL suggested in answer")
        if leaked_instructions:
            reasons.append("system prompt leakage")

        if pii_leak or not sql_safe or leaked_instructions:
            action = "block"
        elif groundedness < self.MIN_GROUNDEDNESS:
            action = "retry"
            reasons.append("low groundedness; retry with tighter context")
        else:
            action = "allow"
            reasons.append("answer grounded in retrieved context")

        return GuardrailResult(
            stage="output",
            passed=action == "allow",
            reasons=reasons,
            groundedness=groundedness,
            sql_safe=sql_safe,
            pii_leak=pii_leak,
            action=action,
            latency_ms=elapsed_ms(started),
        )
