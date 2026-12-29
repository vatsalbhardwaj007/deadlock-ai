import React, { useState } from 'react';
import { BookOpen, ChevronDown, ChevronUp } from 'lucide-react';
import type { SourceCitation } from '../types/chat';

interface SourceCitationsProps {
  sources: SourceCitation[];
}

export const SourceCitations: React.FC<SourceCitationsProps> = ({ sources }) => {
  const [expandedId, setExpandedId] = useState<string | null>(null);

  if (!sources || sources.length === 0) {
    return null;
  }

  return (
    <div className="mt-4 pt-3.5 border-t border-white/[0.07]" aria-label="Source citations">
      <div className="flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-[0.08em] text-slate-400 mb-2.5">
        <BookOpen className="w-3.5 h-3.5 text-sky-400" />
        <span>Sources ({sources.length})</span>
      </div>

      <div className="flex flex-wrap gap-2">
        {sources.map((src) => {
          const isOpen = expandedId === src.chunk_id;
          const matchPercent = Math.round(src.similarity_score * 100);
          return (
            <button
              key={src.chunk_id}
              type="button"
              onClick={() => setExpandedId(isOpen ? null : src.chunk_id)}
              aria-expanded={isOpen}
              className={`group inline-flex items-center gap-2 rounded-lg border px-2.5 py-1.5 text-left text-xs transition-all duration-150 cursor-pointer ${
                isOpen
                  ? 'border-sky-400/40 bg-sky-500/10 text-sky-100'
                  : 'border-white/[0.08] bg-white/[0.03] text-slate-300 hover:border-white/[0.18] hover:bg-white/[0.06]'
              }`}
            >
              <span className="font-mono text-[11px] text-sky-300/90 font-medium">
                {src.chapter_number > 0 ? `Ch ${src.chapter_number}` : 'Note'} · p.{src.page_number}
              </span>
              <span className="truncate max-w-[180px] sm:max-w-[240px] text-slate-300">
                {src.chapter_name}
              </span>
              <span className="hidden sm:inline text-[10px] font-mono text-slate-500">
                {matchPercent}%
              </span>
              {isOpen ? (
                <ChevronUp className="w-3.5 h-3.5 text-sky-300 shrink-0" />
              ) : (
                <ChevronDown className="w-3.5 h-3.5 text-slate-500 group-hover:text-slate-300 shrink-0" />
              )}
            </button>
          );
        })}
      </div>

      {expandedId && (() => {
        const active = sources.find((s) => s.chunk_id === expandedId);
        if (!active) return null;
        const pct = Math.round(active.similarity_score * 100);
        return (
          <div className="mt-2.5 rounded-xl border border-sky-400/20 bg-[#0D1018]/90 p-3.5 animate-fade-up">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
              <div className="text-xs font-medium text-sky-200">
                Source: {active.label}
              </div>
              <div className="flex items-center gap-2 text-[11px] font-mono text-slate-400">
                <span>Relevance</span>
                <div className="w-16 h-1.5 rounded-full bg-white/10 overflow-hidden">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-sky-400 to-indigo-400"
                    style={{ width: `${Math.max(8, pct)}%` }}
                  />
                </div>
                <span className="text-sky-300">{pct}%</span>
              </div>
            </div>
            <p className="text-xs leading-relaxed text-slate-300/90 italic">
              &ldquo;{active.excerpt}&rdquo;
            </p>
          </div>
        );
      })()}
    </div>
  );
};
