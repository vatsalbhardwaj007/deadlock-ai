"""Tests for REST API endpoints and the /ws/chat WebSocket JSON event protocol."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.llm.groq_service import LLMServiceError
from app.main import create_app
from tests.conftest import MockStreamingLLM


def test_rest_endpoints_health_document_and_chapters(test_settings, embedder, indexed_store) -> None:
    store, chunks = indexed_store
    app = create_app(
        settings=test_settings,
        embedding_service=embedder,
        vector_store=store,
        llm_service=MockStreamingLLM(),
        skip_auto_ingest=True,
    )

    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        body = health.json()
        assert body["status"] == "ok"
        assert body["document_ready"] is True
        assert body["chunk_count"] == len(chunks)

        doc = client.get("/api/document")
        assert doc.status_code == 200
        doc_body = doc.json()
        assert doc_body["total_chapters"] == 10
        assert doc_body["total_chunks"] == len(chunks)

        chapters = client.get("/api/chapters")
        assert chapters.status_code == 200
        ch_list = chapters.json()
        assert len([c for c in ch_list if c["chapter_number"] > 0]) == 10


def test_websocket_streaming_lifecycle(test_settings, embedder, indexed_store) -> None:
    store, _ = indexed_store
    llm = MockStreamingLLM(tokens=["KC ", "betrayed ", "TechFusion."])
    app = create_app(
        settings=test_settings,
        embedding_service=embedder,
        vector_store=store,
        llm_service=llm,
        skip_auto_ingest=True,
    )

    with TestClient(app) as client:
        with client.websocket_connect("/ws/chat") as ws:
            connected = ws.receive_json()
            assert connected["type"] == "connected"
            assert connected["metadata"]["document_ready"] is True

            # Ping/pong heartbeat
            ws.send_json({"type": "ping"})
            assert ws.receive_json()["type"] == "pong"

            # Send question
            ws.send_json(
                {
                    "type": "message",
                    "conversation_id": "ws-test-1",
                    "message_id": "msg-1",
                    "content": "Why did KC betray TechFusion?",
                    "chapter_filter": 4,
                }
            )

            events = []
            while True:
                evt = ws.receive_json()
                events.append(evt)
                if evt["type"] in ("complete", "error"):
                    break

            types = [e["type"] for e in events]
            assert "status" in types
            assert "token" in types
            assert "sources" in types
            assert types[-1] == "complete"

            streamed_text = "".join(e["content"] for e in events if e["type"] == "token")
            assert streamed_text == "KC betrayed TechFusion."

            complete_evt = events[-1]
            assert complete_evt["conversation_id"] == "ws-test-1"
            assert complete_evt["message_id"] == "msg-1"
            assert all(s["chapter_number"] == 4 for s in complete_evt["sources"])

            # Clear conversation
            ws.send_json({"type": "clear_conversation", "conversation_id": "ws-test-1"})
            cleared = ws.receive_json()
            assert cleared["type"] == "cleared"


def test_websocket_validation_and_llm_error_events(test_settings, embedder, indexed_store) -> None:
    store, _ = indexed_store
    failing_llm = MockStreamingLLM(
        error=LLMServiceError("Groq authentication failed.", error_code="groq_auth_error")
    )
    app = create_app(
        settings=test_settings,
        embedding_service=embedder,
        vector_store=store,
        llm_service=failing_llm,
        skip_auto_ingest=True,
    )

    with TestClient(app) as client:
        with client.websocket_connect("/ws/chat") as ws:
            ws.receive_json()  # connected

            # Empty message validation
            ws.send_json(
                {
                    "type": "message",
                    "conversation_id": "ws-err",
                    "message_id": "msg-empty",
                    "content": "   ",
                }
            )
            err = ws.receive_json()
            assert err["type"] == "error"
            assert err["error_code"] == "empty_message"

            # Malformed JSON frame
            ws.send_text("{not valid json")
            malformed = ws.receive_json()
            assert malformed["type"] == "error"
            assert malformed["error_code"] == "invalid_payload"

            # LLM failure emits structured error event
            ws.send_json(
                {
                    "type": "message",
                    "conversation_id": "ws-err",
                    "message_id": "msg-llm-err",
                    "content": "Who is Satyam at TechFusion?",
                }
            )
            while True:
                evt = ws.receive_json()
                if evt["type"] in ("error", "complete"):
                    assert evt["type"] == "error"
                    assert evt["error_code"] == "groq_auth_error"
                    break
