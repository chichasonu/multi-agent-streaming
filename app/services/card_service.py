"""Card Service - Business logic for card operations.

Provides endpoints for:
- Retrieving active/inactive cards
- Applying for new cards
- Getting dispatch status of newly applied cards
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class CardStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    BLOCKED = "blocked"
    EXPIRED = "expired"


class CardType(StrEnum):
    CREDIT = "credit"
    DEBIT = "debit"
    PREPAID = "prepaid"


class DispatchStatus(StrEnum):
    PROCESSING = "processing"
    PRINTED = "printed"
    DISPATCHED = "dispatched"
    IN_TRANSIT = "in_transit"
    OUT_FOR_DELIVERY = "out_for_delivery"
    DELIVERED = "delivered"


class Card(BaseModel):
    card_id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8].upper())
    card_number: str
    card_type: CardType
    status: CardStatus
    holder_name: str
    expiry_date: str
    credit_limit: float | None = None
    available_balance: float | None = None
    customer_id: str
    issued_date: str


class CardApplication(BaseModel):
    application_id: str = Field(default_factory=lambda: f"APP-{uuid.uuid4().hex[:8].upper()}")
    customer_id: str
    card_type: CardType
    requested_limit: float | None = None
    status: str = "approved"
    applied_date: str = Field(default_factory=lambda: datetime.now().isoformat())


class CardDispatch(BaseModel):
    application_id: str
    dispatch_status: DispatchStatus
    tracking_number: str | None = None
    estimated_delivery: str | None = None
    last_updated: str


# ---------------------------------------------------------------------------
# Mock data store
# ---------------------------------------------------------------------------
_MOCK_CARDS: list[dict[str, Any]] = [
    {
        "card_id": "CARD-001",
        "card_number": "****-****-****-4532",
        "card_type": "credit",
        "status": "active",
        "holder_name": "John Smith",
        "expiry_date": "12/2027",
        "credit_limit": 50000.00,
        "available_balance": 32450.00,
        "customer_id": "CUST-1001",
        "issued_date": "2024-01-15",
    },
    {
        "card_id": "CARD-002",
        "card_number": "****-****-****-7891",
        "card_type": "debit",
        "status": "active",
        "holder_name": "John Smith",
        "expiry_date": "06/2026",
        "credit_limit": None,
        "available_balance": 125000.00,
        "customer_id": "CUST-1001",
        "issued_date": "2023-06-20",
    },
    {
        "card_id": "CARD-003",
        "card_number": "****-****-****-3456",
        "card_type": "credit",
        "status": "inactive",
        "holder_name": "John Smith",
        "expiry_date": "03/2025",
        "credit_limit": 25000.00,
        "available_balance": 0.00,
        "customer_id": "CUST-1001",
        "issued_date": "2022-03-10",
    },
    {
        "card_id": "CARD-004",
        "card_number": "****-****-****-9012",
        "card_type": "credit",
        "status": "active",
        "holder_name": "Jane Doe",
        "expiry_date": "09/2028",
        "credit_limit": 100000.00,
        "available_balance": 78500.00,
        "customer_id": "CUST-1002",
        "issued_date": "2024-09-01",
    },
    {
        "card_id": "CARD-005",
        "card_number": "****-****-****-5678",
        "card_type": "debit",
        "status": "blocked",
        "holder_name": "Jane Doe",
        "expiry_date": "11/2026",
        "credit_limit": None,
        "available_balance": 45000.00,
        "customer_id": "CUST-1002",
        "issued_date": "2023-11-15",
    },
    {
        "card_id": "CARD-006",
        "card_number": "****-****-****-2345",
        "card_type": "prepaid",
        "status": "active",
        "holder_name": "Bob Wilson",
        "expiry_date": "08/2027",
        "credit_limit": None,
        "available_balance": 5000.00,
        "customer_id": "CUST-1003",
        "issued_date": "2024-08-05",
    },
    {
        "card_id": "CARD-007",
        "card_number": "****-****-****-6789",
        "card_type": "credit",
        "status": "expired",
        "holder_name": "Bob Wilson",
        "expiry_date": "01/2024",
        "credit_limit": 30000.00,
        "available_balance": 0.00,
        "customer_id": "CUST-1003",
        "issued_date": "2021-01-20",
    },
]

_MOCK_APPLICATIONS: dict[str, dict[str, Any]] = {
    "APP-EXISTING1": {
        "application_id": "APP-EXISTING1",
        "customer_id": "CUST-1001",
        "card_type": "credit",
        "requested_limit": 75000.00,
        "status": "approved",
        "applied_date": "2024-12-01T10:30:00",
    },
}

_MOCK_DISPATCHES: dict[str, dict[str, Any]] = {
    "APP-EXISTING1": {
        "application_id": "APP-EXISTING1",
        "dispatch_status": "in_transit",
        "tracking_number": "TRK-987654321",
        "estimated_delivery": (datetime.now() + timedelta(days=3)).strftime("%Y-%m-%d"),
        "last_updated": datetime.now().isoformat(),
    },
}


class CardService:
    """Service layer for card operations."""

    def get_cards_by_customer(
        self,
        customer_id: str,
        status_filter: str | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve cards for a customer, optionally filtered by status."""
        cards = [c for c in _MOCK_CARDS if c["customer_id"] == customer_id]
        if status_filter:
            cards = [c for c in cards if c["status"] == status_filter.lower()]
        return cards

    def get_active_cards(self, customer_id: str) -> list[dict[str, Any]]:
        """Retrieve only active cards for a customer."""
        return self.get_cards_by_customer(customer_id, status_filter="active")

    def get_inactive_cards(self, customer_id: str) -> list[dict[str, Any]]:
        """Retrieve inactive, blocked, and expired cards for a customer."""
        cards = [c for c in _MOCK_CARDS if c["customer_id"] == customer_id]
        return [c for c in cards if c["status"] in ("inactive", "blocked", "expired")]

    def apply_for_card(
        self,
        customer_id: str,
        card_type: str,
        requested_limit: float | None = None,
    ) -> dict[str, Any]:
        """Apply for a new card and return the application details."""
        app = CardApplication(
            customer_id=customer_id,
            card_type=CardType(card_type.lower()),
            requested_limit=requested_limit,
        )
        result = app.model_dump()
        _MOCK_APPLICATIONS[app.application_id] = result
        # Create initial dispatch record
        _MOCK_DISPATCHES[app.application_id] = {
            "application_id": app.application_id,
            "dispatch_status": "processing",
            "tracking_number": None,
            "estimated_delivery": (datetime.now() + timedelta(days=7)).strftime("%Y-%m-%d"),
            "last_updated": datetime.now().isoformat(),
        }
        return result

    def get_dispatch_status(self, application_id: str) -> dict[str, Any] | None:
        """Get the dispatch/delivery status for a card application."""
        return _MOCK_DISPATCHES.get(application_id)

    def get_all_applications(self, customer_id: str) -> list[dict[str, Any]]:
        """Get all card applications for a customer."""
        return [
            app
            for app in _MOCK_APPLICATIONS.values()
            if app["customer_id"] == customer_id
        ]
