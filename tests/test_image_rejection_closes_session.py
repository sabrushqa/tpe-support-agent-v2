"""
Une photo qui ne montre PAS un TPE (voir agent/tools/vision_tool.py::
analyze_photo -> is_tpe=False) doit fermer la session côté front, comme les
autres court-circuits du pipeline (mismatch profil commerçant, code
critique) — pas la laisser ouverte sur un échange hors-sujet. Voir
agent/orchestrator.py::process_image_message.
"""
from __future__ import annotations

from unittest.mock import patch

from agent.orchestrator import process_image_message
from agent.services import session_service


def _fake_non_tpe_analysis(*args, **kwargs):
    return {"is_tpe": False, "description": None, "rejected_reason": "not_a_tpe"}


def test_non_tpe_image_closes_session():
    session_id = "unit-image-reject-close"
    with patch("agent.orchestrator.analyze_photo", side_effect=_fake_non_tpe_analysis):
        result = process_image_message(session_id, "3", b"x" * 200)

    assert result["session_closed"] is True
    assert result["ticket"] is None
    assert result["image_description"] is None
    session = session_service.get_session(session_id)
    assert session["closed"] is True
    assert session["closed_reason"] == "non_tpe_image"


def test_non_tpe_image_is_recorded_in_history_and_resets_counter():
    session_id = "unit-image-reject-history"
    session_service.save_session(
        session_id,
        {**session_service.get_or_create_session(session_id, "3"), "turns_without_resolution": 2},
    )

    with patch("agent.orchestrator.analyze_photo", side_effect=_fake_non_tpe_analysis):
        process_image_message(session_id, "3", b"x" * 200)

    session = session_service.get_session(session_id)
    assert session["turns_without_resolution"] == 0
    assert session["history"][-1]["role"] == "assistant"
    assert session["history"][-2] == {"role": "user", "text": "[Photo envoyée]"}
