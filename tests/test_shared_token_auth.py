"""
Tests du contrat RÉELLEMENT utilisé par le proxy Spring Boot
(ChatbotProxyController.java) : X-Chatbot-Token, pas de JWT Bearer.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from agent.core.config import settings
from agent.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def _set_shared_token(monkeypatch):
    monkeypatch.setattr(settings, "chatbot_shared_token", "test-shared-secret")


def test_message_without_token_rejected():
    r = client.post("/chat/message", json={"message": "bonjour"})
    assert r.status_code == 401


def test_message_with_wrong_token_rejected():
    r = client.post(
        "/chat/message",
        json={"message": "bonjour"},
        headers={"X-Chatbot-Token": "wrong-secret"},
    )
    assert r.status_code == 401


def test_message_with_correct_token_and_critical_code_bypasses_llm():
    r = client.post(
        "/chat/message",
        json={"session_id": "unit-test-critical", "merchant_id": "M1", "message": "code 97 sur mon TPE"},
        headers={"X-Chatbot-Token": "test-shared-secret"},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["critical"] is True
    assert "LanaCash" in data["message"]


def test_message_rejects_session_owned_by_another_merchant():
    from agent.services import session_service

    sid = "unit-test-owner-mismatch"
    session_service.save_session(sid, session_service.get_or_create_session(sid, "M1"))
    r = client.post(
        "/chat/message",
        json={"session_id": sid, "merchant_id": "M2", "message": "mon TPE ne marche plus"},
        headers={"X-Chatbot-Token": "test-shared-secret"},
    )
    assert r.status_code == 403


def test_message_size_is_bounded():
    r = client.post(
        "/chat/message",
        json={"message": "x" * 4001},
        headers={"X-Chatbot-Token": "test-shared-secret"},
    )
    assert r.status_code == 422
