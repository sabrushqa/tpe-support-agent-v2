"""
Le commerçant choisit explicitement son TPE dans le portail avant de
discuter (picker côté front, CommercantReclamationsPage.tsx) — pour réduire
l'hallucination du LLM (qui devait sinon deviner/redemander le modèle ou
l'emplacement du TPE) et pour que le ticket créé porte le contexte complet
(TPE, PDV, commerçant, villes) sans avoir à le recouper manuellement.
"""
from __future__ import annotations

from unittest.mock import patch

from agent.graph.nodes import _build_short_problem_label, _language_instruction, create_ticket_node
from agent.orchestrator import _build_device_context


def test_build_device_context_with_full_info():
    context = _build_device_context({
        "tpe_reference": "TPE-000003",
        "tpe_model": "Ingenico Move 5000",
        "pdv_nom": "PDV1_AEENO",
        "pdv_ville": "Casablanca",
        "merchant_name": "beny youness",
        "commercant_ville": "Casablanca",
    })
    assert context is not None
    assert "TPE-000003" in context
    assert "Ingenico Move 5000" in context
    assert "PDV1_AEENO" in context
    assert "Casablanca" in context
    assert "beny youness" in context


def test_build_device_context_returns_none_without_tpe_reference():
    assert _build_device_context({}) is None
    assert _build_device_context({"tpe_model": "Ingenico"}) is None


def test_build_device_context_degrades_gracefully_with_partial_info():
    context = _build_device_context({"tpe_reference": "TPE-000003"})
    assert context == "TPE TPE-000003"


def test_create_ticket_node_puts_device_context_before_kb_diagnosis():
    captured = {}

    def fake_create_ticket(**kwargs):
        captured.update(kwargs)
        return {"ticket_id": kwargs["ticket_id"], "status": "SYNCED"}

    with patch("agent.graph.nodes._create_ticket_call", side_effect=fake_create_ticket):
        create_ticket_node({
            "session_id": "abcdef123456",
            "intent": "hardware",
            "error_code": "41",
            "response": "Le TPE ne s'allume plus malgré plusieurs tentatives.",
            "kb_fix": "Procédure KB: vérifier le chargeur.",
            "device_context": "TPE TPE-000003 (Ingenico) situé au point de vente PDV1_AEENO, Casablanca — commerçant : beny youness (Casablanca)",
        })

    assert captured["ai_diagnosis"].startswith("TPE TPE-000003")
    assert "Procédure KB" in captured["ai_diagnosis"]
    assert captured["ai_diagnosis"].index("TPE-000003") < captured["ai_diagnosis"].index("Procédure KB")


def test_language_instruction_franco_generates_in_french_then_gets_rephrased():
    """qwen2.5-7b (ce noeud, tool-calling) genere un texte incoherent en
    franco-arabe (observe en reel : melange d'alphabets). Ce noeud fait donc
    generer qwen en français ; le rendu franco naturel est delegue APRES ce
    noeud a rephrase_tool.py (modele Atlas-Chat, sans tool-calling — ne peut
    pas remplacer qwen2.5 ici)."""
    instruction = _language_instruction("franco")
    assert instruction == _language_instruction("fr")


def test_language_instruction_darija_generates_in_french_then_gets_rephrased():
    instruction = _language_instruction("darija")
    assert instruction == _language_instruction("fr")


def test_language_instruction_fr_ar_en_output_unchanged():
    assert "français" in _language_instruction("fr").lower()
    assert "arabe" in _language_instruction("ar").lower()
    assert "anglais" in _language_instruction("en").lower()


def test_language_instruction_falls_back_to_french_for_unknown_code():
    assert _language_instruction("klingon") == _language_instruction("fr")


def test_create_ticket_node_forwards_merchant_id_and_tpe_reference():
    """Item 1 : la référence TPE (repli texte quand tpeId n'est pas résolu
    côté demo, TPE Oracle sans ligne locale) et le merchant_id doivent
    atteindre ticket_tool.create_ticket pour que le ticket soit rattaché au
    bon commerçant et requêtable par TPE — voir
    ChatbotReclamationController.java::tpeReference/merchantId."""
    captured = {}

    def fake_create_ticket(**kwargs):
        captured.update(kwargs)
        return {"ticket_id": kwargs["ticket_id"], "status": "SYNCED"}

    with patch("agent.graph.nodes._create_ticket_call", side_effect=fake_create_ticket):
        create_ticket_node({
            "session_id": "abcdef123456",
            "intent": "hardware",
            "response": "Le TPE ne s'allume plus.",
            "merchant_id": "42",
            "tpe_reference": "TPE-ORACLE-77",
        })

    assert captured["merchant_id"] == 42
    assert captured["tpe_reference"] == "TPE-ORACLE-77"


