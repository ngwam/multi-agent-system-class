"""End-to-end orchestration of every step in the architecture."""

from __future__ import annotations

import json
import re
from pathlib import Path

from .agents import build_agent_graph
from .config import Settings, get_settings
from .evaluation import EvaluationLoop
from .gateway import BudgetExceededError, LLMGateway
from .governance import Governance
from .observability import Tracer
from .rag import HybridRetriever, IndexNotBuiltError, Ingestor
from .schemas import (
    EvalRecord,
    EvalReport,
    Intent,
    PipelineResult,
    QueryRequest,
    SupportEnvelope,
)
from .security import EdgeSecurity, Guardrails
from .utils import elapsed_ms, now_ms

_DOMAIN_PATTERNS = [
    (
        "inventory_supply",
        re.compile(r"\b(stock|inventory|sku|sku-[a-z0-9]+|shipment|warehouse|replen\w*|reorder)\b", re.I),
    ),
    (
        "order_billing",
        re.compile(r"\b(invoice|invoices|billing|bill|payment|customer|order|orders|ord-\d+|inv-\d+)\b", re.I),
    ),
    (
        "finance_gl",
        re.compile(r"\b(ledger|gl-\d+|tax|close|finance|reconcil\w*)\b", re.I),
    ),
    (
        "config_workflow",
        re.compile(r"\b(approval|approve|workflow|config\w*|material master|schema)\b", re.I),
    ),
    ("p2p", re.compile(r"\b(vendor|purchase|supplier|p2p)\b", re.I)),
]


def infer_intent(message: str) -> tuple[Intent, str]:
    for domain, pattern in _DOMAIN_PATTERNS:
        if pattern.search(message):
            return Intent(domain), domain
    return Intent.GENERAL, "general"


