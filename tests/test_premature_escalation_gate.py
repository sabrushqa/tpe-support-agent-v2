"""
Observé en réel (revue de session Redis) : sur "mon TPE n'arrive plus à se
connecter en wifi" — 1er message de la conversation, kb_fix retrouvé avec 5
étapes concrètes (procédure WiFi) — qwen2.5 appelle escalate_to_ticket
DIRECTEMENT au tour 1 (turns_without_resolution=0), sans jamais présenter
les étapes au commerçant, et fabrique en plus dans le résumé du ticket que
le commerçant "a déjà tenté" ces étapes "sans succès" — alors qu'aucun
échange précédent n'existe. Contraire à la fois à la consigne du prompt
("N'appelle escalate_to_ticket que si le problème persiste clairement
malgré les échanges précédents") et à la RÈGLE ABSOLUE anti-fabrication —
les deux ne sont que du texte de prompt, donc pas fiables à 100% (qwen2.5
en local, même limite que partout ailleurs dans nodes.py). Garde-fou
déterministe symétrique à celui du filet hors-sujet : si un kb_fix existe
et n'a jamais été montré dans l'historique de cette conversation, on sert
la procédure au lieu de créer le ticket. Voir
agent/graph/nodes.py::_kb_fix_already_shown.
"""
from __future__ import annotations

from agent.graph.nodes import decide_and_respond_node, retrieve_kb_node


class _FakePrematureTicketMessage:
    content = ""

    def __init__(self, summary: str):
        self.tool_calls = [{"name": "escalate_to_ticket", "args": {"summary": summary}}]


_KB_FIX_WIFI = (
    "voici ce que je recommande pour votre TPE :\n\n"
    "Problème WiFi :\n"
    "1. Vérifier que le WiFi est activé sur le TPE (menu Paramètres)\n"
    "2. Redémarrer le routeur/box (débrancher 30 sec)\n"
    "3. Rapprocher le TPE du routeur\n"
    "4. Vérifier le mot de passe WiFi dans les paramètres TPE\n"
    "5. Oublier le réseau et se reconnecter\n\n"
    "❓ Est-ce que ces étapes ont résolu le problème ?"
)


def test_first_turn_escalation_blocked_when_kb_fix_never_shown(monkeypatch):
    """Reproduit le cas reel exact : le LLM escalade des le 1er tour malgre
    un kb_fix disponible jamais presente — le filet doit servir la
    procedure a la place, sans creer de ticket."""
    import agent.graph.nodes as nodes_module

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            return _FakePrematureTicketMessage(
                "Votre terminal ne peut plus se connecter au WiFi. Vous avez "
                "tenté de vérifier le WiFi, redémarrer le routeur et "
                "rapprocher le TPE sans succès."
            )

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())
    monkeypatch.setattr(nodes_module, "is_relevant_to_tpe_support", lambda *a, **kw: True)

    state = {
        "raw_text": "mon TPE n'arrive plus à se connecter en wifi",
        "language": "fr",
        "error_code": None,
        "kb_fix": _KB_FIX_WIFI,
        "turns_without_resolution": 0,
        "history": [],
    }
    result = decide_and_respond_node(state)

    assert result["should_create_ticket"] is False
    assert result["response"] == _KB_FIX_WIFI


def test_escalation_allowed_once_kb_fix_already_shown(monkeypatch):
    """Regression check symetrique : si la procedure a deja ete presentee
    au tour precedent et que le commercant confirme que ca persiste,
    l'escalade doit fonctionner normalement (le filet ne doit pas bloquer
    indefiniment)."""
    import agent.graph.nodes as nodes_module

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            return _FakePrematureTicketMessage(
                "Problème de connexion WiFi persistant malgré les étapes proposées."
            )

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())
    monkeypatch.setattr(nodes_module, "is_relevant_to_tpe_support", lambda *a, **kw: True)

    state = {
        "raw_text": "j'ai tout essayé, ça marche toujours pas",
        "language": "fr",
        "error_code": None,
        "kb_fix": _KB_FIX_WIFI,
        "turns_without_resolution": 1,
        "history": [
            {"role": "user", "text": "mon TPE n'arrive plus à se connecter en wifi"},
            {"role": "assistant", "text": _KB_FIX_WIFI},
        ],
    }
    result = decide_and_respond_node(state)

    assert result["should_create_ticket"] is True


def test_retrieve_kb_node_populates_priority_metadata(monkeypatch):
    """retrieve_kb_node doit peupler kb_can_self_fix/kb_needs_ticket depuis
    le document KB retrouvé, pas seulement kb_fix — sinon le filet de
    decide_and_respond_node retombe silencieusement sur le comportement par
    défaut (None) même quand le KB a une réponse explicite."""
    import agent.graph.nodes as nodes_module

    monkeypatch.setattr(nodes_module, "search_kb", lambda **kw: "Procédure trouvée.")
    monkeypatch.setattr(
        nodes_module,
        "search_kb_priority",
        lambda **kw: {"can_self_fix": False, "needs_ticket": True},
    )

    result = retrieve_kb_node({"raw_text": "erreur code 58", "language": "fr", "error_code": "58"})

    assert result["kb_fix"] == "Procédure trouvée."
    assert result["kb_can_self_fix"] is False
    assert result["kb_needs_ticket"] is True


