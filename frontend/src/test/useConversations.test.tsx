import { beforeEach, describe, expect, it } from 'vitest';
import { act, renderHook } from '@testing-library/react';
import { STORAGE_KEY } from '../config/constants';
import { createEmptyConversation, useConversations } from '../hooks/useConversations';

describe('useConversations', () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  it('migrates legacy numeric chapter filters to stable section keys', () => {
    window.localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify([
        {
          id: 'conv-legacy',
          title: 'Legacy',
          createdAt: new Date().toISOString(),
          updatedAt: new Date().toISOString(),
          chapterFilter: 4,
          messages: [],
        },
      ])
    );
    const { result } = renderHook(() => useConversations());
    expect(result.current.activeConversation.sectionFilter).toBe('chapter:4');
  });

  it('persists section filter and preserves a fresh conversation when deleting the last one', () => {
    const { result } = renderHook(() => useConversations());
    const id = result.current.activeConversation.id;

    act(() => {
      result.current.setConversationSectionFilter(id, 'epilogue');
    });
    expect(result.current.activeConversation.sectionFilter).toBe('epilogue');

    act(() => {
      result.current.deleteConversation(id);
    });
    expect(result.current.conversations).toHaveLength(1);
    expect(result.current.activeConversation.id).not.toBe(id);
    expect(result.current.activeConversation.messages).toEqual([]);
  });

  it('creates conversations with independent section filters', () => {
    const { result } = renderHook(() => useConversations());
    let freshId = '';
    act(() => {
      const fresh = result.current.startNewConversation('title_page');
      freshId = fresh.id;
    });
    expect(result.current.activeConversation.id).toBe(freshId);
    expect(result.current.activeConversation.sectionFilter).toBe('title_page');
    expect(createEmptyConversation().sectionFilter).toBeNull();
  });
});
