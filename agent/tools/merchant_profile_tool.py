"""
Outil : récupération du profil commerçant réel depuis demo (Spring Boot).

Sans ça, l'agent ne sait pas AVEC QUI il parle : un commerçant affilié
E_COMMERCE pur n'a ni PDV ni TPE au sens encaissement physique (jamais de
TPE affecté par le BOA — voir SupervisorManagementService::assignTpeToCommercant
côté Spring) — un message "j'ai un problème TPE" ne le concerne donc pas et
ne doit pas déclencher un diagnostic TPE générique ni, pire, un ticket TPE.

Endpoint interne côté Spring (ChatbotMerchantProfileController), protégé par
le même X-Internal-Token que ticket_tool.py
(agent/core/config.py::backoffice_internal_token). Si l'appel échoue (Spring
down, merchant_id inconnu, etc.), on dégrade gracieusement vers "profil
inconnu" (None) plutôt que de faire planter le tour de conversation — même
philosophie que ticket_tool.py.
"""
from __future__ import annotations

import logging

import httpx

from agent.core.config import settings

logger = logging.getLogger(__name__)


def fetch_merchant_profile(merchant_id: str) -> dict | None:
    if not merchant_id:
        return None

    url = f"{settings.backoffice_base_url}/api/chatbot/merchants/{merchant_id}/profile"
    headers = {"X-Internal-Token": settings.backoffice_internal_token}

    try:
        resp = httpx.get(url, headers=headers, timeout=5.0)
        if resp.status_code == 404:
            logger.info("[merchant_profile_tool] merchant_id %s introuvable cote Spring", merchant_id)
            return None
        resp.raise_for_status()
        return resp.json()
    except Exception:
        logger.exception("[merchant_profile_tool] echec recuperation profil commerçant %s", merchant_id)
        return None
