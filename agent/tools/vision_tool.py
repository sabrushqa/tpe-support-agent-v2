"""
Outil : analyse de photo (modèle vision Ollama configurable).

Repris de app/routers/chat.py::send_message_with_image (v1) — même logique
en 2 étapes (garde-fou "est-ce bien un TPE ?" puis description), déplacée
ici comme un outil appelable par le graphe plutôt qu'un endpoint séparé.
"""
from __future__ import annotations

import base64
import io
import logging
import re
import subprocess
from collections import Counter

import httpx
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from agent.core.config import settings

logger = logging.getLogger(__name__)

_STATE_RESPONSE_RE = re.compile(
    r"^PHYSICAL_TPE\s*\|\s*(SCREEN_BLACK|SCREEN_LIT|PHYSICALLY_DAMAGED|STATE_UNKNOWN)\s*$",
    re.IGNORECASE,
)

_SAFE_TPE_DESCRIPTION = (
    "Photo probablement compatible avec un TPE physique. Aucun texte, code ou état écran "
    "n'est déduit automatiquement ; demandez au commerçant de les confirmer."
)

_CHECK_PROMPT = (
    "Classify the IMAGE SOURCE, not merely the text visible in it.\n\n"
    "Reply PHOTO_TPE only when this is a camera photo showing the physical body of a dedicated payment terminal/card reader. The device casing, keypad/card slot, or physical terminal shape must be visible.\n\n"
    "Reply SCREENSHOT if this is a computer/phone screenshot, browser, web portal, application UI, document, slide, or an image that merely contains the words TPE/payment without showing a physical terminal.\n\n"
    "Reply NO if the image clearly shows:\n"
    "- A human face, person, or body (even partially)\n"
    "- An identity document, passport, or card with a photo\n"
    "- A landscape, food, animal, vehicle, or everyday object\n"
    "- A smartphone or laptop screen (not a dedicated payment terminal)\n\n"
    "When uncertain, reply NO. Reply with exactly one token: PHOTO_TPE, SCREENSHOT, or NO."
)

_DESCRIBE_PROMPT = (
    "Classify the physical object and its coarse visual state. Do not read, transcribe, infer, "
    "or repeat any screen text, number, error code, brand, model, barcode, or logo. "
    "Reply with exactly one of these values and nothing else:\n"
    "NOT_A_TPE\n"
    "PHYSICAL_TPE|SCREEN_BLACK\n"
    "PHYSICAL_TPE|SCREEN_LIT\n"
    "PHYSICAL_TPE|PHYSICALLY_DAMAGED\n"
    "PHYSICAL_TPE|STATE_UNKNOWN\n"
    "Use NOT_A_TPE for animals, people, documents, screenshots, browsers, smartphones, "
    "laptops, and any image without the visible physical body of a dedicated payment terminal. "
    "When the terminal state is uncertain, use PHYSICAL_TPE|STATE_UNKNOWN."
)

# V-05 (repris de v1) : limite taille upload
MAX_IMAGE_BYTES = 5 * 1024 * 1024

_OCR_CONTEXT_RE = re.compile(r"\b(?:code|erreur|error|err)\b", re.IGNORECASE)
_OCR_CODE_RE = re.compile(r"\b\d{2,4}\b")


def _contextual_error_codes(text: str) -> set[str]:
    """Extrait un code court après un libellé, avec une fenêtre bornée."""
    codes: set[str] = set()
    for context in _OCR_CONTEXT_RE.finditer(text):
        window = text[context.end() : context.end() + 16]
        code = _OCR_CODE_RE.search(window)
        if code:
            codes.add(code.group(0))
    return codes


