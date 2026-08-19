"""Outil : classification d'intention (DarijaBERT/XLM-R, portés depuis v1)."""
from __future__ import annotations

from agent.ml import ml_service


def classify_intent(text: str) -> dict:
    """
    Retourne : {"intent": "connectivity"|"transaction"|"hardware"|"software"|"unknown",
                "confidence": float, "entities": {...}}
    Déterministe (modèle fine-tuné) — pas de LLM ici.
    """
    result = ml_service.analyze(text)
    return result
