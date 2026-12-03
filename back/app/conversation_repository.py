"""Conversation history source for the Concierge.

Loads prior visitor/Concierge/specialist turns so tour criteria can be
extracted from both the current message and earlier turns in the same
conversation.
"""
from __future__ import annotations

from typing import Any, Protocol

from sqlalchemy import text

from app.specialists.tour_planner import ConversationMessage


class ConversationRepository(Protocol):
    """Source of prior conversation messages for a given conversation_id."""

    async def list_messages(
        self, *, conversation_id: str, limit: int = 50
    ) -> tuple[ConversationMessage, ...]:
        """Return prior messages in chronological order (oldest first)."""

    async def append_message(
        self, *, conversation_id: str, message: ConversationMessage
    ) -> None:
        """Persist one message to the conversation history."""


class InMemoryConversationRepository:
    """Explicit test/demo adapter; production uses a PostgreSQL-backed reader."""

    def __init__(self, messages: dict[str, list[ConversationMessage]] | None = None) -> None:
        self._messages: dict[str, list[ConversationMessage]] = dict(messages or {})

    async def list_messages(
        self, *, conversation_id: str, limit: int = 50
    ) -> tuple[ConversationMessage, ...]:
        messages = self._messages.get(conversation_id, [])
        return tuple(messages[-limit:])

    async def append_message(
        self, *, conversation_id: str, message: ConversationMessage
    ) -> None:
        self._messages.setdefault(conversation_id, []).append(message)


class PostgresConversationRepository:
    """Load conversation messages from the PostgreSQL conversation store."""

    def __init__(self, session: Any) -> None:
        self._session = session

    async def list_messages(
        self, *, conversation_id: str, limit: int = 50
    ) -> tuple[ConversationMessage, ...]:
        result = await self._session.execute(
            text("""
                SELECT role, content, specialist, created_at
                FROM conversation_messages
                WHERE conversation_id::text = :conversation_id
                ORDER BY created_at ASC
                LIMIT :limit
            """),
            {"conversation_id": conversation_id, "limit": limit},
        )
        return tuple(
            ConversationMessage(
                role=str(row["role"]),
                content=str(row["content"]),
                specialist=str(row["specialist"]) if row["specialist"] is not None else None,
            )
            for row in result.mappings().all()
        )

    async def append_message(
        self, *, conversation_id: str, message: ConversationMessage
    ) -> None:
        await self._session.execute(
            text("""
                INSERT INTO conversation_messages (conversation_id, role, content, specialist, created_at)
                VALUES (:conversation_id, :role, :content, :specialist, now())
            """),
            {
                "conversation_id": conversation_id,
                "role": message.role,
                "content": message.content,
                "specialist": message.specialist,
            },
        )
        await self._session.commit()