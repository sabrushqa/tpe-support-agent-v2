"""
Tests de la validation JWT — on ne dépend pas d'un vrai token Keycloak
(nécessiterait un login réel). On simule le realm : on génère notre propre
paire de clés RSA, on la sert comme JWKS via monkeypatch, et on signe des
tokens nous-mêmes pour vérifier que verify_token() accepte/rejette
correctement.
"""
from __future__ import annotations

import base64
import time

import jwt
import pytest
from fastapi import HTTPException

from agent.core import auth
from agent.core.config import settings

try:
    from cryptography.hazmat.primitives.asymmetric import rsa
except ImportError:  # pragma: no cover
    rsa = None

pytestmark = pytest.mark.skipif(rsa is None, reason="cryptography non installé")

_KID = "test-key-1"


def _base64url_uint(value: int) -> str:
    raw = value.to_bytes((value.bit_length() + 7) // 8, "big")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


@pytest.fixture(autouse=True)
def _fake_jwks(monkeypatch):
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    numbers = private_key.public_key().public_numbers()

    jwk = {
        "kty": "RSA",
        "kid": _KID,
        "use": "sig",
        "alg": "RS256",
        "n": _base64url_uint(numbers.n),
        "e": _base64url_uint(numbers.e),
    }
    monkeypatch.setattr(auth, "_get_jwks", lambda: {"keys": [jwk]})
    monkeypatch.setattr(auth, "_jwks_cache", {"keys": [jwk]})
    return private_key


def _sign(private_key, claims: dict, azp: str | None = "portail-affiliation") -> str:
    headers = {"kid": _KID}
    payload = {
        "iss": settings.keycloak_issuer_uri,
        "aud": "account",  # comportement réel Keycloak pour un client public sans mapper dédié
        "exp": time.time() + 300,
        **claims,
    }
    if azp:
        payload["azp"] = azp
    pem = private_key.private_bytes(
        encoding=__import__("cryptography.hazmat.primitives.serialization", fromlist=["Encoding"]).Encoding.PEM,
        format=__import__("cryptography.hazmat.primitives.serialization", fromlist=["PrivateFormat"]).PrivateFormat.PKCS8,
        encryption_algorithm=__import__(
            "cryptography.hazmat.primitives.serialization", fromlist=["NoEncryption"]
        ).NoEncryption(),
    )
    return jwt.encode(payload, pem, algorithm="RS256", headers=headers)


def test_valid_token_is_accepted_and_merchant_id_extracted(_fake_jwks):
    token = _sign(_fake_jwks, {"sub": "user-1", "merchant_id": "M123", "preferred_username": "bob"})
    user = auth.verify_token(authorization=f"Bearer {token}")
    assert user.merchant_id == "M123"
    assert user.username == "bob"


def test_token_with_wrong_azp_rejected(_fake_jwks):
    # Simule un token émis pour un AUTRE client Keycloak — ne doit pas être
    # accepté même s'il est valide/bien signé par le même realm.
    token = _sign(_fake_jwks, {"sub": "user-1"}, azp="un-autre-client")
    with pytest.raises(HTTPException) as exc:
        auth.verify_token(authorization=f"Bearer {token}")
    assert exc.value.status_code == 401


def test_missing_bearer_prefix_rejected():
    with pytest.raises(HTTPException) as exc:
        auth.verify_token(authorization="not-a-bearer-token")
    assert exc.value.status_code == 401


def test_garbage_token_rejected(_fake_jwks):
    with pytest.raises(HTTPException) as exc:
        auth.verify_token(authorization="Bearer this.is.not.a.valid.jwt")
    assert exc.value.status_code == 401


def test_expired_token_rejected(_fake_jwks):
    headers = {"kid": _KID}
    payload = {"iss": settings.keycloak_issuer_uri, "sub": "user-1", "exp": time.time() - 10}
    from cryptography.hazmat.primitives import serialization

    pem = _fake_jwks.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    token = jwt.encode(payload, pem, algorithm="RS256", headers=headers)
    with pytest.raises(HTTPException) as exc:
        auth.verify_token(authorization=f"Bearer {token}")
    assert exc.value.status_code == 401


def test_wrong_issuer_rejected(_fake_jwks):
    headers = {"kid": _KID}
    payload = {"iss": "http://evil.example.com/realms/fake", "sub": "user-1", "exp": time.time() + 300}
    from cryptography.hazmat.primitives import serialization

    pem = _fake_jwks.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    token = jwt.encode(payload, pem, algorithm="RS256", headers=headers)
    with pytest.raises(HTTPException) as exc:
        auth.verify_token(authorization=f"Bearer {token}")
    assert exc.value.status_code == 401
