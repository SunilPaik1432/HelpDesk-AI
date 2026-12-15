"""FastAPI entrypoint for HelpDesk AI."""

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import admin, auth, chat, employee, health, knowledge, tickets, voice
from app.config import get_settings
from app.db.connection import close_db_pool
from app.mcp_server.client import start_mcp_session, stop_mcp_session
from app.security.guardrails import safe_error_message

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("helpdesk.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logger.info("Starting %s in %s mode (provider=%s)", settings.app_name, settings.app_env, settings.llm_provider)
    await start_mcp_session()
    try:
        yield
    finally:
        await stop_mcp_session()
        close_db_pool()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="HelpDesk AI — Enterprise Agentic HR & IT Support Platform",
        version="1.0.0",
        description="LangGraph + Official MCP SDK + PostgreSQL/pgvector + Local Ollama + Whisper Voice Support Platform",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception("Unhandled error on %s", request.url.path)
        return JSONResponse(
            status_code=500,
            content={"detail": safe_error_message("An unexpected internal error occurred.")},
        )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(chat.router)
    app.include_router(voice.router)
    app.include_router(employee.router)
    app.include_router(tickets.router)
    app.include_router(knowledge.router)
    app.include_router(admin.router)

    return app


app = create_app()
