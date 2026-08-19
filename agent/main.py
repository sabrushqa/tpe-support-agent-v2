import asyncio

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from agent.core.config import settings
from agent.core.redis_client import get_redis
from agent.ml import rag_service
from agent.routers import chat
from agent.routers.chat import limiter  # limiter défini dans chat.py, comme en v1
from agent.services.session_service import SessionMerchantMismatchError

app = FastAPI(title="TPE Support Agent v2", version="0.1.0")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.include_router(chat.router)


@app.exception_handler(SessionMerchantMismatchError)
async def session_merchant_mismatch_handler(
    request: Request, exc: SessionMerchantMismatchError
) -> JSONResponse:
    return JSONResponse(status_code=403, content={"detail": "Session liée à un autre commerçant"})


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/health/live")
async def liveness():
    return {"status": "alive"}


@app.get("/health/ready")
async def readiness():
    checks: dict[str, bool] = {
        "configuration": bool(
            settings.chatbot_shared_token.strip()
            and settings.backoffice_internal_token.strip()
        )
    }
    try:
        checks["redis"] = bool(await asyncio.to_thread(get_redis().ping))
    except Exception:
        checks["redis"] = False

    try:
        client = await asyncio.to_thread(rag_service._get_client)
        checks["qdrant"] = bool(
            await asyncio.to_thread(client.collection_exists, rag_service.COLLECTION)
        )
    except Exception:
        checks["qdrant"] = False

    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            response = await client.get(f"{settings.ollama_url}/api/tags")
            response.raise_for_status()
            installed = {model.get("name") for model in response.json().get("models", [])}
            checks["ollama"] = settings.ollama_model in installed
            checks["vision_model"] = settings.ollama_vision_model in installed
    except Exception:
        checks["ollama"] = False
        checks["vision_model"] = False

    ready = all(checks.values())
    return JSONResponse(
        status_code=200 if ready else 503,
        content={"status": "ready" if ready else "not_ready", "checks": checks},
    )
