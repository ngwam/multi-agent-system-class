"""Command-line interface for the ERP agentic RAG project."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from .config import get_settings
from .pipeline import ERPPipeline


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="research", description="ERP multi-agent agentic RAG reference implementation"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("build", help="generate/ingest the sample ERP PDF into ChromaDB + BM25")

    query = sub.add_parser("query", help="run one end-to-end support query")
    query.add_argument("message", nargs="+", help="question to ask")
    query.add_argument("--tenant", default="acme")
    query.add_argument("--role", default="support_agent")
    query.add_argument("--channel", default="chat")

    sub.add_parser("serve", help="start the FastAPI service with uvicorn")
    sub.add_parser("ui", help="start the Streamlit chat UI")
    sub.add_parser("eval", help="run the Step 10 evaluation loop on queued records")
    sub.add_parser("check", help="print configuration and dependency status")

    start = sub.add_parser("start", help="start all background services in one go")
    start.add_argument(
        "--service",
        choices=["api", "ui", "worker"],
        action="append",
        help="start only the selected service(s); repeatable",
    )
    start.add_argument("--no-wait", action="store_true", help="skip HTTP health checks")

    stop = sub.add_parser("stop", help="stop all services and release their ports")
    stop.add_argument(
        "--service",
        choices=["api", "ui", "worker"],
        action="append",
        help="stop only the selected service(s); repeatable",
    )

    restart = sub.add_parser("restart", help="stop all services, then start them again")
    restart.add_argument(
        "--service",
        choices=["api", "ui", "worker"],
        action="append",
        help="restart only the selected service(s); repeatable",
    )
    restart.add_argument("--no-wait", action="store_true", help="skip HTTP health checks")

    sub.add_parser("status", help="show running services, PIDs and ports")
    return parser


def main(argv: list[str] | None = None) -> None:
    args = _parser().parse_args(argv)
    settings = get_settings()

    if args.command == "check":
        print(
            json.dumps(
                {
                    "app": settings.app_name,
                    "python": sys.version.split()[0],
                    "live_llm": settings.live_llm_enabled,
                    "logfire": settings.enable_logfire,
                    "deepeval_requested": settings.enable_deepeval,
                    "pdf": str(settings.pdf_path),
                    "pdf_exists": settings.pdf_path.exists(),
                    "chroma_dir": str(settings.chroma_dir),
                },
                indent=2,
            )
        )
        return

    if args.command in {"start", "stop", "restart", "status"}:
        from .services import ServiceManager

        manager = ServiceManager(settings)
        names = getattr(args, "service", None)
        if args.command == "status":
            rows = manager.status()
        elif args.command == "start":
            rows = manager.start(names, wait=not args.no_wait)
        elif args.command == "stop":
            rows = manager.stop(names)
        else:
            rows = manager.restart(names, wait=not args.no_wait)
        print(json.dumps(rows, indent=2, ensure_ascii=False))
        return

    pipeline = ERPPipeline(settings)

    if args.command == "build":
        count = pipeline.build_index()
        print(f"Indexed {count} chunks from {settings.pdf_path}")
    elif args.command == "query":
        result = pipeline.run(
            {
                "message": " ".join(args.message),
                "tenant_id": args.tenant,
                "role": args.role,
                "channel": args.channel,
            }
        )
        print(json.dumps(result.model_dump(mode="json"), indent=2, ensure_ascii=False))
    elif args.command == "eval":
        report = pipeline.evaluate()
        print(json.dumps(report.model_dump(mode="json"), indent=2, ensure_ascii=False))
    elif args.command == "serve":
        import uvicorn

        uvicorn.run("research.api.app:app", host=settings.api_host, port=settings.api_port, reload=False)
    elif args.command == "ui":
        ui_path = Path(__file__).resolve().parent / "ui" / "streamlit_app.py"
        subprocess.run(
            [
                sys.executable,
                "-m",
                "streamlit",
                "run",
                str(ui_path),
                "--server.port",
                str(settings.ui_port),
                "--server.headless",
                "true",
            ],
            check=False,
        )
