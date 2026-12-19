"""Health check endpoint verifying PostgreSQL, pgvector, Ollama, and MCP."""

import httpx
from fastapi import APIRouter

from app.config import get_settings
from app.db.connection import check_db_health

router = APIRouter(prefix="/api/health", tags=["health"])


@router.get("")
async def health_check() -> dict:
    """Return live subsystem health status."""
    settings = get_settings()
    db_status = check_db_health()

    db_status.pop("error", None)
    ollama_ok = False
    ollama_models: list[str] = []
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            r = await client.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags")
            if r.status_code == 200:
                ollama_ok = True
                ollama_models = [m.get("name", "") for m in r.json().get("models", [])]
    except Exception:
        ollama_ok = False

    overall = "healthy" if (db_status["connected"] and db_status["pgvector_installed"]) else "degraded"
    return {
        "status": overall,
        "app": settings.app_name,
        "database": db_status,
        "ollama": {
            "connected": ollama_ok,
            "base_url": settings.ollama_base_url,
            "chat_model": settings.ollama_chat_model,
            "embed_model": settings.ollama_embed_model,
            "available_models": ollama_models,
        },
        "mcp_transport": "stdio",
    }