def _ocr_variants(image_bytes: bytes) -> list[bytes]:
    """Produit plusieurs vues sans conserver l'image sur disque."""
    try:
        with Image.open(io.BytesIO(image_bytes)) as source:
            image = ImageOps.exif_transpose(source).convert("L")
    except Exception:
        return [image_bytes]

    width, height = image.size
    center = image.crop((int(width * 0.15), int(height * 0.05), int(width * 0.85), int(height * 0.62)))
    variants = [(image, False), (center, False), (center, True)]
    prepared: list[bytes] = []
    for variant, thresholded in variants:
        scale = max(1, min(4, 1400 // max(1, variant.width)))
        enhanced = ImageOps.autocontrast(variant.resize(
            (variant.width * scale, variant.height * scale), Image.Resampling.LANCZOS
        )).filter(ImageFilter.SHARPEN)
        enhanced = ImageEnhance.Contrast(enhanced).enhance(1.7)
        if thresholded:
            enhanced = enhanced.point(lambda pixel: 255 if pixel > 145 else 0)
        output = io.BytesIO()
        enhanced.save(output, format="PNG")
        prepared.append(output.getvalue())
    return prepared


def _read_screen_code(image_bytes: bytes) -> dict:
    """OCR indépendant du VLM. Une valeur reste toujours à confirmer.

    Tesseract reçoit l'image sur stdin : aucun fichier commerçant n'est écrit
    sur disque. On ne retient que les nombres explicitement précédés de
    code/erreur afin d'éviter les chiffres du clavier, d'un ticket ou du modèle.
    """
    texts: list[str] = []
    occurrences: Counter[str] = Counter()
    variants = _ocr_variants(image_bytes)
    for variant in variants:
        try:
            completed = subprocess.run(
                ["tesseract", "stdin", "stdout", "-l", "eng", "--psm", "6"],
                input=variant,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
                timeout=15,
            )
        except (FileNotFoundError, subprocess.TimeoutExpired):
            logger.warning("[vision_tool] OCR Tesseract indisponible", exc_info=True)
            return {"text": None, "code_candidates": [], "candidate_confidence": {}}
        if completed.returncode != 0:
            logger.warning("[vision_tool] OCR Tesseract en erreur: %s", completed.stderr[:300])
            continue
        text = completed.stdout.decode("utf-8", errors="replace").strip()
        if text:
            texts.append(text)
            occurrences.update(_contextual_error_codes(text))

    # Consensus obligatoire entre les deux vues. Cela favorise l'abstention
    # et réduit le risque de prendre un chiffre du clavier pour un code écran.
    minimum_votes = 2 if len(variants) >= 2 else 1
    candidates = [code for code, votes in occurrences.items() if votes >= minimum_votes]
    confidence = {code: round(occurrences[code] / max(1, len(variants)), 2) for code in candidates}
    return {
        "text": "\n---\n".join(texts) or None,
        "code_candidates": sorted(candidates),
        "candidate_confidence": confidence,
    }


def analyze_photo(image_bytes: bytes) -> dict:
    """
    Retourne :
      {"is_tpe": bool, "description": str | None, "rejected_reason": str | None}
    Le nœud appelant décide quoi faire de rejected_reason (message utilisateur).
    """
    if len(image_bytes) > MAX_IMAGE_BYTES:
        return {"is_tpe": False, "description": None, "rejected_reason": "too_large"}
    if len(image_bytes) < 100:
        return {"is_tpe": False, "description": None, "rejected_reason": "empty_or_invalid"}

    b64 = base64.standard_b64encode(image_bytes).decode()

    is_tpe = _classify_is_tpe(b64)
    if is_tpe is None:
        return {"is_tpe": False, "description": None, "rejected_reason": "analysis_unavailable"}
    if not is_tpe:
        return {"is_tpe": False, "description": None, "rejected_reason": "not_a_tpe"}

    state_response = _describe_screen(b64)
    if not state_response:
        return {"is_tpe": False, "description": None, "rejected_reason": "analysis_unavailable"}
    if state_response.strip().upper() == "NOT_A_TPE":
        logger.warning(
            "[vision_tool] classification PHOTO_TPE contredite par la verification d'etat — image rejetee"
        )
        return {"is_tpe": False, "description": None, "rejected_reason": "not_a_tpe"}

    state_match = _STATE_RESPONSE_RE.fullmatch(state_response.strip())
    if not state_match:
        logger.warning("[vision_tool] reponse d'etat non conforme — image rejetee sans preuve")
        return {"is_tpe": False, "description": None, "rejected_reason": "analysis_unavailable"}

    # Ne jamais propager la sortie libre du VLM vers le RAG : le benchmark a
    # montré des codes et marques inventés, même sur des écrans noirs/flous.
    # L'enum sert seulement de seconde validation ; même son état visuel n'est
    # pas propagé, car l'écran noir synthétique a été classé SCREEN_LIT.
    state = state_match.group(1).upper()
    ocr = _read_screen_code(image_bytes)
    description = _SAFE_TPE_DESCRIPTION

    return {
        "is_tpe": True,
        "description": description,
        "rejected_reason": None,
        "screen_state": state,
        "screen_code_candidates": ocr["code_candidates"],
        "screen_code_confidence": ocr.get("candidate_confidence", {}),
        # Conservé pour audit/benchmark, jamais injecté directement dans le RAG.
        "ocr_text": ocr["text"],
        "requires_confirmation": bool(ocr["code_candidates"]),
    }


def _classify_is_tpe(image_b64: str) -> bool | None:
    try:
        resp = httpx.post(
            f"{settings.ollama_url}/api/generate",
            json={
                "model": settings.ollama_vision_model,
                "prompt": _CHECK_PROMPT,
                "images": [image_b64],
                "stream": False,
            },
            timeout=20.0,
        )
        resp.raise_for_status()
        answer = resp.json().get("response", "").strip().upper()
        return answer == "PHOTO_TPE"
    except Exception:
        logger.exception("[vision_tool] classification indisponible — analyse refusee sans preuve")
        return None


def _describe_screen(image_b64: str) -> str | None:
    try:
        resp = httpx.post(
            f"{settings.ollama_url}/api/generate",
            json={
                "model": settings.ollama_vision_model,
                "prompt": _DESCRIBE_PROMPT,
                "images": [image_b64],
                "stream": False,
            },
            timeout=30.0,
        )
        resp.raise_for_status()
        return resp.json().get("response", "").strip() or None
    except Exception:
        logger.exception("[vision_tool] description indisponible")
        return None
