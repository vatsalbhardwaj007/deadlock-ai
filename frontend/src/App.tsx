import { useCallback, useEffect, useRef, useState } from 'react';
import { AlertTriangle, BookMarked, Menu, Sparkles, X } from 'lucide-react';
import { ChapterExplorerModal } from './components/ChapterExplorerModal';
import { ChatInput } from './components/ChatInput';
import { InfoModal } from './components/InfoModal';
import { MessageBubble } from './components/MessageBubble';
import { Sidebar } from './components/Sidebar';
import { WelcomeScreen } from './components/WelcomeScreen';
import { APP_NAME, DOCUMENT_TITLE } from './config/constants';
import { useChatSocket } from './hooks/useChatSocket';
import { useConversations } from './hooks/useConversations';
import { deleteServerConversation, fetchDocumentInfo, fetchHealth } from './services/api';
import type { ChatMessage, DocumentInfo, HealthInfo, SourceCitation } from './types/chat';

function makeMessageId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return `msg-${crypto.randomUUID()}`;
  }
  return `msg-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

export default function App() {
  const {
    conversations,
    activeConversation,
    activeId,
    startNewConversation,
    selectConversation,
    deleteConversation,
    clearConversationMessages,
    setConversationSectionFilter,
    appendMessage,
    updateMessage,
  } = useConversations();

  const [inputValue, setInputValue] = useState('');
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [explorerOpen, setExplorerOpen] = useState(false);
  const [infoModalMode, setInfoModalMode] = useState<'about' | 'document' | null>(null);
  const [documentInfo, setDocumentInfo] = useState<DocumentInfo | null>(null);
  const [healthInfo, setHealthInfo] = useState<HealthInfo | null>(null);
  const [backendError, setBackendError] = useState<string | null>(null);

  const messagesEndRef = useRef<HTMLDivElement | null>(null);

  const loadMetadata = useCallback(async () => {
    try {
      const [health, doc] = await Promise.all([fetchHealth(), fetchDocumentInfo()]);
      setHealthInfo(health);
      setDocumentInfo(doc);
      setBackendError(null);
    } catch {
      setBackendError('Backend API is unreachable. Start the FastAPI server to begin chatting.');
    }
  }, []);

  useEffect(() => {
    void loadMetadata();
  }, [loadMetadata]);

  const handleToken = useCallback(
    (conversationId: string, messageId: string, token: string) => {
      updateMessage(conversationId, messageId, (msg) => ({
        ...msg,
        content: msg.content + token,
        isStreaming: true,
      }));
    },
    [updateMessage]
  );

  const handleSources = useCallback(
    (
      conversationId: string,
      messageId: string,
      sources: SourceCitation[],
      metadata?: Record<string, unknown> | null
    ) => {
      updateMessage(conversationId, messageId, (msg) => ({
        ...msg,
        sources,
        insufficientContext: Boolean(metadata?.insufficient_context),
        bestScore: typeof metadata?.best_score === 'number' ? metadata.best_score : msg.bestScore,
      }));
    },
    [updateMessage]
  );

  const handleComplete = useCallback(
    (
      conversationId: string,
      messageId: string,
      content: string,
      sources: SourceCitation[],
      metadata?: Record<string, unknown> | null
    ) => {
      updateMessage(conversationId, messageId, (msg) => ({
        ...msg,
        content: content || msg.content,
        sources: sources.length > 0 ? sources : msg.sources,
        isStreaming: false,
        insufficientContext: Boolean(metadata?.insufficient_context),
        bestScore: typeof metadata?.best_score === 'number' ? metadata.best_score : msg.bestScore,
      }));
    },
    [updateMessage]
  );

  const handleError = useCallback(
    (conversationId: string, messageId: string, message: string, errorCode?: string) => {
      updateMessage(conversationId, messageId, (msg) => ({
        ...msg,
        content: message,
        isStreaming: false,
        isError: true,
        errorCode,
      }));
    },
    [updateMessage]
  );

  const {
    status: connectionStatus,
    statusMessage,
    isStreaming,
    groqConfigured,
    documentReady,
    chunkCount,
    maxMessageLength,
    sendMessage,
    clearServerConversation,
    reconnect,
  } = useChatSocket({
    onToken: handleToken,
    onSources: handleSources,
    onComplete: handleComplete,
    onError: handleError,
  });

  // Auto-scroll smoothly as tokens stream in
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [activeConversation.messages.length, activeConversation.messages[activeConversation.messages.length - 1]?.content]);

  const chapters = documentInfo?.chapters ?? [];
  const activeChapter =
    activeConversation.sectionFilter !== null
      ? chapters.find((c) => c.section_key === activeConversation.sectionFilter) ?? null
      : null;

  const submitPrompt = useCallback(
    (rawText: string) => {
      const content = rawText.trim();
      if (!content || isStreaming) return;

      const userMsg: ChatMessage = {
        id: makeMessageId(),
        role: 'user',
        content,
        timestamp: new Date().toISOString(),
        sectionFilter: activeConversation.sectionFilter,
      };
      const assistantMsgId = makeMessageId();
      const assistantPlaceholder: ChatMessage = {
        id: assistantMsgId,
        role: 'assistant',
        content: '',
        timestamp: new Date().toISOString(),
        isStreaming: true,
      };

      const historySnapshot = activeConversation.messages;
      appendMessage(activeId, userMsg);
      appendMessage(activeId, assistantPlaceholder);
      setInputValue('');

      const sent = sendMessage(
        activeId,
        assistantMsgId,
        content,
        activeConversation.sectionFilter,
        historySnapshot
      );

      if (!sent) {
        handleError(
          activeId,
          assistantMsgId,
          'WebSocket is disconnected. Please wait for reconnection or click Reconnect and try again.',
          'ws_disconnected'
        );
      }
    },
    [
      activeConversation.sectionFilter,
      activeConversation.messages,
      activeId,
      appendMessage,
      handleError,
      isStreaming,
      sendMessage,
    ]
  );

  const handleClearCurrent = useCallback(() => {
    clearConversationMessages(activeId);
    clearServerConversation(activeId);
    void deleteServerConversation(activeId).catch(() => undefined);
  }, [activeId, clearConversationMessages, clearServerConversation]);

  const handleDeleteConversation = useCallback(
    (id: string) => {
      deleteConversation(id);
      clearServerConversation(id);
      void deleteServerConversation(id).catch(() => undefined);
    },
    [clearServerConversation, deleteConversation]
  );

  const effectiveChunks = chunkCount || documentInfo?.total_chunks || 0;
  const showGroqWarning = connectionStatus === 'connected' && !groqConfigured;
  const showDocWarning = connectionStatus === 'connected' && !documentReady && effectiveChunks === 0;

  return (
    <div className="h-screen w-screen flex overflow-hidden bg-[#090A0F] text-[#ECEEF4]">
      <Sidebar
        isOpen={sidebarOpen}
        onCloseMobile={() => setSidebarOpen(false)}
        conversations={conversations}
        activeId={activeId}
        onNewChat={() => startNewConversation(null)}
        onSelectConversation={selectConversation}
        onDeleteConversation={handleDeleteConversation}
        onClearCurrent={handleClearCurrent}
        onOpenExplorer={() => setExplorerOpen(true)}
        onOpenDocumentInfo={() => {
          void loadMetadata();
          setInfoModalMode('document');
        }}
        onOpenAbout={() => setInfoModalMode('about')}
        activeChapter={activeChapter}
        hasMessages={activeConversation.messages.length > 0}
      />

      <div className="relative flex-1 flex flex-col min-w-0 h-full">
        {/* Ambient gradient glow */}
        <div className="ambient-glow pointer-events-none absolute inset-0" aria-hidden="true" />

        {/* Header */}
        <header className="relative z-10 h-14 shrink-0 flex items-center justify-between gap-3 px-3 sm:px-6 border-b border-white/[0.06] bg-[#090A0F]/70 backdrop-blur-xl">
          <div className="flex items-center gap-2.5 min-w-0">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open sidebar"
              className="lg:hidden p-2 rounded-lg text-slate-300 hover:bg-white/[0.07] transition-colors cursor-pointer"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <span className="text-sm font-semibold text-white truncate">
                  {activeConversation.messages.length > 0 ? activeConversation.title : APP_NAME}
                </span>
                <span className="hidden sm:inline-flex items-center gap-1 rounded-full border border-white/[0.08] bg-white/[0.03] px-2 py-0.5 text-[10px] font-mono text-slate-400">
                  <Sparkles className="w-2.5 h-2.5 text-sky-400" />
                  {DOCUMENT_TITLE}
                </span>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {activeChapter && (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-sky-400/30 bg-sky-500/10 px-2.5 py-1 text-[11px] font-medium text-sky-200 max-w-[200px]">
                <BookMarked className="w-3 h-3 shrink-0 text-sky-400" />
                <span className="truncate">{activeChapter.display_title}</span>
                <button
                  type="button"
                  onClick={() => setConversationSectionFilter(activeId, null)}
                  aria-label="Remove chapter filter"
                  className="hover:text-white cursor-pointer"
                >
                  <X className="w-3 h-3" />
                </button>
              </span>
            )}
          </div>
        </header>

        {/* System Notices */}
        {(backendError || showGroqWarning || showDocWarning) && (
          <div className="relative z-10 px-3 sm:px-6 pt-3 space-y-2">
            {backendError && (
              <div className="mx-auto max-w-3xl flex items-center gap-2.5 rounded-xl border border-rose-500/30 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-200">
                <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0" />
                <span>{backendError}</span>
              </div>
            )}
            {showDocWarning && (
              <div className="mx-auto max-w-3xl flex items-center gap-2.5 rounded-xl border border-amber-500/30 bg-amber-500/10 px-3.5 py-2.5 text-xs text-amber-200">
                <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" />
                <span>
                  The document vector index is empty. Open Document Information to rebuild the index
                  from <code className="font-mono">the-digital-deadlock.pdf</code>.
                </span>
              </div>
            )}
            {showGroqWarning && (
              <div className="mx-auto max-w-3xl flex items-center gap-2.5 rounded-xl border border-amber-500/30 bg-amber-500/10 px-3.5 py-2.5 text-xs text-amber-200">
                <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" />
                <span>
                  <strong>GROQ_API_KEY</strong> is not configured in <code className="font-mono">.env</code>.
                  Copy <code className="font-mono">.env.example</code> to <code className="font-mono">.env</code>{' '}
                  and add your Groq key to generate answers. Retrieval &amp; Chapter Explorer remain active.
                </span>
              </div>
            )}
          </div>
        )}

        {/* Chat Stage */}
        <main className="relative z-10 flex-1 overflow-y-auto">
          {activeConversation.messages.length === 0 ? (
            <WelcomeScreen
              onSelectQuestion={(q) => submitPrompt(q)}
              totalChapters={documentInfo?.total_chapters ?? 0}
              totalPages={documentInfo?.total_pages ?? 0}
              chunkCount={effectiveChunks}
              activeChapter={activeChapter}
              onOpenExplorer={() => setExplorerOpen(true)}
              disabled={isStreaming}
            />
          ) : (
            <div className="mx-auto max-w-3xl px-3 sm:px-6 py-6 sm:py-8 space-y-6">
              {activeConversation.messages.map((msg) => (
                <MessageBubble
                  key={msg.id}
                  message={msg}
                  statusMessage={msg.isStreaming ? statusMessage : undefined}
                />
              ))}
              <div ref={messagesEndRef} className="h-2" />
            </div>
          )}
        </main>

        {/* Composer */}
        <div className="relative z-10">
          <ChatInput
            value={inputValue}
            onChange={setInputValue}
            onSubmit={() => submitPrompt(inputValue)}
            connectionStatus={connectionStatus}
            onReconnect={reconnect}
            isStreaming={isStreaming}
            activeChapter={activeChapter}
            onClearChapterFilter={() => setConversationSectionFilter(activeId, null)}
            maxLength={maxMessageLength}
          />
        </div>
      </div>

      <ChapterExplorerModal
        isOpen={explorerOpen}
        onClose={() => setExplorerOpen(false)}
        chapters={chapters}
        selectedSection={activeConversation.sectionFilter}
        onSelectSection={(sectionKey) => setConversationSectionFilter(activeId, sectionKey)}
      />

      <InfoModal
        mode={infoModalMode}
        onClose={() => setInfoModalMode(null)}
        documentInfo={documentInfo}
        healthInfo={healthInfo}
        onRefreshData={loadMetadata}
      />
    </div>
  );
}
