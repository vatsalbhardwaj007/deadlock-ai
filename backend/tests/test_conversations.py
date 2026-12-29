"""Tests for in-memory conversation history limits and lifecycle."""

from __future__ import annotations

from app.conversations.manager import ConversationManager


def test_message_limit_and_clear() -> None:
    manager = ConversationManager(max_messages_per_conversation=3)
    manager.append_user_message("c1", "one")
    manager.append_assistant_message("c1", "two")
    manager.append_user_message("c1", "three")
    manager.append_assistant_message("c1", "four")

    history = manager.get_history("c1")
    assert [m.content for m in history] == ["two", "three", "four"]

    manager.clear_conversation("c1")
    assert manager.get_history("c1") == []


def test_conversation_lru_eviction() -> None:
    manager = ConversationManager(max_conversations=2)
    manager.append_user_message("c1", "one")
    manager.append_user_message("c2", "two")
    manager.get_history("c1")  # touch c1
    manager.append_user_message("c3", "three")

    assert manager.list_conversation_ids() == ["c1", "c3"]
    assert manager.get_history("c2") == []


def test_seed_if_empty_does_not_overwrite_existing_history() -> None:
    manager = ConversationManager()
    manager.append_user_message("c1", "server message")
    manager.seed_if_empty("c1", [{"role": "user", "content": "client message"}])
    assert [m.content for m in manager.get_history("c1")] == ["server message"]

    manager.seed_if_empty("c2", [{"role": "user", "content": "seed"}, {"role": "bad", "content": "x"}])
    assert [m.content for m in manager.get_history("c2")] == ["seed"]
