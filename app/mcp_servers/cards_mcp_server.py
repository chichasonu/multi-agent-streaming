"""Cards MCP Server - Exposes Card Service operations as MCP tools.

Run standalone:
    python -m app.mcp_servers.cards_mcp_server
"""

from __future__ import annotations

import json
import logging

from mcp.server.fastmcp import FastMCP

from app.services.card_service import CardService

logger = logging.getLogger(__name__)

mcp = FastMCP(
    "Cards MCP Server",
    instructions=(
        "This server provides tools for managing banking cards. "
        "You can retrieve active/inactive cards, apply for new cards, "
        "and check dispatch status of card applications."
    ),
)

_card_service = CardService()


@mcp.tool()
def get_active_cards(customer_id: str) -> str:
    """Retrieve all active cards for a customer.

    Args:
        customer_id: The unique identifier of the customer (e.g., CUST-1001).

    Returns:
        JSON string containing a list of active cards with details like
        card number, type, expiry date, and available balance.
    """
    logger.info("MCP tool called: get_active_cards(customer_id=%s)", customer_id)
    cards = _card_service.get_active_cards(customer_id)
    if not cards:
        return json.dumps({"message": f"No active cards found for customer {customer_id}.", "cards": []})
    return json.dumps({"cards": cards, "count": len(cards)})


@mcp.tool()
def get_inactive_cards(customer_id: str) -> str:
    """Retrieve all inactive, blocked, or expired cards for a customer.

    Args:
        customer_id: The unique identifier of the customer (e.g., CUST-1001).

    Returns:
        JSON string containing a list of inactive/blocked/expired cards.
    """
    logger.info("MCP tool called: get_inactive_cards(customer_id=%s)", customer_id)
    cards = _card_service.get_inactive_cards(customer_id)
    if not cards:
        return json.dumps({"message": f"No inactive cards found for customer {customer_id}.", "cards": []})
    return json.dumps({"cards": cards, "count": len(cards)})


@mcp.tool()
def get_all_cards(customer_id: str, status_filter: str | None = None) -> str:
    """Retrieve all cards for a customer, optionally filtered by status.

    Args:
        customer_id: The unique identifier of the customer (e.g., CUST-1001).
        status_filter: Optional filter - one of 'active', 'inactive', 'blocked', 'expired'.

    Returns:
        JSON string containing the list of matching cards.
    """
    logger.info(
        "MCP tool called: get_all_cards(customer_id=%s, status_filter=%s)",
        customer_id,
        status_filter,
    )
    cards = _card_service.get_cards_by_customer(customer_id, status_filter=status_filter)
    if not cards:
        return json.dumps({"message": f"No cards found for customer {customer_id}.", "cards": []})
    return json.dumps({"cards": cards, "count": len(cards)})


@mcp.tool()
def apply_for_card(
    customer_id: str,
    card_type: str,
    requested_limit: float | None = None,
) -> str:
    """Apply for a new banking card.

    Args:
        customer_id: The unique identifier of the customer (e.g., CUST-1001).
        card_type: Type of card to apply for - one of 'credit', 'debit', 'prepaid'.
        requested_limit: Optional credit limit requested (only for credit cards).

    Returns:
        JSON string containing the application details including application ID
        and status.
    """
    logger.info(
        "MCP tool called: apply_for_card(customer_id=%s, card_type=%s, limit=%s)",
        customer_id,
        card_type,
        requested_limit,
    )
    result = _card_service.apply_for_card(customer_id, card_type, requested_limit)
    return json.dumps({"application": result, "message": "Card application submitted successfully."})


@mcp.tool()
def get_card_dispatch_status(application_id: str) -> str:
    """Get the dispatch/delivery status of a newly applied card.

    Args:
        application_id: The application ID received when applying for a card
                        (e.g., APP-EXISTING1).

    Returns:
        JSON string containing dispatch status, tracking number,
        and estimated delivery date.
    """
    logger.info("MCP tool called: get_card_dispatch_status(application_id=%s)", application_id)
    dispatch = _card_service.get_dispatch_status(application_id)
    if not dispatch:
        return json.dumps({"error": f"No dispatch record found for application {application_id}."})
    return json.dumps({"dispatch": dispatch})


@mcp.tool()
def get_card_applications(customer_id: str) -> str:
    """Get all card applications for a customer.

    Args:
        customer_id: The unique identifier of the customer (e.g., CUST-1001).

    Returns:
        JSON string containing all card applications for the customer.
    """
    logger.info("MCP tool called: get_card_applications(customer_id=%s)", customer_id)
    apps = _card_service.get_all_applications(customer_id)
    if not apps:
        return json.dumps({"message": f"No applications found for customer {customer_id}.", "applications": []})
    return json.dumps({"applications": apps, "count": len(apps)})


def get_mcp_server() -> FastMCP:
    """Return the MCP server instance."""
    return mcp


if __name__ == "__main__":
    mcp.run(transport="sse")
