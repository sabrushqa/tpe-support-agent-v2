from __future__ import annotations

from subprocess import CompletedProcess
from unittest.mock import patch

from agent.tools.vision_tool import _read_screen_code


def test_ocr_keeps_only_contextual_error_codes():
    result = CompletedProcess(
        args=[], returncode=0, stdout=b"Ingenico 5000\nErreur code 97\n1 2 3 4", stderr=b""
    )
    with patch("agent.tools.vision_tool.subprocess.run", return_value=result):
        ocr = _read_screen_code(b"image")

    assert ocr["code_candidates"] == ["97"]


def test_ocr_does_not_treat_keypad_or_model_numbers_as_error_code():
    result = CompletedProcess(
        args=[], returncode=0, stdout=b"Ingenico 5000\n1 2 3\n4 5 6", stderr=b""
    )
    with patch("agent.tools.vision_tool.subprocess.run", return_value=result):
        ocr = _read_screen_code(b"image")

    assert ocr["code_candidates"] == []


def test_ocr_unavailable_fails_without_candidate():
    with patch("agent.tools.vision_tool.subprocess.run", side_effect=FileNotFoundError):
        assert _read_screen_code(b"image") == {
            "text": None,
            "code_candidates": [],
            "candidate_confidence": {},
        }
