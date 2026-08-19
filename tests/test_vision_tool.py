"""
Observé en réel : sur une photo de chien sur une plage, _classify_is_tpe
(check binaire YES/NO) a répondu YES — faux positif — alors que
_describe_screen, appelé juste après sur la MÊME image, a lui-même répondu
"il n'y a pas de TPE dans l'image fournie... un dogue labrador... une
plage". analyze_photo doit détecter cette contradiction et rejeter l'image
plutôt que de faire confiance à la classification (moins fiable que la
description, qui a plus de contexte à décrire). Voir
agent/tools/vision_tool.py::_DESCRIPTION_DENIES_TPE_RE.
"""
from __future__ import annotations

from unittest.mock import patch

from agent.tools.vision_tool import analyze_photo

_DOG_ON_BEACH_DESCRIPTION = (
    "Je ne peux pas vous fournir d'informations sur le TPE marocain car il "
    "n'y a pas de TPE dans l'image fournie. Le contenu de la photo est un "
    "dogue labrador qui semble être en train de s'éloigner, accompagné par "
    "un fond de photo qui montre une plage de sable avec des palapas et du "
    "ciel clair."
)

_REAL_TPE_SCREEN_DESCRIPTION = "PHYSICAL_TPE|SCREEN_LIT"


def test_classification_yes_but_description_denies_tpe_is_rejected():
    with patch("agent.tools.vision_tool._classify_is_tpe", return_value=True), patch(
        "agent.tools.vision_tool._describe_screen", return_value=_DOG_ON_BEACH_DESCRIPTION
    ):
        result = analyze_photo(b"x" * 200)

    assert result["is_tpe"] is False
    assert result["description"] is None
    assert result["rejected_reason"] == "analysis_unavailable"


def test_classification_yes_and_consistent_description_is_accepted():
    with patch("agent.tools.vision_tool._classify_is_tpe", return_value=True), patch(
        "agent.tools.vision_tool._describe_screen", return_value=_REAL_TPE_SCREEN_DESCRIPTION
    ), patch(
        "agent.tools.vision_tool._read_screen_code",
        return_value={"text": "Erreur code 97", "code_candidates": ["97"]},
    ):
        result = analyze_photo(b"x" * 200)

    assert result["is_tpe"] is True
    assert result["description"] == (
        "Photo probablement compatible avec un TPE physique. Aucun texte, code ou état écran "
        "n'est déduit automatiquement ; demandez au commerçant de les confirmer."
    )
    assert result["rejected_reason"] is None
    assert result["screen_state"] == "SCREEN_LIT"
    assert result["screen_code_candidates"] == ["97"]
    assert result["requires_confirmation"] is True


def test_description_claiming_external_payment_platform_is_rejected():
    hallucinated = "L'écran affiche Payment failed sur un compte PayPal."
    with patch("agent.tools.vision_tool._classify_is_tpe", return_value=True), patch(
        "agent.tools.vision_tool._describe_screen", return_value=hallucinated
    ):
        result = analyze_photo(b"x" * 200)

    assert result["is_tpe"] is False
    assert result["rejected_reason"] == "analysis_unavailable"


def test_description_of_animal_without_explicit_tpe_denial_is_rejected():
    with patch("agent.tools.vision_tool._classify_is_tpe", return_value=True), patch(
        "agent.tools.vision_tool._describe_screen", return_value="Un chien court sur une plage."
    ):
        result = analyze_photo(b"x" * 200)

    assert result["is_tpe"] is False
    assert result["rejected_reason"] == "analysis_unavailable"


def test_vlm_text_or_code_can_never_reach_returned_description():
    unsafe = "PHYSICAL_TPE|SCREEN_LIT\nCode 97, Ingenico"
    with patch("agent.tools.vision_tool._classify_is_tpe", return_value=True), patch(
        "agent.tools.vision_tool._describe_screen", return_value=unsafe
    ):
        result = analyze_photo(b"x" * 200)

    assert result["is_tpe"] is False
    assert result["description"] is None
    assert result["rejected_reason"] == "analysis_unavailable"


def test_description_unavailable_is_fail_closed():
    with patch("agent.tools.vision_tool._classify_is_tpe", return_value=True), patch(
        "agent.tools.vision_tool._describe_screen", return_value=None
    ):
        result = analyze_photo(b"x" * 200)

    assert result["is_tpe"] is False
    assert result["rejected_reason"] == "analysis_unavailable"


def test_classification_no_never_calls_describe():
    with patch("agent.tools.vision_tool._classify_is_tpe", return_value=False), patch(
        "agent.tools.vision_tool._describe_screen"
    ) as describe_mock:
        result = analyze_photo(b"x" * 200)

    describe_mock.assert_not_called()
    assert result["is_tpe"] is False
    assert result["rejected_reason"] == "not_a_tpe"


def test_classification_unavailable_is_fail_closed():
    with patch("agent.tools.vision_tool._classify_is_tpe", return_value=None), patch(
        "agent.tools.vision_tool._describe_screen"
    ) as describe_mock:
        result = analyze_photo(b"x" * 200)

    describe_mock.assert_not_called()
    assert result == {
        "is_tpe": False,
        "description": None,
        "rejected_reason": "analysis_unavailable",
    }


def test_too_large_image_rejected_before_any_ollama_call():
    with patch("agent.tools.vision_tool._classify_is_tpe") as classify_mock:
        result = analyze_photo(b"x" * (6 * 1024 * 1024))

    classify_mock.assert_not_called()
    assert result["rejected_reason"] == "too_large"
