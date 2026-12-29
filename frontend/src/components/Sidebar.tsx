import React from 'react';
import {
  Compass,
  Eraser,
  FileText,
  Info,
  MessageSquare,
  Plus,
  Trash2,
  X,
} from 'lucide-react';
import { APP_NAME, APP_TAGLINE } from '../config/constants';
import type { ChapterInfo, Conversation } from '../types/chat';
import { BrandLogo } from './BrandLogo';

interface SidebarProps {
  isOpen: boolean;
  onCloseMobile: () => void;
  conversations: Conversation[];
  activeId: string;
  onNewChat: () => void;
  onSelectConversation: (id: string) => void;
  onDeleteConversation: (id: string) => void;
  onClearCurrent: () => void;
  onOpenExplorer: () => void;
  onOpenDocumentInfo: () => void;
  onOpenAbout: () => void;
  activeChapter: ChapterInfo | null;
  hasMessages: boolean;
}

export const Sidebar: React.FC<SidebarProps> = ({
  isOpen,
  onCloseMobile,
  conversations,
  activeId,
  onNewChat,
  onSelectConversation,
  onDeleteConversation,
  onClearCurrent,
  onOpenExplorer,
  onOpenDocumentInfo,
  onOpenAbout,
  activeChapter,
  hasMessages,
}) => {
  return (
    <>
      {/* Mobile backdrop */}
      {isOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/60 backdrop-blur-xs lg:hidden"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 w-[280px] shrink-0 flex flex-col border-r border-white/[0.07] bg-[#0B0D14]/95 backdrop-blur-xl transition-transform duration-200 ease-out lg:static lg:translate-x-0 ${
          isOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
        aria-label="Sidebar navigation"
      >
        {/* Branding */}
        <div className="flex items-center justify-between px-4 py-4 border-b border-white/[0.06]">
          <div className="flex items-center gap-3 min-w-0">
            <BrandLogo size="md" />
            <div className="min-w-0">
              <div className="text-sm font-bold tracking-[0.04em] text-white leading-tight">
                {APP_NAME}
              </div>
              <div className="text-[11px] text-slate-400 truncate mt-0.5">
                {APP_TAGLINE}
              </div>
            </div>
          </div>
          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close sidebar"
            className="lg:hidden p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-white/[0.08] cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Primary Actions */}
        <div className="p-3 space-y-2">
          <button
            type="button"
            onClick={() => {
              onNewChat();
              onCloseMobile();
            }}
            className="w-full flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-sky-500/20 to-indigo-500/20 border border-sky-400/30 px-3.5 py-2.5 text-sm font-medium text-sky-100 hover:from-sky-500/30 hover:to-indigo-500/30 hover:border-sky-400/50 transition-all cursor-pointer"
          >
            <Plus className="w-4 h-4 text-sky-300" />
            <span>New conversation</span>
          </button>

          <button
            type="button"
            onClick={() => {
              onOpenExplorer();
              onCloseMobile();
            }}
            className={`w-full flex items-center justify-between gap-2 rounded-xl border px-3.5 py-2 text-xs font-medium transition-all cursor-pointer ${
              activeChapter
                ? 'border-indigo-400/35 bg-indigo-500/10 text-indigo-100'
                : 'border-white/[0.08] bg-white/[0.02] text-slate-300 hover:border-white/[0.15] hover:bg-white/[0.05]'
            }`}
          >
            <span className="flex items-center gap-2 truncate">
              <Compass className="w-3.5 h-3.5 text-indigo-400 shrink-0" />
              <span className="truncate">
                {activeChapter ? activeChapter.display_title : 'Chapter Explorer'}
              </span>
            </span>
            <span className="text-[10px] font-mono text-slate-400 shrink-0">
              {activeChapter ? 'Filtered' : 'All'}
            </span>
          </button>
        </div>

        {/* Conversation History */}
        <div className="flex-1 overflow-y-auto px-3 py-2">
          <div className="px-2 mb-2 text-[10px] font-semibold uppercase tracking-[0.12em] text-slate-500">
            Conversations
          </div>
          <div className="space-y-1">
            {conversations.map((conv) => {
              const isActive = conv.id === activeId;
              return (
                <div
                  key={conv.id}
                  className={`group flex items-center gap-2 rounded-xl px-2.5 py-2 text-xs transition-colors cursor-pointer ${
                    isActive
                      ? 'bg-white/[0.08] text-white border border-white/[0.08]'
                      : 'text-slate-400 hover:text-slate-200 hover:bg-white/[0.04] border border-transparent'
                  }`}
                  onClick={() => {
                    onSelectConversation(conv.id);
                    onCloseMobile();
                  }}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault();
                      onSelectConversation(conv.id);
                      onCloseMobile();
                    }
                  }}
                >
                  <MessageSquare
                    className={`w-3.5 h-3.5 shrink-0 ${isActive ? 'text-sky-400' : 'text-slate-500'}`}
                  />
                  <span className="flex-1 truncate font-medium">{conv.title}</span>
                  <button
                    type="button"
                    aria-label={`Delete conversation ${conv.title}`}
                    title="Delete conversation"
                    onClick={(e) => {
                      e.stopPropagation();
                      onDeleteConversation(conv.id);
                    }}
                    className="opacity-0 group-hover:opacity-100 focus:opacity-100 p-1 rounded-md text-slate-500 hover:text-rose-400 hover:bg-rose-500/10 transition-all cursor-pointer"
                  >
                    <Trash2 className="w-3 h-3" />
                  </button>
                </div>
              );
            })}
          </div>
        </div>

        {/* Footer utilities */}
        <div className="p-3 border-t border-white/[0.06] space-y-1">
          <button
            type="button"
            disabled={!hasMessages}
            onClick={() => {
              onClearCurrent();
              onCloseMobile();
            }}
            className="w-full flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-xs text-slate-400 hover:text-amber-200 hover:bg-white/[0.04] transition-colors disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
          >
            <Eraser className="w-3.5 h-3.5" />
            <span>Clear conversation</span>
          </button>
          <button
            type="button"
            onClick={() => {
              onOpenDocumentInfo();
              onCloseMobile();
            }}
            className="w-full flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-xs text-slate-400 hover:text-white hover:bg-white/[0.04] transition-colors cursor-pointer"
          >
            <FileText className="w-3.5 h-3.5" />
            <span>Document information</span>
          </button>
          <button
            type="button"
            onClick={() => {
              onOpenAbout();
              onCloseMobile();
            }}
            className="w-full flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-xs text-slate-400 hover:text-white hover:bg-white/[0.04] transition-colors cursor-pointer"
          >
            <Info className="w-3.5 h-3.5" />
            <span>About {APP_NAME}</span>
          </button>
        </div>
      </aside>
    </>
  );
};
