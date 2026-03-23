"""PostgreSQL-based long-term conversation storage.

Stores full conversation history, user preferences, and interaction
patterns for generating Quick Response suggestions.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Index,
    Integer,
    String,
    Text,
    desc,
    func,
    select,
)
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import settings

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# SQLAlchemy Models
# ---------------------------------------------------------------------------
class Base(DeclarativeBase):
    pass


class Conversation(Base):
    """Represents a conversation session."""

    __tablename__ = "conversations"

    id = Column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(128), nullable=False, index=True)
    session_id = Column(String(128), nullable=False, index=True)
    started_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    ended_at = Column(DateTime, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    metadata_ = Column("metadata", JSON, default=dict)

    __table_args__ = (
        Index("ix_conversations_user_active", "user_id", "is_active"),
    )


class Message(Base):
    """Represents a single message in a conversation."""

    __tablename__ = "messages"

    id = Column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    conversation_id = Column(String(64), nullable=False, index=True)
    user_id = Column(String(128), nullable=False, index=True)
    role = Column(String(16), nullable=False)  # 'user' or 'assistant'
    content = Column(Text, nullable=False)
    compressed_content = Column(Text, nullable=True)  # Token-compressed version
    agent_used = Column(String(64), nullable=True)  # Which agent handled this
    token_count = Column(Integer, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    metadata_ = Column("metadata", JSON, default=dict)

    __table_args__ = (
        Index("ix_messages_conv_ts", "conversation_id", "timestamp"),
        Index("ix_messages_user_ts", "user_id", "timestamp"),
    )


class UserInteractionPattern(Base):
    """Tracks user interaction patterns for Quick Response suggestions."""

    __tablename__ = "user_interaction_patterns"

    id = Column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(128), nullable=False, index=True)
    intent_category = Column(String(64), nullable=False)  # e.g., 'cards', 'transactions'
    action = Column(String(128), nullable=False)  # e.g., 'check_active_cards'
    query_template = Column(Text, nullable=False)  # Template for quick response
    frequency = Column(Integer, default=1, nullable=False)
    last_used = Column(DateTime, default=datetime.utcnow, nullable=False)
    metadata_ = Column("metadata", JSON, default=dict)

    __table_args__ = (
        Index("ix_patterns_user_freq", "user_id", "frequency"),
    )


# ---------------------------------------------------------------------------
# Database Manager
# ---------------------------------------------------------------------------
class ConversationDB:
    """Manages long-term conversation storage in PostgreSQL."""

    def __init__(self, database_url: str | None = None):
        self._database_url = database_url or settings.database_url
        self._engine = create_async_engine(
            self._database_url,
            pool_size=10,
            max_overflow=20,
            pool_pre_ping=True,
            pool_recycle=300,
        )
        self._session_factory = async_sessionmaker(
            self._engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

    async def init_db(self) -> None:
        """Create all tables if they don't exist."""
        async with self._engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Database tables initialized")

    async def close(self) -> None:
        """Close the database engine."""
        await self._engine.dispose()
        logger.info("Database engine closed")

    def get_session(self) -> AsyncSession:
        """Get a new database session."""
        return self._session_factory()

    # --- Conversation Operations -----------------------------------------------

    async def create_conversation(
        self,
        user_id: str,
        session_id: str,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        """Create a new conversation record. Returns conversation_id."""
        conv_id = str(uuid.uuid4())
        async with self._session_factory() as session:
            conv = Conversation(
                id=conv_id,
                user_id=user_id,
                session_id=session_id,
                metadata_=metadata or {},
            )
            session.add(conv)
            await session.commit()
        logger.info("Conversation created: id=%s, user=%s", conv_id, user_id)
        return conv_id

    async def end_conversation(self, conversation_id: str) -> None:
        """Mark a conversation as ended."""
        async with self._session_factory() as session:
            result = await session.execute(
                select(Conversation).where(Conversation.id == conversation_id)
            )
            conv = result.scalar_one_or_none()
            if conv:
                conv.is_active = False
                conv.ended_at = datetime.utcnow()
                await session.commit()

    # --- Message Operations ----------------------------------------------------

    async def save_message(
        self,
        conversation_id: str,
        user_id: str,
        role: str,
        content: str,
        compressed_content: str | None = None,
        agent_used: str | None = None,
        token_count: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        """Save a message to the conversation history. Returns message_id."""
        msg_id = str(uuid.uuid4())
        async with self._session_factory() as session:
            msg = Message(
                id=msg_id,
                conversation_id=conversation_id,
                user_id=user_id,
                role=role,
                content=content,
                compressed_content=compressed_content,
                agent_used=agent_used,
                token_count=token_count,
                metadata_=metadata or {},
            )
            session.add(msg)
            await session.commit()
        return msg_id

    async def get_conversation_messages(
        self,
        conversation_id: str,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Retrieve messages for a conversation, ordered by timestamp."""
        async with self._session_factory() as session:
            result = await session.execute(
                select(Message)
                .where(Message.conversation_id == conversation_id)
                .order_by(Message.timestamp.asc())
                .limit(limit)
            )
            messages = result.scalars().all()
            return [
                {
                    "id": m.id,
                    "role": m.role,
                    "content": m.content,
                    "agent_used": m.agent_used,
                    "token_count": m.token_count,
                    "timestamp": m.timestamp.isoformat() if m.timestamp else None,
                }
                for m in messages
            ]

    async def get_user_conversations(
        self,
        user_id: str,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        """Get recent conversations for a user."""
        async with self._session_factory() as session:
            result = await session.execute(
                select(Conversation)
                .where(Conversation.user_id == user_id)
                .order_by(desc(Conversation.started_at))
                .limit(limit)
            )
            convs = result.scalars().all()
            return [
                {
                    "id": c.id,
                    "session_id": c.session_id,
                    "started_at": c.started_at.isoformat() if c.started_at else None,
                    "ended_at": c.ended_at.isoformat() if c.ended_at else None,
                    "is_active": c.is_active,
                }
                for c in convs
            ]

    # --- Interaction Pattern Operations ----------------------------------------

    async def record_interaction(
        self,
        user_id: str,
        intent_category: str,
        action: str,
        query_template: str,
    ) -> None:
        """Record or update a user interaction pattern."""
        async with self._session_factory() as session:
            # Check if pattern exists
            result = await session.execute(
                select(UserInteractionPattern).where(
                    UserInteractionPattern.user_id == user_id,
                    UserInteractionPattern.action == action,
                )
            )
            pattern = result.scalar_one_or_none()
            if pattern:
                pattern.frequency += 1
                pattern.last_used = datetime.utcnow()
            else:
                pattern = UserInteractionPattern(
                    user_id=user_id,
                    intent_category=intent_category,
                    action=action,
                    query_template=query_template,
                )
                session.add(pattern)
            await session.commit()

    async def get_quick_responses(
        self,
        user_id: str,
        count: int | None = None,
    ) -> list[dict[str, Any]]:
        """Get top Quick Response suggestions based on user's interaction history.

        Returns the most frequent interactions as suggested quick responses.
        """
        limit = count or settings.quick_response_count
        async with self._session_factory() as session:
            result = await session.execute(
                select(UserInteractionPattern)
                .where(UserInteractionPattern.user_id == user_id)
                .order_by(
                    desc(UserInteractionPattern.frequency),
                    desc(UserInteractionPattern.last_used),
                )
                .limit(limit)
            )
            patterns = result.scalars().all()

            if not patterns:
                # Return default suggestions for new users
                return _default_quick_responses()

            return [
                {
                    "label": p.action.replace("_", " ").title(),
                    "query": p.query_template,
                    "category": p.intent_category,
                    "frequency": p.frequency,
                }
                for p in patterns
            ]

    async def health_check(self) -> bool:
        """Check if the database is reachable."""
        try:
            async with self._session_factory() as session:
                await session.execute(select(func.now()))
            return True
        except Exception:
            logger.exception("Database health check failed")
            return False


def _default_quick_responses() -> list[dict[str, Any]]:
    """Return default quick response suggestions for new users."""
    return [
        {
            "label": "View Active Cards",
            "query": "Show me my active cards",
            "category": "cards",
            "frequency": 0,
        },
        {
            "label": "Recent Transactions",
            "query": "Show my recent transactions",
            "category": "transactions",
            "frequency": 0,
        },
        {
            "label": "Apply for Credit Card",
            "query": "I want to apply for a new credit card",
            "category": "cards",
            "frequency": 0,
        },
        {
            "label": "Transaction Summary",
            "query": "Give me a summary of my transactions",
            "category": "transactions",
            "frequency": 0,
        },
        {
            "label": "Card Dispatch Status",
            "query": "What is the dispatch status of my card application?",
            "category": "cards",
            "frequency": 0,
        },
    ]
