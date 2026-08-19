"""
Observé en réel : "c'est quoi le prix d'un iPhone 15" a fini par créer un
VRAI ticket back-office — le LLM (qwen2.5) l'a traité comme une "demande
directe" légitime (au même titre que "je veux un rouleau de papier"). Un
ajustement du prompt système s'est avéré trop fragile (le tool-calling de
qwen2.5 perd en fiabilité dès qu'on touche à cette zone du prompt). Détection
déterministe en amont à la place, même famille que le guardrail codes
critiques — bypass total du LLM, comme test_merchant_profile_guardrail.py le
fait déjà pour le mismatch de profil commerçant.
"""
from __future__ import annotations

import uuid

import agent.orchestrator as orchestrator


def _fresh_session_id() -> str:
    return f"test-offtopic-{uuid.uuid4().hex[:8]}"


def test_offtopic_message_never_reaches_the_graph(monkeypatch):
    sid = _fresh_session_id()
    # Si le garde-fou echoue, le flux tomberait sur compiled_graph.invoke —
    # on le fait planter volontairement pour prouver qu'il n'est JAMAIS appele.
    monkeypatch.setattr(
        orchestrator.compiled_graph, "invoke", lambda state: (_ for _ in ()).throw(AssertionError("graph invoked"))
    )

    result = orchestrator.process_message(sid, "3", "c'est quoi le prix d'un iPhone 15")

    assert result["critical"] is False
    assert result["ticket"] is None
    assert "TPE" in result["response"]
    assert result["session_closed"] is True


def test_offtopic_message_never_creates_ticket_and_resets_counter(monkeypatch):
    sid = _fresh_session_id()
    monkeypatch.setattr(
        orchestrator.compiled_graph, "invoke", lambda state: (_ for _ in ()).throw(AssertionError("graph invoked"))
    )

    result = orchestrator.process_message(sid, "3", "quelle est la météo aujourd'hui")

    assert result["ticket"] is None
    assert result.get("turns_without_resolution") is None or result["turns_without_resolution"] == 0


def test_real_tpe_message_still_reaches_the_graph(monkeypatch):
    """Le garde-fou ne doit jamais intercepter un vrai message TPE — on
    verifie que le graphe EST bien appele dans ce cas (comportement inverse
    du test precedent)."""
    sid = _fresh_session_id()
    called = {"invoked": False}

    def fake_invoke(state):
        called["invoked"] = True
        return {"response": "reponse normale", "should_create_ticket": False}

    monkeypatch.setattr(orchestrator.compiled_graph, "invoke", fake_invoke)
    monkeypatch.setattr(orchestrator, "rephrase_for_display", lambda text, language: text)

    orchestrator.process_message(sid, "3", "mon TPE ne s'allume plus")

    assert called["invoked"] is True


def test_brunch_then_single_character_never_reaches_graph(monkeypatch):
    sid = _fresh_session_id()
    monkeypatch.setattr(orchestrator, "is_relevant_to_tpe_support", lambda *args, **kwargs: False)
    monkeypatch.setattr(
        orchestrator.compiled_graph, "invoke", lambda state: (_ for _ in ()).throw(AssertionError("graph invoked"))
    )

    first = orchestrator.process_message(sid, "3", "propose moi des endroits pour faire un bon brunch")
    second = orchestrator.process_message(sid, "3", "p")

    assert first["ticket"] is None
    assert second["ticket"] is None
    assert first["session_closed"] is True
    assert second["session_closed"] is True
    assert "terminée" in second["response"]
    history = orchestrator.session_service.get_session(sid)["history"]
    assert all(turn.get("context_eligible") is False for turn in history)


