# Multi-Agent Streaming System

A production-ready multi-agent banking system built with **Google ADK**, **A2A Protocol**, **OpenAI Models**, and **MCP (Model Context Protocol)** for tool integration. Features real-time SSE streaming, multi-turn conversations, Redis session management, PostgreSQL conversation persistence, and multi-datacenter resilience.

## Architecture

```
                                    ┌─────────────────────┐
                                    │    Load Balancer     │
                                    │    (HAProxy/DNS)     │
                                    └──────────┬──────────┘
                                               │
                    ┌──────────────────────────┼──────────────────────────┐
                    │                          │                          │
           ┌────────▼────────┐       ┌────────▼────────┐       ┌────────▼────────┐
           │  Datacenter 1   │       │  Datacenter 2   │       │  Datacenter 3   │
           │  (Primary)      │       │  (Secondary)    │       │  (Tertiary)     │
           └────────┬────────┘       └────────┬────────┘       └────────┬────────┘
                    │                          │                          │
                    └──────────────────────────┼──────────────────────────┘
                                               │
                                    ┌──────────▼──────────┐
                                    │   FastAPI Gateway    │
                                    │  (SSE Streaming)     │
                                    └──────────┬──────────┘
                                               │
                              ┌────────────────┼────────────────┐
                              │                │                │
                    ┌─────────▼──────┐ ┌───────▼───────┐ ┌─────▼──────┐
                    │     Redis      │ │  PostgreSQL   │ │   OTEL     │
                    │  (Sessions)    │ │ (History/DB)  │ │ (Tracing)  │
                    └────────────────┘ └───────────────┘ └────────────┘
                                               │
                                    ┌──────────▼──────────┐
                                    │  Orchestrator Agent  │
                                    │  (Google ADK + A2A)  │
                                    └──────────┬──────────┘
                                               │
                              ┌────────────────┴────────────────┐
                              │                                 │
                    ┌─────────▼──────────┐          ┌───────────▼────────┐
                    │   Cards Agent      │          │  Transaction Agent │
                    │  (ADK + OpenAI)    │          │  (ADK + OpenAI)    │
                    └─────────┬──────────┘          └───────────┬────────┘
                              │                                 │
                    ┌─────────▼──────────┐          ┌───────────▼────────┐
                    │  Cards MCP Server  │          │  Txn MCP Server    │
                    │  (Tool Exposure)   │          │  (Tool Exposure)   │
                    └─────────┬──────────┘          └───────────┬────────┘
                              │                                 │
                    ┌─────────▼──────────┐          ┌───────────▼────────┐
                    │   Card Service     │          │ Transaction Service│
                    │  (Business Logic)  │          │  (Business Logic)  │
                    └────────────────────┘          └────────────────────┘
```

## Features

| # | Feature | Description |
|---|---------|-------------|
| 1 | **Cards Agent** | Retrieves active/inactive cards, processes new card applications, tracks dispatch status via Cards MCP Server |
| 2 | **Transaction Agent** | Retrieves transactions by account number or ECN, provides transaction summaries via Transaction MCP Server |
| 3 | **Orchestrator Agent** | Intelligently routes user requests to the appropriate agent based on intent analysis |
| 4 | **Response Streaming** | Real-time SSE (Server-Sent Events) streaming with chunk-by-chunk delivery |
| 5 | **Multi-Turn Conversation** | Full conversation context preservation across multiple turns |
| 6 | **Redis Sessions** | Fast session storage with TTL-based auto-expiry and connection pooling |
| 7 | **PostgreSQL Persistence** | Long-term conversation history, message storage, and interaction pattern tracking |
| 8 | **Quick Response Buttons** | 3-5 personalized suggestions based on user's previous interaction patterns |
| 9 | **Token Compression** | Conversation history summarization and tool response truncation to reduce LLM costs |
| 10 | **OpenAI Models** | Uses OpenAI GPT-4o via LiteLLM wrapper in Google ADK |
| 11 | **Google ADK A2A** | Full A2A protocol support - each agent exposed as an A2A server with Agent Cards |
| 12 | **Observability** | Structured JSON logging (structlog), OpenTelemetry tracing, correlation IDs |
| 13 | **Multi-DC Resilience** | Circuit breakers, datacenter-aware failover, health checks, HAProxy load balancing |

