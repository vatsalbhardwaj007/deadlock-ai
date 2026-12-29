import React from 'react';
import { BookOpen, Check, Compass, Layers, X } from 'lucide-react';
import type { ChapterInfo } from '../types/chat';

interface ChapterExplorerModalProps {
  isOpen: boolean;
  onClose: () => void;
  chapters: ChapterInfo[];
  selectedSection: string | null;
  onSelectSection: (sectionKey: string | null) => void;
}

export const ChapterExplorerModal: React.FC<ChapterExplorerModalProps> = ({
  isOpen,
  onClose,
  chapters,
  selectedSection,
  onSelectSection,
}) => {
  React.useEffect(() => {
    if (!isOpen) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm animate-fade-up"
      role="dialog"
      aria-modal="true"
      aria-labelledby="chapter-explorer-title"
      onClick={onClose}
    >
      <div
        className="w-full max-w-2xl max-h-[82vh] flex flex-col rounded-2xl border border-white/[0.1] bg-[#0F121B] shadow-2xl shadow-black/60 overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between px-5 py-4 border-b border-white/[0.08]">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-sky-500/15 border border-sky-400/25 flex items-center justify-center">
              <Compass className="w-4 h-4 text-sky-400" />
            </div>
            <div>
              <h2 id="chapter-explorer-title" className="text-sm font-semibold text-white">
                Chapter Explorer
              </h2>
              <p className="text-xs text-slate-400">
                Restrict semantic retrieval to a specific chapter via ChromaDB metadata filtering
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close chapter explorer"
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-white/[0.08] transition-colors cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="overflow-y-auto p-4 space-y-2.5">
          {/* All Chapters option */}
          <button
            type="button"
            onClick={() => {
              onSelectSection(null);
              onClose();
            }}
            className={`w-full flex items-center justify-between gap-3 rounded-xl border px-4 py-3 text-left transition-all cursor-pointer ${
              selectedSection === null
                ? 'border-sky-400/45 bg-sky-500/10'
                : 'border-white/[0.08] bg-white/[0.02] hover:border-white/[0.18] hover:bg-white/[0.05]'
            }`}
          >
            <div className="flex items-center gap-3">
              <Layers className={`w-4 h-4 ${selectedSection === null ? 'text-sky-400' : 'text-slate-400'}`} />
              <div>
                <div className="text-sm font-medium text-white">All Chapters</div>
                <div className="text-xs text-slate-400">
                  Search across the entire story for multi-chapter questions
                </div>
              </div>
            </div>
            {selectedSection === null && <Check className="w-4 h-4 text-sky-400 shrink-0" />}
          </button>

          {chapters.length === 0 ? (
            <div className="py-10 text-center text-sm text-slate-400">
              No chapters indexed yet. Ensure the backend is running and the PDF is ingested.
            </div>
          ) : (
            chapters.map((chapter) => {
              const isSelected = selectedSection === chapter.section_key;
              const pageLabel =
                chapter.page_numbers.length === 1
                  ? `Page ${chapter.page_numbers[0]}`
                  : `Pages ${chapter.page_numbers[0]}–${chapter.page_numbers[chapter.page_numbers.length - 1]}`;
              return (
                <button
                  key={chapter.section_key}
                  type="button"
                  onClick={() => {
                    onSelectSection(chapter.section_key);
                    onClose();
                  }}
                  className={`w-full flex flex-col gap-1.5 rounded-xl border px-4 py-3 text-left transition-all cursor-pointer ${
                    isSelected
                      ? 'border-sky-400/45 bg-sky-500/10'
                      : 'border-white/[0.08] bg-white/[0.02] hover:border-white/[0.18] hover:bg-white/[0.05]'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 w-full">
                    <div className="flex items-center gap-2 min-w-0">
                      <BookOpen className={`w-3.5 h-3.5 shrink-0 ${isSelected ? 'text-sky-400' : 'text-indigo-400'}`} />
                      <span className="text-sm font-medium text-slate-100 truncate">
                        {chapter.display_title}
                      </span>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      <span className="text-[11px] font-mono text-slate-400">{pageLabel}</span>
                      {isSelected && <Check className="w-4 h-4 text-sky-400" />}
                    </div>
                  </div>
                  <p className="text-xs text-slate-400 leading-relaxed line-clamp-2">
                    {chapter.preview}
                  </p>
                  <div className="flex items-center gap-3 text-[10px] font-mono text-slate-500 mt-0.5">
                    <span>{chapter.chunk_count} chunks</span>
                    <span>{chapter.word_count} words</span>
                  </div>
                </button>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
};
