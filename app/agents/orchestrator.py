"""Orchestrator Agent - Routes user requests to the appropriate sub-agent.

Uses Google ADK's built-in routing with sub_agents. The orchestrator
analyzes user utterances and delegates to either the Cards Agent or
the Transaction Agent via A2A protocol.
"""

from __future__ import annotations

import logging

from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm

from app.agents.cards_agent import create_cards_agent
from app.agents.transaction_agent import create_transaction_agent
from app.config import settings

logger = logging.getLogger(__name__)

ORCHESTRATOR_INSTRUCTION = """\
You are the Banking Orchestrator Agent. Your role is to understand user requests
and route them to the appropriate specialized agent.

You have two sub-agents:
1. **cards_agent** - For ALL card-related queries:
   - Viewing active or inactive cards
   - Applying for new cards (credit, debit, prepaid)
   - Checking card dispatch/delivery status
   - Card applications history
   - Any question about banking cards

2. **transaction_agent** - For ALL transaction-related queries:
   - Viewing transaction history
   - Looking up transactions by account number
   - Looking up transactions by ECN (Electronic Clearing Number)
   - Transaction summaries and totals
   - Any question about banking transactions, payments, transfers

Routing rules:
- If the user mentions "card", "cards", "apply", "dispatch", "delivery status",
  "credit card", "debit card", "prepaid" -> Route to cards_agent
- If the user mentions "transaction", "transactions", "payment", "transfer",
  "ECN", "account statement", "balance", "debit", "credit" (in transaction context),
  "history" -> Route to transaction_agent
- If the intent is ambiguous, ask the user to clarify whether they need help
  with cards or transactions.
- If the user greets you or asks a general question, respond directly and let
  them know you can help with cards and transactions.

Always maintain context across the conversation. If the user switches topics
from cards to transactions (or vice versa), route to the appropriate agent.
"""


def create_orchestrator_agent() -> Agent:
    """Create the orchestrator agent with cards and transaction sub-agents."""
    cards_agent = create_cards_agent()
    transaction_agent = create_transaction_agent()

    orchestrator = Agent(
        name="orchestrator_agent",
        model=LiteLlm(model=settings.openai_model),
        description=(
            "Banking Orchestrator Agent that intelligently routes user requests "
            "to either the Cards Agent or Transaction Agent based on user intent."
        ),
        instruction=ORCHESTRATOR_INSTRUCTION,
        sub_agents=[cards_agent, transaction_agent],
    )
    logger.info("Orchestrator Agent created with sub-agents: cards_agent, transaction_agent")
    return orchestrator