## Tech Stack

- **Agent Framework**: Google ADK (Agent Development Kit)
- **Agent Protocol**: A2A (Agent-to-Agent) Protocol
- **Tool Protocol**: MCP (Model Context Protocol)
- **LLM**: OpenAI GPT-4o (via LiteLLM)
- **API Framework**: FastAPI + Uvicorn
- **Session Store**: Redis 7
- **Database**: PostgreSQL 16 + SQLAlchemy (async)
- **Streaming**: SSE (Server-Sent Events)
- **Load Balancer**: HAProxy
- **Observability**: structlog + OpenTelemetry
- **Resilience**: Circuit breakers, retry with backoff, health checks
- **Containerization**: Docker + Docker Compose

## Quick Start

### Prerequisites

- Python 3.12+
- Docker & Docker Compose
- OpenAI API key

### 1. Clone and Configure

```bash
git clone https://github.com/chichasonu/multi-agent-streaming.git
cd multi-agent-streaming
cp .env.example .env
# Edit .env and set your OPENAI_API_KEY
```

### 2. Start with Docker Compose

```bash
# Start all services (API, Redis, PostgreSQL, Agent servers)
docker-compose up -d

# View logs
docker-compose logs -f api
```

### 3. Start Locally (Development)

```bash
# Create virtual environment
python -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -e ".[dev]"

# Start Redis and PostgreSQL
docker-compose up -d redis postgres

# Start all services
python scripts/start_all.py
```

### 4. Test the API

```bash
# Health check
curl http://localhost:8000/api/v1/health

# Non-streaming chat
curl -X POST http://localhost:8000/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Show me my active cards",
    "user_id": "user-123",
    "customer_id": "CUST-1001"
  }'

# Streaming chat (SSE)
curl -X POST http://localhost:8000/api/v1/chat/stream \
  -H "Content-Type: application/json" \
  -H "Accept: text/event-stream" \
  -d '{
    "message": "What are my recent transactions?",
    "user_id": "user-123",
    "customer_id": "CUST-1001"
  }'

# Get quick response suggestions
curl "http://localhost:8000/api/v1/quick-responses?user_id=user-123"

# Get conversation history
curl "http://localhost:8000/api/v1/conversations?user_id=user-123"
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/v1/chat` | Send a message (non-streaming response) |
| `POST` | `/api/v1/chat/stream` | Send a message (SSE streaming response) |
| `GET` | `/api/v1/conversations` | Get user's conversation history |
| `GET` | `/api/v1/conversations/{id}/messages` | Get messages in a conversation |
| `GET` | `/api/v1/quick-responses` | Get personalized quick response suggestions |
| `GET` | `/api/v1/health` | Basic health check |
| `GET` | `/api/v1/health/detailed` | Detailed health with all component checks |
| `GET` | `/api/v1/datacenter/status` | Datacenter routing and peer status |

## A2A Agent Servers

Each agent can run as a standalone A2A-compliant server:

```bash
# Cards Agent A2A Server (port 8001)
python -m app.a2a_servers cards

# Transaction Agent A2A Server (port 8002)
python -m app.a2a_servers transactions

# Orchestrator A2A Server (port 8003)
python -m app.a2a_servers orchestrator
```

Discover agent capabilities via Agent Cards:
```bash
curl http://localhost:8001/.well-known/agent-card.json
curl http://localhost:8002/.well-known/agent-card.json
curl http://localhost:8003/.well-known/agent-card.json
```

## Multi-Datacenter Deployment

### Simulate 3 Datacenters Locally

```bash
docker-compose -f docker-compose.yml -f docker-compose.multi-dc.yml up -d
```

This creates:
- **DC-1** (Primary): `http://localhost:8010`
- **DC-2** (Secondary): `http://localhost:8020`
- **DC-3** (Tertiary): `http://localhost:8030`
- **Load Balancer**: `http://localhost:80`
- **HAProxy Stats**: `http://localhost:8404/stats`

