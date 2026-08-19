import uuid

import pytest

from agent.services import session_service


def _fresh_session_id() -> str:
    return f"test-{uuid.uuid4().hex[:8]}"


def test_create_then_reload_session_from_redis():
    sid = _fresh_session_id()
    session = session_service.get_or_create_session(sid, merchant_id="M123")
    assert session["merchant_id"] == "M123"
    assert session["turns_without_resolution"] == 0

    session_service.save_session(sid, session)
    reloaded = session_service.get_session(sid)
    assert reloaded is not None
    assert reloaded["merchant_id"] == "M123"


def test_append_turn_increments_counter_when_not_resolved():
    sid = _fresh_session_id()
    session = session_service.get_or_create_session(sid, None)

    session = session_service.append_turn(session, "message 1", "réponse 1", resolved=False)
    assert session["turns_without_resolution"] == 1

    session = session_service.append_turn(session, "message 2", "réponse 2", resolved=False)
    assert session["turns_without_resolution"] == 2
    assert len(session["history"]) == 4  # 2 tours x (user + assistant)


def test_append_turn_resets_counter_when_resolved():
    sid = _fresh_session_id()
    session = session_service.get_or_create_session(sid, None)
    session = session_service.append_turn(session, "m1", "r1", resolved=False)
    assert session["turns_without_resolution"] == 1

    session = session_service.append_turn(session, "m2", "r2", resolved=True)
    assert session["turns_without_resolution"] == 0


def test_missing_session_returns_none():
    assert session_service.get_session(_fresh_session_id()) is None


def test_existing_session_cannot_change_merchant():
    sid = _fresh_session_id()
    session_service.save_session(sid, session_service.get_or_create_session(sid, "M1"))

    with pytest.raises(session_service.SessionMerchantMismatchError):
        session_service.get_or_create_session(sid, "M2")
