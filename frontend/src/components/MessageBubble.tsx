import React from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { AlertCircle, BookMarked, Check, Copy } from 'lucide-react';
import type { ChatMessage } from '../types/chat';
import { BrandLogo } from './BrandLogo';
import { SourceCitations } from './SourceCitations';
import { TypingIndicator } from './TypingIndicator';

interface MessageBubbleProps {
  message: ChatMessage;
  statusMessage?: string;
}

export const MessageBubble: React.FC<MessageBubbleProps> = ({ message, statusMessage }) => {
  const [copied, setCopied] = React.useState(false);

  const sectionBadge = (() => {
    if (message.sectionFilter) {
      if (message.sectionFilter.startsWith('chapter:')) {
        return `Chapter ${message.sectionFilter.split(':', 2)[1]}`;
      }
      if (message.sectionFilter === 'title_page') return 'Title Page';
      if (message.sectionFilter === 'epilogue') return 'Epilogue';
      return message.sectionFilter.replace(/[:_]/g, ' ');
    }
    if (message.chapterFilter !== null && message.chapterFilter !== undefined) {
      return message.chapterFilter > 0 ? `Chapter ${message.chapterFilter}` : 'Epilogue / Title';
    }
    return null;
  })();

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(message.content);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      // Clipboard unavailable
    }
  };

  if (message.role === 'user') {
    return (
      <div className="flex justify-end animate-fade-up">
        <div className="max-w-[85%] sm:max-w-[75%] flex flex-col items-end gap-1.5">
          {sectionBadge && (
            <span className="inline-flex items-center gap-1 text-[10px] font-mono uppercase tracking-wider text-sky-300/80 px-2 py-0.5 rounded-full border border-sky-400/20 bg-sky-500/10">
              <BookMarked className="w-3 h-3" />
              {sectionBadge}
            </span>
          )}
          <div className="rounded-2xl rounded-br-sm bg-gradient-to-br from-[#1C2233] to-[#151A28] border border-white/[0.1] px-4 py-3 text-[15px] leading-relaxed text-slate-100 shadow-lg shadow-black/20">
            <p className="whitespace-pre-wrap break-words">{message.content}</p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="flex items-start gap-3.5 animate-fade-up group">
      <BrandLogo size="sm" className="mt-0.5" />

      <div className="flex-1 min-w-0">
        <div className="flex items-center justify-between gap-2 mb-1.5">
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold tracking-wide text-slate-200">
              DEADLOCK AI
            </span>
            {message.insufficientContext && !message.isStreaming && (
              <span className="text-[10px] font-mono uppercase tracking-wider px-2 py-0.5 rounded-full border border-amber-400/25 bg-amber-500/10 text-amber-300">
                {message.sectionFilter ? 'Not in section' : 'Not in story'}
              </span>
            )}
          </div>
          {!message.isStreaming && !message.isError && message.content && (
            <button
              type="button"
              onClick={handleCopy}
              title="Copy response"
              aria-label="Copy response"
              className="opacity-0 group-hover:opacity-100 focus:opacity-100 transition-opacity inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] text-slate-400 hover:text-slate-200 hover:bg-white/[0.06] cursor-pointer"
            >
              {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
              <span>{copied ? 'Copied' : 'Copy'}</span>
            </button>
          )}
        </div>

        {message.isError ? (
          <div
            className="rounded-xl border border-rose-500/30 bg-rose-500/[0.08] px-4 py-3 text-sm text-rose-200 flex items-start gap-2.5"
            role="alert"
          >
            <AlertCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
            <div className="space-y-1">
              <p className="leading-relaxed">{message.content}</p>
              {message.errorCode && (
                <p className="text-[11px] font-mono text-rose-300/70">code: {message.errorCode}</p>
              )}
            </div>
          </div>
        ) : message.isStreaming && !message.content ? (
          <div className="py-1">
            <TypingIndicator label={statusMessage || 'Searching The Digital Deadlock…'} />
          </div>
        ) : (
          <div className="rounded-2xl rounded-tl-sm border border-white/[0.06] bg-white/[0.02] px-4 sm:px-5 py-4">
            <div className="prose-deadlock break-words">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{message.content}</ReactMarkdown>
              {message.isStreaming && <span className="streaming-cursor" aria-hidden="true" />}
            </div>

            {!message.isStreaming && message.sources && message.sources.length > 0 && (
              <SourceCitations sources={message.sources} />
            )}
          </div>
        )}
      </div>
    </div>
  );
};
