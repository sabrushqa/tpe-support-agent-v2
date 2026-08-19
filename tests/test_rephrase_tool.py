"""
rephrase_for_display : 2e appel LLM (Atlas-Chat, spécialisé darija) qui
reformule le texte français produit par qwen2.5 (decide_and_respond_node)
en darija/franco naturel — voir agent/tools/rephrase_tool.py pour le
compromis (Atlas-Chat ne supporte pas le tool-calling).
"""
from __future__ import annotations

from unittest.mock import Mock, patch

from agent.tools.rephrase_tool import rephrase_for_display


def _fake_llm(response_text: str):
    llm = Mock()
    ai_msg = Mock()
    ai_msg.content = response_text
    llm.invoke = Mock(return_value=ai_msg)
    return llm


def test_rephrase_darija_calls_atlas_chat_and_returns_its_output():
    with patch("agent.tools.rephrase_tool.ChatOllama", return_value=_fake_llm("واش جربتي تعاود تشغل الجهاز؟")):
        result = rephrase_for_display("Avez-vous essayé de redémarrer l'appareil ?", "darija")
    assert result == "واش جربتي تعاود تشغل الجهاز؟"


def test_rephrase_franco_uses_latin_script_when_clean():
    with patch("agent.tools.rephrase_tool.ChatOllama", return_value=_fake_llm("wach jarrebti t3awd chghel jihaz?")):
        result = rephrase_for_display("Avez-vous essayé de redémarrer l'appareil ?", "franco")
    assert result == "wach jarrebti t3awd chghel jihaz?"


def test_rephrase_franco_falls_back_to_arabic_script_if_mixed():
    """Atlas-Chat mélange parfois des lettres arabes dans ses réponses
    "alphabet latin" malgré l'instruction (limite du modèle, vérifiée
    manuellement, ex. "makhdamch mزيان") — dans ce cas on retente en
    alphabet arabe (fiable) plutôt que de servir un texte mélangé illisible.
    Voir docstring de rephrase_tool.py."""
    mixed = "wach jarrebti t3awd chghel جهاز؟"
    clean_arabic = "واش جربتي تعاود تشغل الجهاز؟"
    with patch(
        "agent.tools.rephrase_tool.ChatOllama",
        side_effect=[_fake_llm(mixed), _fake_llm(clean_arabic)],
    ):
        result = rephrase_for_display("Avez-vous essayé de redémarrer l'appareil ?", "franco")
    assert result == clean_arabic


def test_rephrase_passthrough_for_french_arabic_english():
    for lang in ["fr", "ar", "en"]:
        assert rephrase_for_display("texte original", lang) == "texte original"


def test_rephrase_passthrough_for_empty_text():
    assert rephrase_for_display("", "darija") == ""


def test_rephrase_falls_back_to_original_text_on_llm_failure():
    """Une panne sur cette etape secondaire ne doit jamais faire planter la
    conversation — voir docstring de module."""
    with patch("agent.tools.rephrase_tool.ChatOllama", side_effect=Exception("ollama down")):
        result = rephrase_for_display("Avez-vous essayé de redémarrer l'appareil ?", "darija")
    assert result == "Avez-vous essayé de redémarrer l'appareil ?"


def test_rephrase_falls_back_to_original_text_if_llm_returns_empty():
    with patch("agent.tools.rephrase_tool.ChatOllama", return_value=_fake_llm("")):
        result = rephrase_for_display("Avez-vous essayé de redémarrer l'appareil ?", "darija")
    assert result == "Avez-vous essayé de redémarrer l'appareil ?"
