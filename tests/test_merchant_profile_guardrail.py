"""
Le chatbot doit savoir AVEC QUI il parle avant de traiter un message : un
commerçant affilié E_COMMERCE pur n'a pas de TPE physique (voir
ChatbotMerchantProfileResponse côté Spring — supportsTpe=false). Sans ce
garde-fou, "j'ai un problème TPE" envoyé par ce profil serait traité comme
un vrai cas TPE (et pourrait déclencher un ticket TPE pour un appareil que
le commerçant ne possède pas). Ces tests exercent orchestrator.process_message
directement (vraie session Redis), en mockant uniquement l'appel réseau vers
Spring (merchant_profile_tool) — comme test_shared_token_auth.py le fait déjà
pour bypasser le LLM sur le cas critical-code.
"""
from __future__ import annotations

import uuid

import agent.orchestrator as orchestrator


def _fresh_session_id() -> str:
    return f"test-mismatch-{uuid.uuid4().hex[:8]}"


def test_pure_ecommerce_merchant_gets_redirect_instead_of_tpe_flow(monkeypatch):
    sid = _fresh_session_id()
    monkeypatch.setattr(
        orchestrator,
        "fetch_merchant_profile",
        lambda merchant_id: {"commercantId": 42, "typeAffiliation": "E_COMMERCE", "supportsTpe": False, "supportsEcommerce": True},
    )
    # Si le garde-fou echoue, le flux tomberait sur compiled_graph.invoke —
    # on le fait planter volontairement pour prouver qu'il n'est JAMAIS appele.
    monkeypatch.setattr(orchestrator.compiled_graph, "invoke", lambda state: (_ for _ in ()).throw(AssertionError("graph invoked")))

    result = orchestrator.process_message(sid, "42", "j'ai un problème avec mon TPE, il ne s'allume plus")

    assert result["critical"] is False
    assert result["ticket"] is None
    assert "e-commerce" in result["response"].lower()
    assert "TPE" in result["response"]


def test_merchant_profile_is_cached_after_first_fetch(monkeypatch):
    sid = _fresh_session_id()
    call_count = {"n": 0}

    def fake_fetch(merchant_id):
        call_count["n"] += 1
        return {"commercantId": 42, "typeAffiliation": "E_COMMERCE", "supportsTpe": False, "supportsEcommerce": True}

    monkeypatch.setattr(orchestrator, "fetch_merchant_profile", fake_fetch)
    monkeypatch.setattr(orchestrator.compiled_graph, "invoke", lambda state: (_ for _ in ()).throw(AssertionError("graph invoked")))

    # Des messages explicitement liés au TPE gardent ce test unitaire : un
    # texte générique déclencherait légitimement le classifieur sémantique
    # externe et transformerait ce test de cache en test réseau Hugging Face.
    orchestrator.process_message(sid, "42", "premier problème TPE")
    orchestrator.process_message(sid, "42", "deuxième problème TPE")

    assert call_count["n"] == 1


def test_tpe_merchant_is_not_blocked_by_guardrail(monkeypatch):
    sid = _fresh_session_id()
    monkeypatch.setattr(
        orchestrator,
        "fetch_merchant_profile",
        lambda merchant_id: {"commercantId": 7, "typeAffiliation": "TPE", "supportsTpe": True, "supportsEcommerce": False},
    )
    monkeypatch.setattr(
        orchestrator.compiled_graph,
        "invoke",
        lambda state: {"response": "reponse normale du graphe", "should_create_ticket": False},
    )

    result = orchestrator.process_message(sid, "7", "mon TPE affiche un ecran noir")

    assert result["response"] == "reponse normale du graphe"


def test_unknown_merchant_profile_does_not_block_flow(monkeypatch):
    """Spring down / merchant_id inconnu -> on degrade vers le comportement
    normal plutot que de bloquer tout le monde par excès de prudence."""
    sid = _fresh_session_id()
    monkeypatch.setattr(orchestrator, "fetch_merchant_profile", lambda merchant_id: None)
    monkeypatch.setattr(
        orchestrator.compiled_graph,
        "invoke",
        lambda state: {"response": "reponse normale du graphe", "should_create_ticket": False},
    )

    result = orchestrator.process_message(sid, "999", "mon TPE ne repond plus")

    assert result["response"] == "reponse normale du graphe"


