"""
Observé en réel : qwen2.5 annonce parfois une escalade en texte
("Escaladons cela au support technique.") SANS appeler l'outil
escalate_to_ticket au même tour — le commerçant voit un message qui laisse
croire qu'un ticket est créé, alors que result["ticket"] reste None côté
orchestrator (aucun appel réel au back-office). decide_and_respond_node doit
détecter ce décalage et relancer une fois avec une consigne explicite avant
d'abandonner. Voir agent/graph/nodes.py::_announces_escalation_without_tool_call.
"""
from __future__ import annotations

from agent.graph.nodes import decide_and_respond_node

_BASE_STATE = {
    "raw_text": "toujours pas resolu",
    "language": "fr",
    "error_code": None,
    "kb_fix": None,
    "history": [],
    # Volontairement sous MAX_TURNS_BEFORE_ESCALATION : ces tests isolent le
    # garde-fou "annonce sans tool_call" (_announces_escalation_without_tool_call),
    # pas le seuil dur (voir test_forced_escalation_threshold.py) — un
    # turns_without_resolution trop haut ferait interferer les deux.
    "turns_without_resolution": 0,
}


class _FakeToolCallMessage:
    content = "D'accord, je crée le ticket."

    def __init__(self, summary: str):
        self.tool_calls = [{"name": "escalate_to_ticket", "args": {"summary": summary}}]


class _FakeAnnouncementOnlyMessage:
    content = "Escaladons cela au support technique."
    tool_calls = []


class _FakeNeutralMessage:
    content = "Pouvez-vous préciser le message exact affiché ?"
    tool_calls = []


def test_announcement_without_tool_call_triggers_retry_that_succeeds(monkeypatch):
    """1er appel : annonce sans tool_call -> détecté -> relance -> 2e appel
    appelle bien l'outil -> le ticket est créé, pas de décalage texte/action."""
    import agent.graph.nodes as nodes_module

    calls = []

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            calls.append(messages)
            if len(calls) == 1:
                return _FakeAnnouncementOnlyMessage()
            return _FakeToolCallMessage("TPE en panne, diagnostic epuise")

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())
    # Filet final anti hors-sujet (nodes.py) : appelle Qdrant/LLM reels si le
    # ticket se cree sans autre signal fort — mocke a True ici, ces tests
    # portent sur la fiabilite du tool-calling, pas la pertinence du sujet
    # (deja couverte par tests/test_offtopic_ticket_gate.py).
    monkeypatch.setattr(nodes_module, "is_relevant_to_tpe_support", lambda *a, **kw: True)

    result = decide_and_respond_node(dict(_BASE_STATE))

    assert len(calls) == 2  # la relance a bien eu lieu
    assert result["should_create_ticket"] is True
    assert result["response"] == "TPE en panne, diagnostic epuise"


def test_announcement_without_tool_call_forces_ticket_after_one_retry(monkeypatch):
    """Si le modele persiste a annoncer une escalade sans jamais appeler
    l'outil structure (meme apres relance) — limite connue de qwen2.5 en
    tool-calling, pas une hesitation — on honore l'intention exprimee deux
    fois plutot que d'afficher un texte casse au commercant : ticket force,
    resume = raw_text a defaut de mieux extractible."""
    import agent.graph.nodes as nodes_module

    calls = []

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            calls.append(messages)
            return _FakeAnnouncementOnlyMessage()

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())
    # Filet final anti hors-sujet (nodes.py) : appelle Qdrant/LLM reels si le
    # ticket se cree sans autre signal fort — mocke a True ici, ces tests
    # portent sur la fiabilite du tool-calling, pas la pertinence du sujet
    # (deja couverte par tests/test_offtopic_ticket_gate.py).
    monkeypatch.setattr(nodes_module, "is_relevant_to_tpe_support", lambda *a, **kw: True)

    result = decide_and_respond_node(dict(_BASE_STATE))

    assert len(calls) == 2  # une seule relance tentee, pas de boucle infinie
    assert result["should_create_ticket"] is True
    assert result["response"] == _BASE_STATE["raw_text"]


class _FakeBrokenJsonToolCallMessage:
    content = 'escalate_to_ticket({"summary": "Le commercant a demande un rouleau de papier."})'
    tool_calls = []


def test_announcement_extracts_summary_from_broken_json_text(monkeypatch):
    """Le modele ecrit parfois l'appel d'outil comme texte JSON-esque au
    lieu d'un vrai tool_call — on en extrait le resume plutot que de se
    rabattre sur raw_text quand c'est possible."""
    import agent.graph.nodes as nodes_module

    calls = []

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            calls.append(messages)
            return _FakeBrokenJsonToolCallMessage()

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())
    # Filet final anti hors-sujet (nodes.py) : appelle Qdrant/LLM reels si le
    # ticket se cree sans autre signal fort — mocke a True ici, ces tests
    # portent sur la fiabilite du tool-calling, pas la pertinence du sujet
    # (deja couverte par tests/test_offtopic_ticket_gate.py).
    monkeypatch.setattr(nodes_module, "is_relevant_to_tpe_support", lambda *a, **kw: True)

    result = decide_and_respond_node(dict(_BASE_STATE))

    assert result["should_create_ticket"] is True
    assert result["response"] == "Le commercant a demande un rouleau de papier."


def test_neutral_response_without_tool_call_never_retries(monkeypatch):
    """Une reponse normale (pas d'annonce d'escalade) ne doit jamais
    declencher de relance — un seul appel LLM, comportement inchange."""
    import agent.graph.nodes as nodes_module

    calls = []

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            calls.append(messages)
            return _FakeNeutralMessage()

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())
    # Filet final anti hors-sujet (nodes.py) : appelle Qdrant/LLM reels si le
    # ticket se cree sans autre signal fort — mocke a True ici, ces tests
    # portent sur la fiabilite du tool-calling, pas la pertinence du sujet
    # (deja couverte par tests/test_offtopic_ticket_gate.py).
    monkeypatch.setattr(nodes_module, "is_relevant_to_tpe_support", lambda *a, **kw: True)

    result = decide_and_respond_node(dict(_BASE_STATE))

    assert len(calls) == 1
    assert result["should_create_ticket"] is False
    assert result["response"] == "Pouvez-vous préciser le message exact affiché ?"
