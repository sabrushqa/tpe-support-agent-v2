"""
Observé en réel : sur un message hors-sujet enchaîné plusieurs fois
("iPhone 15" puis "macbook pro m6"), qwen2.5 a fini par recopier mot pour
mot sa PROPRE réponse précédente au lieu de réagir au nouveau message — même
quand ce nouveau message n'avait plus rien en commun avec le précédent.
decide_and_respond_node doit détecter ce cas et relancer une fois avant de
retomber sur un message générique. Voir
agent/graph/nodes.py::_repeats_previous_response.
"""
from __future__ import annotations

from agent.graph.nodes import decide_and_respond_node

_BASE_STATE = {
    "raw_text": "prix de macbook pro m6",
    "language": "fr",
    "error_code": None,
    "kb_fix": None,
    "turns_without_resolution": 0,
    "history": [
        {"role": "user", "text": "c'est quoi le prix d'un iPhone 15"},
        {
            "role": "assistant",
            "text": "Le code 15 peut avoir plusieurs causes selon le modèle et la configuration du TPE.",
        },
    ],
}

_REPEATED_TEXT = "Le code 15 peut avoir plusieurs causes selon le modèle et la configuration du TPE."


class _FakeRepeatedMessage:
    content = _REPEATED_TEXT
    tool_calls = []


class _FakeFreshMessage:
    content = "Je ne peux pas vous aider avec ça — décrivez-moi un problème lié à votre TPE."
    tool_calls = []


def test_repeated_response_triggers_retry_that_recovers(monkeypatch):
    import agent.graph.nodes as nodes_module

    calls = []

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            calls.append(messages)
            return _FakeRepeatedMessage() if len(calls) == 1 else _FakeFreshMessage()

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())

    result = decide_and_respond_node(dict(_BASE_STATE))

    assert len(calls) == 2
    assert result["response"] == _FakeFreshMessage.content


def test_repeated_response_falls_back_to_generic_if_persistent(monkeypatch):
    import agent.graph.nodes as nodes_module

    calls = []

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            calls.append(messages)
            return _FakeRepeatedMessage()

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())

    result = decide_and_respond_node(dict(_BASE_STATE))

    assert len(calls) == 2  # une seule relance tentee
    assert result["response"] != _REPEATED_TEXT
    assert "reformuler" in result["response"].lower() or "compris" in result["response"].lower()


def test_fresh_response_never_triggers_retry(monkeypatch):
    import agent.graph.nodes as nodes_module

    calls = []

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            calls.append(messages)
            return _FakeFreshMessage()

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())

    result = decide_and_respond_node(dict(_BASE_STATE))

    assert len(calls) == 1
    assert result["response"] == _FakeFreshMessage.content


def test_no_history_never_triggers_repetition_check(monkeypatch):
    """Premier message de la conversation (pas d'historique) : rien a
    comparer, ne doit jamais declencher ce garde-fou."""
    import agent.graph.nodes as nodes_module

    calls = []

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            calls.append(messages)
            return _FakeRepeatedMessage()

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())

    state = {**_BASE_STATE, "history": []}
    result = decide_and_respond_node(state)

    assert len(calls) == 1
    assert result["response"] == _REPEATED_TEXT
