import { useCallback, useEffect, useRef, useState } from 'react';
import { STORAGE_KEY } from '../config/constants';
import type { ChatMessage, Conversation } from '../types/chat';

function createId(prefix: string): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return `${prefix}-${crypto.randomUUID()}`;
  }
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
}

export function createEmptyConversation(sectionFilter: string | null = null): Conversation {
  const now = new Date().toISOString();
  return {
    id: createId('conv'),
    title: 'New conversation',
    createdAt: now,
    updatedAt: now,
    sectionFilter,
    messages: [],
  };
}

function migrateSectionFilter(raw: Conversation & { chapterFilter?: number | null }): string | null {
  if (raw.sectionFilter === null || typeof raw.sectionFilter === 'string') {
    return raw.sectionFilter;
  }
  if (typeof raw.chapterFilter === 'number') {
    return raw.chapterFilter > 0 ? `chapter:${raw.chapterFilter}` : 'title_page';
  }
  return null;
}

function loadSavedConversations(): Conversation[] {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as Conversation[];
    if (!Array.isArray(parsed)) return [];
    return parsed
      .filter((c) => c && typeof c.id === 'string' && Array.isArray(c.messages))
      .map((c) => ({
        ...c,
        sectionFilter: migrateSectionFilter(c),
        messages: c.messages.map((m) => ({ ...m, isStreaming: false })),
      }));
  } catch {
    return [];
  }
}

export function useConversations() {
  const initialRef = useRef<{ conversations: Conversation[]; activeId: string } | null>(null);
  if (initialRef.current === null) {
    const saved = loadSavedConversations();
    const initial = saved.length > 0 ? saved : [createEmptyConversation()];
    initialRef.current = { conversations: initial, activeId: initial[0].id };
  }
  const [conversations, setConversations] = useState<Conversation[]>(
    initialRef.current.conversations
  );
  const [activeId, setActiveId] = useState<string>(initialRef.current.activeId);

  // Ensure activeId always points to a valid conversation
  useEffect(() => {
    if (!activeId || !conversations.some((c) => c.id === activeId)) {
      if (conversations.length > 0) {
        setActiveId(conversations[0].id);
      } else {
        const fresh = createEmptyConversation();
        setConversations([fresh]);
        setActiveId(fresh.id);
      }
    }
  }, [activeId, conversations]);

  // Persist to localStorage (excluding transient streaming flags)
  useEffect(() => {
    try {
      const serializable = conversations.map((c) => ({
        ...c,
        messages: c.messages.map((m) => ({ ...m, isStreaming: false })),
      }));
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(serializable));
    } catch {
      // Ignore quota errors gracefully; the in-memory session still works.
    }
  }, [conversations]);

  const activeConversation =
    conversations.find((c) => c.id === activeId) ?? conversations[0];

  const startNewConversation = useCallback((sectionFilter: string | null = null): Conversation => {
    const fresh = createEmptyConversation(sectionFilter);
    setConversations((prev) => [fresh, ...prev]);
    setActiveId(fresh.id);
    return fresh;
  }, []);

  const selectConversation = useCallback((id: string) => {
    setActiveId(id);
  }, []);

  const deleteConversation = useCallback((id: string) => {
    setConversations((prev) => {
      const remaining = prev.filter((c) => c.id !== id);
      return remaining.length === 0 ? [createEmptyConversation()] : remaining;
    });
  }, []);

  const clearConversationMessages = useCallback((id: string) => {
    setConversations((prev) =>
      prev.map((c) =>
        c.id === id
          ? { ...c, title: 'New conversation', messages: [], updatedAt: new Date().toISOString() }
          : c
      )
    );
  }, []);

  const setConversationSectionFilter = useCallback((id: string, sectionFilter: string | null) => {
    setConversations((prev) =>
      prev.map((c) =>
        c.id === id ? { ...c, sectionFilter, updatedAt: new Date().toISOString() } : c
      )
    );
  }, []);

  const appendMessage = useCallback((conversationId: string, message: ChatMessage) => {
    setConversations((prev) =>
      prev.map((c) => {
        if (c.id !== conversationId) return c;
        const isFirstUser =
          message.role === 'user' && !c.messages.some((m) => m.role === 'user');
        const nextTitle = isFirstUser
          ? message.content.length > 44
            ? `${message.content.slice(0, 43).trim()}…`
            : message.content
          : c.title;
        return {
          ...c,
          title: nextTitle,
          updatedAt: new Date().toISOString(),
          messages: [...c.messages, message],
        };
      })
    );
  }, []);

  const updateMessage = useCallback(
    (conversationId: string, messageId: string, updater: (msg: ChatMessage) => ChatMessage) => {
      setConversations((prev) =>
        prev.map((c) => {
          if (c.id !== conversationId) return c;
          return {
            ...c,
            updatedAt: new Date().toISOString(),
            messages: c.messages.map((m) => (m.id === messageId ? updater(m) : m)),
          };
        })
      );
    },
    []
  );

  return {
    conversations,
    activeConversation,
    activeId: activeConversation.id,
    startNewConversation,
    selectConversation,
    deleteConversation,
    clearConversationMessages,
    setConversationSectionFilter,
    appendMessage,
    updateMessage,
  };
}
