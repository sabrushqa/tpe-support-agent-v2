"""
Reformulation en darija/franco naturel — 2e appel LLM, séparé de la
décision (escalade ou pas).

Pourquoi un 2e appel plutôt qu'un seul modèle pour tout :
qwen2.5 (utilisé pour decide_and_respond_node, tool-calling) génère un
darija/franco incohérent (mélange d'alphabets — voir nodes.py). Atlas-Chat
(MBZUAI-Paris, fine-tuné spécifiquement sur du darija marocain) produit un
texte nettement plus naturel, MAIS ne supporte pas le tool-calling
(vérifié : Ollama renvoie "does not support tools") — il ne peut donc pas
remplacer qwen2.5 pour la décision d'escalade.

Compromis retenu : qwen2.5 décide et rédige la réponse en français comme
avant (fiable, testé) ; SI la langue de session est darija/franco, un 2e
appel à Atlas-Chat reformule uniquement le TEXTE AFFICHÉ à l'utilisateur —
sans toucher à la décision d'escalade ni au texte envoyé au ticket
(orchestrator.py garde le français original pour l'historique de
conversation et pour create_ticket_node, qui tourne AVANT ce 2e appel dans
le graphe — voir build.py).

Tâche volontairement cadrée comme une REFORMULATION, pas une génération
libre : le prompt interdit d'ajouter des informations, questions ou
étapes qui n'étaient pas dans le texte source — réduit le risque qu'un 2e
appel LLM introduise sa propre hallucination.
"""
from __future__ import annotations

import logging
import re

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_ollama import ChatOllama

from agent.core.config import settings

logger = logging.getLogger(__name__)

_DARIJA_ARABIC_SCRIPT_INSTRUCTION = (
    "Reformule EXACTEMENT le message suivant en darija marocaine "
    "naturelle, écrite en alphabet arabe. Ne change RIEN au sens : "
    "n'ajoute aucune information, question ou étape qui n'est pas déjà "
    "dans le texte. Ne réponds qu'avec la reformulation, sans "
    "commentaire ni introduction."
)

# Tentative en alphabet latin (franco) — sans few-shot, le modèle retombe
# systématiquement sur l'alphabet arabe (voire, sur les textes longs à
# étapes numérotées, invente carrément un autre contenu — observé : une
# procédure TPE transformée en message évoquant une banque "ADCB"
# inexistante dans le texte source). Les exemples few-shot ci-dessous
# corrigent le script pour les messages courts/moyens ; le garde-fou
# _has_too_much_arabic ci-dessous rattrape le reste (mélange d'alphabets OU
# dérive complète vers l'arabe) en retombant sur la version alphabet arabe
# (fiable, vérifiée fidèle même sur les textes longs) plutôt que de servir un
# texte mélangé ou halluciné — l'utilisateur a une réponse en darija dans les
# deux cas, seul le script varie selon ce que le modèle a réussi à produire.
_DARIJA_LATIN_SCRIPT_INSTRUCTION = (
    "Tu reformules des phrases françaises en darija marocaine écrite EN "
    "ALPHABET LATIN (arabizi), JAMAIS en alphabet arabe et JAMAIS en "
    "anglais. Exemples :\n"
    "FR: Avez-vous essayé de redémarrer le TPE ?\n"
    "DARIJA_LATIN: Wach jarrebti t3awd chghel TPE?\n"
    "FR: Le problème persiste depuis plusieurs échanges, sans solution.\n"
    "DARIJA_LATIN: Lmochkil mazal kayn, ma l9itch7al lwla.\n"
    "FR: Redémarrez le terminal et vérifiez la connexion réseau, puis "
    "relancez la transaction.\n"
    "DARIJA_LATIN: 3awd chghel jihaz o tcheki connexion dyal reseau, mn "
    "ba3d 3awd transaction.\n"
    "FR: D'accord, j'escalade ce problème au support technique. Merci "
    "pour votre patience.\n"
    "DARIJA_LATIN: Wakha, ghadi nsift had lmochkil l support technique. "
    "Choukran 3la sabrek.\n"
    "Reformule la phrase suivante en darija latin UNIQUEMENT (pas un "
    "caractère arabe, pas un mot anglais), sans rien ajouter et sans "
    "commentaire :"
)

_REPHRASE_LANGUAGES = {"darija", "franco"}

_ARABIC_CHARS_RE = re.compile(r"[؀-ۿ]")
# Tolérance : quelques caractères arabes isolés (ponctuation, citation) ne
# doivent pas déclencher le fallback ; un mélange réel (mots coupés entre
# alphabets) dépasse largement ce seuil.
_ARABIC_RATIO_THRESHOLD = 0.05


def _has_too_much_arabic(text: str) -> bool:
    total = len(text.replace(" ", "")) or 1
    return (len(_ARABIC_CHARS_RE.findall(text)) / total) > _ARABIC_RATIO_THRESHOLD


def _call_rephrase_llm(text: str, instruction: str) -> str | None:
    llm = ChatOllama(
        base_url=settings.ollama_url,
        model=settings.darija_model,
        temperature=0.3,
        client_kwargs={"timeout": 30.0},
    )
    ai_msg = llm.invoke([
        SystemMessage(content=instruction),
        HumanMessage(content=text),
    ])
    return (ai_msg.content or "").strip() or None


def rephrase_for_display(text: str, language: str) -> str:
    """Reformule `text` (français, produit par decide_and_respond_node) en
    darija naturel pour l'affichage : alphabet arabe pour une session
    "darija", alphabet latin (franco) pour une session "franco" — avec repli
    sur l'alphabet arabe si la tentative latine mélange les deux (voir
    _has_too_much_arabic). Retourne `text` tel quel si la langue n'est pas
    darija/franco, ou si tous les appels échouent (aucune conversation ne
    doit planter pour une panne réseau/modèle sur cette étape secondaire)."""
    if language not in _REPHRASE_LANGUAGES or not text:
        return text

    try:
        if language == "franco":
            rephrased = _call_rephrase_llm(text, _DARIJA_LATIN_SCRIPT_INSTRUCTION)
            if rephrased and not _has_too_much_arabic(rephrased):
                return rephrased
            logger.info(
                "[rephrase_tool] reformulation franco (latin) absente/mélangée — repli alphabet arabe"
            )
        return _call_rephrase_llm(text, _DARIJA_ARABIC_SCRIPT_INSTRUCTION) or text
    except Exception:
        logger.exception("[rephrase_tool] échec reformulation darija/franco — fallback texte original")
        return text
