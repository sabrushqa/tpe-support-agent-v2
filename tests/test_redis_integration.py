"""Contrat minimal avec un vrai serveur Redis, exécuté séparément en CI."""

from __future__ import annotations

import uuid

import pytest

from agent.core.redis_client import get_redis
from agent.services import session_service

pytestmark = pytest.mark.integration


def test_session_round_trip_and_ttl_with_real_redis():
    client = get_redis()
    assert client.ping() is True

    session_id = f"integration-{uuid.uuid4().hex}"
    key = f"session:{session_id}"
    try:
        session = session_service.get_or_create_session(session_id, "merchant-ci")
        session_service.save_session(session_id, session)

        assert session_service.get_session(session_id)["merchant_id"] == "merchant-ci"
        ttl = client.ttl(key)
        assert 0 < ttl <= session_service.settings.session_ttl_seconds
    finally:
        client.delete(key)
