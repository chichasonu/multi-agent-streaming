"""Tests for MCP server tool functions."""

import json

from app.mcp_servers.cards_mcp_server import (
    apply_for_card,
    get_active_cards,
    get_all_cards,
    get_card_applications,
    get_card_dispatch_status,
    get_inactive_cards,
)
from app.mcp_servers.transactions_mcp_server import (
    get_transaction_by_ecn,
    get_transaction_summary,
    get_transactions_by_account,
    get_transactions_by_customer,
)


class TestCardsMCPTools:
    def test_get_active_cards(self):
        result = json.loads(get_active_cards("CUST-1001"))
        assert "cards" in result
        assert result["count"] > 0
        for card in result["cards"]:
            assert card["status"] == "active"

    def test_get_inactive_cards(self):
        result = json.loads(get_inactive_cards("CUST-1001"))
        assert "cards" in result
        assert result["count"] > 0

    def test_get_all_cards(self):
        result = json.loads(get_all_cards("CUST-1001"))
        assert "cards" in result
        assert result["count"] >= 2

    def test_get_all_cards_with_filter(self):
        result = json.loads(get_all_cards("CUST-1001", status_filter="active"))
        for card in result["cards"]:
            assert card["status"] == "active"

    def test_apply_for_card(self):
        result = json.loads(apply_for_card("CUST-1001", "credit", 60000.0))
        assert "application" in result
        app = result["application"]
        assert app["customer_id"] == "CUST-1001"
        assert app["card_type"] == "credit"

    def test_get_dispatch_status(self):
        result = json.loads(get_card_dispatch_status("APP-EXISTING1"))
        assert "dispatch" in result
        assert result["dispatch"]["application_id"] == "APP-EXISTING1"

    def test_get_dispatch_status_not_found(self):
        result = json.loads(get_card_dispatch_status("APP-FAKE"))
        assert "error" in result

    def test_get_card_applications_empty(self):
        result = json.loads(get_card_applications("CUST-9999"))
        assert result["applications"] == []


class TestTransactionsMCPTools:
    def test_get_transactions_by_account(self):
        result = json.loads(get_transactions_by_account("ACC-100200300"))
        assert "transactions" in result
        assert result["count"] > 0

    def test_get_transactions_by_account_with_filters(self):
        result = json.loads(
            get_transactions_by_account("ACC-100200300", transaction_type="credit")
        )
        for txn in result["transactions"]:
            assert txn["transaction_type"] == "credit"

    def test_get_transaction_by_ecn(self):
        result = json.loads(get_transaction_by_ecn("ECN-2024-001"))
        assert "transaction" in result
        assert result["transaction"]["ecn"] == "ECN-2024-001"

    def test_get_transaction_by_ecn_not_found(self):
        result = json.loads(get_transaction_by_ecn("ECN-FAKE"))
        assert "error" in result

    def test_get_transactions_by_customer(self):
        result = json.loads(get_transactions_by_customer("CUST-1001"))
        assert "transactions" in result
        assert result["count"] > 0

    def test_get_transaction_summary(self):
        result = json.loads(get_transaction_summary("ACC-100200300"))
        assert "summary" in result
        summary = result["summary"]
        assert summary["account_number"] == "ACC-100200300"
        assert summary["total_transactions"] > 0
        assert "total_credits" in summary
        assert "total_debits" in summary
