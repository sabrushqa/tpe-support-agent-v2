"""
Un code d'erreur mentionné ("erreur code 9019") mais sans article KB
confirmé ne doit JAMAIS être diagnostiqué par le LLM — observé en réel :
"9019" hallucinait à tort "problème de PIN" puis recommandait une
"injection de clés", sans aucun diagnostic confirmé. decide_and_respond_node
doit court-circuiter le LLM entièrement dans ce cas (zéro appel Ollama,
réponse générique sûre et déterministe), pour qu'aucune hallucination ne
soit possible sur ce point précis — même philosophie que le guardrail
codes critiques (bypass total du LLM).
"""
from __future__ import annotations

from unittest.mock import patch

from agent.graph.nodes import decide_and_respond_node


def _failing_chat_ollama(*args, **kwargs):
    raise AssertionError("ChatOllama ne doit jamais etre appele quand error_code present sans kb_fix")


def test_unrecognized_code_without_kb_fix_never_calls_llm():
    with patch("agent.graph.nodes.ChatOllama", side_effect=_failing_chat_ollama):
        result = decide_and_respond_node({
            "raw_text": "il affiche l'erreur code 9019",
            "language": "fr",
            "error_code": "9019",
            "kb_fix": None,
            "history": [],
            "turns_without_resolution": 0,
        })

    assert result["should_create_ticket"] is False
    assert "9019" in result["response"]
    # Ne doit jamais contenir de cause inventee (observe en reel : "PIN",
    # "injection de cles") — juste les 3 actions generiques sures.
    assert "PIN" not in result["response"]
    assert "injection" not in result["response"].lower()
    assert "redémarrez" in result["response"].lower() or "redemarrez" in result["response"].lower()


def test_unrecognized_code_response_is_language_aware():
    with patch("agent.graph.nodes.ChatOllama", side_effect=_failing_chat_ollama):
        result = decide_and_respond_node({
            "raw_text": "error code 9019",
            "language": "en",
            "error_code": "9019",
            "kb_fix": None,
            "history": [],
            "turns_without_resolution": 0,
        })

    assert "Restart" in result["response"] or "restart" in result["response"].lower()


def test_unrecognized_code_escalates_at_hard_threshold_without_llm():
    with patch("agent.graph.nodes.ChatOllama", side_effect=_failing_chat_ollama):
        result = decide_and_respond_node({
            "raw_text": "toujours le code 9019",
            "language": "fr",
            "error_code": "9019",
            "kb_fix": None,
            "history": [{"role": "user", "text": "erreur 9019"}],
            "turns_without_resolution": 3,
        })

    assert result["should_create_ticket"] is True
    assert "9019" in result["ticket_summary"]


def test_recognized_code_with_kb_fix_still_uses_llm(monkeypatch):
    """Si le RAG a bien trouve un article KB pour ce code, le comportement
    normal (LLM + procedure KB) doit continuer de s'appliquer — le
    court-circuit ne doit jouer QUE quand kb_fix est absent."""
    import agent.graph.nodes as nodes_module

    class FakeAIMessage:
        content = "Voici la procédure confirmée pour ce code."
        tool_calls = []

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            return FakeAIMessage()

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())

    result = decide_and_respond_node({
        "raw_text": "erreur code 91",
        "language": "fr",
        "error_code": "91",
        "kb_fix": "Procédure confirmée : vérifier la carte SIM.",
        "history": [],
        "turns_without_resolution": 0,
    })

    assert result["response"] == "Voici la procédure confirmée pour ce code."


def test_no_error_code_still_uses_llm(monkeypatch):
    import agent.graph.nodes as nodes_module

    class FakeAIMessage:
        content = "Pouvez-vous préciser votre problème ?"
        tool_calls = []

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            return FakeAIMessage()

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())

    result = decide_and_respond_node({
        "raw_text": "mon TPE ne marche plus",
        "language": "fr",
        "error_code": None,
        "kb_fix": None,
        "history": [],
        "turns_without_resolution": 0,
    })

    assert result["response"] == "Pouvez-vous préciser votre problème ?"
