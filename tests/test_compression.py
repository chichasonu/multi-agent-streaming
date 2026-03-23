"""Tests for token compression utilities."""


from app.common.compression import (
    compress_conversation_history,
    compress_tool_response,
    count_messages_tokens,
    count_tokens,
    estimate_cost,
)


class TestTokenCounting:
    def test_count_tokens_simple(self):
        tokens = count_tokens("Hello, world!")
        assert tokens > 0
        assert tokens < 10

    def test_count_tokens_empty(self):
        tokens = count_tokens("")
        assert tokens == 0

    def test_count_messages_tokens(self):
        messages = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there!"},
        ]
        tokens = count_messages_tokens(messages)
        assert tokens > 0


class TestConversationCompression:
    def test_no_compression_needed(self):
        messages = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi!"},
        ]
        result = compress_conversation_history(messages, max_tokens=10000)
        assert len(result) == len(messages)

    def test_compression_with_many_messages(self):
        messages = [{"role": "system", "content": "You are a helpful assistant."}]
        for i in range(50):
            messages.append({"role": "user", "content": f"Question {i}: " + "x" * 100})
            messages.append({"role": "assistant", "content": f"Answer {i}: " + "y" * 100})

        result = compress_conversation_history(messages, max_tokens=500, keep_recent=4)
        assert len(result) < len(messages)
        # System message should be preserved
        assert result[0]["role"] == "system"

    def test_recent_messages_preserved(self):
        messages = []
        for i in range(20):
            messages.append({"role": "user", "content": f"Message {i}: " + "x" * 200})
            messages.append({"role": "assistant", "content": f"Reply {i}: " + "y" * 200})

        result = compress_conversation_history(messages, max_tokens=500, keep_recent=4)
        # Last 4 messages should be preserved
        last_four = messages[-4:]
        result_last_four = result[-4:]
        for orig, compressed in zip(last_four, result_last_four, strict=False):
            assert orig["content"] == compressed["content"]


class TestToolResponseCompression:
    def test_short_response_unchanged(self):
        response = "Short response"
        result = compress_tool_response(response, max_chars=2000)
        assert result == response

    def test_long_response_truncated(self):
        response = "x" * 5000
        result = compress_tool_response(response, max_chars=2000)
        assert len(result) < len(response)
        assert "truncated" in result.lower()


class TestCostEstimation:
    def test_estimate_cost_gpt4o(self):
        cost = estimate_cost(1000, 500, "openai/gpt-4o")
        assert cost > 0
        assert isinstance(cost, float)

    def test_estimate_cost_gpt4o_mini(self):
        cost_mini = estimate_cost(1000, 500, "openai/gpt-4o-mini")
        cost_full = estimate_cost(1000, 500, "openai/gpt-4o")
        assert cost_mini < cost_full
