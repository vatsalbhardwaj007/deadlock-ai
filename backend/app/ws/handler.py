"""WebSocket /ws/chat endpoint implementing the DEADLOCK AI JSON event protocol."""

from __future__ import annotations

import json
import logging
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from app.llm.groq_service import LLMServiceError
from app.models.chat import ClientChatEvent, ServerEvent, ServerEventType

router = APIRouter()
logger = logging.getLogger(__name__)


def _extract_ids(raw_text: str) -> tuple[Optional[str], Optional[str]]:
    """Best-effort extraction of conversation/message IDs from malformed payloads."""
    try:
        payload = json.loads(raw_text)
    except (TypeError, ValueError):
        return None, None
    if not isinstance(payload, dict):
        return None, None
    conv = payload.get("conversation_id")
    msg = payload.get("message_id")
    conv_id = conv.strip()[:128] if isinstance(conv, str) and conv.strip() else None
    msg_id = msg.strip()[:128] if isinstance(msg, str) and msg.strip() else None
    return conv_id, msg_id


@router.websocket("/ws/chat")
async def chat_websocket(websocket: WebSocket) -> None:
    """Handle real-time streaming RAG Q&A over WebSocket."""
    state = websocket.app.state
    settings = state.settings
    ws_manager = state.ws_manager
    rag_engine = state.rag_engine
    conversation_manager = state.conversation_manager
    vector_store = state.vector_store

    client_id = await ws_manager.connect(websocket)

    try:
        chunk_count = vector_store.count()
        # Send connection handshake event with runtime metadata
        await ws_manager.send_event(
            client_id,
            ServerEvent(
                type=ServerEventType.CONNECTED,
                content="Connected to DEADLOCK AI.",
                metadata={
                    "client_id": client_id,
                    "document_name": settings.document_name,
                    "document_ready": chunk_count > 0,
                    "chunk_count": chunk_count,
                    "groq_configured": settings.groq_configured,
                    "groq_model": settings.groq_model,
                    "max_message_length": settings.max_message_length,
                },
            ),
        )

        while True:
            raw_text = await websocket.receive_text()

            # Protect against oversized raw frames
            if len(raw_text) > settings.max_message_length * 10:
                conv_id, msg_id = _extract_ids(raw_text)
                await ws_manager.send_event(
                    client_id,
                    ServerEvent(
                        type=ServerEventType.ERROR,
                        conversation_id=conv_id,
                        message_id=msg_id,
                        error_code="payload_too_large",
                        content="Message payload exceeds the maximum allowed size.",
                    ),
                )
                continue

            try:
                event = ClientChatEvent.model_validate_json(raw_text)
            except ValidationError:
                conv_id, msg_id = _extract_ids(raw_text)
                await ws_manager.send_event(
                    client_id,
                    ServerEvent(
                        type=ServerEventType.ERROR,
                        conversation_id=conv_id,
                        message_id=msg_id,
                        error_code="invalid_payload",
                        content="Malformed chat request. Please refresh and try again.",
                    ),
                )
                continue

            if event.type == "ping":
                await ws_manager.send_event(
                    client_id,
                    ServerEvent(type=ServerEventType.PONG, content="pong"),
                )
                continue

            conversation_id = (event.conversation_id or f"conv-{client_id}").strip()[:128]
            if not conversation_id:
                conversation_id = f"conv-{client_id}"

            if event.type == "clear_conversation":
                conversation_manager.clear_conversation(conversation_id)
                await ws_manager.send_event(
                    client_id,
                    ServerEvent(
                        type=ServerEventType.CLEARED,
                        conversation_id=conversation_id,
                        content="Conversation history cleared.",
                    ),
                )
                continue

            # --- Handle "message" ---
            message_id = (event.message_id or str(uuid4())).strip()[:128] or str(uuid4())
            user_content = (event.content or "").strip()
            section_filter = event.effective_section_filter()

            if not user_content:
                await ws_manager.send_event(
                    client_id,
                    ServerEvent(
                        type=ServerEventType.ERROR,
                        conversation_id=conversation_id,
                        message_id=message_id,
                        error_code="empty_message",
                        content="Please enter a question before sending.",
                    ),
                )
                continue

            if len(user_content) > settings.max_message_length:
                await ws_manager.send_event(
                    client_id,
                    ServerEvent(
                        type=ServerEventType.ERROR,
                        conversation_id=conversation_id,
                        message_id=message_id,
                        error_code="message_too_long",
                        content=f"Your message exceeds the {settings.max_message_length}-character limit.",
                    ),
                )
                continue

            if vector_store.count() == 0:
                await ws_manager.send_event(
                    client_id,
                    ServerEvent(
                        type=ServerEventType.ERROR,
                        conversation_id=conversation_id,
                        message_id=message_id,
                        error_code="document_not_ready",
                        content=(
                            "The Digital Deadlock has not been indexed yet. "
                            "Please verify that the-digital-deadlock.pdf is available and run ingestion."
                        ),
                    ),
                )
                continue

            # Seed server memory from client history only when server has no record for this ID
            conversation_manager.seed_if_empty(conversation_id, event.history)

            try:
                async for rag_event in rag_engine.answer_stream(
                    conversation_id=conversation_id,
                    user_query=user_content,
                    chapter_filter=event.chapter_filter,
                    section_key=section_filter,
                ):
                    if rag_event.kind == "status":
                        sent = await ws_manager.send_event(
                            client_id,
                            ServerEvent(
                                type=ServerEventType.STATUS,
                                conversation_id=conversation_id,
                                message_id=message_id,
                                stage=rag_event.stage,
                                content=rag_event.content,
                            ),
                        )
                    elif rag_event.kind == "token":
                        sent = await ws_manager.send_event(
                            client_id,
                            ServerEvent(
                                type=ServerEventType.TOKEN,
                                conversation_id=conversation_id,
                                message_id=message_id,
                                content=rag_event.content,
                            ),
                        )
                    elif rag_event.kind == "sources":
                        sent = await ws_manager.send_event(
                            client_id,
                            ServerEvent(
                                type=ServerEventType.SOURCES,
                                conversation_id=conversation_id,
                                message_id=message_id,
                                sources=rag_event.sources or [],
                                metadata={
                                    "best_score": round(rag_event.best_score, 4),
                                    "insufficient_context": rag_event.insufficient_context,
                                    "chapter_filter": event.chapter_filter,
                                    "section_filter": section_filter,
                                },
                            ),
                        )
                    elif rag_event.kind == "complete":
                        sent = await ws_manager.send_event(
                            client_id,
                            ServerEvent(
                                type=ServerEventType.COMPLETE,
                                conversation_id=conversation_id,
                                message_id=message_id,
                                content=rag_event.content,
                                sources=rag_event.sources or [],
                                metadata={
                                    "best_score": round(rag_event.best_score, 4),
                                    "insufficient_context": rag_event.insufficient_context,
                                    "chapter_filter": event.chapter_filter,
                                    "section_filter": section_filter,
                                    "model": settings.groq_model,
                                },
                            ),
                        )
                    else:
                        sent = True

                    if not sent:
                        break

            except LLMServiceError as exc:
                await ws_manager.send_event(
                    client_id,
                    ServerEvent(
                        type=ServerEventType.ERROR,
                        conversation_id=conversation_id,
                        message_id=message_id,
                        error_code=exc.error_code,
                        content=str(exc),
                    ),
                )
            except Exception:
                logger.exception("Unhandled error processing WS message %s.", message_id)
                await ws_manager.send_event(
                    client_id,
                    ServerEvent(
                        type=ServerEventType.ERROR,
                        conversation_id=conversation_id,
                        message_id=message_id,
                        error_code="internal_error",
                        content="An internal error occurred while answering your question. Please try again.",
                    ),
                )

    except WebSocketDisconnect:
        pass
    except Exception:
        logger.exception("WebSocket session error for client %s.", client_id)
    finally:
        ws_manager.disconnect(client_id)
