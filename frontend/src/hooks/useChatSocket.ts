import { useCallback, useEffect, useRef, useState } from 'react';
import { DeadlockWebSocketClient } from '../services/wsClient';
import type { ChatMessage, ConnectionStatus, ServerEvent, SourceCitation } from '../types/chat';

interface UseChatSocketOptions {
  onToken: (conversationId: string, messageId: string, token: string) => void;
  onSources: (
    conversationId: string,
    messageId: string,
    sources: SourceCitation[],
    metadata?: Record<string, unknown> | null
  ) => void;
  onComplete: (
    conversationId: string,
    messageId: string,
    content: string,
    sources: SourceCitation[],
    metadata?: Record<string, unknown> | null
  ) => void;
  onError: (conversationId: string, messageId: string, message: string, errorCode?: string) => void;
}

export function useChatSocket(options: UseChatSocketOptions) {
  const clientRef = useRef<DeadlockWebSocketClient | null>(null);
  const optionsRef = useRef(options);
  optionsRef.current = options;
  const activeTargetRef = useRef<{ conversationId: string; messageId: string } | null>(null);

  const [status, setStatus] = useState<ConnectionStatus>('connecting');
  const [statusMessage, setStatusMessage] = useState<string>('');
  const [statusStage, setStatusStage] = useState<string>('');
  const [activeMessageId, setActiveMessageId] = useState<string | null>(null);
  const [groqConfigured, setGroqConfigured] = useState<boolean>(true);
  const [groqModel, setGroqModel] = useState<string>('');
  const [documentReady, setDocumentReady] = useState<boolean>(true);
  const [chunkCount, setChunkCount] = useState<number>(0);
  const [maxMessageLength, setMaxMessageLength] = useState<number>(2000);

  useEffect(() => {
    const client = new DeadlockWebSocketClient();
    clientRef.current = client;

    const unsubStatus = client.onStatus((next) => {
      setStatus(next);
      if (next !== 'connected') {
        setStatusMessage('');
        setStatusStage('');
        setActiveMessageId(null);
        const active = activeTargetRef.current;
        activeTargetRef.current = null;
        if (active) {
          optionsRef.current.onError(
            active.conversationId,
            active.messageId,
            'The connection to the server was interrupted. Please retry your question.',
            'ws_disconnected'
          );
        }
      }
    });

    const unsubEvent = client.onEvent((event: ServerEvent) => {
      if (event.type === 'connected' && event.metadata) {
        if (typeof event.metadata.groq_configured === 'boolean') {
          setGroqConfigured(event.metadata.groq_configured);
        }
        if (typeof event.metadata.groq_model === 'string') {
          setGroqModel(event.metadata.groq_model);
        }
        if (typeof event.metadata.document_ready === 'boolean') {
          setDocumentReady(event.metadata.document_ready);
        }
        if (typeof event.metadata.chunk_count === 'number') {
          setChunkCount(event.metadata.chunk_count);
        }
        if (typeof event.metadata.max_message_length === 'number') {
          setMaxMessageLength(event.metadata.max_message_length);
        }
        return;
      }

      if (event.type === 'status') {
        setStatusMessage(event.content ?? 'Thinking…');
        setStatusStage(event.stage ?? '');
        return;
      }

      const convId = event.conversation_id ?? '';
      const msgId = event.message_id ?? '';

      if (event.type === 'token' && convId && msgId) {
        setStatusMessage('');
        setStatusStage('');
        optionsRef.current.onToken(convId, msgId, event.content ?? '');
        return;
      }

      if (event.type === 'sources' && convId && msgId) {
        optionsRef.current.onSources(convId, msgId, event.sources ?? [], event.metadata);
        return;
      }

      if (event.type === 'complete' && convId && msgId) {
        setStatusMessage('');
        setStatusStage('');
        setActiveMessageId(null);
        activeTargetRef.current = null;
        optionsRef.current.onComplete(
          convId,
          msgId,
          event.content ?? '',
          event.sources ?? [],
          event.metadata
        );
        return;
      }

      if (event.type === 'error') {
        setStatusMessage('');
        setStatusStage('');
        const active = activeTargetRef.current;
        const errorConvId = convId || active?.conversationId;
        const errorMsgId = msgId || active?.messageId;
        setActiveMessageId(null);
        activeTargetRef.current = null;
        if (errorConvId && errorMsgId) {
          optionsRef.current.onError(
            errorConvId,
            errorMsgId,
            event.content ?? 'Something went wrong. Please try again.',
            event.error_code ?? undefined
          );
        }
      }
    });

    client.connect();

    return () => {
      unsubStatus();
      unsubEvent();
      client.disconnect();
      clientRef.current = null;
    };
  }, []);

  const sendMessage = useCallback(
    (
      conversationId: string,
      messageId: string,
      content: string,
      sectionFilter: string | null,
      history: ChatMessage[]
    ): boolean => {
      const client = clientRef.current;
      if (!client) return false;

      const compactHistory = history
        .filter((m) => !m.isError && m.content.trim().length > 0)
        .slice(-12)
        .map((m) => ({ role: m.role, content: m.content }));

      const sent = client.send({
        type: 'message',
        conversation_id: conversationId,
        message_id: messageId,
        content,
        section_filter: sectionFilter,
        history: compactHistory,
      });

      if (sent) {
        activeTargetRef.current = { conversationId, messageId };
        setActiveMessageId(messageId);
        setStatusMessage('Searching The Digital Deadlock…');
        setStatusStage('retrieving');
      }
      return sent;
    },
    []
  );

  const clearServerConversation = useCallback((conversationId: string) => {
    clientRef.current?.send({
      type: 'clear_conversation',
      conversation_id: conversationId,
    });
  }, []);

  const reconnect = useCallback(() => {
    clientRef.current?.reconnect();
  }, []);

  return {
    status,
    statusMessage,
    statusStage,
    isStreaming: activeMessageId !== null,
    activeMessageId,
    groqConfigured,
    groqModel,
    documentReady,
    chunkCount,
    maxMessageLength,
    sendMessage,
    clearServerConversation,
    reconnect,
  };
}