def test_pure_tpe_merchant_mentioning_ecommerce_gets_redirect(monkeypatch):
    """Symetrique du cas E_COMMERCE pur : un commerçant TPE seul
    (supportsEcommerce=false) qui parle d'e-commerce ne doit pas recevoir un
    diagnostic TPE hors-sujet ("your LanaCash terminal in your eCommerce
    setup?", observe en reel avant ce fix)."""
    sid = _fresh_session_id()
    monkeypatch.setattr(
        orchestrator,
        "fetch_merchant_profile",
        lambda merchant_id: {"commercantId": 3, "typeAffiliation": "TPE", "supportsTpe": True, "supportsEcommerce": False},
    )
    monkeypatch.setattr(orchestrator.compiled_graph, "invoke", lambda state: (_ for _ in ()).throw(AssertionError("graph invoked")))

    result = orchestrator.process_message(sid, "3", "i have problem in my ecommerce")

    assert result["critical"] is False
    assert result["ticket"] is None
    assert "e-commerce" in result["response"].lower()
    assert "TPE" in result["response"]


def test_pure_tpe_merchant_without_ecommerce_keyword_is_not_blocked(monkeypatch):
    sid = _fresh_session_id()
    monkeypatch.setattr(
        orchestrator,
        "fetch_merchant_profile",
        lambda merchant_id: {"commercantId": 3, "typeAffiliation": "TPE", "supportsTpe": True, "supportsEcommerce": False},
    )
    monkeypatch.setattr(
        orchestrator.compiled_graph,
        "invoke",
        lambda state: {"response": "reponse normale du graphe", "should_create_ticket": False},
    )

    result = orchestrator.process_message(sid, "3", "hello")

    assert result["response"] == "reponse normale du graphe"


def test_combined_affiliation_merchant_mentioning_ecommerce_is_not_blocked(monkeypatch):
    sid = _fresh_session_id()
    monkeypatch.setattr(
        orchestrator,
        "fetch_merchant_profile",
        lambda merchant_id: {
            "commercantId": 5, "typeAffiliation": "ENCAISSEMENT_ET_ECOMMERCE",
            "supportsTpe": True, "supportsEcommerce": True,
        },
    )
    monkeypatch.setattr(
        orchestrator.compiled_graph,
        "invoke",
        lambda state: {"response": "reponse normale du graphe", "should_create_ticket": False},
    )

    result = orchestrator.process_message(sid, "5", "j'ai un problème avec mon site e-commerce")

    assert result["response"] == "reponse normale du graphe"


def test_ecommerce_only_merchant_requesting_tpe_affiliation_reaches_graph(monkeypatch):
    """Observé en réel : "je veux une affiliation TPE et e-commerce" envoyé
    par un commerçant e-commerce pur (supportsTpe=False) était intercepté
    par le garde-fou mismatch et renvoyé vers "contactez votre conseiller
    commercial" — alors que c'est exactement la demande que documente
    affiliation_tpe/affiliation_combined dans le KB (needs_ticket=True, le
    chatbot doit transmettre). Le mismatch EST la raison de la demande, pas
    une confusion à corriger."""
    sid = _fresh_session_id()
    monkeypatch.setattr(
        orchestrator,
        "fetch_merchant_profile",
        lambda merchant_id: {"commercantId": 42, "typeAffiliation": "E_COMMERCE", "supportsTpe": False, "supportsEcommerce": True},
    )
    monkeypatch.setattr(
        orchestrator.compiled_graph,
        "invoke",
        lambda state: {"response": "reponse normale du graphe", "should_create_ticket": False},
    )

    result = orchestrator.process_message(sid, "42", "je veux une affiliation TPE en plus de mon e-commerce")

    assert result["response"] == "reponse normale du graphe"


def test_tpe_only_merchant_requesting_ecommerce_affiliation_reaches_graph(monkeypatch):
    """Symétrique : un commerçant TPE pur (supportsEcommerce=False) qui
    demande une affiliation e-commerce ne doit pas être bloqué par le
    garde-fou mismatch — voir affiliation_ecommerce dans le KB."""
    sid = _fresh_session_id()
    monkeypatch.setattr(
        orchestrator,
        "fetch_merchant_profile",
        lambda merchant_id: {"commercantId": 3, "typeAffiliation": "TPE", "supportsTpe": True, "supportsEcommerce": False},
    )
    monkeypatch.setattr(
        orchestrator.compiled_graph,
        "invoke",
        lambda state: {"response": "reponse normale du graphe", "should_create_ticket": False},
    )

    result = orchestrator.process_message(sid, "3", "je veux une affiliation e-commerce")

    assert result["response"] == "reponse normale du graphe"


