"""Token compression utilities for reducing LLM usage costs.

Provides:
- Conversation history compression using summarization
- Token counting with tiktoken
- Sliding window with summary for long conversations
- Request/response token optimization
"""

from __future__ import annotations

import logging
from typing import Any

import tiktoken

from app.config import settings

logger = logging.getLogger(__name__)

# Use cl100k_base encoding (GPT-4, GPT-3.5-turbo compatible)
_ENCODING: tiktoken.Encoding | None = None


def _get_encoding() -> tiktoken.Encoding:
    """Lazily initialize tiktoken encoding."""
    global _ENCODING
    if _ENCODING is None:
        _ENCODING = tiktoken.get_encoding("cl100k_base")
    return _ENCODING


def count_tokens(text: str) -> int:
    """Count the number of tokens in a text string."""
    return len(_get_encoding().encode(text))


def count_messages_tokens(messages: list[dict[str, str]]) -> int:
    """Count tokens across a list of message dicts with 'role' and 'content'."""
    total = 0
    for msg in messages:
        # Every message follows <|im_start|>{role}\n{content}<|im_end|>\n
        total += 4  # overhead per message
        total += count_tokens(msg.get("content", ""))
        total += count_tokens(msg.get("role", ""))
    total += 2  # priming tokens
    return total


def compress_conversation_history(
    messages: list[dict[str, Any]],
    max_tokens: int | None = None,
    keep_recent: int = 4,
) -> list[dict[str, Any]]:
    """Compress conversation history to fit within token limits.

    Strategy:
    1. Always keep the system message (first message) if present
    2. Always keep the most recent `keep_recent` messages
    3. Summarize older messages into a condensed format
    4. Remove redundant context and tool call details

    Args:
        messages: Full conversation history.
        max_tokens: Maximum token budget (defaults to settings).
        keep_recent: Number of recent messages to always preserve.

    Returns:
        Compressed message list fitting within the token budget.
    """
    if not settings.token_compression_enabled:
        return messages

    target = max_tokens or settings.max_conversation_tokens
    current_tokens = count_messages_tokens(
        [{"role": m.get("role", ""), "content": m.get("content", "")} for m in messages]
    )

    if current_tokens <= target:
        return messages

    logger.info(
        "Compressing conversation: %d tokens -> target %d tokens",
        current_tokens,
        target,
    )

    compressed: list[dict[str, Any]] = []

    # Separate system message, old messages, and recent messages
    system_msgs = [m for m in messages if m.get("role") == "system"]
    non_system = [m for m in messages if m.get("role") != "system"]

    recent = non_system[-keep_recent:] if len(non_system) > keep_recent else non_system
    older = non_system[:-keep_recent] if len(non_system) > keep_recent else []

    # Always include system messages
    compressed.extend(system_msgs)

    # Summarize older messages
    if older:
        summary = _summarize_messages(older)
        compressed.append({
            "role": "system",
            "content": f"[Conversation Summary]\n{summary}",
        })

    # Add recent messages
    compressed.extend(recent)

    new_tokens = count_messages_tokens(
        [{"role": m.get("role", ""), "content": m.get("content", "")} for m in compressed]
    )
    logger.info(
        "Compression result: %d tokens -> %d tokens (%.1f%% reduction)",
        current_tokens,
        new_tokens,
        (1 - new_tokens / current_tokens) * 100,
    )

    return compressed


def _summarize_messages(messages: list[dict[str, Any]]) -> str:
    """Create a concise summary of older messages.

    This is a local summarization that doesn't require an LLM call,
    reducing costs while preserving key context.
    """
    summaries: list[str] = []

    for msg in messages:
        role = msg.get("role", "unknown")
        content = msg.get("content", "")

        if not content:
            continue

        # Truncate long messages
        if len(content) > 200:
            content = content[:200] + "..."

        # Strip tool call details for compression
        if "tool_call" in str(msg.get("metadata", {})):
            agent = msg.get("agent_used", "agent")
            summaries.append(f"- {role} used {agent} tool")
        else:
            summaries.append(f"- {role}: {content}")

    return "\n".join(summaries[-10:])  # Keep last 10 summary lines


def compress_tool_response(response: str, max_chars: int = 2000) -> str:
    """Compress a tool response to reduce token usage.

    Truncates very long tool responses while preserving structure.
    """
    if len(response) <= max_chars:
        return response

    # Try to preserve JSON structure
    truncated = response[:max_chars]
    logger.info(
        "Tool response compressed: %d chars -> %d chars",
        len(response),
        len(truncated),
    )
    return truncated + "\n... [truncated for token efficiency]"


def estimate_cost(
    input_tokens: int,
    output_tokens: int,
    model: str = "gpt-4o",
) -> float:
    """Estimate the cost of an LLM call in USD.

    Pricing as of 2024 (approximate):
    - GPT-4o: $2.50/1M input, $10.00/1M output
    - GPT-4o-mini: $0.15/1M input, $0.60/1M output
    """
    pricing = {
        "gpt-4o": {"input": 2.50, "output": 10.00},
        "openai/gpt-4o": {"input": 2.50, "output": 10.00},
        "gpt-4o-mini": {"input": 0.15, "output": 0.60},
        "openai/gpt-4o-mini": {"input": 0.15, "output": 0.60},
    }
    rates = pricing.get(model, pricing["gpt-4o"])
    return (input_tokens * rates["input"] + output_tokens * rates["output"]) / 1_000_000
