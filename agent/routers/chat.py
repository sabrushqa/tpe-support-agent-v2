"""
Endpoints /chat/*.

Auth : X-Chatbot-Token (secret partagé), pas de JWT Bearer ici.

Le VRAI appelant en production est le proxy Spring Boot
(ChatbotProxyController.java, /api/merchant/chatbot/**), pas le navigateur
directement. Spring valide déjà le JWT Keycloak du navigateur de son côté
(Spring Security, réalm PFE26) avant de relayer l'appel ici avec ce secret
statique — c'est un modèle "trusted subsystem" classique : le chatbot fait
confiance à Spring, pas à un JWT qu'il devrait revalider lui-même.

Conséquence assumée : merchant_id revient dans le body (comme en v1),
transmis par Spring — PAS depuis un JWT vérifié ici. La garantie
"merchant_id correct" dépend donc de la rigueur de Spring à l'extraire de
son propre JWT plutôt que de faire confiance au payload du navigateur ; ce
n'est pas du ressort de ce service. Voir README pour la recommandation
côté Java (à traiter séparément, hors scope Python).
"""
from __future__ import annotations

import asyncio
import logging
import os
import tempfile
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from slowapi import Limiter
from slowapi.util import get_remote_address

from agent.core.audit import audit
from agent.core.auth import verify_shared_token
from agent.orchestrator import process_audio_message, process_image_message, process_message
from agent.services import session_service
from agent.services.session_service import SessionMerchantMismatchError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["Chat"], dependencies=[Depends(verify_shared_token)])

# Repris de ../tpe-support-agent/app/routers/chat.py (V-03) — protège le coût
# Ollama en cas d'abus. Limiter défini ici et exposé (agent/main.py l'attache
# via app.state.limiter + le handler d'exception), comme en v1.
#
# Caveat (déploiement réel) : le VRAI appelant est le proxy Spring
# (ChatbotProxyController.java), pas le navigateur — voir docstring de
# module ci-dessus. get_remote_address voit donc l'IP de Spring, pas celle
# du commerçant : la limite est globale à l'instance Spring plutôt que
# par-commerçant. Suffisant comme garde-fou anti-abus/coût dans ce modèle
# "trusted subsystem" ; un raffinement par merchant_id serait à faire côté
# Spring (qui, lui, connaît le vrai appelant via le JWT) si besoin d'une
# granularité plus fine.
limiter = Limiter(key_func=get_remote_address)

MAX_AUDIO_BYTES = 10 * 1024 * 1024
MAX_IMAGE_BYTES = 5 * 1024 * 1024


def _process_audio_upload(
    session_id: str,
    merchant_id: str | None,
    audio_bytes: bytes,
    suffix: str,
) -> dict:
    """Execute les E/S fichier et le traitement audio hors de la boucle async."""
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(audio_bytes)
        tmp_path = tmp.name
    try:
        return process_audio_message(session_id, merchant_id, tmp_path)
    finally:
        os.unlink(tmp_path)


class ChatRequest(BaseModel):
    session_id: str | None = Field(default=None, max_length=128)
    merchant_id: str | None = Field(default=None, max_length=64)
    message: str = Field(min_length=1, max_length=4000)
    # Espace actif dans le portail (ENCAISSEMENT / E_COMMERCE) pour un
    # commerçant à affiliation combinée — voir CommercantReclamationsPage.tsx
    # et orchestrator._effective_channel_support. None pour tout le reste
    # (profil à type unique, ou front pas encore mis à jour).
    active_profile: str | None = Field(default=None, max_length=20)


