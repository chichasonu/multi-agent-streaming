"""Transaction Service - Business logic for transaction operations.

Provides endpoints for:
- Retrieving transactions by account number
- Retrieving transactions by ECN (Electronic Clearing Number)
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel


class TransactionType(StrEnum):
    CREDIT = "credit"
    DEBIT = "debit"
    TRANSFER = "transfer"
    REFUND = "refund"
    PAYMENT = "payment"


class TransactionStatus(StrEnum):
    COMPLETED = "completed"
    PENDING = "pending"
    FAILED = "failed"
    REVERSED = "reversed"


class Transaction(BaseModel):
    transaction_id: str
    account_number: str
    ecn: str
    transaction_type: TransactionType
    amount: float
    currency: str = "INR"
    description: str
    merchant: str | None = None
    status: TransactionStatus
    timestamp: str
    balance_after: float
    reference_number: str


# ---------------------------------------------------------------------------
# Mock data store
# ---------------------------------------------------------------------------
_MOCK_TRANSACTIONS: list[dict[str, Any]] = [
    {
        "transaction_id": "TXN-001",
        "account_number": "ACC-100200300",
        "ecn": "ECN-2024-001",
        "transaction_type": "debit",
        "amount": 15000.00,
        "currency": "INR",
        "description": "Online purchase - Amazon",
        "merchant": "Amazon India",
        "status": "completed",
        "timestamp": "2024-12-15T14:30:00",
        "balance_after": 85000.00,
        "reference_number": "REF-A001",
    },
    {
        "transaction_id": "TXN-002",
        "account_number": "ACC-100200300",
        "ecn": "ECN-2024-002",
        "transaction_type": "credit",
        "amount": 50000.00,
        "currency": "INR",
        "description": "Salary credit - Dec 2024",
        "merchant": None,
        "status": "completed",
        "timestamp": "2024-12-01T09:00:00",
        "balance_after": 100000.00,
        "reference_number": "REF-S001",
    },
    {
        "transaction_id": "TXN-003",
        "account_number": "ACC-100200300",
        "ecn": "ECN-2024-003",
        "transaction_type": "debit",
        "amount": 2500.00,
        "currency": "INR",
        "description": "Electricity bill payment",
        "merchant": "BESCOM",
        "status": "completed",
        "timestamp": "2024-12-10T11:15:00",
        "balance_after": 97500.00,
        "reference_number": "REF-B001",
    },
    {
        "transaction_id": "TXN-004",
        "account_number": "ACC-100200300",
        "ecn": "ECN-2024-004",
        "transaction_type": "transfer",
        "amount": 10000.00,
        "currency": "INR",
        "description": "Fund transfer to Jane Doe",
        "merchant": None,
        "status": "completed",
        "timestamp": "2024-12-12T16:45:00",
        "balance_after": 87500.00,
        "reference_number": "REF-T001",
    },
    {
        "transaction_id": "TXN-005",
        "account_number": "ACC-100200300",
        "ecn": "ECN-2024-005",
        "transaction_type": "debit",
        "amount": 3200.00,
        "currency": "INR",
        "description": "Restaurant - The Taj",
        "merchant": "Taj Hotels",
        "status": "pending",
        "timestamp": "2024-12-16T20:30:00",
        "balance_after": 81800.00,
        "reference_number": "REF-R001",
    },
    {
        "transaction_id": "TXN-006",
        "account_number": "ACC-400500600",
        "ecn": "ECN-2024-006",
        "transaction_type": "credit",
        "amount": 75000.00,
        "currency": "INR",
        "description": "Salary credit - Dec 2024",
        "merchant": None,
        "status": "completed",
        "timestamp": "2024-12-01T09:00:00",
        "balance_after": 200000.00,
        "reference_number": "REF-S002",
    },
    {
        "transaction_id": "TXN-007",
        "account_number": "ACC-400500600",
        "ecn": "ECN-2024-007",
        "transaction_type": "debit",
        "amount": 45000.00,
        "currency": "INR",
        "description": "EMI payment - Home Loan",
        "merchant": "HDFC Home Loans",
        "status": "completed",
        "timestamp": "2024-12-05T06:00:00",
        "balance_after": 155000.00,
        "reference_number": "REF-E001",
    },
    {
        "transaction_id": "TXN-008",
        "account_number": "ACC-400500600",
        "ecn": "ECN-2024-008",
        "transaction_type": "refund",
        "amount": 5600.00,
        "currency": "INR",
        "description": "Refund - Flipkart order cancelled",
        "merchant": "Flipkart",
        "status": "completed",
        "timestamp": "2024-12-08T13:20:00",
        "balance_after": 160600.00,
        "reference_number": "REF-RF001",
    },
    {
        "transaction_id": "TXN-009",
        "account_number": "ACC-400500600",
        "ecn": "ECN-2024-009",
        "transaction_type": "payment",
        "amount": 8900.00,
        "currency": "INR",
        "description": "Credit card bill payment",
        "merchant": "HDFC Credit Cards",
        "status": "completed",
        "timestamp": "2024-12-14T10:00:00",
        "balance_after": 151700.00,
        "reference_number": "REF-P001",
    },
    {
        "transaction_id": "TXN-010",
        "account_number": "ACC-700800900",
        "ecn": "ECN-2024-010",
        "transaction_type": "debit",
        "amount": 1200.00,
        "currency": "INR",
        "description": "Uber ride",
        "merchant": "Uber",
        "status": "completed",
        "timestamp": "2024-12-15T08:30:00",
        "balance_after": 23800.00,
        "reference_number": "REF-U001",
    },
    {
        "transaction_id": "TXN-011",
        "account_number": "ACC-700800900",
        "ecn": "ECN-2024-011",
        "transaction_type": "debit",
        "amount": 500.00,
        "currency": "INR",
        "description": "Netflix subscription",
        "merchant": "Netflix",
        "status": "failed",
        "timestamp": "2024-12-16T00:00:00",
        "balance_after": 23800.00,
        "reference_number": "REF-N001",
    },
]

# Customer to account mapping
_CUSTOMER_ACCOUNTS: dict[str, list[str]] = {
    "CUST-1001": ["ACC-100200300"],
    "CUST-1002": ["ACC-400500600"],
    "CUST-1003": ["ACC-700800900"],
}


class TransactionService:
    """Service layer for transaction operations."""

    def get_transactions_by_account(
        self,
        account_number: str,
        limit: int = 50,
        transaction_type: str | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve transactions for a given account number."""
        txns = [
            t for t in _MOCK_TRANSACTIONS if t["account_number"] == account_number
        ]
        if transaction_type:
            txns = [t for t in txns if t["transaction_type"] == transaction_type.lower()]
        if status:
            txns = [t for t in txns if t["status"] == status.lower()]
        # Sort by timestamp descending
        txns.sort(key=lambda t: t["timestamp"], reverse=True)
        return txns[:limit]

    def get_transaction_by_ecn(self, ecn: str) -> dict[str, Any] | None:
        """Retrieve a specific transaction by its ECN."""
        for txn in _MOCK_TRANSACTIONS:
            if txn["ecn"] == ecn:
                return txn
        return None

    def get_transactions_by_customer(
        self,
        customer_id: str,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """Retrieve all transactions across all accounts for a customer."""
        accounts = _CUSTOMER_ACCOUNTS.get(customer_id, [])
        txns: list[dict[str, Any]] = []
        for acc in accounts:
            txns.extend(self.get_transactions_by_account(acc, limit=limit))
        txns.sort(key=lambda t: t["timestamp"], reverse=True)
        return txns[:limit]

    def get_transaction_summary(self, account_number: str) -> dict[str, Any]:
        """Get a summary of transactions for an account."""
        txns = self.get_transactions_by_account(account_number)
        total_credits = sum(t["amount"] for t in txns if t["transaction_type"] in ("credit", "refund"))
        total_debits = sum(
            t["amount"]
            for t in txns
            if t["transaction_type"] in ("debit", "transfer", "payment")
        )
        return {
            "account_number": account_number,
            "total_transactions": len(txns),
            "total_credits": total_credits,
            "total_debits": total_debits,
            "net_flow": total_credits - total_debits,
            "pending_count": sum(1 for t in txns if t["status"] == "pending"),
            "failed_count": sum(1 for t in txns if t["status"] == "failed"),
        }
