"""Additional REST and WebSocket edge-case tests."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.models.document import IngestionState
from app.vectorstore.chroma_store import ChromaVectorStore
from tests.conftest import MockStreamingLLM


def test_websocket_oversize_invalid_and_length_errors_include_ids(
    test_settings, embedder, indexed_store
) -> None:
    store, _ = indexed_store
    app = create_app(
        settings=test_settings,
        embedding_service=embedder,
        vector_store=store,
        llm_service=MockStreamingLLM(),
        skip_auto_ingest=True,
    )

    with TestClient(app) as client:
        with client.websocket_connect("/ws/chat") as ws:
            ws.receive_json()  # connected

            too_long_text = "x" * (test_settings.max_message_length + 1)
            ws.send_json(
                {
                    "type": "message",
                    "conversation_id": "conv-len",
                    "message_id": "msg-len",
                    "content": too_long_text,
                }
            )
            err = ws.receive_json()
            assert err["type"] == "error"
            assert err["error_code"] == "message_too_long"
            assert err["conversation_id"] == "conv-len"
            assert err["message_id"] == "msg-len"

            unknown_type = {
                "type": "bogus",
                "conversation_id": "conv-bad",
                "message_id": "msg-bad",
            }
            ws.send_json(unknown_type)
            invalid = ws.receive_json()
            assert invalid["error_code"] == "invalid_payload"
            assert invalid["conversation_id"] == "conv-bad"
            assert invalid["message_id"] == "msg-bad"

            huge = "y" * (test_settings.max_message_length * 10 + 20)
            ws.send_text(
                '{"type":"message","conversation_id":"conv-huge","message_id":"msg-huge",'
                f'"content":"{huge}"}}'
            )
            oversized = ws.receive_json()
            assert oversized["error_code"] == "payload_too_large"
            assert oversized["conversation_id"] == "conv-huge"
            assert oversized["message_id"] == "msg-huge"


def test_websocket_document_not_ready(tmp_path: Path, test_settings, embedder) -> None:
    empty_store = ChromaVectorStore(
        persist_dir=tmp_path / "empty_chroma",
        collection_name="empty_collection",
    )
    app = create_app(
        settings=test_settings,
        embedding_service=embedder,
        vector_store=empty_store,
        llm_service=MockStreamingLLM(),
        skip_auto_ingest=True,
    )
    with TestClient(app) as client:
        with client.websocket_connect("/ws/chat") as ws:
            connected = ws.receive_json()
            assert connected["metadata"]["document_ready"] is False
            ws.send_json(
                {
                    "type": "message",
                    "conversation_id": "conv-empty",
                    "message_id": "msg-empty",
                    "content": "Who is Satyam?",
                }
            )
            err = ws.receive_json()
            assert err["type"] == "error"
            assert err["error_code"] == "document_not_ready"


def test_rest_ingestion_status_and_conversation_delete(
    test_settings, embedder, indexed_store
) -> None:
    store, _ = indexed_store
    app = create_app(
        settings=test_settings,
        embedding_service=embedder,
        vector_store=store,
        llm_service=MockStreamingLLM(),
        skip_auto_ingest=True,
    )
    with TestClient(app) as client:
        status = client.get("/api/ingest/status")
        assert status.status_code == 200
        assert status.json()["state"] in {"idle", "ready"}

        ingest = client.post("/api/ingest", json={"force_rebuild": False})
        assert ingest.status_code == 200
        body = ingest.json()
        assert body["state"] == IngestionState.READY.value
        assert body["total_chunks"] > 0

        deleted = client.delete("/api/conversations/conv-test")
        assert deleted.status_code == 200
        assert deleted.json()["conversation_id"] == "conv-test"

        invalid = client.delete("/api/conversations/%20%20")
        assert invalid.status_code == 400
