"""
Outil : création de ticket.

Endpoint et format de payload repris tels quels de
../tpe-support-agent/app/services/ticket_service.py (_sync_to_backoffice),
qui fonctionne déjà en v1 — on ne réinvente pas ce contrat.
Si l'appel échoue, on retombe sur un stub journalisé : le flux
conversationnel ne doit jamais planter pour une panne réseau côté backoffice.
"""
from __future__ import annotations

import logging
import uuid

import httpx

from agent.core.config import settings

logger = logging.getLogger(__name__)

# Observé en réel (revue back-office) : "CONNEXION" n'est reconnu par
# AUCUNE des deux copies de normalizeType() côté Java
# (ChatbotReclamationController.java / ReclamationService.java — qui
# n'acceptent que CONNECTIVITY/CONNECTIVITE/NETWORK/RESEAU), donc TOUS les
# tickets connectivité créés par le chatbot depuis le début retombaient
# silencieusement en catégorie "AUTRE" côté back-office (le switch Java
# retombe sur son cas default). Valeurs alignées sur les listes acceptées
# par les deux copies de normalizeType (elles uppercasent/lowercasent
# elles-mêmes avant de comparer, donc la casse ici n'a pas d'importance,
# seul le mot compte).
_TYPE_MAP = {
    "connectivity": "CONNECTIVITY",
    "transaction": "TRANSACTION",
    "hardware": "MATERIEL",
    "software": "LOGICIEL",
}
_PRIORITY_MAP = {"low": "BASSE", "medium": "MOYENNE", "high": "HAUTE"}


def create_ticket(
    ticket_id: str,
    incident_type: str,
    priority: str,
    summary: str,
    ai_diagnosis: str = "",
    tpe_id: int | None = None,
    merchant_id: int | None = None,
    tpe_reference: str | None = None,
    short_label: str | None = None,
) -> dict:
    payload = {
        "referenceChat": ticket_id,
        "typeProbleme": _TYPE_MAP.get(incident_type, "AUTRE"),
        "description": summary,
        "priorite": _PRIORITY_MAP.get(priority, "MOYENNE"),
        "commentaire": ai_diagnosis,
        "tpeId": tpe_id,
        # merchantId : la majorité des TPE réellement affectés (flux BOA
        # principal) n'ont pas de ligne dans la table locale `tpe`, donc
        # tpeId reste souvent null — merchantId permet quand même de
        # rattacher le ticket au bon commerçant (voir
        # ChatbotReclamationController.java côté demo).
        "merchantId": merchant_id,
        # tpeReference : repli texte requêtable pour "tous les tickets du
        # TPE X" quand tpeId ne peut pas être résolu.
        "tpeReference": tpe_reference,
        # resumeCourt : label court (2-4 mots, voir nodes.py::
        # _build_short_problem_label) pour un tri visuel rapide côté
        # back-office (entities/Reclamation.java::resumeCourt).
        "resumeCourt": short_label,
    }
    headers = {"X-Internal-Token": settings.backoffice_internal_token}
    url = f"{settings.backoffice_base_url}/api/chatbot/reclamations"

    try:
        resp = httpx.post(url, json=payload, headers=headers, timeout=8.0)
        resp.raise_for_status()
        return {"ticket_id": ticket_id, "status": "SYNCED", "backoffice_id": resp.json().get("idReclamation")}
    except Exception:
        logger.exception("[ticket_tool] échec de la sync backoffice — fallback local stub")
        return {"ticket_id": ticket_id or f"TPE-{uuid.uuid4().hex[:6].upper()}", "status": "PENDING_SYNC"}
