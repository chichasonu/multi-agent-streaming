"""A2A Server exposure for individual agents.

Each agent (Cards, Transaction, Orchestrator) can be exposed as a
standalone A2A server for inter-datacenter communication and
distributed agent orchestration.

Usage:
    # Start Cards A2A Server
    python -m app.a2a_servers cards

    # Start Transaction A2A Server
    python -m app.a2a_servers transactions

    # Start Orchestrator A2A Server
    python -m app.a2a_servers orchestrator
"""

from __future__ import annotations

import logging
import os
import sys

from app.config import settings

logger = logging.getLogger(__name__)

# Ensure OpenAI API key is set
os.environ.setdefault("OPENAI_API_KEY", settings.openai_api_key)


def start_cards_a2a_server():
    """Start the Cards Agent as an A2A server."""
    from google.adk.a2a.utils.agent_to_a2a import to_a2a

    from app.agents.cards_agent import create_cards_agent

    agent = create_cards_agent()
    a2a_app = to_a2a(agent, port=settings.cards_agent_port)
    logger.info("Cards A2A server starting on port %d", settings.cards_agent_port)
    return a2a_app


def start_transaction_a2a_server():
    """Start the Transaction Agent as an A2A server."""
    from google.adk.a2a.utils.agent_to_a2a import to_a2a

    from app.agents.transaction_agent import create_transaction_agent

    agent = create_transaction_agent()
    a2a_app = to_a2a(agent, port=settings.transaction_agent_port)
    logger.info("Transaction A2A server starting on port %d", settings.transaction_agent_port)
    return a2a_app


def start_orchestrator_a2a_server():
    """Start the Orchestrator Agent as an A2A server."""
    from google.adk.a2a.utils.agent_to_a2a import to_a2a

    from app.agents.orchestrator import create_orchestrator_agent

    agent = create_orchestrator_agent()
    a2a_app = to_a2a(agent, port=settings.orchestrator_agent_port)
    logger.info("Orchestrator A2A server starting on port %d", settings.orchestrator_agent_port)
    return a2a_app


# Module-level A2A app instances for uvicorn
cards_a2a_app = None
transaction_a2a_app = None
orchestrator_a2a_app = None


def _create_apps():
    """Lazily create A2A app instances."""
    global cards_a2a_app, transaction_a2a_app, orchestrator_a2a_app
    if cards_a2a_app is None:
        cards_a2a_app = start_cards_a2a_server()
    if transaction_a2a_app is None:
        transaction_a2a_app = start_transaction_a2a_server()
    if orchestrator_a2a_app is None:
        orchestrator_a2a_app = start_orchestrator_a2a_server()


if __name__ == "__main__":
    import uvicorn

    if len(sys.argv) < 2:
        print("Usage: python -m app.a2a_servers [cards|transactions|orchestrator]")
        sys.exit(1)

    agent_type = sys.argv[1].lower()

    if agent_type == "cards":
        app = start_cards_a2a_server()
        uvicorn.run(app, host="0.0.0.0", port=settings.cards_agent_port)
    elif agent_type == "transactions":
        app = start_transaction_a2a_server()
        uvicorn.run(app, host="0.0.0.0", port=settings.transaction_agent_port)
    elif agent_type == "orchestrator":
        app = start_orchestrator_a2a_server()
        uvicorn.run(app, host="0.0.0.0", port=settings.orchestrator_agent_port)
    else:
        print(f"Unknown agent type: {agent_type}")
        print("Valid options: cards, transactions, orchestrator")
        sys.exit(1)
