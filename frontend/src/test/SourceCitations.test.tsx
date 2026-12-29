import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { SourceCitations } from '../components/SourceCitations';
import type { SourceCitation } from '../types/chat';

const SAMPLE_SOURCES: SourceCitation[] = [
  {
    chunk_id: 'ch04_p05_00',
    document_name: 'The Digital Deadlock',
    chapter_number: 4,
    chapter_name: 'The Betrayal',
    page_number: 5,
    similarity_score: 0.87,
    excerpt: 'Live feeds of data — personal messages, financial transactions, private photos.',
    label: 'Chapter 4 — The Betrayal | Page 5',
  },
];

describe('SourceCitations', () => {
  it('renders citation pills and expands excerpt on click', async () => {
    const user = userEvent.setup();
    render(<SourceCitations sources={SAMPLE_SOURCES} />);

    const pill = screen.getByRole('button', { name: /Ch 4 · p\.5/i });
    expect(pill).toBeInTheDocument();
    expect(screen.queryByText(/Chapter 4 — The Betrayal \| Page 5/i)).not.toBeInTheDocument();

    await user.click(pill);
    expect(screen.getByText(/Source: Chapter 4 — The Betrayal \| Page 5/i)).toBeInTheDocument();
    expect(screen.getByText(/Live feeds of data/i)).toBeInTheDocument();
    expect(screen.getAllByText('87%').length).toBeGreaterThanOrEqual(1);
  });

  it('renders nothing when sources array is empty', () => {
    const { container } = render(<SourceCitations sources={[]} />);
    expect(container.firstChild).toBeNull();
  });
});
