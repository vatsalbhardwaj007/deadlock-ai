import { describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ChapterExplorerModal } from '../components/ChapterExplorerModal';
import type { ChapterInfo } from '../types/chat';

const CHAPTERS: ChapterInfo[] = [
  {
    chapter_number: 0,
    chapter_name: 'Title Page',
    display_title: 'Title Page',
    page_numbers: [1],
    chunk_count: 1,
    word_count: 11,
    preview: 'The Digital Deadlock',
    section_type: 'title',
    section_key: 'title_page',
  },
  {
    chapter_number: 4,
    chapter_name: 'The Betrayal',
    display_title: 'Chapter 4: The Betrayal',
    page_numbers: [5],
    chunk_count: 3,
    word_count: 250,
    preview: 'The betrayal unfolds.',
    section_type: 'chapter',
    section_key: 'chapter:4',
  },
  {
    chapter_number: 0,
    chapter_name: "Epilogue & Author's Note",
    display_title: "Epilogue & Author's Note",
    page_numbers: [12],
    chunk_count: 1,
    word_count: 57,
    preview: 'Looking back on the story.',
    section_type: 'epilogue',
    section_key: 'epilogue',
  },
];

describe('ChapterExplorerModal', () => {
  it('selects title page, epilogue and chapter by stable section key', async () => {
    const user = userEvent.setup();
    const onSelectSection = vi.fn();
    render(
      <ChapterExplorerModal
        isOpen
        onClose={vi.fn()}
        chapters={CHAPTERS}
        selectedSection="epilogue"
        onSelectSection={onSelectSection}
      />
    );

    await user.click(screen.getByRole('button', { name: /Title Page/i }));
    expect(onSelectSection).toHaveBeenLastCalledWith('title_page');

    await user.click(screen.getByRole('button', { name: /Epilogue & Author/i }));
    expect(onSelectSection).toHaveBeenLastCalledWith('epilogue');

    await user.click(screen.getByRole('button', { name: /Chapter 4: The Betrayal/i }));
    expect(onSelectSection).toHaveBeenLastCalledWith('chapter:4');
  });

  it('closes on Escape', async () => {
    const onClose = vi.fn();
    render(
      <ChapterExplorerModal
        isOpen
        onClose={onClose}
        chapters={CHAPTERS}
        selectedSection={null}
        onSelectSection={vi.fn()}
      />
    );
    await userEvent.keyboard('{Escape}');
    expect(onClose).toHaveBeenCalled();
  });
});
