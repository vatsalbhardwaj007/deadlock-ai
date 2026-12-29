import React from 'react';
import { ArrowUpRight, BookOpen, Compass, ShieldCheck, Sparkles } from 'lucide-react';
import { APP_NAME, APP_TAGLINE, DOCUMENT_TITLE, SUGGESTED_QUESTIONS } from '../config/constants';
import type { ChapterInfo } from '../types/chat';
import { BrandLogo } from './BrandLogo';

interface WelcomeScreenProps {
  onSelectQuestion: (question: string) => void;
  totalChapters: number;
  totalPages: number;
  chunkCount: number;
  activeChapter: ChapterInfo | null;
  onOpenExplorer: () => void;
  disabled?: boolean;
}

export const WelcomeScreen: React.FC<WelcomeScreenProps> = ({
  onSelectQuestion,
  totalChapters,
  totalPages,
  chunkCount,
  activeChapter,
  onOpenExplorer,
  disabled = false,
}) => {
  return (
    <div className="relative flex flex-col items-center justify-center min-h-full px-4 py-10 sm:py-14">
      <div className="subtle-grid pointer-events-none absolute inset-0" aria-hidden="true" />

      <div className="relative z-10 w-full max-w-2xl flex flex-col items-center text-center animate-fade-up">
        <BrandLogo size="lg" className="mb-6" />

        <div className="inline-flex items-center gap-2 rounded-full border border-sky-400/20 bg-sky-500/[0.08] px-3 py-1 text-[11px] font-medium text-sky-300 mb-4">
          <Sparkles className="w-3 h-3" />
          <span>Grounded RAG · {DOCUMENT_TITLE}</span>
        </div>

        <h1 className="text-3xl sm:text-5xl font-bold tracking-[-0.03em] text-white mb-2.5">
          {APP_NAME}
        </h1>
        <p className="text-base sm:text-lg font-medium bg-gradient-to-r from-sky-300 via-slate-200 to-indigo-300 bg-clip-text text-transparent mb-4">
          {APP_TAGLINE}
        </p>

        <p className="max-w-lg text-sm sm:text-[15px] leading-relaxed text-slate-400 mb-7">
          Ask anything about the characters, conspiracies, chapters, and turning points of{' '}
          <span className="text-slate-200 font-medium">{DOCUMENT_TITLE}</span>. Every answer is
          retrieved directly from the text with verifiable chapter and page citations.
        </p>

        {/* Grounding stats strip */}
        <div className="flex flex-wrap items-center justify-center gap-2.5 mb-9 text-xs text-slate-400">
          <div className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.08] bg-white/[0.025] px-3 py-1.5">
            <BookOpen className="w-3.5 h-3.5 text-sky-400" />
            <span>
              {totalChapters > 0 ? `${totalChapters} Chapters` : 'Indexing…'}
              {totalPages > 0 ? ` · ${totalPages} Pages` : ''}
            </span>
          </div>
          {chunkCount > 0 && (
            <div className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.08] bg-white/[0.025] px-3 py-1.5 font-mono text-[11px]">
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
              <span>{chunkCount} semantic chunks</span>
            </div>
          )}
          <button
            type="button"
            onClick={onOpenExplorer}
            className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.08] bg-white/[0.025] px-3 py-1.5 text-slate-300 hover:border-sky-400/35 hover:bg-sky-500/10 hover:text-sky-200 transition-colors cursor-pointer"
          >
            <Compass className="w-3.5 h-3.5 text-indigo-400" />
            <span>{activeChapter ? activeChapter.display_title : 'Explore Chapters'}</span>
          </button>
        </div>

        {/* Suggested questions */}
        <div className="w-full">
          <div className="flex items-center justify-center gap-2 text-[11px] font-medium uppercase tracking-[0.12em] text-slate-500 mb-3.5">
            <span>Suggested Questions</span>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-left">
            {SUGGESTED_QUESTIONS.map((question, idx) => (
              <button
                key={question}
                type="button"
                disabled={disabled}
                onClick={() => onSelectQuestion(question)}
                className={`group flex items-start justify-between gap-3 rounded-xl border border-white/[0.08] bg-[#10121B]/80 px-4 py-3.5 text-sm text-slate-200 transition-all duration-150 hover:border-sky-400/35 hover:bg-[#141826] hover:-translate-y-[1px] cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed ${
                  idx === SUGGESTED_QUESTIONS.length - 1 ? 'sm:col-span-2' : ''
                }`}
              >
                <span className="leading-snug">{question}</span>
                <ArrowUpRight className="w-4 h-4 text-slate-500 shrink-0 mt-0.5 transition-transform duration-150 group-hover:text-sky-400 group-hover:translate-x-0.5 group-hover:-translate-y-0.5" />
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
