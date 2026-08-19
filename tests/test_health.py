from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from agent.main import app

client = TestClient(app)


def test_liveness_does_not_depend_on_external_services():
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "alive"}


def test_readiness_reports_failed_dependencies(monkeypatch):
    class BrokenRedis:
        def ping(self):
            raise ConnectionError("down")

    monkeypatch.setattr("agent.main.get_redis", lambda: BrokenRedis())
    monkeypatch.setattr("agent.main.rag_service._get_client", lambda: (_ for _ in ()).throw(RuntimeError("down")))
    monkeypatch.setattr("agent.main.settings.chatbot_shared_token", "")
    monkeypatch.setattr("agent.main.settings.backoffice_internal_token", "")

    with patch("agent.main.httpx.AsyncClient.get", new_callable=AsyncMock, side_effect=ConnectionError("down")):
        response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"
    assert response.json()["checks"] == {
        "configuration": False,
        "redis": False,
        "qdrant": False,
        "ollama": False,
        "vision_model": False,
    }