class ChatResponse(BaseModel):
    session_id: str
    # Nom de champ "message" volontaire (pas "response") : c'est le contrat
    # REELLEMENT attendu par le front (CommercantReclamationsPage.tsx::
    # handleReply lit `d.message`, herite du contrat v1). En interne le code
    # Python garde la cle "response" partout (state du graphe, orchestrator,
    # tests) — seule cette serialisation JSON change, pour ne pas declencher
    # un refactor invasif de tout le pipeline pour un simple nom de champ.
    message: str
    critical: bool = False
    ticket: dict | None = None
    # True si le commerçant a confirmé que le problème est réglé ("oui
    # merci", "safi"...) ou si un ticket vient d'être créé (escalade) : le
    # front doit alors fermer la session et revenir à l'écran de choix de
    # TPE plutôt que de laisser la conversation ouverte sur un sujet clos.
    session_closed: bool = False
    # Rempli uniquement par /chat/audio (voir process_audio_message) — le
    # front (CommercantReclamationsPage.tsx::sendAudio) l'affiche en pastille
    # au-dessus du message vocal pour que le commerçant voie ce qui a été
    # compris. Cherchait avant un champ "suggestions" hérité du contrat v1,
    # jamais implémenté ici : la transcription n'était donc jamais affichée.
    transcription: str | None = None
    screen_state: str | None = None
    screen_code_candidates: list[str] = Field(default_factory=list)
    requires_confirmation: bool = False


@router.post("/session/prefill")
async def prefill_session(
    request: Request,
    session_id: str | None = None,
    merchant_id: str | None = None,
    phone: str | None = None,
    merchant_name: str | None = None,
    location: str | None = None,
    tpe_id: str | None = None,
    tpe_model: str | None = None,
    pdv_nom: str | None = None,
    pdv_ville: str | None = None,
    commercant_ville: str | None = None,
) -> dict:
    """Reprend le contrat de app/routers/chat.py::prefill_session (v1) —
    appelé par le portail marchand (CommercantReclamationsPage.tsx) juste
    après ouverture du chat, avant le 1er message, pour que l'agent parte
    déjà avec le contexte connu du portail (numéro, nom, localisation).

    pdv_nom/pdv_ville/commercant_ville et tpe_id/tpe_model : le commerçant
    CHOISIT explicitement son TPE dans le portail avant de discuter (réduit
    l'hallucination — voir orchestrator._build_device_context). Ces champs
    sont donc TOUJOURS écrasables (contrairement à phone/merchant_name/
    location, figés une fois connus) : le commerçant peut changer de TPE
    en cours de session ("Changer de TPE" côté front)."""
    sid = session_id or str(uuid.uuid4())
    session = session_service.get_or_create_session(sid, merchant_id)
    info = session.setdefault("collected_info", {})

    if merchant_id and info.get("merchant_id") and info["merchant_id"] != merchant_id:
        raise HTTPException(status_code=403, detail="Merchant ID incohérent avec la session")

    if phone and not info.get("phone"):
        info["phone"] = str(phone)[:20]
    if merchant_name and not info.get("merchant_name"):
        info["merchant_name"] = str(merchant_name)[:80]
    if location and not info.get("location"):
        info["location"] = str(location)[:100]
    if commercant_ville and not info.get("commercant_ville"):
        info["commercant_ville"] = str(commercant_ville)[:80]
    if tpe_id:
        info["tpe_reference"] = str(tpe_id)[:20]
    if tpe_model:
        info["tpe_model"] = str(tpe_model)[:50]
    if pdv_nom:
        info["pdv_nom"] = str(pdv_nom)[:80]
    if pdv_ville:
        info["pdv_ville"] = str(pdv_ville)[:80]
    if merchant_id:
        info["merchant_id"] = merchant_id

    session_service.save_session(sid, session)
    audit(request, "SESSION_PREFILL", session_id=sid, merchant_id=merchant_id)
    return {"session_id": sid, "prefilled": list(info.keys())}


