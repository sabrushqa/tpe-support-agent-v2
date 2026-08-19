"""
Normalisation-pivot : reformule une requête darija/franco-arabe en français
simple, uniquement pour améliorer le rappel de la recherche RAG. La réponse
finale à l'utilisateur reste toujours dans SA langue d'origine — ce pivot
ne sert qu'en interne, jamais affiché.
"""
from __future__ import annotations

import logging

from langchain_ollama import ChatOllama

from agent.core.config import settings

logger = logging.getLogger(__name__)

_PIVOT_PROMPT = (
    "Reformule cette phrase en darija ou franco-arabe marocain en français "
    "standard simple, sans rien ajouter, sans explication. "
    "Réponds uniquement avec la phrase reformulée.\n\nPhrase : {text}"
)


def to_pivot_french(text: str) -> str:
    try:
        llm = ChatOllama(
            base_url=settings.ollama_url,
            model=settings.ollama_model,
            temperature=0.0,
            client_kwargs={"timeout": 30.0},
        )
        resp = llm.invoke(_PIVOT_PROMPT.format(text=text))
        pivot = (resp.content or "").strip()
        return pivot or text
    except Exception:
        logger.exception("[pivot] échec de la reformulation, requête originale conservée")
        return text
