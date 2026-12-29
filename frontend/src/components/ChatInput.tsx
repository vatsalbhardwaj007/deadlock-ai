import React, { useEffect, useRef } from 'react';
import { ArrowUp, BookMarked, RefreshCw, X } from 'lucide-react';
import type { ChapterInfo, ConnectionStatus } from '../types/chat';

interface ChatInputProps {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  connectionStatus: ConnectionStatus;
  onReconnect: () => void;
  isStreaming: boolean;
  activeChapter: ChapterInfo | null;
  onClearChapterFilter: () => void;
  maxLength?: number;
}

const STATUS_META: Record<
  ConnectionStatus,
  { label: string; dotClass: string; textClass: string }
> = {
  connected: {
    label: 'Live',
    dotClass: 'bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.7)]',
    textClass: 'text-emerald-400/90',
  },
  connecting: {
    label: 'Connecting…',
    dotClass: 'bg-amber-400 animate-pulse',
    textClass: 'text-amber-300/90',
  },
  reconnecting: {
    label: 'Reconnecting…',
    dotClass: 'bg-amber-400 animate-pulse',
    textClass: 'text-amber-300/90',
  },
  disconnected: {
    label: 'Offline',
    dotClass: 'bg-rose-400',
    textClass: 'text-rose-300/90',
  },
};

export const ChatInput: React.FC<ChatInputProps> = ({
  value,
  onChange,
  onSubmit,
  connectionStatus,
  onReconnect,
  isStreaming,
  activeChapter,
  onClearChapterFilter,
  maxLength = 2000,
}) => {
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 168)}px`;
  }, [value]);

  const canSend =
    value.trim().length > 0 &&
    value.length <= maxLength &&
    connectionStatus === 'connected' &&
    !isStreaming;

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      if (canSend) {
        onSubmit();
      }
    }
  };

  const statusMeta = STATUS_META[connectionStatus];
  const nearLimit = value.length > maxLength * 0.85;

  return (
    <div className="shrink-0 border-t border-white/[0.06] bg-[#090A0F]/85 backdrop-blur-xl px-3 sm:px-6 pt-3 pb-4">
      <div className="mx-auto max-w-3xl">
        <div
          className={`relative rounded-2xl border bg-[#10131D]/95 transition-all duration-150 shadow-[0_8px_30px_rgba(0,0,0,0.45)] ${
            connectionStatus === 'connected'
              ? 'border-white/[0.11] focus-within:border-sky-400/45 focus-within:shadow-[0_0_0_1px_rgba(56,189,248,0.18),0_12px_36px_rgba(0,0,0,0.5)]'
              : 'border-rose-500/25'
          }`}
        >
          {activeChapter && (
            <div className="px-3.5 pt-2.5 flex items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-sky-400/30 bg-sky-500/10 px-2.5 py-0.5 text-[11px] font-medium text-sky-200">
                <BookMarked className="w-3 h-3 text-sky-400" />
                <span>Scoped to {activeChapter.display_title}</span>
                <button
                  type="button"
                  onClick={onClearChapterFilter}
                  aria-label="Clear chapter filter"
                  className="ml-0.5 rounded-full p-0.5 hover:bg-sky-400/20 transition-colors cursor-pointer"
                >
                  <X className="w-3 h-3" />
                </button>
              </span>
            </div>
          )}

          <div className="flex items-end gap-2 px-3.5 py-2.5">
            <textarea
              ref={textareaRef}
              rows={1}
              value={value}
              onChange={(e) => onChange(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={isStreaming}
              placeholder={
                activeChapter
                  ? `Ask about ${activeChapter.display_title}…`
                  : 'Ask anything about The Digital Deadlock…'
              }
              aria-label="Message input"
              className="flex-1 resize-none bg-transparent py-1.5 text-[15px] leading-relaxed text-slate-100 placeholder:text-slate-500 focus:outline-none disabled:opacity-60 max-h-[168px]"
            />

            <button
              type="button"
              onClick={onSubmit}
              disabled={!canSend}
              aria-label="Send message"
              title="Send message (Enter)"
              className={`shrink-0 flex items-center justify-center w-9 h-9 rounded-xl transition-all duration-150 ${
                canSend
                  ? 'bg-gradient-to-br from-sky-400 to-indigo-500 text-white shadow-[0_0_20px_-4px_rgba(56,189,248,0.65)] hover:brightness-110 cursor-pointer'
                  : 'bg-white/[0.06] text-slate-500 cursor-not-allowed'
              }`}
            >
              <ArrowUp className="w-4 h-4 stroke-[2.4]" />
            </button>
          </div>
        </div>

        <div className="mt-2 px-1 flex items-center justify-between gap-2 text-[11px] text-slate-500">
          <div className="flex items-center gap-2.5">
            <span className={`inline-flex items-center gap-1.5 font-medium ${statusMeta.textClass}`}>
              <span className={`w-1.5 h-1.5 rounded-full ${statusMeta.dotClass}`} />
              <span>WebSocket: {statusMeta.label}</span>
            </span>
            {connectionStatus === 'disconnected' && (
              <button
                type="button"
                onClick={onReconnect}
                className="inline-flex items-center gap-1 text-sky-400 hover:text-sky-300 transition-colors cursor-pointer"
              >
                <RefreshCw className="w-3 h-3" />
                <span>Reconnect</span>
              </button>
            )}
          </div>

          <div className="flex items-center gap-3">
            {nearLimit && (
              <span className={value.length > maxLength ? 'text-rose-400 font-mono' : 'text-amber-300 font-mono'}>
                {value.length}/{maxLength}
              </span>
            )}
            <span className="hidden sm:inline text-slate-600">
              Enter to send · Shift+Enter for newline
            </span>
          </div>
        </div>
      </div>
    </div>
  );
};
