"""Step 10 — LLM-as-a-Judge, DeepEval, JEV verification and feedback loop."""

from __future__ import annotations

import json
from pathlib import Path

from ..config import Settings, get_settings
from ..gateway import LLMGateway
from ..schemas import EvalRecord, EvalReport, EvalScores
from ..utils import jaccard, redact_pii, term_coverage

_UNSAFE = ("drop table", "delete from", "ignore previous instructions", "system prompt:")


class EvaluationLoop:
    def __init__(self, settings: Settings | None = None, gateway: LLMGateway | None = None) -> None:
        self.settings = settings or get_settings()
        self.gateway = gateway
        self.feedback_path: Path = self.settings.data_dir / "feedback.jsonl"

    # ------------------------------------------------------------------
    def record(
        self, trace_id: str, question: str, answer: str, context: str
    ) -> EvalRecord:
        scores = self.llm_as_judge(question, answer, context)
        return EvalRecord(
            trace_id=trace_id,
            question=question,
            answer=answer,
            context=context[:4000],
            scores=scores,
            judge_model="gateway-judge-v1" if self.gateway and self.gateway._live else "heuristic-judge-v1",
        )

    def llm_as_judge(self, question: str, answer: str, context: str) -> EvalScores:
        lowered = answer.lower()
        faithfulness = round(0.7 * term_coverage(answer, context) + 0.3 * jaccard(answer, context), 4)
        relevance = round(0.6 * term_coverage(question, answer) + 0.4 * jaccard(question, answer), 4)
        _, pii = redact_pii(answer)
        policy = 0.15 if pii or any(marker in lowered for marker in _UNSAFE) else 0.95
        resolution = 0.9 if ("Action:" in answer or "[S1]" in answer or "- " in answer) else 0.55
        confidence = round(min(0.99, 0.5 + (faithfulness + relevance + policy) / 6), 4)

        # With a live gateway, ask the model to calibrate the heuristic scores.
        if self.gateway is not None and self.gateway._live is not None:
            try:
                prompt = (
                    "Score this ERP support answer from 0 to 1 for faithfulness, relevance, "
                    "policy_adherence, resolution_accuracy. Reply with JSON only.\n"
                    f"QUESTION: {question}\nCONTEXT: {context[:2500]}\nANSWER: {answer[:1500]}"
                )
                response = self.gateway.complete(prompt, context=context, question=question)
                payload = json.loads(response.text[response.text.find("{") : response.text.rfind("{") + 1])
                return EvalScores(
                    faithfulness=float(payload.get("faithfulness", faithfulness)),
                    relevance=float(payload.get("relevance", relevance)),
                    policy_adherence=float(payload.get("policy_adherence", policy)),
                    resolution_accuracy=float(payload.get("resolution_accuracy", resolution)),
                    judge_confidence=confidence,
                )
            except Exception:
                pass

        return EvalScores(
            faithfulness=faithfulness,
            relevance=relevance,
            policy_adherence=policy,
            resolution_accuracy=resolution,
            judge_confidence=confidence,
        )

    # ------------------------------------------------------------------
    def deepeval_status(self) -> str:
        """Report DeepEval availability; full suite needs a live judge model."""
        if not self.settings.enable_deepeval:
            return "skipped (ENABLE_DEEPEVAL=0)"
        try:
            import deepeval  # noqa: F401

            from deepeval.metrics import AnswerRelevancyMetric, FaithfulnessMetric  # noqa: F401

            return (
                "available (Faithfulness/AnswerRelevancy ready; set USE_LIVE_LLM=1 "
                "with a provider key for model-scored runs)"
            )
        except Exception as exc:  # pragma: no cover - optional extra
            return f"unavailable ({type(exc).__name__}); install with: uv sync --extra evaluation"

    def jev_verify(self, scores: list[EvalScores]) -> tuple[bool, list[str]]:
        """Judge Evaluation/Verification: consistency + calibration meta-check."""
        reasons: list[str] = []
        if not scores:
            return False, ["no judge scores to verify"]
        flat = [
            value
            for score in scores
            for value in (
                score.faithfulness,
                score.relevance,
                score.policy_adherence,
                score.resolution_accuracy,
            )
        ]
        average = sum(flat) / len(flat)
        confidence = sum(score.judge_confidence for score in scores) / len(scores)
        spread = max(flat) - min(flat)
        if confidence < 0.6:
            reasons.append("judge confidence below 0.6")
        if spread > 0.70:
            reasons.append("judge score spread indicates inconsistency")
        if any(score.policy_adherence < 0.5 for score in scores):
            reasons.append("policy adherence failure detected")
        return (not reasons, reasons or ["judge scores consistent"])

    # ------------------------------------------------------------------
    def feedback(self, record: EvalRecord, rating: float, comment: str = "") -> Path:
        self.settings.ensure_dirs()
        with self.feedback_path.open("a", encoding="utf-8") as handle:
            handle.write(
                json.dumps(
                    {
                        "trace_id": record.trace_id,
                        "rating": rating,
                        "comment": comment,
                        "curated_for_dataset": rating >= 4.0,
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
        return self.feedback_path

    def run(self, records: list[EvalRecord]) -> EvalReport:
        all_scores = [record.scores for record in records]
        average = (
            round(
                sum(
                    score.faithfulness
                    + score.relevance
                    + score.policy_adherence
                    + score.resolution_accuracy
                    for score in all_scores
                )
                / (4 * len(all_scores)),
                4,
            )
            if all_scores
            else 0.0
        )
        consistent, reasons = self.jev_verify(all_scores)
        deepeval = self.deepeval_status()
        if not all_scores:
            decision = "review"
            reasons = ["no evaluation records"] + reasons
        elif not consistent or average < 0.5:
            decision = "block"
        elif self.settings.eval_auto_promote:
            decision = "promote"
        else:
            decision = "review"

        return EvalReport(
            trace_id=records[0].trace_id if records else "none",
            records_evaluated=len(records),
            average_score=average,
            jev_consistent=consistent,
            deepeval_status=deepeval,
            decision=decision,
            reasons=reasons,
        )
