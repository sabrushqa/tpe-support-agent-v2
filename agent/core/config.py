from pathlib import Path

from pydantic_settings import BaseSettings

_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    app_name: str = "TPE Support Agent v2"

    # Ollama
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:3b"
    # Modèle de vision pour vision_tool.py — champ manquant jusqu'ici
    # (AttributeError non couvert par les tests, car ils s'arrêtent avant
    # d'atteindre l'appel au modèle de vision). Corrigé au passage.
    ollama_vision_model: str = "gemma3:4b"

    # Modèle spécialisé darija (MBZUAI-Paris/Atlas-Chat-9B, quantifié GGUF) —
    # utilisé UNIQUEMENT pour reformuler le texte déjà décidé par
    # `ollama_model` en darija/franco naturel (voir rephrase_tool.py).
    # Ne supporte PAS le tool-calling (vérifié manuellement : Ollama renvoie
    # "does not support tools"), donc ne peut pas remplacer `ollama_model`
    # dans decide_and_respond_node — d'où ce pipeline en 2 appels plutôt
    # qu'un remplacement direct.
    darija_model: str = "hf.co/QuantFactory/Atlas-Chat-9B-GGUF:Q4_K_M"

    # Redis
    redis_url: str = "redis://localhost:6379/0"
    session_ttl_seconds: int = 86400

    # Qdrant Server recommandé en déploiement multi-worker. Laisser vide en
    # développement pour conserver le stockage local embarqué compatible.
    qdrant_url: str | None = None
    qdrant_api_key: str | None = None

    # Keycloak (realm PFE26 déjà déployé)
    # V-01 (repris de v1) : token statique partagé avec Spring Boot pour
    # l'appel /api/merchant/chatbot/** → /chat/**. Doit être identique à
    # app.chatbot.token côté demo/application.properties. Le navigateur
    # n'appelle JAMAIS le chatbot directement — c'est Spring qui valide le
    # JWT Keycloak du navigateur et relaie ensuite avec ce secret.
    chatbot_shared_token: str = ""

    keycloak_issuer_uri: str = "http://localhost:8088/realms/PFE26"
    # Vérifié via l'API admin du realm PFE26 : "portail-affiliation" est un
    # client public sans mapper d'audience — on valide donc le claim "azp"
    # (authorized party) contre cette valeur, pas "aud" (qui vaut "account"
    # par défaut chez Keycloak pour ce type de client).
    keycloak_audience: str = "portail-affiliation"

    # Backoffice Spring Boot
    backoffice_base_url: str = "http://127.0.0.1:8000"
    backoffice_internal_token: str = ""

    model_config = {"env_file": str(_ENV_FILE), "extra": "ignore"}


settings = Settings()
