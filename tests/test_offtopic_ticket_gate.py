"""
Observé en réel : une conversation entière sur des "robes" (jamais un mot
lié au TPE — le classifieur ML DarijaBERT classait pourtant "robe noire ou
robe vert" comme "hardware" à 99,9% de confiance) a fini par créer un VRAI
ticket back-office ("le commerçant demande comment annuler une commande
chez Zara"), le LLM ayant même recommandé des boutiques de vêtements en
ligne (Zara, H&M, ASOS...) avant d'escalader. Aucune détection de sujet
n'étant fiable en amont (prompt système, classifieur ML), le dernier filet
porte directement sur l'action irréversible : decide_and_respond_node doit
refuser de créer le ticket si la conversation est clairement hors-sujet,
quel que soit le mécanisme qui a décidé d'escalader (tool-call LLM, seuil
forcé, intention répétée). Voir agent/graph/nodes.py (filet final) et
agent/guardrail/normalizer.py::is_offtopic.
"""
from __future__ import annotations

from agent.graph.nodes import decide_and_respond_node


class _FakeOfftopicTicketMessage:
    content = "peu importe"

    def __init__(self, summary: str):
        self.tool_calls = [{"name": "escalate_to_ticket", "args": {"summary": summary}}]


class _FakeLegitTicketMessage:
    content = "peu importe"

    def __init__(self, summary: str):
        self.tool_calls = [{"name": "escalate_to_ticket", "args": {"summary": summary}}]


def test_offtopic_not_covered_by_keywords_still_blocked_via_semantic_layer(monkeypatch):
    """Observé en réel une 2e fois, après le fix mots-clés du cas "robe" :
    une conversation sur "boulangerie pour des bon macaron" a quand même créé
    un ticket. Cause : classify_intent (DarijaBERT) a classé ce message
    "network" avec confiance, ce qui rend diagnosed_intent "sticky" et
    désactive le filtre sémantique en AMONT (orchestrator.py) pour tout le
    reste de la session — et "macaron"/"boulangerie" n'est dans aucune liste
    de mots-clés. Le filet FINAL (ce test) doit rattraper ce cas via
    is_relevant_to_tpe_support (Qdrant + LLM dédié), pas seulement is_offtopic
    (mots-clés) qui ne suffit pas ici."""
    import agent.graph.nodes as nodes_module

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            return _FakeOfftopicTicketMessage("Le commerçant recommande des boulangeries pour des macarons.")

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())
    monkeypatch.setattr(nodes_module, "is_relevant_to_tpe_support", lambda *a, **kw: False)

    state = {
        "raw_text": "OUI OU SE TROUVE MACARON",
        "language": "fr",
        "error_code": None,
        "kb_fix": None,
        "turns_without_resolution": 0,
        "history": [
            {"role": "user", "text": "RECOMMNDE MOI DES BOULANGERIE POUR DES BON MACARON"},
            {"role": "assistant", "text": "Pourriez-vous préciser quel problème vous rencontrez ?"},
            {"role": "user", "text": "OUI PROPOSE MOI JE SUIS A CASA"},
            {"role": "assistant", "text": "Pourriez-vous préciser quel problème vous rencontrez ?"},
        ],
    }
    result = decide_and_respond_node(state)

    assert result["should_create_ticket"] is False
    assert "macaron" not in result["response"].lower()
    assert "boulangerie" not in result["response"].lower()


def test_offtopic_conversation_blocks_ticket_creation(monkeypatch):
    """Reproduit le scenario reel : le LLM DECIDE quand meme d'escalader
    (tool_call reel, pas juste une annonce ratee) sur une conversation
    hors-sujet — le filet final doit bloquer malgre tout."""
    import agent.graph.nodes as nodes_module

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            return _FakeOfftopicTicketMessage("Le commerçant demande comment annuler une commande chez Zara.")

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())

    state = {
        "raw_text": "j ai changer d avis quelle les prix des robe en zara",
        "language": "fr",
        "error_code": None,
        "kb_fix": None,
        "turns_without_resolution": 0,
        "history": [
            {"role": "user", "text": "robe noire ou robe vert"},
            {"role": "assistant", "text": "Pouvez-vous préciser votre demande ?"},
            {"role": "user", "text": "propose moi des store pour acheter des robes"},
            {"role": "assistant", "text": "Vous pouvez consulter Zara, H&M, ASOS..."},
        ],
    }
    result = decide_and_respond_node(state)

    assert result["should_create_ticket"] is False
    assert "Zara" not in result["response"]


