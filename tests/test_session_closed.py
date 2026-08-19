"""
Une fois le probleme regle, la conversation ne doit pas rester ouverte
indefiniment : le commerçant confirme ("oui merci", "safi"...) ou un ticket
vient d'etre cree (escalade) -> orchestrator.process_message renvoie
session_closed=True, que le front (CommercantReclamationsPage.tsx) utilise
pour fermer la session et revenir a l'ecran de choix de TPE.
"""
from __future__ import annotations

import uuid

import agent.orchestrator as orchestrator


def _fresh_session_id() -> str:
    return f"test-close-{uuid.uuid4().hex[:8]}"


def test_resolution_confirmation_closes_session(monkeypatch):
    sid = _fresh_session_id()
    monkeypatch.setattr(
        orchestrator.compiled_graph,
        "invoke",
        lambda state: {"response": "De rien, bonne journée !", "should_create_ticket": False},
    )

    result = orchestrator.process_message(sid, None, "oui merci")

    assert result["session_closed"] is True
    assert result["ticket"] is None


def test_ticket_creation_closes_session(monkeypatch):
    sid = _fresh_session_id()
    monkeypatch.setattr(
        orchestrator.compiled_graph,
        "invoke",
        lambda state: {
            "response": "Un ticket a été créé pour vous.",
            "should_create_ticket": True,
            "ticket": {"ticket_id": "TPE-ABC123", "status": "SYNCED"},
        },
    )

    # Le sujet TPE est explicite : ce test porte sur la fermeture après ticket,
    # pas sur la classification probabiliste d'un message sans contexte.
    result = orchestrator.process_message(sid, None, "mon TPE ne fonctionne toujours pas")

    assert result["session_closed"] is True
    assert result["ticket"] is not None


def test_ongoing_conversation_does_not_close_session(monkeypatch):
    sid = _fresh_session_id()
    monkeypatch.setattr(
        orchestrator.compiled_graph,
        "invoke",
        lambda state: {"response": "Avez-vous essayé de redémarrer le TPE ?", "should_create_ticket": False},
    )

    result = orchestrator.process_message(sid, None, "mon TPE ne s'allume plus")

    assert result["session_closed"] is False


def test_critical_code_response_does_not_set_session_closed_key_error():
    """Le guardrail codes critiques renvoie un dict sans la cle
    "session_closed" — le router (chat.py) doit degrader avec
    result.get("session_closed", False) plutot que planter."""
    sid = _fresh_session_id()
    result = orchestrator.process_message(sid, None, "code 97 sur mon TPE")
    assert result.get("session_closed", False) is False