def test_create_ticket_node_tolerates_non_numeric_merchant_id():
    captured = {}

    def fake_create_ticket(**kwargs):
        captured.update(kwargs)
        return {"ticket_id": kwargs["ticket_id"], "status": "SYNCED"}

    with patch("agent.graph.nodes._create_ticket_call", side_effect=fake_create_ticket):
        create_ticket_node({
            "session_id": "abcdef123456",
            "intent": "hardware",
            "response": "Le TPE ne s'allume plus.",
            "merchant_id": "not-a-number",
        })

    assert captured["merchant_id"] is None


def test_create_ticket_node_without_device_context_only_has_kb_diagnosis():
    captured = {}

    def fake_create_ticket(**kwargs):
        captured.update(kwargs)
        return {"ticket_id": kwargs["ticket_id"], "status": "SYNCED"}

    with patch("agent.graph.nodes._create_ticket_call", side_effect=fake_create_ticket):
        create_ticket_node({
            "session_id": "abcdef123456",
            "intent": "hardware",
            "response": "Résumé du problème.",
            "kb_fix": "Procédure KB seule.",
        })

    assert captured["ai_diagnosis"] == "Procédure KB seule."


def test_create_ticket_node_prefers_ticket_summary_over_display_response():
    """Le ticket doit contenir une reformulation TECHNIQUE du problème, pas
    le message d'excuse affiché au commerçant (escalade forcée par seuil —
    voir nodes.py::_build_forced_escalation_summary). Quand ticket_summary
    est présent, il prime sur response pour le champ summary du ticket."""
    captured = {}

    def fake_create_ticket(**kwargs):
        captured.update(kwargs)
        return {"ticket_id": kwargs["ticket_id"], "status": "SYNCED"}

    with patch("agent.graph.nodes._create_ticket_call", side_effect=fake_create_ticket):
        create_ticket_node({
            "session_id": "abcdef123456",
            "intent": "unknown",
            "response": "Je n'arrive pas à identifier clairement votre problème...",
            "ticket_summary": "Escalade automatique après 3 échanges. Derniers messages : hnbbwjne / qsdkjqsd",
        })

    assert captured["summary"] == (
        "Escalade automatique après 3 échanges. Derniers messages : hnbbwjne / qsdkjqsd"
    )
    assert "Je n'arrive pas" not in captured["summary"]


def test_create_ticket_node_falls_back_to_response_without_ticket_summary():
    """Cas normal (escalade décidée par le LLM via l'outil) : response EST
    déjà un résumé neutre/descriptif, pas besoin de ticket_summary."""
    captured = {}

    def fake_create_ticket(**kwargs):
        captured.update(kwargs)
        return {"ticket_id": kwargs["ticket_id"], "status": "SYNCED"}

    with patch("agent.graph.nodes._create_ticket_call", side_effect=fake_create_ticket):
        create_ticket_node({
            "session_id": "abcdef123456",
            "intent": "hardware",
            "response": "TPE en panne, diagnostic epuise.",
        })

    assert captured["summary"] == "TPE en panne, diagnostic epuise."


def test_build_short_problem_label_uses_detected_intent():
    assert _build_short_problem_label({"intent": "connectivity"}) == "Problème connexion"
    assert _build_short_problem_label({"intent": "transaction"}) == "Anomalie transaction"
    assert _build_short_problem_label({"intent": "hardware"}) == "Panne matérielle"
    assert _build_short_problem_label({"intent": "software"}) == "Problème logiciel"


def test_build_short_problem_label_falls_back_for_unknown_intent():
    assert _build_short_problem_label({"intent": None}) == "Problème TPE"
    assert _build_short_problem_label({}) == "Problème TPE"


def test_build_short_problem_label_includes_error_code_when_present():
    assert _build_short_problem_label({"intent": "transaction", "error_code": "41"}) == (
        "Anomalie transaction (code 41)"
    )


def test_create_ticket_node_forwards_short_label_to_ticket_tool():
    captured = {}

    def fake_create_ticket(**kwargs):
        captured.update(kwargs)
        return {"ticket_id": kwargs["ticket_id"], "status": "SYNCED"}

    with patch("agent.graph.nodes._create_ticket_call", side_effect=fake_create_ticket):
        create_ticket_node({
            "session_id": "abcdef123456",
            "intent": "hardware",
            "response": "Le TPE ne s'allume plus.",
        })

    assert captured["short_label"] == "Panne matérielle"
