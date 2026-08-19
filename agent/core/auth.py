"""
Validation JWT Keycloak — corrige la faille du v1 (V-09 : le merchant_id
était accepté tel quel, sans vérifier le token qui le porte).

Le token doit être signé par le realm PFE26 déjà déployé (Docker, port 8088).
On récupère les clés publiques (JWKS) une fois et on les cache.
"""
from __future__ import annotations

import logging
import time

import httpx
import jwt
from fastapi import Header, HTTPException, Request
from jwt import InvalidTokenError

from agent.core.audit import audit
from agent.core.config import settings

logger = logging.getLogger(__name__)

_jwks_cache: dict | None = None
_jwks_cached_at: float = 0.0
_JWKS_TTL_SECONDS = 3600  # les clés Keycloak tournent rarement ; 1h de cache suffit


def _get_jwks() -> dict:
    global _jwks_cache, _jwks_cached_at
    now = time.time()
    if _jwks_cache is None or (now - _jwks_cached_at) > _JWKS_TTL_SECONDS:
        url = f"{settings.keycloak_issuer_uri}/protocol/openid-connect/certs"
        resp = httpx.get(url, timeout=5.0)
        resp.raise_for_status()
        _jwks_cache = resp.json()
        _jwks_cached_at = now
    return _jwks_cache


def _find_key(kid: str) -> dict | None:
    for key in _get_jwks().get("keys", []):
        if key.get("kid") == kid:
            return key
    return None


def verify_shared_token(
    request: Request,
    x_chatbot_token: str = Header(default=None, alias="X-Chatbot-Token"),
) -> None:
    """
    Reproduit exactement app/core/security.py::require_api_key du v1.

    C'est le VRAI contrat utilisé par le proxy Spring Boot
    (ChatbotProxyController.java) : le navigateur ne parle jamais au chatbot
    directement — Spring valide le JWT Keycloak du navigateur lui-même, puis
    relaie l'appel avec ce secret statique partagé (app.chatbot.token côté
    Spring == settings.chatbot_shared_token ici).
    """
    if not x_chatbot_token or x_chatbot_token != settings.chatbot_shared_token:
        logger.warning("[auth] X-Chatbot-Token invalide ou manquant (%s)", request.url.path)
        audit(request, "AUTH_FAILURE", path=str(request.url.path))
        raise HTTPException(status_code=401, detail="Token d'accès invalide ou manquant")


class AuthenticatedUser:
    def __init__(self, claims: dict):
        self.claims = claims
        self.merchant_id: str | None = claims.get("merchant_id") or claims.get("sub")
        self.username: str | None = claims.get("preferred_username")


def verify_token(authorization: str = Header(...)) -> AuthenticatedUser:
    """Dépendance FastAPI — rejette toute requête sans JWT Keycloak valide.

    Item 6 (revue) : volontairement non branchée sur une route aujourd'hui.
    Le VRAI appelant est le proxy Spring (ChatbotProxyController.java) via
    verify_shared_token (secret partagé, modèle "trusted subsystem" — voir
    docstring de module agent/routers/chat.py) ; Spring a déjà validé le
    JWT Keycloak du navigateur avant de relayer. Gardée testée (tests/
    test_auth.py) et prête pour un futur appelant DIRECT (hors Spring) qui
    devrait revalider un JWT lui-même — pas du code mort accidentel, mais
    du code d'assurance délibérément non câblé tant que ce besoin n'existe
    pas."""
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Token Bearer manquant")

    token = authorization.removeprefix("Bearer ").strip()

    try:
        unverified_header = jwt.get_unverified_header(token)
        key = _find_key(unverified_header.get("kid", ""))
        if key is None:
            # cache potentiellement périmé (rotation de clé côté Keycloak) → un seul retry
            global _jwks_cache
            _jwks_cache = None
            key = _find_key(unverified_header.get("kid", ""))
        if key is None:
            raise HTTPException(status_code=401, detail="Clé de signature inconnue")

        signing_key = jwt.PyJWK.from_dict(key).key
        claims = jwt.decode(
            token,
            signing_key,
            algorithms=["RS256"],
            issuer=settings.keycloak_issuer_uri,
            # Le client "portail-affiliation" est un client PUBLIC Keycloak
            # sans mapper d'audience dédié (vérifié via l'API admin du realm
            # PFE26) : Keycloak émet donc aud=["account"] par défaut, pas le
            # client_id. Le claim fiable pour identifier QUI a demandé le
            # token est "azp" (authorized party) — c'est lui qu'on valide.
            options={"verify_aud": False},
        )
        if claims.get("azp") != settings.keycloak_audience:
            raise HTTPException(status_code=401, detail="Token émis pour un client non autorisé")
        return AuthenticatedUser(claims)

    except HTTPException:
        raise
    except InvalidTokenError as exc:
        logger.warning("[auth] JWT invalide : %s", exc)
        raise HTTPException(status_code=401, detail="Token invalide ou expiré")
    except Exception:
        logger.exception("[auth] échec inattendu de la validation JWT")
        raise HTTPException(status_code=401, detail="Authentification impossible")
