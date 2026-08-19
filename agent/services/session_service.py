"""
État de conversation persisté dans Redis.

C'est ce qui manquait pour que le nœud agentic (decide_and_respond) puisse
réellement observer "le problème persiste depuis plusieurs échanges" au lieu
de recevoir turns_without_resolution=0 à chaque appel.

Clé : session:{session_id}   → JSON   TTL : settings.session_ttl_seconds
"""
from __future__ import annotations

import json
import logging
from typing import Any

from agent.core.config import settings
from agent.core.redis_client import get_redis

logger = logging.getLogger(__name__)

_PREFIX = "session:"
_MAX_HISTORY = 6  # derniers messages gardés pour le contexte du LLM


class SessionMerchantMismatchError(ValueError):
    """Une session existante ne peut jamais changer de commerçant."""


def _key(session_id: str) -> str:
    return f"{_PREFIX}{session_id}"


def _default_session(merchant_id: str | None) -> dict[str, Any]:
    return {
        "merchant_id": merchant_id,
        "language": None,          # se fixe au 1er message, reste "sticky"
        "turns_without_resolution": 0,
        "history": [],             # [{"role": "user"|"assistant", "text": "..."}]
        "ticket_id": None,
        # Rempli par /chat/session/prefill (portail marchand, avant le 1er
        # message) : phone, merchant_name, location, tpe_reference,
        # tpe_model. Repris tel quel du v1 (app/routers/chat.py::prefill_session)
        # pour rester compatible avec le contrat déjà utilisé par le front React
        # (CommercantReclamationsPage.tsx) — non consommé plus loin dans le
        # graphe pour l'instant, mais conservé pour ne pas perdre l'info et
        # pour une future extraction cote LLM/nodes.py.
        "collected_info": {},
        # Profil reel du commerçant (type d'affiliation, PDV, TPE), recupere
        # via merchant_profile_tool.fetch_merchant_profile et mis en cache ici
        # une fois obtenu, pour ne pas re-interroger Spring a chaque tour.
        # Reste a None tant que non recupere — orchestrator.process_message
        # retente tant qu'il n'a rien (transient : Spring pas encore up,
        # merchant_id pas encore connu au 1er tour, etc.), sans jamais
        # bloquer le flux si l'appel echoue.
        "merchant_profile": None,
        # Espace actif dans le portail (ENCAISSEMENT / E_COMMERCE) pour un
        # commerçant à affiliation combinée — voir orchestrator.process_message
        # et _effective_channel_support. Contrairement à merchant_profile, PAS
        # mis en cache une fois pour toutes : le commerçant peut basculer
        # d'espace en cours de session (CommercantDashboard.tsx), donc
        # réécrit à chaque message où le front en fournit un.
        "active_profile": None,
        # Dernier intent CONFIANT detecte (connectivity/transaction/hardware/
        # software) — "sticky" comme la langue, voir orchestrator.process_message.
        # Sans ca, le tour qui declenche l'escalade (souvent une phrase de
        # suivi generique : "rien ne marche", "toujours pas resolu") ecrase
        # le vrai symptome diagnostique plus tot ("mon TPE ne s'allume plus")
        # avec un intent "unknown" — observe en reel : ticket cree avec
        # typeProbleme=AUTRE et resumeCourt="Probleme TPE" (generiques) au
        # lieu de MATERIEL / "Panne materielle".
        "diagnosed_intent": None,
        "pending_ocr_codes": [],
        "closed": False,
        "closed_reason": None,
    }


def get_session(session_id: str) -> dict[str, Any] | None:
    raw = get_redis().get(_key(session_id))
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        logger.warning("[session_service] session %s corrompue en Redis, réinitialisée", session_id)
        return None


def get_or_create_session(session_id: str, merchant_id: str | None) -> dict[str, Any]:
    session = get_session(session_id)
    if session is None:
        session = _default_session(merchant_id)
    elif merchant_id:
        existing_merchant_id = session.get("merchant_id")
        if existing_merchant_id and str(existing_merchant_id) != str(merchant_id):
            raise SessionMerchantMismatchError(
                f"session {session_id} liée à un autre commerçant"
            )
        if not existing_merchant_id:
            session["merchant_id"] = merchant_id
    return session


def save_session(session_id: str, session: dict[str, Any]) -> None:
    get_redis().set(_key(session_id), json.dumps(session, ensure_ascii=False), ex=settings.session_ttl_seconds)


def diagnostic_history(session: dict[str, Any]) -> list[dict]:
    """Historique sûr pour le RAG/LLM, sans tours explicitement hors-sujet."""
    return [turn for turn in (session.get("history") or []) if turn.get("context_eligible", True)]


def append_turn(
    session: dict[str, Any],
    user_text: str,
    assistant_text: str,
    resolved: bool,
    *,
    context_eligible: bool = True,
) -> dict[str, Any]:
    """Met à jour l'historique et le compteur de non-résolution (en mémoire ;
    appeler save_session ensuite pour persister)."""
    user_turn = {"role": "user", "text": user_text}
    assistant_turn = {"role": "assistant", "text": assistant_text}
    if not context_eligible:
        user_turn["context_eligible"] = False
        assistant_turn["context_eligible"] = False
    session["history"] = (session.get("history") or [])[-(_MAX_HISTORY - 2):] + [
        user_turn,
        assistant_turn,
    ]
    session["turns_without_resolution"] = 0 if resolved else session.get("turns_without_resolution", 0) + 1
    return session
