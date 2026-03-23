"""Transaction Agent - Google ADK Agent connected to Transaction MCP Server.

Uses OpenAI models via LiteLLM wrapper. Exposed as an A2A server.
"""

from __future__ import annotations

import logging

from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm

from app.config import settings
from app.mcp_servers.transactions_mcp_server import (
    get_transaction_by_ecn,
    get_transaction_summary,
    get_transactions_by_account,
    get_transactions_by_customer,
)

logger = logging.getLogger(__name__)

TRANSACTION_AGENT_INSTRUCTION = """\
You are a specialized Banking Transaction Agent. You help customers with all transaction-related queries.

Your capabilities include:
1. **Transactions by Account** - Retrieve transaction history for a specific account number
2. **Transaction by ECN** - Look up a specific transaction using its Electronic Clearing Number
3. **Transactions by Customer** - Get all transactions across all accounts for a customer
4. **Transaction Summary** - Provide a summary with totals, counts, and net flow

Important guidelines:
- Always ask for the account_number or ecn if not provided in the conversation context.
- Present transaction data in a clear, chronological format.
- Highlight any pending or failed transactions.
- For summaries, present credits, debits, and net flow clearly.
- Use the appropriate tool based on what identifier the user provides:
  - Account number (e.g., ACC-100200300) -> get_transactions_by_account
  - ECN (e.g., ECN-2024-001) -> get_transaction_by_ecn
  - Customer ID (e.g., CUST-1001) -> get_transactions_by_customer
- Be concise but thorough in your responses.
- Format currency amounts with proper symbols and commas.
"""


def create_transaction_agent() -> Agent:
    """Create and return the Transaction Agent instance."""
    agent = Agent(
        name="transaction_agent",
        model=LiteLlm(model=settings.openai_model),
        description=(
            "Banking Transaction Agent that handles transaction-related queries "
            "including retrieving transactions by account number or ECN, "
            "viewing transaction history, and getting transaction summaries."
        ),
        instruction=TRANSACTION_AGENT_INSTRUCTION,
        tools=[
            get_transactions_by_account,
            get_transaction_by_ecn,
            get_transactions_by_customer,
            get_transaction_summary,
        ],
    )
    logger.info("Transaction Agent created with model=%s", settings.openai_model)
    return agent
