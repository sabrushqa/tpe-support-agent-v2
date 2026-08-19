"""
merchantId/tpeReference : voir ChatbotReclamationController.java côté demo
(Item 1 — la majorité des TPE réellement affectés, flux BOA principal,
n'ont pas de ligne dans la table locale `tpe`, donc tpeId reste souvent
null ; merchantId et tpeReference permettent quand même de rattacher/
retrouver le ticket).
"""
from __future__ import annotations

from unittest.mock import Mock, patch

from agent.tools.ticket_tool import create_ticket

# Valeurs acceptées par normalizeType() côté Java — voir
# ChatbotReclamationController.java ET ReclamationService.java (deux copies
# indépendantes, mêmes valeurs). Toute valeur absente de ces listes retombe
# silencieusement sur "AUTRE" côté back-office (cas default du switch).
_JAVA_ACCEPTED_TYPES = {
    "CONNECTIVITY", "CONNECTIVITE", "CONNECTIVITÉ", "NETWORK", "RESEAU", "RÉSEAU",
    "TRANSACTION",
    "HARDWARE", "MATERIEL", "MATÉRIEL",
    "SOFTWARE", "LOGICIEL",
}


def _mock_response(json_body: dict):
    resp = Mock()
    resp.raise_for_status = Mock()
    resp.json = Mock(return_value=json_body)
    return resp


def test_create_ticket_includes_merchant_id_and_tpe_reference_in_payload():
    captured = {}

    def fake_post(url, json, headers, timeout):
        captured["url"] = url
        captured["json"] = json
        return _mock_response({"idReclamation": 1})

    with patch("agent.tools.ticket_tool.httpx.post", side_effect=fake_post):
        create_ticket(
            ticket_id="TPE-ABC123",
            incident_type="hardware",
            priority="high",
            summary="Le TPE ne s'allume plus.",
            ai_diagnosis="Diagnostic.",
            tpe_id=None,
            merchant_id=42,
            tpe_reference="TPE-ORACLE-77",
        )

    assert captured["json"]["merchantId"] == 42
    assert captured["json"]["tpeReference"] == "TPE-ORACLE-77"


def test_create_ticket_defaults_merchant_id_and_tpe_reference_to_none():
    captured = {}

    def fake_post(url, json, headers, timeout):
        captured["json"] = json
        return _mock_response({"idReclamation": 1})

    with patch("agent.tools.ticket_tool.httpx.post", side_effect=fake_post):
        create_ticket(
            ticket_id="TPE-ABC123",
            incident_type="hardware",
            priority="high",
            summary="Résumé.",
        )

    assert captured["json"]["merchantId"] is None
    assert captured["json"]["tpeReference"] is None


def test_create_ticket_includes_short_label_when_provided():
    captured = {}

    def fake_post(url, json, headers, timeout):
        captured["json"] = json
        return _mock_response({"idReclamation": 1})

    with patch("agent.tools.ticket_tool.httpx.post", side_effect=fake_post):
        create_ticket(
            ticket_id="TPE-ABC123",
            incident_type="hardware",
            priority="high",
            summary="Le TPE ne s'allume plus.",
            short_label="Panne matérielle",
        )

    assert captured["json"]["resumeCourt"] == "Panne matérielle"


def test_create_ticket_defaults_short_label_to_none():
    captured = {}

    def fake_post(url, json, headers, timeout):
        captured["json"] = json
        return _mock_response({"idReclamation": 1})

    with patch("agent.tools.ticket_tool.httpx.post", side_effect=fake_post):
        create_ticket(
            ticket_id="TPE-ABC123",
            incident_type="hardware",
            priority="high",
            summary="Résumé.",
        )

    assert captured["json"]["resumeCourt"] is None


def test_all_incident_types_map_to_a_category_java_actually_recognizes():
    """Observé en réel (revue back-office) : _TYPE_MAP envoyait "CONNEXION"
    pour incident_type="connectivity" — une valeur qu'AUCUNE des deux copies
    de normalizeType() côté Java ne reconnaît (elles n'acceptent que
    CONNECTIVITY/CONNECTIVITE/NETWORK/RESEAU). Conséquence : tous les
    tickets connectivité créés par le chatbot retombaient silencieusement
    en catégorie "AUTRE" côté back-office — le dashboard/les filtres par
    catégorie perdaient cette info pour un des symptômes les plus fréquents
    (WiFi). Ce test vérifie que CHAQUE valeur de _TYPE_MAP correspond à une
    catégorie que Java reconnaît vraiment, pas seulement qu'une valeur est
    envoyée."""
    from agent.tools.ticket_tool import _TYPE_MAP

    for incident_type, sent_value in _TYPE_MAP.items():
        assert sent_value.upper() in _JAVA_ACCEPTED_TYPES, (
            f"incident_type={incident_type!r} envoie {sent_value!r}, "
            f"non reconnu par normalizeType() cote Java (retombe sur AUTRE)"
        )


def test_connectivity_ticket_is_sent_as_a_category_java_recognizes():
    captured = {}

    def fake_post(url, json, headers, timeout):
        captured["json"] = json
        return _mock_response({"idReclamation": 1})

    with patch("agent.tools.ticket_tool.httpx.post", side_effect=fake_post):
        create_ticket(
            ticket_id="TPE-ABC123",
            incident_type="connectivity",
            priority="medium",
            summary="TPE déconnecté du WiFi.",
        )

    assert captured["json"]["typeProbleme"].upper() in _JAVA_ACCEPTED_TYPES
    assert captured["json"]["typeProbleme"] != "CONNEXION"
