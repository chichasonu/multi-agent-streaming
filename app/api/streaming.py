"""SSE (Server-Sent Events) streaming handler for real-time response delivery.

Provides streaming capabilities for:
- Agent response streaming via SSE
- Multi-turn conversation streaming
- Progress updates during agent execution
"""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator
from typing import Any

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from app.common.compression import count_tokens

logger = logging.getLogger(__name__)


class StreamingHandler:
    """Handles SSE streaming of agent responses."""

    def __init__(self, runner: Runner, session_service: InMemorySessionService):
        self._runner = runner
        self._session_service = session_service

    async def stream_response(
        self,
        user_message: str,
        user_id: str,
        session_id: str,
    ) -> AsyncIterator[str]:
        """Stream agent responses as SSE events.

        Yields SSE-formatted strings: 'data: {...}\n\n'
        """
        content = types.Content(
            role="user",
            parts=[types.Part(text=user_message)],
        )

        # Emit a start event
        yield _sse_event("stream_start", {
            "session_id": session_id,
            "message": "Processing your request...",
        })

        accumulated_text = ""
        agent_name = None
        token_count = 0

        try:
            async for event in self._runner.run_async(
                user_id=user_id,
                session_id=session_id,
                new_message=content,
            ):
                # Track which agent is responding
                if hasattr(event, "author") and event.author:
                    agent_name = event.author

                # Stream intermediate content
                if event.content and event.content.parts:
                    for part in event.content.parts:
                        if hasattr(part, "text") and part.text:
                            chunk = part.text
                            accumulated_text += chunk
                            yield _sse_event("chunk", {
                                "text": chunk,
                                "agent": agent_name,
                            })

                # Stream tool usage notifications
                if hasattr(event, "tool_code") and event.tool_code:
                    yield _sse_event("tool_call", {
                        "tool": str(event.tool_code),
                        "agent": agent_name,
                    })

                # Final response
                if event.is_final_response():
                    if event.content and event.content.parts:
                        final_text = ""
                        for part in event.content.parts:
                            if hasattr(part, "text") and part.text:
                                final_text += part.text

                        if final_text and final_text != accumulated_text:
                            yield _sse_event("chunk", {
                                "text": final_text,
                                "agent": agent_name,
                            })
                            accumulated_text = final_text

                    token_count = count_tokens(accumulated_text)
                    break

        except Exception as e:
            logger.exception("Error during streaming: %s", str(e))
            yield _sse_event("error", {
                "message": f"An error occurred: {str(e)}",
            })
            return

        # Emit completion event
        yield _sse_event("stream_end", {
            "full_response": accumulated_text,
            "agent": agent_name,
            "token_count": token_count,
        })

    async def get_response(
        self,
        user_message: str,
        user_id: str,
        session_id: str,
    ) -> dict[str, Any]:
        """Get a non-streaming response from the agent."""
        content = types.Content(
            role="user",
            parts=[types.Part(text=user_message)],
        )

        final_text = ""
        agent_name = None

        async for event in self._runner.run_async(
            user_id=user_id,
            session_id=session_id,
            new_message=content,
        ):
            if hasattr(event, "author") and event.author:
                agent_name = event.author

            if event.is_final_response():
                if event.content and event.content.parts:
                    for part in event.content.parts:
                        if hasattr(part, "text") and part.text:
                            final_text += part.text
                break

        return {
            "response": final_text,
            "agent": agent_name,
            "token_count": count_tokens(final_text),
        }


def _sse_event(event_type: str, data: dict[str, Any]) -> str:
    """Format data as an SSE event string."""
    payload = json.dumps({"type": event_type, **data})
    return f"event: {event_type}\ndata: {payload}\n\n"
