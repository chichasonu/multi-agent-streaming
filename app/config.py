"""Centralized configuration using pydantic-settings."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables / .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- OpenAI -----------------------------------------------------------------
    openai_api_key: str = ""
    openai_model: str = "openai/gpt-4o"

    # --- Redis ------------------------------------------------------------------
    redis_url: str = "redis://localhost:6379/0"
    redis_session_ttl: int = 3600  # seconds

    # --- PostgreSQL -------------------------------------------------------------
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/multi_agent_db"

    # --- Agent Ports ------------------------------------------------------------
    cards_agent_port: int = 8001
    transaction_agent_port: int = 8002
    orchestrator_agent_port: int = 8003
    api_port: int = 8000

    # --- MCP Server Ports -------------------------------------------------------
    cards_mcp_port: int = 9001
    transactions_mcp_port: int = 9002

    # --- Datacenter / Resilience ------------------------------------------------
    datacenter_id: str = "dc-1"
    datacenter_peers: str = ""  # comma-separated URLs

    # --- Observability ----------------------------------------------------------
    log_level: str = "INFO"
    otel_exporter_otlp_endpoint: str = "http://localhost:4317"
    otel_service_name: str = "multi-agent-streaming"
    enable_otel_tracing: bool = False

    # --- Token Compression ------------------------------------------------------
    token_compression_enabled: bool = True
    max_conversation_tokens: int = 4000
    compression_target_ratio: float = 0.5

    # --- Quick Response ---------------------------------------------------------
    quick_response_count: int = 5

    @property
    def datacenter_peer_list(self) -> list[str]:
        if not self.datacenter_peers:
            return []
        return [p.strip() for p in self.datacenter_peers.split(",") if p.strip()]


settings = Settings()
