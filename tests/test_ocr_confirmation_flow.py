from __future__ import annotations

from unittest.mock import patch

from agent import orchestrator
from agent.services import session_service


def _ocr_analysis(code: str = "97") -> dict:
    return {"is_tpe": True, "description": "Photo compatible avec un TPE.",
            "rejected_reason": None, "screen_state": "SCREEN_LIT",
            "screen_code_candidates": [code], "requires_confirmation": True}


def test_ocr_candidate_is_persisted_but_does_not_trigger_critical_action():
    sid = "unit-ocr-pending"
    with patch("agent.orchestrator.analyze_photo", return_value=_ocr_analysis()):
        result = orchestrator.process_image_message(sid, "M1", b"x" * 200)
    assert result["critical"] is False
    assert result["requires_confirmation"] is True
    assert session_service.get_session(sid)["pending_ocr_codes"] == ["97"]


def test_vague_yes_does_not_confirm_pending_ocr_code():
    sid = "unit-ocr-vague-confirmation"
    session = session_service.get_or_create_session(sid, "M1")
    session["pending_ocr_codes"] = ["97"]
    session_service.save_session(sid, session)
    result = orchestrator.process_message(sid, "M1", "oui")
    assert result["critical"] is False
    assert result["requires_confirmation"] is True
    assert session_service.get_session(sid)["pending_ocr_codes"] == ["97"]


def test_exact_typed_critical_code_confirms_and_uses_guardrail():
    sid = "unit-ocr-exact-confirmation"
    session = session_service.get_or_create_session(sid, "M1")
    session["pending_ocr_codes"] = ["97"]
    session_service.save_session(sid, session)
    result = orchestrator.process_message(sid, "M1", "97")
    assert result["critical"] is True
    assert session_service.get_session(sid)["pending_ocr_codes"] == []


def test_attached_image_message_is_used_when_substantive():
    with patch("agent.orchestrator.analyze_photo", return_value={
        **_ocr_analysis(), "screen_code_candidates": [], "requires_confirmation": False
    }), patch("agent.orchestrator.process_message", return_value={
        "response": "ok", "critical": False, "ticket": None
    }) as process:
        orchestrator.process_image_message(
            "unit-image-attached-text", "M1", b"x" * 200, user_message="il ne s'allume plus"
        )
    assert "il ne s'allume plus" in process.call_args.args[2]
