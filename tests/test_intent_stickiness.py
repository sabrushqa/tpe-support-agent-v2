"""
L'intent doit rester "sticky" comme la langue (voir test_language_stickiness.py) :
observé en réel, le tour qui déclenche l'escalade est souvent une phrase de
suivi générique ("rien ne marche", "toujours pas résolu") que le classifieur
range à raison en "unknown" — sans ce garde-fou, le ticket hérite de cet
"unknown" (typeProbleme=AUTRE, resumeCourt="Problème TPE" générique) au lieu
du vrai symptôme diagnostiqué plus tôt ("mon TPE ne s'allume plus" -> hardware).
Voir agent/graph/nodes.py::classify_intent_node et
agent/orchestrator.py::process_message.
"""
from __future__ import annotations

import uuid
from unittest.mock import patch

import agent.orchestrator as orchestrator
from agent.graph.nodes import classify_intent_node
from agent.services import session_service


def _fresh_session_id() -> str:
    return f"test-intent-{uuid.uuid4().hex[:8]}"


def test_classify_intent_node_updates_intent_when_confident():
    with patch(
        "agent.graph.nodes._classify_intent",
        return_value={"intent": "hardware", "confidence": 0.99, "entities": {}},
    ):
        update = classify_intent_node({"raw_text": "mon TPE ne s'allume plus"})

    assert update["intent"] == "hardware"


def test_classify_intent_node_omits_intent_key_when_unknown():
    """Cle "intent" absente du dict retourne -> LangGraph ne l'ecrase pas
    dans le state (merge partiel), donc l'intent deja diagnostique plus tot
    survit a ce tour."""
    with patch(
        "agent.graph.nodes._classify_intent",
        return_value={"intent": "unknown", "confidence": 0.99, "entities": {}},
    ):
        update = classify_intent_node({"raw_text": "rien ne marche"})

    assert "intent" not in update


def test_orchestrator_seeds_graph_state_with_diagnosed_intent_from_session(monkeypatch):
    sid = _fresh_session_id()
    session = session_service.get_or_create_session(sid, None)
    session["diagnosed_intent"] = "hardware"
    session_service.save_session(sid, session)

    captured_state = {}

    def fake_invoke(state):
        captured_state.update(state)
        return {"response": "reponse", "should_create_ticket": False, "intent": state.get("intent")}

    monkeypatch.setattr(orchestrator.compiled_graph, "invoke", fake_invoke)
    monkeypatch.setattr(orchestrator, "rephrase_for_display", lambda text, language: text)

    orchestrator.process_message(sid, None, "toujours pas resolu")

    assert captured_state["intent"] == "hardware"


def test_orchestrator_persists_confident_intent_across_turns(monkeypatch):
    sid = _fresh_session_id()

    responses = iter([
        {"response": "quelle est la panne ?", "should_create_ticket": False, "intent": "hardware"},
        # 2e tour : simule classify_intent_node qui n'a rien de confiant a
        # offrir (input generique) -> LangGraph garde la valeur du state deja
        # seedee par l'orchestrator (voir test precedent) -> le graphe stub
        # la renvoie donc inchangee, comme le ferait le vrai graphe.
        {"response": "je transmets au technicien", "should_create_ticket": True, "intent": "hardware"},
    ])

    monkeypatch.setattr(orchestrator.compiled_graph, "invoke", lambda state: next(responses))
    monkeypatch.setattr(orchestrator, "rephrase_for_display", lambda text, language: text)

    orchestrator.process_message(sid, None, "mon TPE ne s'allume plus")
    orchestrator.process_message(sid, None, "rien ne marche, j'ai tout essaye")

    session = session_service.get_session(sid)
    assert session["diagnosed_intent"] == "hardware"
