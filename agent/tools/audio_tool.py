"""Outil : transcription vocale (Whisper local, dans le venv propre à v2)."""
from __future__ import annotations

# whisper est un module lourd (torch) — désormais installé directement dans
# le venv de v2 (voir requirements.txt), plus besoin du venv/pont v1.
# Pas de logique métier propre à réutiliser depuis whisper_service.py (v1) :
# juste un load_model + transcribe, reproduit ici directement.
import whisper

_model = None


def _get_model():
    global _model
    if _model is None:
        # "small" plutôt que "base" (défaut v1) : nécessaire pour une
        # précision correcte sur l'arabe/darija oral — cf. décision prise
        # plus tôt dans le projet (v1 reste sur "base", non modifié pour ne
        # pas casser son comportement existant).
        _model = whisper.load_model("small")
    return _model


def transcribe_audio(audio_path: str) -> dict:
    """Retourne {"text": str, "language": str} — texte à faire suivre à
    normalize() comme s'il s'agissait d'un message texte classique."""
    model = _get_model()
    result = model.transcribe(audio_path, language=None, task="transcribe", fp16=False, temperature=0.0)
    return {"text": result.get("text", "").strip(), "language": result.get("language", "")}
