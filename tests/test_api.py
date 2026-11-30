"""FastAPI smoke tests."""

from fastapi.testclient import TestClient

from research.api.app import app


def test_health_and_query():
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"
        assert health.json()["indexed_chunks"] > 0

        response = client.post(
            "/v1/query",
            json={"message": "What is the status of order ORD-1001?", "tenant_id": "acme"},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["trace_id"]
        assert body["citations"]

        trace = client.get(f"/v1/trace/{body['trace_id']}")
        assert trace.status_code == 200
        assert len(trace.json()) > 0

        report = client.get("/v1/eval")
        assert report.status_code == 200
        assert report.json()["decision"] in {"promote", "block", "review"}
