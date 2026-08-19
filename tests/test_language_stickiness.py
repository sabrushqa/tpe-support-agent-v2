"""
La langue doit se figer au 1er message qui apporte un VRAI signal, pas sur
une salutation vide ("salam", "hi"...) — sinon le commerçant reste coincé en
français pour toute la conversation même s'il enchaîne clairement en
darija/franco juste après (observé en réel : "salam" -> langue figée "fr" ->
tous les messages suivants traités/répondus en français).
"""
from __future__ import annotations

import uuid

import agent.orchestrator as orchestrator
from agent.services import session_service


def _GRAPH_STUB(state):
    return {"response": "reponse normale du graphe", "should_create_ticket": False}


def _fresh_session_id() -> str:
    return f"test-lang-{uuid.uuid4().hex[:8]}"


def test_bare_greeting_does_not_lock_language(monkeypatch):
    sid = _fresh_session_id()
    monkeypatch.setattr(orchestrator.compiled_graph, "invoke", _GRAPH_STUB)
    # Evite un vrai appel Ollama/Atlas-Chat (rephrase_tool.py) pour les cas
    # franco testes ici — hors-scope de ces tests (langue "sticky"), voir
    # tests/test_rephrase_tool.py pour la reformulation elle-meme.
    monkeypatch.setattr(orchestrator, "rephrase_for_display", lambda text, language: text)

    orchestrator.process_message(sid, None, "salam")

    session = session_service.get_session(sid)
    assert session["language"] is None


def test_substantive_first_message_locks_language_immediately(monkeypatch):
    sid = _fresh_session_id()
    monkeypatch.setattr(orchestrator.compiled_graph, "invoke", _GRAPH_STUB)
    # Evite un vrai appel Ollama/Atlas-Chat (rephrase_tool.py) pour les cas
    # franco testes ici — hors-scope de ces tests (langue "sticky"), voir
    # tests/test_rephrase_tool.py pour la reformulation elle-meme.
    monkeypatch.setattr(orchestrator, "rephrase_for_display", lambda text, language: text)

    orchestrator.process_message(sid, None, "3ndi muchkil f tpe tfa mb9ach baghi ych3l")

    session = session_service.get_session(sid)
    assert session["language"] == "franco"


def test_language_locks_on_first_substantive_message_after_bare_greeting(monkeypatch):
    sid = _fresh_session_id()
    monkeypatch.setattr(orchestrator.compiled_graph, "invoke", _GRAPH_STUB)
    # Evite un vrai appel Ollama/Atlas-Chat (rephrase_tool.py) pour les cas
    # franco testes ici — hors-scope de ces tests (langue "sticky"), voir
    # tests/test_rephrase_tool.py pour la reformulation elle-meme.
    monkeypatch.setattr(orchestrator, "rephrase_for_display", lambda text, language: text)

    orchestrator.process_message(sid, None, "salam")
    orchestrator.process_message(sid, None, "3ndi muchkil f tpe tfa mb9ach baghi ych3l")

    session = session_service.get_session(sid)
    assert session["language"] == "franco"


def test_locked_language_persists_even_if_later_message_is_ambiguous(monkeypatch):
    sid = _fresh_session_id()
    monkeypatch.setattr(orchestrator.compiled_graph, "invoke", _GRAPH_STUB)
    # Evite un vrai appel Ollama/Atlas-Chat (rephrase_tool.py) pour les cas
    # franco testes ici — hors-scope de ces tests (langue "sticky"), voir
    # tests/test_rephrase_tool.py pour la reformulation elle-meme.
    monkeypatch.setattr(orchestrator, "rephrase_for_display", lambda text, language: text)

    orchestrator.process_message(sid, None, "3ndi muchkil f tpe tfa mb9ach baghi ych3l")
    orchestrator.process_message(sid, None, "ok")  # message ambigu, ne doit pas re-detecter "fr"

    session = session_service.get_session(sid)
    assert session["language"] == "franco"
