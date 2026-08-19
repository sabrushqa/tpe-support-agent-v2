"""
Détection hors-sujet générale — voir orchestrator.py pour l'utilisation.

Ni le prompt système (fragile, dégrade le tool-calling de qwen2.5 — voir
nodes.py), ni une liste de mots-clés (chasse sans fin), ni le classifieur ML
d'intent (observé à 99,9% de confiance "hardware" sur "robe noire ou robe
vert") ne suffisent seuls à détecter fiablement TOUT sujet hors-sujet.

Approche combinée, calibrée sur des mesures réelles (voir docstring de
_HIGH_CONFIDENCE_SCORE) :
1. Pré-filtre rapide par similarité sémantique (Qdrant, déjà utilisé pour le
   RAG — zéro dépendance supplémentaire) : un message clairement proche
   d'un document KB est accepté directement, sans appel LLM.
2. Pour tout le reste (messages courts/vagues/ambigus, ET messages
   réellement hors-sujet), un appel LLM DÉDIÉ isolé — même pattern que
   vision_tool.py::_classify_is_tpe (classification binaire simple, PAS le
   nœud agentic à tool-calling qui s'est montré fragile) — tranche en tenant
   compte de l'historique récent, pour ne pas bloquer à tort une réponse
   vague à une question déjà posée par le support ("oui", "toujours pas"...).
"""
from __future__ import annotations

import logging

import httpx

from agent.core.config import settings
from agent.ml import rag_service

logger = logging.getLogger(__name__)

# Calibré sur des mesures réelles (paraphrase-multilingual-MiniLM-L12-v2
# contre les documents du KB) : le pire score hors-sujet observé était 0.269
# ("combien coûte un macbook pro"), le meilleur score legitime-mais-vague
# en-dessous de ce seuil était "oui" à 0.230 — zone de chevauchement réelle
# entre ~0.23 et ~0.27, donc le seuil "accepté direct, sans appel LLM" est
# fixé AU-DESSUS de tout hors-sujet mesuré plutôt qu'au milieu de cette
# zone : mieux vaut un appel LLM de confirmation en trop (léger coût de
# latence) qu'un faux positif d'acceptation hors-sujet.
_CONFIDENT_ACCEPT_SCORE = 0.35

_CLASSIFY_PROMPT = (
    "Tu es un classificateur pour le support des SOLUTIONS D'ENCAISSEMENT "
    "LanaCash. Le commerçant peut légitimement parler de : TPE physique "
    "(4G, Wi-Fi, Ethernet, autonome), SoftPOS, QR Code, paiement e-commerce, "
    "API/webhooks, transactions, remboursements, consommables, réclamations "
    "et demandes d'affiliation à un ou plusieurs de ces canaux. Un produit "
    "non encore souscrit reste pertinent car il peut s'agir d'une affiliation. "
    "Il peut aussi répondre vaguement/brièvement à une question déjà "
    "posée par le support (\"ça marche pas\", \"toujours pas\", \"oui\", "
    "\"non\", un code d'erreur seul...).\n\n"
    "Historique récent de la conversation :\n{history}\n\n"
    "Dernier message du commerçant : \"{message}\"\n\n"
    "Ce dernier message a-t-il un rapport, même vague ou implicite compte "
    "tenu de l'historique, avec ce chat de support TPE ? Réponds "
    "UNIQUEMENT par YES ou NO, rien d'autre."
)


def _format_history(history: list[dict] | None) -> str:
    if not history:
        return "(aucun — premier message de la conversation)"
    lines = [f"{turn.get('role', '?')}: {turn.get('text', '')}" for turn in history[-4:]]
    return "\n".join(lines)


def _llm_confirms_relevant(message: str, history: list[dict] | None) -> bool:
    try:
        resp = httpx.post(
            f"{settings.ollama_url}/api/generate",
            json={
                "model": settings.ollama_model,
                "prompt": _CLASSIFY_PROMPT.format(history=_format_history(history), message=message),
                "stream": False,
            },
            timeout=15.0,
        )
        resp.raise_for_status()
        answer = resp.json().get("response", "").strip().upper()
        return answer.startswith("YES")
    except Exception:
        logger.exception("[topic_relevance] classification indisponible — refus sans preuve")
        return False


def is_relevant_to_tpe_support(message: str, history: list[dict] | None = None) -> bool:
    """True si le message est pertinent (ou pourrait raisonnablement l'être,
    compte tenu du contexte) pour le support TPE LanaCash."""
    try:
        score = rag_service.raw_top_score(message)
    except Exception:
        logger.exception("[topic_relevance] Qdrant indisponible — refus sans preuve")
        return False

    if score >= _CONFIDENT_ACCEPT_SCORE:
        return True

    return _llm_confirms_relevant(message, history)
