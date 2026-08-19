"""
Observé en réel : des messages illisibles/clavier-mash enchaînés font
tourner decide_and_respond_node en boucle ("je n'ai pas compris, pouvez-vous
préciser ?") sans jamais escalader — MAX_TURNS_BEFORE_ESCALATION n'était
qu'un indice ajouté au prompt, pas une limite dure. Au-delà du seuil,
l'escalade doit être forcée côté code, indépendamment de ce que décide le
LLM. Voir agent/graph/nodes.py::_forced_escalation_response.
"""
from __future__ import annotations

from agent.graph.nodes import MAX_TURNS_BEFORE_ESCALATION, decide_and_respond_node

_BASE_STATE = {
    "raw_text": "hnbbwjne",
    "language": "fr",
    "error_code": None,
    "kb_fix": None,
    "history": [],
}


class _FakeClarifyMessage:
    content = "Je suis désolé, je n'ai pas compris. Pouvez-vous préciser le problème ?"
    tool_calls = []


class _FakeTicketMessage:
    content = "peu importe"

    def __init__(self):
        self.tool_calls = [{"name": "escalate_to_ticket", "args": {"summary": "Vrai probleme diagnostique"}}]


def test_below_threshold_llm_keeps_asking_to_clarify(monkeypatch):
    """Sous le seuil, le comportement actuel (laisser le LLM decider) est
    inchange — pas d'escalade forcee prematuree."""
    import agent.graph.nodes as nodes_module

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            return _FakeClarifyMessage()

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())

    state = {**_BASE_STATE, "turns_without_resolution": MAX_TURNS_BEFORE_ESCALATION - 1}
    result = decide_and_respond_node(state)

    assert result["should_create_ticket"] is False
    assert result["response"] == _FakeClarifyMessage.content


def test_at_threshold_forces_escalation_even_if_llm_keeps_clarifying(monkeypatch):
    """Au seuil, meme si le LLM persiste a redemander une clarification (ex.
    messages illisibles enchaines), l'escalade est forcee cote code — et le
    ticket recoit un resume TECHNIQUE (derniers messages bruts), distinct du
    message d'excuse affiche au commercant (voir aussi
    test_device_context.py::test_create_ticket_node_prefers_ticket_summary_over_display_response)."""
    import agent.graph.nodes as nodes_module

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            return _FakeClarifyMessage()

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())

    state = {**_BASE_STATE, "turns_without_resolution": MAX_TURNS_BEFORE_ESCALATION}
    result = decide_and_respond_node(state)

    assert result["should_create_ticket"] is True
    assert "technicien" in result["response"]
    assert "hnbbwjne" in result["ticket_summary"]  # raw_text de _BASE_STATE
    assert "Je n'arrive pas" not in result["ticket_summary"]


def test_at_threshold_bypasses_llm_entirely(monkeypatch):
    """Au seuil dur, aucune inférence lente/non déterministe n'est utile."""
    import agent.graph.nodes as nodes_module

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            raise AssertionError("LLM ne doit pas être appelé au seuil dur")

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())

    state = {**_BASE_STATE, "turns_without_resolution": MAX_TURNS_BEFORE_ESCALATION}
    result = decide_and_respond_node(state)

    assert result["should_create_ticket"] is True
    assert "technicien" in result["response"]


def test_forced_escalation_message_is_language_aware(monkeypatch):
    import agent.graph.nodes as nodes_module

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            return _FakeClarifyMessage()

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())

    state = {**_BASE_STATE, "language": "en", "turns_without_resolution": MAX_TURNS_BEFORE_ESCALATION}
    result = decide_and_respond_node(state)

    assert result["should_create_ticket"] is True
    assert "technician" in result["response"]
