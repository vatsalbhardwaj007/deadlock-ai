"""Thread-safe in-memory conversation store isolated per conversation_id."""

from __future__ import annotations

import threading
from collections import OrderedDict
from typing import Dict, List, Optional, Sequence

from app.models.chat import ChatMessage, MessageRole, SourceCitation


class ConversationManager:
    """Stores bounded conversation histories keyed by conversation_id."""

    def __init__(self, max_conversations: int = 200, max_messages_per_conversation: int = 40) -> None:
        self._max_conversations = max_conversations
        self._max_messages = max_messages_per_conversation
        self._store: OrderedDict[str, List[ChatMessage]] = OrderedDict()
        self._lock = threading.Lock()

    def get_history(self, conversation_id: str) -> List[ChatMessage]:
        """Return a copy of the message history for a conversation."""
        with self._lock:
            messages = self._store.get(conversation_id)
            if not messages:
                return []
            self._store.move_to_end(conversation_id)
            return list(messages)

    def seed_if_empty(self, conversation_id: str, raw_history: Optional[Sequence[Dict[str, str]]]) -> None:
        """Seed conversation history from validated client-supplied messages if missing server-side.

        Ensures seamless continuity across server restarts while keeping unrelated
        conversations completely isolated.
        """
        if not raw_history:
            return
        with self._lock:
            if conversation_id in self._store and self._store[conversation_id]:
                return
            seeded: List[ChatMessage] = []
            for item in raw_history[-self._max_messages :]:
                role_str = str(item.get("role", "")).lower()
                content = str(item.get("content", "")).strip()
                if not content or role_str not in ("user", "assistant"):
                    continue
                seeded.append(
                    ChatMessage(
                        role=MessageRole(role_str),
                        content=content[:2000],
                    )
                )
            if seeded:
                self._store[conversation_id] = seeded
                self._evict_if_needed()

    def append_user_message(
        self,
        conversation_id: str,
        content: str,
        chapter_filter: Optional[int] = None,
        section_filter: Optional[str] = None,
    ) -> ChatMessage:
        msg = ChatMessage(
            role=MessageRole.USER,
            content=content,
            chapter_filter=chapter_filter,
            section_filter=section_filter,
        )
        self._append(conversation_id, msg)
        return msg

    def append_assistant_message(
        self,
        conversation_id: str,
        content: str,
        sources: Optional[List[SourceCitation]] = None,
        chapter_filter: Optional[int] = None,
        section_filter: Optional[str] = None,
    ) -> ChatMessage:
        msg = ChatMessage(
            role=MessageRole.ASSISTANT,
            content=content,
            sources=sources or [],
            chapter_filter=chapter_filter,
            section_filter=section_filter,
        )
        self._append(conversation_id, msg)
        return msg

    def clear_conversation(self, conversation_id: str) -> None:
        with self._lock:
            self._store.pop(conversation_id, None)

    def list_conversation_ids(self) -> List[str]:
        with self._lock:
            return list(self._store.keys())

    def _append(self, conversation_id: str, msg: ChatMessage) -> None:
        with self._lock:
            if conversation_id not in self._store:
                self._store[conversation_id] = []
            self._store[conversation_id].append(msg)
            if len(self._store[conversation_id]) > self._max_messages:
                self._store[conversation_id] = self._store[conversation_id][-self._max_messages :]
            self._store.move_to_end(conversation_id)
            self._evict_if_needed()

    def _evict_if_needed(self) -> None:
        while len(self._store) > self._max_conversations:
            self._store.popitem(last=False)
