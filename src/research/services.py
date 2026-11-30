"""Background service manager for the ERP RAG stack.

Tracks child processes with JSON PID files under ``data/run`` and logs under
``data/logs``. Used by ``research start|stop|restart|status``.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

import psutil

from .config import Settings, get_settings

PROJECT_ROOT = Path(__file__).resolve().parents[2]
_UI_PATH = Path(__file__).resolve().parent / "ui" / "streamlit_app.py"


class ServiceManager:
    """Start, stop and inspect FastAPI, Streamlit and the eval worker."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.settings.ensure_dirs()
        self.run_dir = self.settings.data_dir / "run"
        self.log_dir = self.settings.data_dir / "logs"
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.log_dir.mkdir(parents=True, exist_ok=True)

        python = sys.executable
        self.definitions: dict[str, dict[str, Any]] = {
            "api": {
                "label": "FastAPI (uvicorn)",
                "port": self.settings.api_port,
                "health": "/health",
                "args": [
                    python, "-m", "uvicorn", "research.api.app:app",
                    "--host", self.settings.api_host,
                    "--port", str(self.settings.api_port),
                ],
            },
            "ui": {
                "label": "Streamlit chat UI",
                "port": self.settings.ui_port,
                "health": "/_stcore/health",
                "args": [
                    python, "-m", "streamlit", "run", str(_UI_PATH),
                    "--server.port", str(self.settings.ui_port),
                    "--server.headless", "true",
                ],
            },
            "worker": {
                "label": "Step 10 async evaluation worker",
                "port": None,
                "health": None,
                "args": [python, "-m", "research.worker", "--interval", "60"],
            },
        }

    # ------------------------------------------------------------------
    def _meta_path(self, name: str) -> Path:
        return self.run_dir / f"{name}.json"

    def _log_path(self, name: str) -> Path:
        return self.log_dir / f"{name}.log"

    def _read_meta(self, name: str) -> dict[str, Any] | None:
        path = self._meta_path(name)
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None

    def _write_meta(self, name: str, meta: dict[str, Any]) -> None:
        self._meta_path(name).write_text(json.dumps(meta, indent=2), encoding="utf-8")

    @staticmethod
    def _alive(pid: int) -> bool:
        if not psutil.pid_exists(pid):
            return False
        try:
            return psutil.Process(pid).status() not in (
                psutil.STATUS_DEAD, psutil.STATUS_ZOMBIE
            )
        except psutil.NoSuchProcess:
            return False

    @staticmethod
    def _port_pids(port: int) -> set[int]:
        pids: set[int] = set()
        try:
            connections = psutil.net_connections(kind="inet")
        except (psutil.AccessDenied, OSError):
            return pids
        for connection in connections:
            if (
                connection.status == psutil.CONN_LISTEN
                and connection.laddr
                and connection.laddr.port == port
                and connection.pid
            ):
                pids.add(connection.pid)
        return pids

    def _cmdline(self, pid: int) -> str:
        try:
            return " ".join(psutil.Process(pid).cmdline())
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            return "<unknown>"

    def _is_ours(self, command: str) -> bool:
        markers = (
            "research.api.app",
            "streamlit_app.py",
            "research.worker",
            str(PROJECT_ROOT),
        )
        return any(marker in command for marker in markers)

    def _terminate(self, pid: int) -> None:
        if not self._alive(pid):
            return
        try:
            process = psutil.Process(pid)
            process.terminate()
            process.wait(timeout=3)
            return
        except (psutil.NoSuchProcess, psutil.TimeoutExpired, psutil.AccessDenied):
            pass
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/PID", str(pid), "/T", "/F"],
                capture_output=True,
                check=False,
            )
        else:
            try:
                os.killpg(os.getpgid(pid), signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                try:
                    psutil.Process(pid).kill()
                except psutil.NoSuchProcess:
                    pass

    def _wait_healthy(self, name: str, timeout: int = 30) -> bool:
        definition = self.definitions[name]
        port, health = definition["port"], definition["health"]
        if port is None or health is None:
            time.sleep(0.5)
            meta = self._read_meta(name)
            return bool(meta and self._alive(meta["pid"]))
        url = f"http://127.0.0.1:{port}{health}"
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(url, timeout=1) as response:
                    if response.status == 200:
                        return True
            except Exception:
                time.sleep(0.25)
        return False

    # ------------------------------------------------------------------
    def start(self, names: list[str] | None = None, wait: bool = True) -> list[dict[str, Any]]:
        selected = names or list(self.definitions)
        results: list[dict[str, Any]] = []
        started: list[str] = []

        for name in selected:
            definition = self.definitions[name]
            meta = self._read_meta(name)
            if meta and self._alive(meta["pid"]):
                results.append(
                    {"service": name, "status": "already-running", "pid": meta["pid"]}
                )
                continue

            port = definition["port"]
            holders = self._port_pids(port) if port else set()
            if holders:
                results.append(
                    {
                        "service": name,
                        "status": "error",
                        "detail": f"port {port} in use by PID(s) {sorted(holders)}",
                    }
                )
                continue

            log_handle = self._log_path(name).open("ab")
            kwargs: dict[str, Any] = {
                "cwd": str(PROJECT_ROOT),
                "stdout": log_handle,
                "stderr": subprocess.STDOUT,
            }
            if os.name == "nt":
                kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            else:
                kwargs["start_new_session"] = True
            process = subprocess.Popen(definition["args"], **kwargs)
            log_handle.close()

            self._write_meta(
                name,
                {
                    "pid": process.pid,
                    "port": port,
                    "command": definition["args"],
                    "log": str(self._log_path(name)),
                    "started_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                },
            )
            results.append({"service": name, "status": "starting", "pid": process.pid})
            started.append(name)

        if wait:
            for name in started:
                healthy = self._wait_healthy(name)
                results.append(
                    {"service": name, "status": "healthy" if healthy else "starting-no-health-yet"}
                )
        else:
            for name in started:
                results.append({"service": name, "status": "started"})
        return results

    def stop(self, names: list[str] | None = None) -> list[dict[str, Any]]:
        selected = names or list(self.definitions)
        results: list[dict[str, Any]] = []

        for name in selected:
            meta = self._read_meta(name)
            if meta is None:
                results.append({"service": name, "status": "not-running"})
                continue
            pid = int(meta["pid"])
            if self._alive(pid):
                self._terminate(pid)
                results.append({"service": name, "status": "stopped", "pid": pid})
            else:
                results.append({"service": name, "status": "stale-entry-removed", "pid": pid})
            self._meta_path(name).unlink(missing_ok=True)

        # Release ports even if a PID file was lost or the child was reparented.
        for name in selected:
            port = self.definitions[name]["port"]
            if not port:
                continue
            for holder in sorted(self._port_pids(port)):
                command = self._cmdline(holder)
                if self._is_ours(command):
                    self._terminate(holder)
                    results.append(
                        {"service": name, "status": "port-released", "port": port, "pid": holder}
                    )
                else:
                    results.append(
                        {
                            "service": name,
                            "status": "port-still-held",
                            "port": port,
                            "pid": holder,
                            "detail": command[:160],
                        }
                    )
        return results

    def restart(
        self, names: list[str] | None = None, wait: bool = True
    ) -> list[dict[str, Any]]:
        return self.stop(names) + self.start(names, wait=wait)

    def status(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for name, definition in self.definitions.items():
            meta = self._read_meta(name)
            pid = int(meta["pid"]) if meta else None
            alive = bool(pid and self._alive(pid))
            port = definition["port"]
            holders = sorted(self._port_pids(port)) if port else []
            rows.append(
                {
                    "service": name,
                    "label": definition["label"],
                    "status": "running" if alive else "stopped",
                    "pid": pid,
                    "port": port,
                    "port_pids": holders,
                    "log": str(self._log_path(name)),
                }
            )
        return rows