def test_combined_affiliation_merchant_in_ecommerce_space_blocks_tpe(monkeypatch):
    """Bug remonté en réel : un commerçant ENCAISSEMENT_ET_ECOMMERCE consultant
    l'espace e-commerce du portail (profileSwitcher côté React) recevait quand
    même un diagnostic TPE, car Spring renvoie toujours supportsTpe=True pour
    ce type — l'espace actif est un état purement front. active_profile
    corrige ça."""
    sid = _fresh_session_id()
    monkeypatch.setattr(
        orchestrator,
        "fetch_merchant_profile",
        lambda merchant_id: {
            "commercantId": 5, "typeAffiliation": "ENCAISSEMENT_ET_ECOMMERCE",
            "supportsTpe": True, "supportsEcommerce": True,
        },
    )
    monkeypatch.setattr(orchestrator.compiled_graph, "invoke", lambda state: (_ for _ in ()).throw(AssertionError("graph invoked")))

    result = orchestrator.process_message(sid, "5", "mon TPE ne s'allume plus", "E_COMMERCE")

    assert result["critical"] is False
    assert result["ticket"] is None
    assert "e-commerce" in result["response"].lower()
    assert "TPE" in result["response"]


def test_combined_affiliation_merchant_in_encaissement_space_blocks_ecommerce(monkeypatch):
    """Symétrique : espace ENCAISSEMENT actif -> les sujets e-commerce sont
    redirigés, même si le dossier supporte aussi l'e-commerce."""
    sid = _fresh_session_id()
    monkeypatch.setattr(
        orchestrator,
        "fetch_merchant_profile",
        lambda merchant_id: {
            "commercantId": 5, "typeAffiliation": "ENCAISSEMENT_ET_ECOMMERCE",
            "supportsTpe": True, "supportsEcommerce": True,
        },
    )
    monkeypatch.setattr(orchestrator.compiled_graph, "invoke", lambda state: (_ for _ in ()).throw(AssertionError("graph invoked")))

    result = orchestrator.process_message(sid, "5", "mon site e-commerce est en panne", "ENCAISSEMENT")

    assert result["critical"] is False
    assert result["ticket"] is None
    assert "TPE" in result["response"]


def test_combined_affiliation_active_profile_updates_across_turns(monkeypatch):
    """Le commerçant peut basculer d'espace en cours de session (pas de cache
    figé comme merchant_profile) : le garde-fou doit suivre le dernier espace
    signalé par le front, pas celui du 1er message."""
    sid = _fresh_session_id()
    monkeypatch.setattr(
        orchestrator,
        "fetch_merchant_profile",
        lambda merchant_id: {
            "commercantId": 5, "typeAffiliation": "ENCAISSEMENT_ET_ECOMMERCE",
            "supportsTpe": True, "supportsEcommerce": True,
        },
    )
    monkeypatch.setattr(
        orchestrator.compiled_graph,
        "invoke",
        lambda state: {"response": "reponse normale du graphe", "should_create_ticket": False},
    )

    blocked = orchestrator.process_message(sid, "5", "mon TPE ne s'allume plus", "E_COMMERCE")
    assert "e-commerce" in blocked["response"].lower()

    # Bascule vers l'espace ENCAISSEMENT (active_profile) : un message TPE
    # doit maintenant atteindre le graphe normalement (supportsTpe redevient
    # effectivement True pour ce tour).
    allowed = orchestrator.process_message(sid, "5", "mon TPE affiche un ecran noir", "ENCAISSEMENT")
    assert allowed["response"] == "reponse normale du graphe"


def test_no_merchant_id_skips_profile_fetch_entirely(monkeypatch):
    sid = _fresh_session_id()

    def fail_if_called(merchant_id):
        raise AssertionError("fetch_merchant_profile ne doit pas etre appele sans merchant_id")

    monkeypatch.setattr(orchestrator, "fetch_merchant_profile", fail_if_called)
    monkeypatch.setattr(
        orchestrator.compiled_graph,
        "invoke",
        lambda state: {"response": "reponse normale du graphe", "should_create_ticket": False},
    )

    result = orchestrator.process_message(sid, None, "bonjour")

    assert result["response"] == "reponse normale du graphe"
