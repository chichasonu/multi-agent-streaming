"""API routes for the multi-agent streaming system.

Endpoints:
- POST /chat              - Send a message (non-streaming)
- POST /chat/stream       - Send a message (SSE streaming)
- GET  /conversations     - Get user's conversation history
- GET  /conversations/{id}/messages - Get messages in a conversation
- GET  /quick-responses   - Get personalized quick response suggestions
- GET  /health            - Health check endpoint
- GET  /health/detailed   - Detailed health check with all components
- GET  /datacenter/status - Datacenter routing status
"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

router = APIRouter()


# ---------------------------------------------------------------------------
# Request / Response Models
# ---------------------------------------------------------------------------
class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=5000, description="User message")
    user_id: str = Field(..., min_length=1, description="User identifier")
    session_id: str | None = Field(None, description="Existing session ID (auto-created if None)")
    customer_id: str | None = Field(None, description="Banking customer ID for context")


class ChatResponse(BaseModel):
    response: str
    session_id: str
    conversation_id: str
    agent_used: str | None = None
    token_count: int = 0


class QuickResponse(BaseModel):
    label: str
    query: str
    category: str
    frequency: int = 0


class QuickResponsesResponse(BaseModel):
    user_id: str
    suggestions: list[QuickResponse]


class HealthResponse(BaseModel):
    status: str
    datacenter: str
    checks: list[dict[str, Any]] | None = None


# ---------------------------------------------------------------------------
# Chat Endpoints
# ---------------------------------------------------------------------------
@router.post("/chat", response_model=ChatResponse)
async def chat(request: Request, body: ChatRequest):
    """Send a message and get a non-streaming response."""
    app_state = request.app.state

    # Ensure or create session
    session_id = body.session_id or str(uuid.uuid4())
    session = await app_state.redis_store.get_session(body.user_id, session_id)
    if not session:
        await app_state.redis_store.create_session(
            body.user_id,
            session_id,
            metadata={"customer_id": body.customer_id},
        )
        conversation_id = await app_state.conversation_db.create_conversation(
            body.user_id,
            session_id,
            metadata={"customer_id": body.customer_id},
        )
    else:
        conversation_id = session.get("context", {}).get("conversation_id", "")
        if not conversation_id:
            conversation_id = await app_state.conversation_db.create_conversation(
                body.user_id,
                session_id,
            )

    # Store conversation_id in session context
    await app_state.redis_store.update_session_context(
        body.user_id,
        session_id,
        {"conversation_id": conversation_id, "customer_id": body.customer_id},
    )

    # Inject customer context into message if available
    enriched_message = _enrich_message(body.message, body.customer_id)

    # Get agent response
    result = await app_state.streaming_handler.get_response(
        user_message=enriched_message,
        user_id=body.user_id,
        session_id=session_id,
    )

    # Save messages to long-term storage
    await app_state.conversation_db.save_message(
        conversation_id=conversation_id,
        user_id=body.user_id,
        role="user",
        content=body.message,
        token_count=result.get("token_count", 0),
    )
    await app_state.conversation_db.save_message(
        conversation_id=conversation_id,
        user_id=body.user_id,
        role="assistant",
        content=result["response"],
        agent_used=result.get("agent"),
        token_count=result.get("token_count", 0),
    )

    # Record interaction pattern for quick responses
    await _record_interaction_pattern(
        app_state.conversation_db,
        body.user_id,
        body.message,
        result.get("agent"),
    )

    # Update session activity
    await app_state.redis_store.update_session_activity(body.user_id, session_id)

    return ChatResponse(
        response=result["response"],
        session_id=session_id,
        conversation_id=conversation_id,
        agent_used=result.get("agent"),
        token_count=result.get("token_count", 0),
    )


@router.post("/chat/stream")
async def chat_stream(request: Request, body: ChatRequest):
    """Send a message and get a streaming SSE response."""
    app_state = request.app.state

    # Ensure or create session
    session_id = body.session_id or str(uuid.uuid4())
    session = await app_state.redis_store.get_session(body.user_id, session_id)
    if not session:
        await app_state.redis_store.create_session(
            body.user_id,
            session_id,
            metadata={"customer_id": body.customer_id},
        )
        conversation_id = await app_state.conversation_db.create_conversation(
            body.user_id,
            session_id,
            metadata={"customer_id": body.customer_id},
        )
    else:
        conversation_id = session.get("context", {}).get("conversation_id", "")
        if not conversation_id:
            conversation_id = await app_state.conversation_db.create_conversation(
                body.user_id,
                session_id,
            )

    await app_state.redis_store.update_session_context(
        body.user_id,
        session_id,
        {"conversation_id": conversation_id, "customer_id": body.customer_id},
    )

    enriched_message = _enrich_message(body.message, body.customer_id)

    # Save user message to DB
    await app_state.conversation_db.save_message(
        conversation_id=conversation_id,
        user_id=body.user_id,
        role="user",
        content=body.message,
    )

    async def event_generator():
        full_response = ""
        agent_used = None

        async for event in app_state.streaming_handler.stream_response(
            user_message=enriched_message,
            user_id=body.user_id,
            session_id=session_id,
        ):
            yield event

            # Capture final response for DB storage
            if '"type": "stream_end"' in event:
                import json
                try:
                    # Parse event data
                    data_line = event.split("data: ", 1)[1].split("\n")[0]
                    data = json.loads(data_line)
                    full_response = data.get("full_response", "")
                    agent_used = data.get("agent")
                except (IndexError, json.JSONDecodeError):
                    pass

        # Save assistant response to long-term DB
        if full_response:
            await app_state.conversation_db.save_message(
                conversation_id=conversation_id,
                user_id=body.user_id,
                role="assistant",
                content=full_response,
                agent_used=agent_used,
            )
            await _record_interaction_pattern(
                app_state.conversation_db,
                body.user_id,
                body.message,
                agent_used,
            )

        await app_state.redis_store.update_session_activity(body.user_id, session_id)

    return EventSourceResponse(event_generator())


# ---------------------------------------------------------------------------
# Conversation History Endpoints
# ---------------------------------------------------------------------------
@router.get("/conversations")
async def get_conversations(
    request: Request,
    user_id: str = Query(..., description="User identifier"),
    limit: int = Query(20, ge=1, le=100),
):
    """Get a user's conversation history."""
    conversations = await request.app.state.conversation_db.get_user_conversations(
        user_id, limit=limit
    )
    return {"user_id": user_id, "conversations": conversations}