def test_legit_conversation_still_creates_ticket(monkeypatch):
    """Le filet ne doit jamais bloquer une vraie escalade TPE — regression
    check symetrique du test precedent."""
    import agent.graph.nodes as nodes_module

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            return _FakeLegitTicketMessage("Le TPE-000003 ne s'allume plus malgré plusieurs tentatives.")

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())

    state = {
        "raw_text": "toujours rien",
        "language": "fr",
        "error_code": None,
        "kb_fix": None,
        "turns_without_resolution": 0,
        "history": [
            {"role": "user", "text": "mon TPE ne s'allume plus"},
            {"role": "assistant", "text": "Avez-vous vérifié l'alimentation ?"},
        ],
    }
    result = decide_and_respond_node(state)

    assert result["should_create_ticket"] is True


def test_vague_complaint_without_tpe_keyword_still_escalates(monkeypatch):
    """Regression check specifique : une plainte vague ("ca marche pas",
    "toujours pas") qui ne mentionne JAMAIS explicitement TPE/terminal ne
    doit pas etre bloquee a tort — seule une conversation OFF-TOPIC
    CONFIRMEE (marqueur hors-sujet, pas juste absence de mot-cle TPE) doit
    l'etre. Cas reellement observe le meme jour. is_relevant_to_tpe_support
    mocke a True : verifie mesure en reel independamment ("ca marche pas"
    score 0.428, au-dessus du seuil de confiance directe — voir
    topic_relevance_tool.py) — pas la peine de dependre de Qdrant/Ollama
    reels pour ce test de la logique du filet, deja couverts ailleurs."""
    import agent.graph.nodes as nodes_module

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            return _FakeLegitTicketMessage("Le TPE-000003 ne fonctionne pas depuis plusieurs tentatives.")

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())
    monkeypatch.setattr(nodes_module, "is_relevant_to_tpe_support", lambda *a, **kw: True)

    state = {
        "raw_text": "toujours pas",
        "language": "fr",
        "error_code": None,
        "kb_fix": None,
        "turns_without_resolution": 0,
        "history": [
            {"role": "user", "text": "bonjour"},
            {"role": "assistant", "text": "Comment puis-je vous aider ?"},
            {"role": "user", "text": "ça marche pas"},
            {"role": "assistant", "text": "Pouvez-vous préciser ?"},
        ],
    }
    result = decide_and_respond_node(state)

    assert result["should_create_ticket"] is True


def test_error_code_present_bypasses_offtopic_gate(monkeypatch):
    """Un code d'erreur present est un signal de pertinence a lui seul,
    meme si aucun mot-cle TPE explicite n'apparait dans le texte.
    kb_fix est deja present dans l'historique (1. ...) : le filet
    anti-escalade-prematuree (_kb_fix_already_shown) ne doit donc pas
    interferer avec ce test, qui porte uniquement sur le filet hors-sujet."""
    import agent.graph.nodes as nodes_module

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            return _FakeLegitTicketMessage("Code 41 persiste malgré plusieurs tentatives.")

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())

    kb_fix = "Procédure confirmée pour le code 41 :\n1. Ne pas effectuer la transaction."
    state = {
        "raw_text": "toujours le meme probleme",
        "language": "fr",
        "error_code": "41",
        "kb_fix": kb_fix,
        "turns_without_resolution": 1,
        "history": [
            {"role": "user", "text": "code 41"},
            {"role": "assistant", "text": kb_fix},
        ],
    }
    result = decide_and_respond_node(state)

    assert result["should_create_ticket"] is True