class ERPPipeline:
    """Single entry point used by FastAPI, Streamlit and the CLI."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.settings.ensure_dirs()
        self.tracer = Tracer(self.settings)
        self.gateway = LLMGateway(self.settings)
        self.edge = EdgeSecurity(self.settings)
        self.guardrails = Guardrails()
        self.governance = Governance(self.settings)
        self.ingestor = Ingestor(self.settings)
        self.evaluation = EvaluationLoop(self.settings, self.gateway)
        self.graph = build_agent_graph(self.gateway, self.guardrails)
        self._retriever: HybridRetriever | None = None

    # ------------------------------------------------------------------
    @property
    def retriever(self) -> HybridRetriever:
        if self._retriever is None:
            try:
                self._retriever = HybridRetriever(self.settings)
            except IndexNotBuiltError:
                self.build_index()
                self._retriever = HybridRetriever(self.settings)
        return self._retriever

    def build_index(self) -> int:
        with self.tracer.span("system", "index", "rebuild hybrid index"):
            return self.ingestor.build()

    def indexed_chunks(self) -> int:
        return self.ingestor.chunk_count()

    def _finish(
        self,
        envelope: SupportEnvelope,
        answer: str,
        timings: dict[str, float],
        *,
        blocked: bool = False,
        block_reason: str | None = None,
        domain: str = "general",
        specialist: str = "general",
        governance_action: str = "allow",
        guardrail_action: str = "allow",
        citations: list[str] | None = None,
        context: str = "",
    ) -> PipelineResult:
        trace_id = envelope.trace_id
        decision = None
        try:
            record = self.evaluation.record(trace_id, envelope.message, answer, context)
            self.tracer.queue_eval(record)
            report: EvalReport = self.evaluation.run([record])
            decision = report.decision
            timings["eval_ms"] = 0.1
        except Exception as exc:  # evaluation must never break the request path
            self.tracer.event(trace_id, "step-10", "eval error", error=type(exc).__name__)

        return PipelineResult(
            trace_id=trace_id,
            answer=answer,
            citations=citations or [],
            domain=domain,
            specialist=specialist,
            blocked=blocked,
            block_reason=block_reason,
            governance_action=governance_action,
            guardrail_action=guardrail_action,
            evaluation_decision=decision,
            timings_ms={key: round(value, 3) for key, value in timings.items()},
            trace=self.tracer.for_trace(trace_id),
        )

    # ------------------------------------------------------------------
    def run(self, request: QueryRequest | SupportEnvelope | dict) -> PipelineResult:
        started = now_ms()
        timings: dict[str, float] = {}

        if isinstance(request, dict):
            request = QueryRequest.model_validate(request)
        if isinstance(request, QueryRequest):
            intent, domain = infer_intent(request.message)
            envelope = SupportEnvelope(
                channel=request.channel,
                tenant_id=request.tenant_id,
                user_id=request.user_id,
                role=request.role,
                region=request.region,
                intent=intent,
                domain=domain,
                message=request.message,
                metadata=request.metadata,
            )
        else:
            envelope = request

        trace_id = envelope.trace_id

        # Step 01 — channel normalization
        with self.tracer.span(trace_id, "step-01", "normalize channel envelope", channel=envelope.channel.value):
            timings["step_01_ms"] = elapsed_ms(started)

        # Step 02 — edge / LLM security
        step = now_ms()
        with self.tracer.span(trace_id, "step-02", "edge security screen", tenant=envelope.tenant_id):
            security = self.edge.screen(envelope)
        timings["step_02_ms"] = elapsed_ms(step)
        envelope.message = security.clean_message
        if security.blocked:
            return self._finish(
                envelope,
                f"Blocked by edge security: {security.block_reason}",
                timings,
                blocked=True,
                block_reason=security.block_reason,
                domain=envelope.domain,
                citations=[],
            )

        # Step 04 (input) — guardrails
        step = now_ms()
        with self.tracer.span(trace_id, "step-04", "input guardrails"):
            input_guard = self.guardrails.check_input(envelope.message, security.flags)
        timings["step_04_input_ms"] = elapsed_ms(step)
        if input_guard.action == "block":
            return self._finish(
                envelope,
                "Blocked by input guardrails: " + "; ".join(input_guard.reasons),
                timings,
                blocked=True,
                block_reason="; ".join(input_guard.reasons),
                domain=envelope.domain,
                guardrail_action="block",
            )

        # Step 05 — governance
        step = now_ms()
        with self.tracer.span(trace_id, "step-05", "governance policy check", role=envelope.role):
            governance = self.governance.decide(envelope, security)
        timings["step_05_ms"] = elapsed_ms(step)

        # Step 07 — hybrid RAG
        step = now_ms()
        with self.tracer.span(trace_id, "step-07", "hybrid RAG retrieval", domain=envelope.domain):
            retrieval = self.retriever.retrieve(envelope.message)
        timings["step_07_ms"] = elapsed_ms(step)
        self.tracer.event(
            trace_id,
            "step-07",
            "hybrid hits",
            dense=str(round(retrieval.hits[0].dense_score, 4)) if retrieval.hits else "none",
            bm25=str(round(retrieval.hits[0].bm25_score, 4)) if retrieval.hits else "none",
        )

        # Steps 03 + 08 + 09 + 04(output) via the compiled LangGraph
        step = now_ms()
        with self.tracer.span(trace_id, "step-08", "agent mesh invoke"):
            try:
                final = self.graph.invoke(
                    {
                        "trace_id": trace_id,
                        "question": envelope.message,
                        "context": retrieval.context,
                        "citations": retrieval.citations,
                        "domain": envelope.domain,
                        "tenant_id": envelope.tenant_id,
                        "route": "",
                        "specialist": "",
                        "tool_output": "",
                        "draft": "",
                        "retry_count": 0,
                        "governance_action": governance.action,
                        "governance_reasons": governance.reasons,
                        "guardrail_action": "allow",
                        "guardrail_reasons": [],
                    }
                )
            except BudgetExceededError as exc:
                final = {
                    "final_answer": f"Request rejected by LLM gateway budget: {exc}",
                    "blocked": True,
                    "block_reason": str(exc),
                    "guardrail_action": "block",
                    "specialist": "",
                }
        timings["step_08_ms"] = elapsed_ms(step)

        answer = str(final.get("final_answer") or final.get("draft") or "No answer produced.")
        if final.get("citations"):
            citations = list(final["citations"])
        else:
            citations = retrieval.citations
        if citations and "[S" not in answer:
            answer += "\n\nSources: " + ", ".join(f"[{i}]" for i in range(1, len(citations) + 1))

        result = self._finish(
            envelope,
            answer,
            timings,
            blocked=bool(final.get("blocked")),
            block_reason=final.get("block_reason"),
            domain=envelope.domain,
            specialist=str(final.get("specialist") or ""),
            governance_action=governance.action,
            guardrail_action=str(final.get("guardrail_action", "allow")),
            citations=citations,
            context=retrieval.context,
        )
        timings["total_ms"] = elapsed_ms(started)
        result.timings_ms["total_ms"] = round(timings["total_ms"], 3)
        return result

    # ------------------------------------------------------------------
    def recent_eval_records(self, limit: int = 20) -> list[EvalRecord]:
        path: Path = self.settings.data_dir / "eval_queue.jsonl"
        if not path.exists():
            return []
        lines = path.read_text(encoding="utf-8").splitlines()[-limit:]
        records: list[EvalRecord] = []
        for line in lines:
            try:
                records.append(EvalRecord.model_validate(json.loads(line)))
            except Exception:
                continue
        return records

    def evaluate(self) -> EvalReport:
        return self.evaluation.run(self.recent_eval_records())
