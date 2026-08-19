"""Fixtures communes : la suite unitaire ne dépend d'aucun Redis externe."""

from __future__ import annotations

import threading
import time

import pytest

from agent.core import redis_client


class InMemoryRedis:
    """Sous-ensemble Redis utilisé par le service de sessions.

    Le vrai Redis est couvert séparément par les tests d'intégration Docker.
    """

    def __init__(self) -> None:
        self._values: dict[str, tuple[str, float | None]] = {}
        self._lock = threading.Lock()

    def get(self, key: str) -> str | None:
        with self._lock:
            item = self._values.get(key)
            if item is None:
                return None
            value, expires_at = item
            if expires_at is not None and expires_at <= time.monotonic():
                self._values.pop(key, None)
                return None
            return value

    def set(self, key: str, value: str, *, ex: int | None = None) -> bool:
        expires_at = time.monotonic() + ex if ex is not None else None
        with self._lock:
            self._values[key] = (value, expires_at)
        return True

    def delete(self, *keys: str) -> int:
        with self._lock:
            removed = sum(key in self._values for key in keys)
            for key in keys:
                self._values.pop(key, None)
        return removed

    def ping(self) -> bool:
        return True

    def flushdb(self) -> bool:
        with self._lock:
            self._values.clear()
        return True


@pytest.fixture(autouse=True)
def isolated_redis(monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest):
    """Un stockage neuf par test empêche les fuites de sessions."""
    if request.node.get_closest_marker("integration") is not None:
        yield None
        return
    fake = InMemoryRedis()
    monkeypatch.setattr(redis_client, "_client", fake)
    yield fake
    monkeypatch.setattr(redis_client, "_client", None)
