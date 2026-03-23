"""Main FastAPI application - Entry point for the multi-agent streaming system.

Initializes all components:
- Orchestrator agent with Cards and Transaction sub-agents
- Redis session store
- PostgreSQL conversation database
- SSE streaming handler
- Datacenter router with failover
- Health checks
- OpenTelemetry tracing
"""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

from app.agents.orchestrator import create_orchestrator_agent
from app.api.routes import router
from app.api.streaming import StreamingHandler
from app.common.observability import get_logger, setup_logging, setup_tracing
from app.common.resilience import DatacenterRouter, HealthChecker
from app.config import settings
from app.storage.conversation_db import ConversationDB
from app.storage.redis_session import RedisSessionStore

logger = logging.getLogger(__name__)

# Ensure OpenAI API key is set
os.environ.setdefault("OPENAI_API_KEY", settings.openai_api_key)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager - initialize and clean up resources."""
    # --- Setup Logging & Tracing ---
    setup_logging()
    setup_tracing()
    log = get_logger("startup")

    log.info("Starting multi-agent streaming system", datacenter=settings.datacenter_id)

    # --- Initialize Redis Session Store ---
    redis_store = RedisSessionStore()
    try:
        await redis_store.connect()
        log.info("Redis session store connected")
    except Exception as e:
        log.warning("Redis not available, sessions will not persist", error=str(e))

    # --- Initialize PostgreSQL Conversation DB ---
    conversation_db = ConversationDB()
    try:
        await conversation_db.init_db()
        log.info("Conversation database initialized")
    except Exception as e:
        log.warning("Database not available, conversations will not persist", error=str(e))

    # --- Create Orchestrator Agent ---
    orchestrator = create_orchestrator_agent()
    log.info("Orchestrator agent created")

    # --- Setup ADK Runner with Session Service ---
    session_service = InMemorySessionService()
    runner = Runner(
        agent=orchestrator,
        app_name="multi_agent_banking",
        session_service=session_service,
    )
    log.info("ADK Runner initialized")

    # --- Setup Streaming Handler ---
    streaming_handler = StreamingHandler(runner=runner, session_service=session_service)

    # --- Setup Datacenter Router ---
    dc_router = DatacenterRouter()
    await dc_router.start()

    # --- Setup Health Checker ---
    health_checker = HealthChecker()
    health_checker.register("redis", redis_store.health_check)
    health_checker.register("database", conversation_db.health_check)

    # --- Store references in app state ---
    app.state.redis_store = redis_store
    app.state.conversation_db = conversation_db
    app.state.orchestrator = orchestrator
    app.state.runner = runner
    app.state.session_service = session_service
    app.state.streaming_handler = streaming_handler
    app.state.dc_router = dc_router
    app.state.health_checker = health_checker
    app.state.datacenter_id = settings.datacenter_id

    log.info("All components initialized successfully")

    yield

    # --- Cleanup ---
    log.info("Shutting down multi-agent streaming system")
    await dc_router.stop()
    await redis_store.disconnect()
    await conversation_db.close()
    log.info("Shutdown complete")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="Multi-Agent Banking Streaming System",
        description=(
            "A multi-agent system with Google ADK A2A protocol, OpenAI models, "
            "MCP-based tool servers, SSE streaming, Redis sessions, "
            "and PostgreSQL conversation storage."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include API routes
    app.include_router(router, prefix="/api/v1")

    return app


# Application instance
app = create_app()
