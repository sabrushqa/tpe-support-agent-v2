"""
v1's rag_service.retrieve() filtre d'abord EXACTEMENT sur le champ "code",
mais retombe silencieusement sur une recherche sémantique sans filtre si
rien ne matche — et peut alors renvoyer un article qui documente un AUTRE
code (observé en réel : "erreur code 9019" -> article "problème de bloc
PIN" destiné à un code totalement différent, absent du KB qui ne connaît
que des codes à 2 chiffres). search_kb doit rejeter ce genre de faux match
avant même d'appeler get_fix_rag.
"""
from __future__ import annotations

from unittest.mock import patch

from agent.tools.rag_tool import search_kb


def test_search_kb_rejects_semantic_fallback_match_for_unconfirmed_code():
    with patch("agent.tools.rag_tool.legacy_rag_service") as mock_service:
        mock_service.retrieve.return_value = [{"code": "91", "score": 0.62}]  # mauvais code
        mock_service.get_fix_rag.return_value = "Article pour un AUTRE code — ne doit jamais etre utilise."

        result = search_kb(query="erreur code 9019", language="fr", error_code="9019", intent="hardware")

        assert result is None
        mock_service.get_fix_rag.assert_not_called()


def test_search_kb_uses_kb_fix_when_code_genuinely_confirmed():
    with patch("agent.tools.rag_tool.legacy_rag_service") as mock_service:
        mock_service.retrieve.return_value = [{"code": "91", "score": 0.85}]
        mock_service.get_fix_rag.return_value = "Procédure confirmée pour le code 91."

        result = search_kb(query="erreur code 91", language="fr", error_code="91", intent="connectivity")

        assert result == "Procédure confirmée pour le code 91."
        mock_service.get_fix_rag.assert_called_once()


def test_search_kb_without_error_code_skips_confirmation_check_entirely():
    with patch("agent.tools.rag_tool.legacy_rag_service") as mock_service:
        mock_service.get_fix_rag.return_value = "Réponse générique."

        result = search_kb(query="mon TPE ne marche plus", language="fr", error_code=None, intent="hardware")

        assert result == "Réponse générique."
        mock_service.retrieve.assert_not_called()


def test_search_kb_fails_safe_when_retrieve_raises():
    with patch("agent.tools.rag_tool.legacy_rag_service") as mock_service:
        mock_service.retrieve.side_effect = RuntimeError("Qdrant indisponible")
        mock_service.get_fix_rag.return_value = "Ne doit jamais etre utilise."

        result = search_kb(query="erreur code 9019", language="fr", error_code="9019", intent="hardware")

        assert result is None
        mock_service.get_fix_rag.assert_not_called()


def test_search_kb_rejects_when_no_docs_returned_at_all():
    with patch("agent.tools.rag_tool.legacy_rag_service") as mock_service:
        mock_service.retrieve.return_value = []
        mock_service.get_fix_rag.return_value = "Ne doit jamais etre utilise."

        result = search_kb(query="erreur code 9019", language="fr", error_code="9019")

        assert result is None
        mock_service.get_fix_rag.assert_not_called()
