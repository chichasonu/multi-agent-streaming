"""Tests for Card and Transaction services."""


from app.services.card_service import CardService
from app.services.transaction_service import TransactionService


class TestCardService:
    def setup_method(self):
        self.service = CardService()

    def test_get_active_cards(self):
        cards = self.service.get_active_cards("CUST-1001")
        assert len(cards) > 0
        for card in cards:
            assert card["status"] == "active"
            assert card["customer_id"] == "CUST-1001"

    def test_get_inactive_cards(self):
        cards = self.service.get_inactive_cards("CUST-1001")
        assert len(cards) > 0
        for card in cards:
            assert card["status"] in ("inactive", "blocked", "expired")

    def test_get_cards_by_customer_with_filter(self):
        cards = self.service.get_cards_by_customer("CUST-1002", status_filter="active")
        assert len(cards) > 0
        for card in cards:
            assert card["status"] == "active"

    def test_get_cards_unknown_customer(self):
        cards = self.service.get_active_cards("CUST-9999")
        assert cards == []

    def test_apply_for_card(self):
        result = self.service.apply_for_card("CUST-1001", "credit", 50000.0)
        assert "application_id" in result
        assert result["customer_id"] == "CUST-1001"
        assert result["card_type"] == "credit"
        assert result["status"] == "approved"

    def test_get_dispatch_status(self):
        dispatch = self.service.get_dispatch_status("APP-EXISTING1")
        assert dispatch is not None
        assert dispatch["application_id"] == "APP-EXISTING1"
        assert "dispatch_status" in dispatch

    def test_get_dispatch_status_not_found(self):
        dispatch = self.service.get_dispatch_status("APP-NONEXISTENT")
        assert dispatch is None

    def test_apply_and_get_dispatch(self):
        result = self.service.apply_for_card("CUST-1003", "debit")
        app_id = result["application_id"]
        dispatch = self.service.get_dispatch_status(app_id)
        assert dispatch is not None
        assert dispatch["dispatch_status"] == "processing"


class TestTransactionService:
    def setup_method(self):
        self.service = TransactionService()

    def test_get_transactions_by_account(self):
        txns = self.service.get_transactions_by_account("ACC-100200300")
        assert len(txns) > 0
        for txn in txns:
            assert txn["account_number"] == "ACC-100200300"

    def test_get_transactions_by_account_with_type_filter(self):
        txns = self.service.get_transactions_by_account(
            "ACC-100200300", transaction_type="credit"
        )
        assert len(txns) > 0
        for txn in txns:
            assert txn["transaction_type"] == "credit"

    def test_get_transaction_by_ecn(self):
        txn = self.service.get_transaction_by_ecn("ECN-2024-001")
        assert txn is not None
        assert txn["ecn"] == "ECN-2024-001"
        assert txn["transaction_id"] == "TXN-001"

    def test_get_transaction_by_ecn_not_found(self):
        txn = self.service.get_transaction_by_ecn("ECN-NONEXISTENT")
        assert txn is None

    def test_get_transactions_by_customer(self):
        txns = self.service.get_transactions_by_customer("CUST-1001")
        assert len(txns) > 0

    def test_get_transaction_summary(self):
        summary = self.service.get_transaction_summary("ACC-100200300")
        assert summary["account_number"] == "ACC-100200300"
        assert summary["total_transactions"] > 0
        assert "total_credits" in summary
        assert "total_debits" in summary
        assert "net_flow" in summary

    def test_transactions_sorted_by_date(self):
        txns = self.service.get_transactions_by_account("ACC-100200300")
        timestamps = [t["timestamp"] for t in txns]
        assert timestamps == sorted(timestamps, reverse=True)

    def test_transactions_limit(self):
        txns = self.service.get_transactions_by_account("ACC-100200300", limit=2)
        assert len(txns) <= 2
