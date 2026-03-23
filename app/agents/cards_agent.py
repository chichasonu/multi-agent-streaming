"""Cards Agent - Google ADK Agent connected to Cards MCP Server.

Uses OpenAI models via LiteLLM wrapper. Exposed as an A2A server.
"""

from __future__ import annotations

import logging

from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm

from app.config import settings
from app.mcp_servers.cards_mcp_server import (
    apply_for_card,
    get_active_cards,
    get_all_cards,
    get_card_applications,
    get_card_dispatch_status,
    get_inactive_cards,
)

logger = logging.getLogger(__name__)

CARDS_AGENT_INSTRUCTION = """\
You are a specialized Banking Cards Agent. You help customers with all card-related queries.

Your capabilities include:
1. **Retrieve Active Cards** - Show customers their currently active cards with details
2. **Retrieve Inactive Cards** - Show blocked, expired, or inactive cards
3. **Apply for New Card** - Help customers apply for credit, debit, or prepaid cards
4. **Card Dispatch Status** - Check delivery/dispatch status of newly applied cards
5. **Card Applications** - View all card applications for a customer

Important guidelines:
- Always ask for the customer_id if not provided in the conversation context.
- Present card information in a clear, structured format.
- When applying for a card, confirm the card type and any requested credit limit.
- For dispatch status queries, you need the application_id.
- Be concise but thorough in your responses.
- If a tool returns an error, explain it clearly to the user.
- Never expose full card numbers - they are already masked in the system.
"""


def create_cards_agent() -> Agent:
    """Create and return the Cards Agent instance."""
    agent = Agent(
        name="cards_agent",
        model=LiteLlm(model=settings.openai_model),
        description=(
            "Banking Cards Agent that handles card-related queries including "
            "retrieving active/inactive cards, applying for new cards, "
            "and checking card dispatch status."
        ),
        instruction=CARDS_AGENT_INSTRUCTION,
        tools=[
            get_active_cards,
            get_inactive_cards,
            get_all_cards,
            apply_for_card,
            get_card_dispatch_status,
            get_card_applications,
        ],
    )
    logger.info("Cards Agent created with model=%s", settings.openai_model)
    return agent
