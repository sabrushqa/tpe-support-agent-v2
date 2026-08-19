"""
Observé en réel (~1 fois sur 5, reproductible) : sur une entrée darija/arabe
ambiguë (ex. transcription vocale Whisper approximative), qwen2.5 part
occasionnellement en chinois malgré "Réponds UNIQUEMENT dans cette langue"
dans _SYSTEM_PROMPT — mode collapse connu des petits modèles multilingues
sur une entrée hors distribution. decide_and_respond_node doit détecter
cette dérive de script (aucune langue supportée par ce projet n'utilise
l'écriture CJK) et relancer une fois avant de retomber sur un message
générique — jamais de texte hors-script servi tel quel au commerçant.
Voir agent/graph/nodes.py::_has_unexpected_script.
"""
from __future__ import annotations

from agent.graph.nodes import decide_and_respond_node

_BASE_STATE = {
    "raw_text": "تبعي مكدوش لكارت انترنيسيون",
    "language": "ar",
    "error_code": None,
    "kb_fix": None,
    "history": [],
    "turns_without_resolution": 0,
}


class _FakeCorruptedMessage:
    content = "هل تواجه مشاكل مع كارت انترنيسيون بشكل مستمر؟ 请提供更多信息请查看下方的英文翻译。"
    tool_calls = []


class _FakeCleanArabicMessage:
    content = "هل تواجه مشكلة مع الكارت الخاص بك؟ يرجى توضيح المشكلة أكثر."
    tool_calls = []


def test_cjk_drift_triggers_retry_that_recovers(monkeypatch):
    """1er appel corrompu (chinois) -> detecte -> relance -> 2e appel propre
    -> la reponse propre est servie, pas de fallback generique inutile."""
    import agent.graph.nodes as nodes_module

    calls = []

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            calls.append(messages)
            return _FakeCorruptedMessage() if len(calls) == 1 else _FakeCleanArabicMessage()

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())

    result = decide_and_respond_node(dict(_BASE_STATE))

    assert len(calls) == 2
    assert result["response"] == _FakeCleanArabicMessage.content
    assert result["should_create_ticket"] is False


def test_cjk_drift_falls_back_to_generic_message_if_persistent(monkeypatch):
    """Si la derive persiste malgre la relance, on ne sert jamais le texte
    corrompu — repli sur un message generique dans la langue de la session."""
    import agent.graph.nodes as nodes_module

    calls = []

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            calls.append(messages)
            return _FakeCorruptedMessage()

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())

    result = decide_and_respond_node(dict(_BASE_STATE))

    assert len(calls) == 2  # une seule relance tentee
    assert "请" not in result["response"]
    assert "لم أفهم" in result["response"]


def test_clean_response_never_triggers_script_retry(monkeypatch):
    import agent.graph.nodes as nodes_module

    calls = []

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            calls.append(messages)
            return _FakeCleanArabicMessage()

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())

    result = decide_and_respond_node(dict(_BASE_STATE))

    assert len(calls) == 1
    assert result["response"] == _FakeCleanArabicMessage.content