@router.post("/message", response_model=ChatResponse)
@limiter.limit("30/minute")  # V-03 : 30 messages max par minute (voir caveat ci-dessus)
async def send_message(request: Request, body: ChatRequest) -> ChatResponse:
    session_id = body.session_id or str(uuid.uuid4())
    try:
        result = process_message(session_id, body.merchant_id, body.message, body.active_profile)
    except SessionMerchantMismatchError:
        raise
    except Exception:
        # Defense en profondeur : decide_and_respond_node degrade deja
        # gracieusement une panne Ollama (voir nodes.py), mais d'autres
        # etapes du pipeline (Redis, classification d'intention, RAG) ne
        # sont pas toutes individuellement protegees. Sans ce filet, une
        # panne ailleurs remontait en 500 brut jusqu'au commercant au lieu
        # d'un message clair — le proxy Java (ChatbotProxyController) a son
        # propre message de repli, mais autant renvoyer une reponse propre
        # ici plutot que de compter sur lui.
        logger.exception("[chat/message] echec inattendu, reponse de repli renvoyee")
        audit(request, "MESSAGE", session_id=session_id, status="error")
        return ChatResponse(
            session_id=session_id,
            message=(
                "Le service d'assistance est momentanément indisponible. "
                "Réessayez dans quelques instants."
            ),
            critical=False,
            ticket=None,
            session_closed=False,
        )
    status = "ticket" if result.get("ticket") else ("critical" if result.get("critical") else "ok")
    audit(request, "MESSAGE", session_id=session_id, status=status)
    return ChatResponse(
        session_id=session_id,
        message=result["response"],
        critical=result["critical"],
        ticket=result.get("ticket"),
        session_closed=result.get("session_closed", False),
        screen_state=result.get("screen_state"),
        screen_code_candidates=result.get("screen_code_candidates", []),
        requires_confirmation=result.get("requires_confirmation", False),
    )


@router.post("/audio", response_model=ChatResponse)
@limiter.limit("30/minute")  # transcription Whisper + LLM — même coût qu'un message texte
async def send_audio(
    request: Request,
    session_id: str | None = Form(None),
    merchant_id: str | None = Form(None),
    audio: UploadFile = File(...),
) -> ChatResponse:
    audio_bytes = await audio.read()
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="Audio trop volumineux — maximum 10 MB")
    if len(audio_bytes) < 100:
        raise HTTPException(status_code=400, detail="Fichier audio vide ou invalide")

    sid = session_id or str(uuid.uuid4())
    audit(request, "AUDIO_UPLOAD", session_id=sid, size=len(audio_bytes))
    suffix = Path(audio.filename or "audio.wav").suffix or ".wav"
    result = await asyncio.to_thread(
        _process_audio_upload,
        sid,
        merchant_id,
        audio_bytes,
        suffix,
    )

    return ChatResponse(
        session_id=sid,
        message=result["response"] if isinstance(result["response"], str) else str(result["response"]),
        critical=result.get("critical", False),
        ticket=result.get("ticket"),
        session_closed=result.get("session_closed", False),
        transcription=result.get("transcription"),
    )


@router.post("/message-with-image", response_model=ChatResponse)
@limiter.limit("30/minute")  # analyse vision + LLM — même coût qu'un message texte
async def send_image(
    request: Request,
    session_id: str | None = Form(None),
    merchant_id: str | None = Form(None),
    # Accepté pour compatibilité de contrat avec le front (form.append('message', ...))
    # et avec le proxy Spring (ChatbotProxyController::messageWithImage) — v2
    # Le texte joint est conservé comme contexte quand il est substantiel.
    message: str | None = Form(None),
    image: UploadFile = File(...),
) -> ChatResponse:
    image_bytes = await image.read()
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image trop grande — maximum 5 MB")
    if len(image_bytes) < 100:
        raise HTTPException(status_code=400, detail="Fichier image invalide")
    if image.content_type not in {"image/jpeg", "image/png", "image/webp"}:
        raise HTTPException(status_code=415, detail="Format image non supporté")
    try:
        from io import BytesIO

        from PIL import Image

        with Image.open(BytesIO(image_bytes)) as decoded:
            width, height = decoded.size
            if width <= 0 or height <= 0 or width * height > 20_000_000:
                raise HTTPException(status_code=413, detail="Dimensions image trop grandes")
            decoded.verify()
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=400, detail="Contenu image invalide")

    sid = session_id or str(uuid.uuid4())
    audit(request, "IMAGE_UPLOAD", session_id=sid, size=len(image_bytes))
    result = process_image_message(sid, merchant_id, image_bytes, user_message=message)

    return ChatResponse(
        session_id=sid,
        message=result["response"],
        critical=result.get("critical", False),
        ticket=result.get("ticket"),
        session_closed=result.get("session_closed", False),
        screen_state=result.get("screen_state"),
        screen_code_candidates=result.get("screen_code_candidates", []),
        requires_confirmation=result.get("requires_confirmation", False),
    )