def test_reply_to_bots_own_clarifying_question_never_treated_as_offtopic(monkeypatch):
    """Observé en réel : "problème d'alimentation" envoyé juste après que le
    bot ait demandé une précision ("Pourriez-vous préciser quel problème
    vous rencontrez... ? Par exemple, avez-vous des problèmes... ou une
    connexion réseau qui ne fonctionne pas.") était bloqué à tort par le
    filtre hors-sujet — diagnosed_intent encore None (1re question du
    graphe classée "unknown"), score sémantique trop bas (message court) et
    le LLM de classification dédié répondant NO malgré l'historique fourni.
    Une réponse à une question posée par le bot lui-même ne peut, par
    construction, pas être hors-sujet. Reproduit aussi le cas exact qui a
    rendu le 1er correctif non déterministe : la question du bot se termine
    par un POINT (les exemples après le "?" initial), pas un "?" — d'où la
    détection par présence du "?" n'importe où dans le texte, pas seulement
    en fin de chaîne. Voir orchestrator.py::_last_message_was_clarifying_question."""
    sid = _fresh_session_id()
    monkeypatch.setattr(
        orchestrator.compiled_graph,
        "invoke",
        lambda state: {"response": "Voici la procédure...", "should_create_ticket": False},
    )
    monkeypatch.setattr(orchestrator, "rephrase_for_display", lambda text, language: text)
    monkeypatch.setattr(
        orchestrator,
        "is_relevant_to_tpe_support",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("semantic gate called")),
    )

    session = orchestrator.session_service.get_or_create_session(sid, "3")
    session = orchestrator.session_service.append_turn(
        session,
        "comment je branche tpe",
        "Pourriez-vous préciser quel problème vous rencontrez lors de la "
        "connexion de votre TPE ? Par exemple, avez-vous des problèmes avec "
        "l'affichage d'erreur, le fonctionnement en mode test ou une "
        "connexion réseau qui ne fonctionne pas.",
        resolved=False,
    )
    orchestrator.session_service.save_session(sid, session)

    result = orchestrator.process_message(sid, "3", "probleme d alimentation")

    assert result["ticket"] is None
    assert "LanaCash" not in result["response"]


def test_ecommerce_and_affiliation_are_in_scope_without_qdrant_or_llm_gate(monkeypatch):
    called = []
    monkeypatch.setattr(
        orchestrator,
        "is_relevant_to_tpe_support",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("semantic gate called")),
    )
    monkeypatch.setattr(
        orchestrator.compiled_graph,
        "invoke",
        lambda state: called.append(state) or {"response": "réponse métier", "should_create_ticket": False},
    )
    monkeypatch.setattr(orchestrator, "rephrase_for_display", lambda text, language: text)

    orchestrator.process_message(_fresh_session_id(), None, "mon webhook e-commerce retourne 401")
    orchestrator.process_message(_fresh_session_id(), None, "je veux une affiliation TPE et e-commerce")

    assert len(called) == 2


def test_short_acknowledgment_after_critical_code_never_treated_as_offtopic(monkeypatch):
    """Observé en réel : "ok" envoyé juste après une alerte code critique (97)
    était renvoyé vers le filtre hors-sujet (le guardrail critique
    court-circuite classify_intent, donc diagnosed_intent reste None — aucune
    des autres exemptions ne couvrait "ok") et fermait la session, comme si
    le commerçant changeait de sujet — alors que c'est la reaction la plus
    naturelle a un message de securite. Voir normalizer.py::is_short_support_reply.
    "ok" n'est ni critique ni hors-sujet : il doit atteindre le graphe
    normalement, comme n'importe quel autre message exploitable."""
    sid = _fresh_session_id()
    monkeypatch.setattr(
        orchestrator.compiled_graph,
        "invoke",
        lambda state: {"response": "Autre chose à signaler ?", "should_create_ticket": False},
    )
    monkeypatch.setattr(orchestrator, "rephrase_for_display", lambda text, language: text)

    critical = orchestrator.process_message(sid, "3", "code erreur 97")
    assert critical["critical"] is True

    ack = orchestrator.process_message(sid, "3", "ok")

    assert "terminée" not in ack["response"]
    assert "LanaCash" not in ack["response"]
    assert orchestrator.session_service.get_session(sid).get("closed") is not True
