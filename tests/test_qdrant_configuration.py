from unittest.mock import patch

from agent.ml import rag_service


def test_qdrant_server_is_used_when_url_is_configured(monkeypatch):
    rag_service.close_client()
    monkeypatch.setattr(rag_service.settings, "qdrant_url", "http://qdrant:6333")
    monkeypatch.setattr(rag_service.settings, "qdrant_api_key", "secret")

    with patch("qdrant_client.QdrantClient") as client:
        assert rag_service._get_client() is client.return_value
        client.assert_called_once_with(url="http://qdrant:6333", api_key="secret", timeout=10)

    rag_service.close_client()


def test_qdrant_local_mode_remains_available(monkeypatch):
    rag_service.close_client()
    monkeypatch.setattr(rag_service.settings, "qdrant_url", None)

    with patch("qdrant_client.QdrantClient") as client:
        assert rag_service._get_client() is client.return_value
        client.assert_called_once_with(path=rag_service._STORAGE_PATH)

    rag_service.close_client()
