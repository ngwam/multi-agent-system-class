"""FastAPI service exposing the full 10-step architecture."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from ..config import get_settings
from ..pipeline import ERPPipeline
from ..schemas import (
    EvalReport,
    HealthResponse,
    IngestResponse,
    PipelineResult,
    QueryRequest,
    TraceEvent,
)

_pipeline: ERPPipeline | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _pipeline
    _pipeline = ERPPipeline(get_settings())
    yield
    _pipeline = None


app = FastAPI(
    title="ERP Multi-Agent Agentic RAG",
    version="0.1.0",
    description="Ultra-low-latency agentic RAG for ERP support (10-step architecture).",
    lifespan=lifespan,
)


def _get_pipeline() -> ERPPipeline:
    if _pipeline is None:
        raise HTTPException(status_code=503, detail="Pipeline not initialized")
    return _pipeline


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    settings = get_settings()
    pipeline = _get_pipeline()
    return HealthResponse(
        status="ok",
        app=settings.app_name,
        environment=settings.environment,
        live_llm=settings.live_llm_enabled,
        indexed_chunks=pipeline.indexed_chunks(),
    )


@app.post("/v1/query", response_model=PipelineResult)
def query(request: QueryRequest) -> PipelineResult:
    return _get_pipeline().run(request)


@app.post("/v1/ingest", response_model=IngestResponse)
def ingest() -> IngestResponse:
    pipeline = _get_pipeline()
    settings = get_settings()
    count = pipeline.build_index()
    pipeline._retriever = None
    return IngestResponse(
        chunks=count,
        collection=settings.collection_name,
        pdf_path=str(settings.pdf_path),
        rebuilt=True,
    )


@app.get("/v1/eval", response_model=EvalReport)
def evaluate() -> EvalReport:
    return _get_pipeline().evaluate()


@app.get("/v1/trace/{trace_id}", response_model=list[TraceEvent])
def trace(trace_id: str) -> list[TraceEvent]:
    return _get_pipeline().tracer.for_trace(trace_id)


@app.post("/v1/feedback")
def feedback(trace_id: str, rating: float, comment: str = "") -> dict:
    pipeline = _get_pipeline()
    records = [record for record in pipeline.recent_eval_records(500) if record.trace_id == trace_id]
    if not records:
        raise HTTPException(status_code=404, detail="No eval record for that trace_id")
    path = pipeline.evaluation.feedback(records[0], rating, comment)
    return {"status": "recorded", "path": str(path)}
