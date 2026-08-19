"""
Item 2 : rate limiting sur /chat/* — repris de
../tpe-support-agent/app/routers/chat.py (V-03, 30/minute), absent en v2
jusqu'ici. Protège le coût Ollama en cas d'abus.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

import agent.routers.chat as chat_router
from agent.core.config import settings
from agent.main import app
from agent.routers.chat import limiter

client = TestClient(app)


@pytest.fixture(autouse=True)
def _set_shared_token(monkeypatch):
    monkeypatch.setattr(settings, "chatbot_shared_token", "test-shared-secret")
    # Ce test mesure exclusivement SlowAPI. Une vraie inférence par requête
    # peut dépasser la fenêtre d'une minute et invalider le protocole.
    monkeypatch.setattr(
        chat_router,
        "process_message",
        lambda session_id, merchant_id, message: {
            "response": "ok",
            "critical": False,
            "ticket": None,
        },
    )


@pytest.fixture(autouse=True)
def _reset_limiter():
    # slowapi garde son compteur en mémoire process — sans reset, les tests
    # se pollueraient entre eux (et avec test_shared_token_auth.py, qui
    # tape aussi /chat/message sur le même TestClient/process).
    limiter.reset()
    yield
    limiter.reset()


def _send(i: int):
    return client.post(
        "/chat/message",
        json={"session_id": f"rl-test-{i}", "message": "bonjour"},
        headers={"X-Chatbot-Token": "test-shared-secret"},
    )


def test_31st_message_in_a_minute_is_rate_limited():
    for i in range(30):
        r = _send(i)
        assert r.status_code == 200, f"appel {i} inattendu: {r.status_code} {r.text}"

    r = _send(30)
    assert r.status_code == 429


def test_rate_limit_response_body_mentions_limit():
    for i in range(30):
        _send(i)
    r = _send(30)
    assert r.status_code == 429
    assert "30" in r.text