@router.get("/conversations/{conversation_id}/messages")
async def get_conversation_messages(
    request: Request,
    conversation_id: str,
    limit: int = Query(100, ge=1, le=500),
):
    """Get messages for a specific conversation."""
    messages = await request.app.state.conversation_db.get_conversation_messages(
        conversation_id, limit=limit
    )
    return {"conversation_id": conversation_id, "messages": messages}


# ---------------------------------------------------------------------------
# Quick Response Endpoint
# ---------------------------------------------------------------------------
@router.get("/quick-responses", response_model=QuickResponsesResponse)
async def get_quick_responses(
    request: Request,
    user_id: str = Query(..., description="User identifier"),
):
    """Get personalized quick response suggestions based on user's history.

    Returns 3-5 quick response buttons based on the user's previous
    interaction patterns. New users get default suggestions.
    """
    suggestions = await request.app.state.conversation_db.get_quick_responses(user_id)
    return QuickResponsesResponse(
        user_id=user_id,
        suggestions=[QuickResponse(**s) for s in suggestions],
    )


# ---------------------------------------------------------------------------
# Health Check Endpoints
# ---------------------------------------------------------------------------
@router.get("/health")
async def health_check(request: Request):
    """Basic health check - returns 200 if the service is running."""
    return {"status": "healthy", "datacenter": request.app.state.datacenter_id}


@router.get("/health/detailed", response_model=HealthResponse)
async def detailed_health_check(request: Request):
    """Detailed health check covering all system components."""
    result = await request.app.state.health_checker.check_all()
    status_code = 200 if result["status"] == "healthy" else 503
    return JSONResponse(content=result, status_code=status_code)


@router.get("/datacenter/status")
async def datacenter_status(request: Request):
    """Get the status of datacenter routing and peer health."""
    return request.app.state.dc_router.get_status()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _enrich_message(message: str, customer_id: str | None) -> str:
    """Enrich a user message with context like customer_id."""
    if customer_id:
        return f"[Customer ID: {customer_id}] {message}"
    return message


async def _record_interaction_pattern(
    db: Any,
    user_id: str,
    message: str,
    agent_used: str | None,
) -> None:
    """Detect and record user interaction patterns for quick responses."""
    msg_lower = message.lower()
    patterns = [
        ("cards", "check_active_cards", "Show me my active cards", ["active card", "my card"]),
        ("cards", "check_inactive_cards", "Show me my inactive cards", ["inactive card", "blocked card", "expired card"]),
        ("cards", "apply_new_card", "I want to apply for a new card", ["apply", "new card", "get a card"]),
        ("cards", "card_dispatch_status", "What is the dispatch status of my card?", ["dispatch", "delivery", "tracking", "where is my card"]),
        ("transactions", "view_transactions", "Show my recent transactions", ["transaction", "recent transaction", "my transaction"]),
        ("transactions", "transaction_by_ecn", "Look up a transaction by ECN", ["ecn", "electronic clearing"]),
        ("transactions", "transaction_summary", "Give me a summary of my transactions", ["summary", "total", "overview"]),
        ("transactions", "account_statement", "Show my account statement", ["statement", "account history"]),
    ]

    for category, action, template, keywords in patterns:
        if any(kw in msg_lower for kw in keywords):
            await db.record_interaction(user_id, category, action, template)
            break