def test_retrieve_kb_node_no_priority_lookup_when_no_fix_found(monkeypatch):
    """Pas la peine d'interroger le KB une 2e fois pour les métadonnées si
    aucune procédure n'a été trouvée du tout."""
    import agent.graph.nodes as nodes_module

    monkeypatch.setattr(nodes_module, "search_kb", lambda **kw: None)
    monkeypatch.setattr(
        nodes_module,
        "search_kb_priority",
        lambda **kw: (_ for _ in ()).throw(AssertionError("search_kb_priority ne devrait pas etre appele")),
    )

    result = retrieve_kb_node({"raw_text": "bonjour", "language": "fr", "error_code": None})

    assert result == {"kb_fix": None}


def test_can_self_fix_false_allows_immediate_escalation(monkeypatch):
    """can_self_fix=False (ex. code 58 — 'transaction non autorisée pour ce
    terminal', pas une alerte fraude critique donc pas interceptée par le
    garde-fou critical_codes.py plus en amont, mais aucune étape d'auto-
    dépannage réelle selon le KB) : l'escalade immédiate au 1er tour doit
    être autorisée, sans exiger que la procédure ait déjà été montrée."""
    import agent.graph.nodes as nodes_module

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            return _FakePrematureTicketMessage("Erreur code 58 détectée sur le terminal.")

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())
    monkeypatch.setattr(nodes_module, "is_relevant_to_tpe_support", lambda *a, **kw: True)

    state = {
        "raw_text": "erreur code 58 sur mon terminal",
        "language": "fr",
        "error_code": "58",
        "kb_fix": "Ce type de transaction n'est pas autorisé pour votre terminal :\n1. Vérifiez...",
        "kb_can_self_fix": False,
        "kb_needs_ticket": True,
        "turns_without_resolution": 0,
        "history": [],
    }
    result = decide_and_respond_node(state)

    assert result["should_create_ticket"] is True


def test_needs_ticket_false_never_creates_ticket_even_if_llm_tries(monkeypatch):
    """needs_ticket=False (ex. code 05 — banque du client refuse, pas un
    problème TPE) : même si le LLM appelle escalate_to_ticket, aucun ticket
    ne doit être créé — un ticket LanaCash ne résoudrait rien ici."""
    import agent.graph.nodes as nodes_module

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            return _FakePrematureTicketMessage("Le commerçant signale une transaction refusée (code 05).")

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())
    monkeypatch.setattr(nodes_module, "is_relevant_to_tpe_support", lambda *a, **kw: True)

    kb_fix = "La banque refuse la transaction. Le client doit appeler sa banque pour comprendre."
    state = {
        "raw_text": "ca marche toujours pas",
        "language": "fr",
        "error_code": "05",
        "kb_fix": kb_fix,
        "kb_can_self_fix": False,
        "kb_needs_ticket": False,
        "turns_without_resolution": 1,
        "history": [
            {"role": "user", "text": "erreur code 05 transaction refusee"},
            {"role": "assistant", "text": kb_fix},
        ],
    }
    result = decide_and_respond_node(state)

    assert result["should_create_ticket"] is False
    assert result["response"] == kb_fix


def test_resolution_confirmation_never_creates_ticket_even_with_hallucinated_tool_call(monkeypatch):
    """Observé en réel (rejoué ~1 fois sur 3 à cause de la température du
    modèle) : "Oui c'est bon merci maintenant il est fonctionnel." envoyé
    juste après la procédure écran noir a fait appeler escalate_to_ticket à
    qwen2.5 avec un résumé fabriqué de toutes pièces — "TPE toujours
    éteinte après redémarrage... problème matérielle" — contredisant
    directement le message du commerçant. is_resolution_confirmation est un
    filet ABSOLU, prioritaire sur tout le reste : une confirmation de
    résolution ne doit jamais pouvoir déclencher un ticket, quel que soit
    ce que l'outil a été appelé avec."""
    import agent.graph.nodes as nodes_module

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            return _FakePrematureTicketMessage(
                "TPE toujours éteinte après redémarrage, vérification de "
                "l'alimentation électrique : problème matérielle"
            )

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())
    monkeypatch.setattr(nodes_module, "is_relevant_to_tpe_support", lambda *a, **kw: True)

    kb_fix = "Écran noir :\n1. Appuyer sur le bouton ON/OFF pendant 10 secondes\n..."
    state = {
        "raw_text": "Oui c est bon merci maintenant il est fonctionnel.",
        "language": "fr",
        "error_code": None,
        "kb_fix": kb_fix,
        "kb_can_self_fix": True,
        "kb_needs_ticket": True,
        "turns_without_resolution": 1,
        "history": [
            {"role": "user", "text": "j'ai un problème d'écran noir sur mon TPE"},
            {"role": "assistant", "text": kb_fix},
        ],
    }
    result = decide_and_respond_node(state)

    assert result["should_create_ticket"] is False
    assert "éteinte" not in result["response"]
    assert "problème matérielle" not in result["response"]


def test_escalation_without_kb_fix_never_blocked(monkeypatch):
    """Le filet ne doit s'appliquer que si un kb_fix existe (voir la
    RÈGLE demande directe / action hors de portée du system prompt) — une
    demande directe sans kb_fix associe (ex. rouleau de papier) doit
    toujours pouvoir escalader immediatement."""
    import agent.graph.nodes as nodes_module

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            return _FakePrematureTicketMessage("Le commerçant demande un rouleau de papier.")

    monkeypatch.setattr(nodes_module, "ChatOllama", lambda *a, **kw: FakeLLM())
    monkeypatch.setattr(nodes_module, "is_relevant_to_tpe_support", lambda *a, **kw: True)

    state = {
        "raw_text": "il me faut un rouleau de papier",
        "language": "fr",
        "error_code": None,
        "kb_fix": None,
        "turns_without_resolution": 0,
        "history": [],
    }
    result = decide_and_respond_node(state)

    assert result["should_create_ticket"] is True
