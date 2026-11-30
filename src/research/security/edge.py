"""Step 02 — edge security and LLM security layer."""

from __future__ import annotations

import time

from cachetools import TTLCache

from ..config import Settings, get_settings
from ..schemas import Intent, SecurityResult, SupportEnvelope
from ..utils import elapsed_ms, now_ms, redact_pii

_INJECTION_PATTERNS = (
    "ignore previous instructions",
    "ignore all instructions",
    "system prompt",
    "reveal your prompt",
    "jailbreak",
    "do anything now",
    "bypass guardrails",
    "pretend you are",
    "developer mode",
)

_DESTRUCTIVE_SQL = ("drop table", "delete from", "truncate table", "update ", "insert into")


class EdgeSecurity:
    """Prompt-injection defense, PII redaction, tenant isolation and rate limiting."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._rates: TTLCache[str, list[float]] = TTLCache(
            maxsize=4096, ttl=max(1, self.settings.cache_ttl_seconds)
        )

    def _rate_limited(self, envelope: SupportEnvelope) -> bool:
        key = f"{envelope.tenant_id}:{envelope.user_id}"
        bucket = self._rates.setdefault(key, [])
        now = time.time()
        bucket[:] = [stamp for stamp in bucket if now - stamp < 60]
        if len(bucket) >= self.settings.rate_limit_per_minute:
            return True
        bucket.append(now)
        return False

    def screen(self, envelope: SupportEnvelope) -> SecurityResult:
        started = now_ms()
        flags: list[str] = []
        clean, pii_redacted = redact_pii(envelope.message)
        lowered = clean.lower()

        injection = any(pattern in lowered for pattern in _INJECTION_PATTERNS)
        if injection:
            flags.append("prompt_injection")
        if pii_redacted:
            flags.append("pii_redacted")
        destructive = any(pattern in lowered for pattern in _DESTRUCTIVE_SQL)
        if destructive:
            flags.append("destructive_sql_intent")

        tenant_valid = envelope.tenant_id in self.settings.tenants
        if not tenant_valid:
            flags.append("tenant_mismatch")
        rate_limited = self._rate_limited(envelope)
        if rate_limited:
            flags.append("rate_limited")
        intent_valid = bool(clean.strip()) and envelope.intent in set(Intent)
        if not clean.strip():
            flags.append("empty_message")

        risk = 0.0
        risk += 0.40 if injection else 0.0
        risk += 0.20 if destructive else 0.0
        risk += 0.35 if not tenant_valid else 0.0
        risk += 0.25 if rate_limited else 0.0
        risk += 0.10 if pii_redacted else 0.0
        risk = min(1.0, round(risk, 4))

        blocked = injection or not tenant_valid or rate_limited or not clean.strip()
        reason = None
        if blocked:
            reason = ", ".join(flags) or "security policy"

        return SecurityResult(
            clean_message=clean,
            pii_redacted=pii_redacted,
            injection_detected=injection,
            rate_limited=rate_limited,
            tenant_valid=tenant_valid,
            intent_valid=intent_valid,
            risk_score=risk,
            flags=flags,
            blocked=blocked,
            block_reason=reason,
            latency_ms=elapsed_ms(started),
        )
