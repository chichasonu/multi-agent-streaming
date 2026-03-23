"""Transactions MCP Server - Exposes Transaction Service operations as MCP tools.

Run standalone:
    python -m app.mcp_servers.transactions_mcp_server
"""

from __future__ import annotations

import json
import logging

from mcp.server.fastmcp import FastMCP

from app.services.transaction_service import TransactionService

logger = logging.getLogger(__name__)

mcp = FastMCP(
    "Transactions MCP Server",
    instructions=(
        "This server provides tools for querying banking transactions. "
        "You can retrieve transactions by account number or ECN, "
        "and get transaction summaries."
    ),
)

_transaction_service = TransactionService()


@mcp.tool()
def get_transactions_by_account(
    account_number: str,
    limit: int = 50,
    transaction_type: str | None = None,
    status: str | None = None,
) -> str:
    """Retrieve transactions for a given account number.

    Args:
        account_number: The bank account number (e.g., ACC-100200300).
        limit: Maximum number of transactions to return (default 50).
        transaction_type: Optional filter - one of 'credit', 'debit', 'transfer', 'refund', 'payment'.
        status: Optional filter - one of 'completed', 'pending', 'failed', 'reversed'.

    Returns:
        JSON string containing a list of transactions sorted by date (newest first).
    """
    logger.info(
        "MCP tool called: get_transactions_by_account(account=%s, limit=%d, type=%s, status=%s)",
        account_number,
        limit,
        transaction_type,
        status,
    )
    txns = _transaction_service.get_transactions_by_account(
        account_number,
        limit=limit,
        transaction_type=transaction_type,
        status=status,
    )
    if not txns:
        return json.dumps({
            "message": f"No transactions found for account {account_number}.",
            "transactions": [],
        })
    return json.dumps({"transactions": txns, "count": len(txns)})


@mcp.tool()
def get_transaction_by_ecn(ecn: str) -> str:
    """Retrieve a specific transaction by its ECN (Electronic Clearing Number).

    Args:
        ecn: The Electronic Clearing Number of the transaction (e.g., ECN-2024-001).

    Returns:
        JSON string containing the transaction details, or an error message
        if the transaction is not found.
    """
    logger.info("MCP tool called: get_transaction_by_ecn(ecn=%s)", ecn)
    txn = _transaction_service.get_transaction_by_ecn(ecn)
    if not txn:
        return json.dumps({"error": f"No transaction found with ECN {ecn}."})
    return json.dumps({"transaction": txn})


@mcp.tool()
def get_transactions_by_customer(customer_id: str, limit: int = 50) -> str:
    """Retrieve all transactions across all accounts for a customer.

    Args:
        customer_id: The unique identifier of the customer (e.g., CUST-1001).
        limit: Maximum number of transactions to return (default 50).

    Returns:
        JSON string containing transactions from all accounts belonging
        to the customer, sorted by date (newest first).
    """
    logger.info(
        "MCP tool called: get_transactions_by_customer(customer_id=%s, limit=%d)",
        customer_id,
        limit,
    )
    txns = _transaction_service.get_transactions_by_customer(customer_id, limit=limit)
    if not txns:
        return json.dumps({
            "message": f"No transactions found for customer {customer_id}.",
            "transactions": [],
        })
    return json.dumps({"transactions": txns, "count": len(txns)})


@mcp.tool()
def get_transaction_summary(account_number: str) -> str:
    """Get a summary of transactions for an account including totals and counts.

    Args:
        account_number: The bank account number (e.g., ACC-100200300).

    Returns:
        JSON string containing transaction summary with total credits,
        total debits, net flow, and counts of pending/failed transactions.
    """
    logger.info("MCP tool called: get_transaction_summary(account=%s)", account_number)
    summary = _transaction_service.get_transaction_summary(account_number)
    return json.dumps({"summary": summary})


def get_mcp_server() -> FastMCP:
    """Return the MCP server instance."""
    return mcp


if __name__ == "__main__":
    mcp.run(transport="sse")
