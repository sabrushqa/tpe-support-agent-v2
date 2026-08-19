"""
Tests des deux endpoints qui manquaient pour que le portail marchand
(react-portail-affiliation/CommercantReclamationsPage.tsx, via le proxy
Spring ChatbotProxyController.java) puisse communiquer avec v2 sans 404 :

- POST /chat/session/prefill  (le front l'appelle en query string, sans body)
- POST /chat/message-with-image  (chemin exact appelé par le proxy Java,
  qui différait de l'ancien /chat/image)
"""
from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agent.core.config import settings
from agent.main import app
from agent.services import session_service

client = TestClient(app)
HEADERS = {"X-Chatbot-Token": "test-shared-secret"}


@pytest.fixture(autouse=True)
def _set_shared_token(monkeypatch):
    monkeypatch.setattr(settings, "chatbot_shared_token", "test-shared-secret")


def test_prefill_without_token_rejected():
    r = client.post("/chat/session/prefill", params={"session_id": "unit-prefill-noauth"})
    assert r.status_code == 401


def test_prefill_stores_fields_and_returns_prefilled_keys():
    sid = "unit-prefill-fields"
    r = client.post(
        "/chat/session/prefill",
        params={
            "session_id": sid,
            "phone": "0600000000",
            "merchant_name": "Boutique Test",
            "location": "Casablanca",
            "tpe_id": "TPE-000123",
            "tpe_model": "Ingenico Move 5000",
        },
        headers=HEADERS,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["session_id"] == sid
    assert set(data["prefilled"]) == {"phone", "merchant_name", "location", "tpe_reference", "tpe_model"}

    session = session_service.get_session(sid)
    assert session["collected_info"]["phone"] == "0600000000"
    assert session["collected_info"]["tpe_reference"] == "TPE-000123"


def test_prefill_does_not_overwrite_already_set_field():
    sid = "unit-prefill-no-overwrite"
    client.post(
        "/chat/session/prefill",
        params={"session_id": sid, "phone": "0600000000"},
        headers=HEADERS,
    )
    r = client.post(
        "/chat/session/prefill",
        params={"session_id": sid, "phone": "0611111111"},
        headers=HEADERS,
    )
    assert r.status_code == 200
    session = session_service.get_session(sid)
    assert session["collected_info"]["phone"] == "0600000000"


def test_prefill_stores_pdv_and_villes():
    sid = "unit-prefill-pdv-villes"
    r = client.post(
        "/chat/session/prefill",
        params={
            "session_id": sid,
            "tpe_id": "TPE-000003",
            "tpe_model": "Ingenico",
            "pdv_nom": "PDV1_AEENO",
            "pdv_ville": "Casablanca",
            "commercant_ville": "Casablanca",
        },
        headers=HEADERS,
    )
    assert r.status_code == 200
    session = session_service.get_session(sid)
    assert session["collected_info"]["pdv_nom"] == "PDV1_AEENO"
    assert session["collected_info"]["pdv_ville"] == "Casablanca"
    assert session["collected_info"]["commercant_ville"] == "Casablanca"


def test_prefill_allows_changing_selected_tpe_mid_session():
    """Contrairement a phone/merchant_name/location (figes une fois connus),
    le TPE choisi doit rester modifiable : le commerçant peut se tromper ou
    vouloir signaler un probleme sur un autre terminal (bouton "Changer de
    TPE" cote front)."""
    sid = "unit-prefill-change-tpe"
    client.post(
        "/chat/session/prefill",
        params={"session_id": sid, "tpe_id": "TPE-000003", "pdv_nom": "PDV1"},
        headers=HEADERS,
    )
    client.post(
        "/chat/session/prefill",
        params={"session_id": sid, "tpe_id": "TPE-000004", "pdv_nom": "PDV2"},
        headers=HEADERS,
    )
    session = session_service.get_session(sid)
    assert session["collected_info"]["tpe_reference"] == "TPE-000004"
    assert session["collected_info"]["pdv_nom"] == "PDV2"


def test_prefill_rejects_mismatched_merchant_id():
    sid = "unit-prefill-mismatch"
    client.post(
        "/chat/session/prefill",
        params={"session_id": sid, "merchant_id": "M1"},
        headers=HEADERS,
    )
    r = client.post(
        "/chat/session/prefill",
        params={"session_id": sid, "merchant_id": "M2"},
        headers=HEADERS,
    )
    assert r.status_code == 403


def test_message_with_image_path_matches_java_proxy_contract():
    # Trop petit/invalide -> rejeté par le meme garde-fou que /chat/image
    # avant meme d'atteindre le modele de vision ; suffit a prouver que la
    # route existe desormais sous le bon chemin (404 avant ce fix).
    files = {"image": ("tiny.png", io.BytesIO(b"x"), "image/png")}
    r = client.post(
        "/chat/message-with-image",
        data={"message": "photo", "session_id": "unit-image-tiny"},
        files=files,
        headers=HEADERS,
    )
    assert r.status_code == 400


def test_message_with_image_without_token_rejected():
    files = {"image": ("tiny.png", io.BytesIO(b"x"), "image/png")}
    r = client.post("/chat/message-with-image", files=files)
    assert r.status_code == 401


def test_old_image_path_no_longer_exists():
    files = {"image": ("tiny.png", io.BytesIO(b"x"), "image/png")}
    r = client.post("/chat/image", files=files, headers=HEADERS)
    assert r.status_code == 404


def test_audio_processing_runs_with_temporary_file_and_cleans_it(monkeypatch):
    observed_path: Path | None = None

    def fake_process_audio(_sid, _merchant_id, audio_path):
        nonlocal observed_path
        observed_path = Path(audio_path)
        assert observed_path.exists()
        assert observed_path.read_bytes() == b"a" * 200
        return {
            "response": "Audio compris",
            "critical": False,
            "ticket": None,
            "session_closed": False,
            "transcription": "test audio",
        }

    monkeypatch.setattr("agent.routers.chat.process_audio_message", fake_process_audio)
    response = client.post(
        "/chat/audio",
        files={"audio": ("message.wav", io.BytesIO(b"a" * 200), "audio/wav")},
        data={"session_id": "unit-audio-thread", "merchant_id": "M1"},
        headers=HEADERS,
    )

    assert response.status_code == 200
    assert response.json()["transcription"] == "test audio"
    assert observed_path is not None
    assert not observed_path.exists()


def test_image_with_valid_mime_but_invalid_content_is_rejected():
    files = {"image": ("fake.png", io.BytesIO(b"x" * 200), "image/png")}
    r = client.post("/chat/message-with-image", files=files, headers=HEADERS)
    assert r.status_code == 400


def test_image_with_unsupported_mime_is_rejected():
    files = {"image": ("fake.gif", io.BytesIO(b"GIF89a" + b"x" * 200), "image/gif")}
    r = client.post("/chat/message-with-image", files=files, headers=HEADERS)
    assert r.status_code == 415


def test_image_response_exposes_ocr_candidate_only_for_confirmation(monkeypatch):
    from PIL import Image

    image = io.BytesIO()
    # Une image blanche minuscule peut être compressée sous le seuil API de
    # 100 octets selon la version de Pillow. Ce motif garantit un vrai PNG
    # suffisamment grand et rend le test identique sur macOS et Linux CI.
    pixels = bytes((index * 37) % 256 for index in range(64 * 64))
    Image.frombytes("L", (64, 64), pixels).save(image, format="PNG")
    assert len(image.getvalue()) > 100
    monkeypatch.setattr(
        "agent.routers.chat.process_image_message",
        lambda *_, **__: {
            "response": "Confirmez le code 97",
            "critical": False,
            "ticket": None,
            "session_closed": False,
            "screen_state": "SCREEN_LIT",
            "screen_code_candidates": ["97"],
            "requires_confirmation": True,
        },
    )
    response = client.post(
        "/chat/message-with-image",
        files={"image": ("tpe.png", io.BytesIO(image.getvalue()), "image/png")},
        headers=HEADERS,
    )

    assert response.status_code == 200
    assert response.json()["screen_code_candidates"] == ["97"]
    assert response.json()["requires_confirmation"] is True
    assert response.json()["critical"] is False