### Failover Testing

```bash
# Stop DC-1 to test failover
docker-compose stop api-dc1

# Requests automatically route to DC-2 or DC-3
curl http://localhost:80/api/v1/health

# Bring DC-1 back
docker-compose start api-dc1
```

### Resilience Features

- **Circuit Breakers**: Protect against cascading failures. Opens after 5 consecutive failures, auto-recovers after 30s.
- **Health Checks**: HAProxy checks `/api/v1/health` every 5s. Failed nodes removed after 3 consecutive failures.
- **Session Affinity**: Cookie-based sticky sessions ensure multi-turn conversations stay on the same DC.
- **Automatic Failover**: When a DC goes down, requests seamlessly route to healthy peers with zero user impact.
- **Retry with Backoff**: Transient failures automatically retried with exponential backoff.

## Project Structure

```
multi-agent-streaming/
├── app/
│   ├── agents/                    # Google ADK agents
│   │   ├── cards_agent.py         # Cards Agent (OpenAI + MCP tools)
│   │   ├── transaction_agent.py   # Transaction Agent (OpenAI + MCP tools)
│   │   └── orchestrator.py        # Orchestrator (routes to sub-agents)
│   ├── api/                       # FastAPI application layer
│   │   ├── routes.py              # API endpoints
│   │   └── streaming.py           # SSE streaming handler
│   ├── common/                    # Shared utilities
│   │   ├── compression.py         # Token compression (tiktoken)
│   │   ├── observability.py       # Structured logging + OpenTelemetry
│   │   └── resilience.py          # Circuit breaker, failover, health checks
│   ├── mcp_servers/               # MCP tool servers
│   │   ├── cards_mcp_server.py    # Cards MCP Server (FastMCP)
│   │   └── transactions_mcp_server.py  # Transactions MCP Server
│   ├── services/                  # Business logic layer
│   │   ├── card_service.py        # Card operations + mock data
│   │   └── transaction_service.py # Transaction operations + mock data
│   ├── storage/                   # Data persistence
│   │   ├── conversation_db.py     # PostgreSQL (SQLAlchemy async)
│   │   └── redis_session.py       # Redis session management
│   ├── a2a_servers.py             # A2A server exposure for agents
│   ├── config.py                  # Centralized settings (pydantic-settings)
│   └── main.py                    # FastAPI app entry point
├── alembic/                       # Database migrations
├── scripts/
│   └── start_all.py               # Start all services script
├── tests/                         # Test suite
├── docker-compose.yml             # Standard deployment
├── docker-compose.multi-dc.yml    # Multi-datacenter simulation
├── haproxy.cfg                    # Load balancer configuration
├── Dockerfile                     # Multi-stage Docker build
└── pyproject.toml                 # Python project configuration
```

## Configuration

All configuration is via environment variables (see `.env.example`):

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | (required) | OpenAI API key |
| `OPENAI_MODEL` | `openai/gpt-4o` | LLM model identifier |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection URL |
| `DATABASE_URL` | `postgresql+asyncpg://...` | PostgreSQL connection URL |
| `DATACENTER_ID` | `dc-1` | Current datacenter identifier |
| `DATACENTER_PEERS` | (empty) | Comma-separated peer DC URLs |
| `TOKEN_COMPRESSION_ENABLED` | `true` | Enable conversation compression |
| `MAX_CONVERSATION_TOKENS` | `4000` | Max tokens before compression |
| `LOG_LEVEL` | `INFO` | Logging level |
| `ENABLE_OTEL_TRACING` | `false` | Enable OpenTelemetry tracing |

## Running Tests

```bash
pip install -e ".[dev]"
pytest tests/ -v
```

## Token Compression Strategy

The system uses a multi-level compression approach:

1. **Conversation History Compression**: When conversation exceeds `MAX_CONVERSATION_TOKENS`, older messages are summarized while recent messages (last 4) are preserved verbatim.
2. **Tool Response Truncation**: Long tool responses are truncated to 2000 chars with structure preservation.
3. **Cost Estimation**: Built-in cost tracking per interaction using tiktoken.

## License

MIT
