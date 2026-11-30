"""Step 06 — Pydantic Logfire/OpenTelemetry tracing and eval queue export."""

from __future__ import annotations

import json
import re
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

import logfire

from ..config import Settings, get_settings
from ..schemas import EvalRecord, TraceEvent
from ..utils import elapsed_ms, now_ms

_ATTR_RE = re.compile(r"[^A-Za-z0-9_]")


class Tracer:
    """In-process trace buffer plus optional Logfire export.

    Logfire is enabled only with ``ENABLE_LOGFIRE=1``; otherwise spans are
    recorded locally so the UI and tests still get full trace visibility.
    """

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.events: list[TraceEvent] = []
        self.logfire_enabled = False
        if self.settings.enable_logfire:
            try:
                logfire.configure(
                    send_to_logfire="if-token-present" if self.settings.logfire_token else False,
                    token=self.settings.logfire_token,
                    service_name=self.settings.logfire_service_name,
                    environment=self.settings.environment,
                )
                self.logfire_enabled = True
            except Exception:
                self.logfire_enabled = False

    def _attrs(self, attributes: dict[str, Any]) -> dict[str, Any]:
        return {_ATTR_RE.sub("_", str(key)).strip("_"): value for key, value in attributes.items()}

    @contextmanager
    def span(
        self, trace_id: str, step: str, name: str, **attributes: Any
    ) -> Iterator[None]:
        started = now_ms()
        attrs = self._attrs(attributes)
        if self.logfire_enabled:
            with logfire.span(name, **attrs):
                yield
        else:
            yield
        self.events.append(
            TraceEvent(
                trace_id=trace_id,
                step=step,
                name=name,
                duration_ms=elapsed_ms(started),
                attributes=attrs,
            )
        )

    def event(self, trace_id: str, step: str, name: str, **attributes: Any) -> None:
        attrs = self._attrs(attributes)
        self.events.append(
            TraceEvent(trace_id=trace_id, step=step, name=name, attributes=attrs)
        )
        if self.logfire_enabled:
            logfire.info(name, **attrs)

    def for_trace(self, trace_id: str) -> list[TraceEvent]:
        return [event for event in self.events if event.trace_id == trace_id]

    def queue_eval(self, record: EvalRecord) -> Path:
        """Append to the async evaluation queue (JSONL)."""
        self.settings.ensure_dirs()
        path: Path = self.settings.data_dir / "eval_queue.jsonl"
        with path.open("a", encoding="utf-8") as handle:
            handle.write(record.model_dump_json() + "\n")
        self.event(
            record.trace_id,
            "step-06->step-10",
            "async eval queued",
            judge_model=record.judge_model,
        )
        return path
