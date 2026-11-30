"""Tests for the background service manager and its CLI commands."""

from __future__ import annotations

import json

from research.cli import _parser
from research.config import Settings
from research.services import ServiceManager


def _manager(tmp_path, monkeypatch) -> ServiceManager:
    monkeypatch.setattr(ServiceManager, "_port_pids", staticmethod(lambda port: set()))
    return ServiceManager(Settings(data_dir=tmp_path))


def test_service_definitions_and_status(tmp_path, monkeypatch):
    manager = _manager(tmp_path, monkeypatch)
    assert set(manager.definitions) == {"api", "ui", "worker"}

    rows = manager.status()
    assert [row["service"] for row in rows] == ["api", "ui", "worker"]
    assert all(row["status"] == "stopped" for row in rows)
    assert rows[0]["port"] == 8000
    assert rows[1]["port"] == 8501
    assert rows[2]["port"] is None


def test_stop_is_idempotent(tmp_path, monkeypatch):
    manager = _manager(tmp_path, monkeypatch)
    first = manager.stop()
    second = manager.stop()
    assert [row["status"] for row in first] == ["not-running"] * 3
    assert [row["status"] for row in second] == ["not-running"] * 3


def test_stale_pid_entry_is_cleaned_up(tmp_path, monkeypatch):
    manager = _manager(tmp_path, monkeypatch)
    manager._write_meta("api", {"pid": 999_999, "port": 8000})
    rows = manager.stop(["api"])
    assert rows == [{"service": "api", "status": "stale-entry-removed", "pid": 999_999}]
    assert not manager._meta_path("api").exists()


def test_pid_metadata_round_trip(tmp_path, monkeypatch):
    manager = _manager(tmp_path, monkeypatch)
    meta = {"pid": 1234, "port": 8000, "log": "api.log"}
    manager._write_meta("api", meta)
    assert manager._read_meta("api") == meta
    assert json.loads(manager._meta_path("api").read_text(encoding="utf-8")) == meta


def test_cli_lifecycle_commands_parse():
    parser = _parser()
    assert parser.parse_args(["start"]).command == "start"
    assert parser.parse_args(["start"]).no_wait is False
    assert parser.parse_args(["start", "--no-wait"]).no_wait is True
    assert parser.parse_args(["stop", "--service", "api"]).service == ["api"]
    assert parser.parse_args(["restart", "--service", "ui", "--service", "worker"]).service == [
        "ui",
        "worker",
    ]
    assert parser.parse_args(["status"]).command == "status"
