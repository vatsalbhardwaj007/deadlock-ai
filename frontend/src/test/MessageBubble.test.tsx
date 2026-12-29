import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MessageBubble } from '../components/MessageBubble';

describe('MessageBubble', () => {
  it('renders user messages cleanly', () => {
    render(
      <MessageBubble
        message={{
          id: 'u1',
          role: 'user',
          content: 'Who is Satyam?',
          timestamp: new Date().toISOString(),
          chapterFilter: 1,
        }}
      />
    );
    expect(screen.getByText('Who is Satyam?')).toBeInTheDocument();
    expect(screen.getByText('Chapter 1')).toBeInTheDocument();
  });

  it('renders typing indicator while streaming with no content yet', () => {
    render(
      <MessageBubble
        message={{
          id: 'a1',
          role: 'assistant',
          content: '',
          timestamp: new Date().toISOString(),
          isStreaming: true,
        }}
        statusMessage="Searching The Digital Deadlock…"
      />
    );
    expect(screen.getByRole('status')).toHaveTextContent('Searching The Digital Deadlock…');
  });

  it('renders streamed markdown and citations for assistant responses', () => {
    render(
      <MessageBubble
        message={{
          id: 'a2',
          role: 'assistant',
          content: '**Satyam** leads the team at TechFusion.',
          timestamp: new Date().toISOString(),
          isStreaming: false,
          sources: [
            {
              chunk_id: 'ch01_p02_00',
              document_name: 'The Digital Deadlock',
              chapter_number: 1,
              chapter_name: 'The Startup Dream',
              page_number: 2,
              similarity_score: 0.91,
              excerpt: 'The gentle hum of servers filled the air as Satyam rubbed his tired eyes.',
              label: 'Chapter 1 — The Startup Dream | Page 2',
            },
          ],
        }}
      />
    );
    expect(screen.getByText('Satyam')).toBeInTheDocument();
    expect(screen.getByText(/leads the team at TechFusion/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Ch 1 · p\.2/i })).toBeInTheDocument();
  });

  it('renders error alert state clearly', () => {
    render(
      <MessageBubble
        message={{
          id: 'a3',
          role: 'assistant',
          content: 'Groq API rate limit reached.',
          timestamp: new Date().toISOString(),
          isError: true,
          errorCode: 'groq_rate_limit',
        }}
      />
    );
    expect(screen.getByRole('alert')).toHaveTextContent('Groq API rate limit reached.');
    expect(screen.getByText('code: groq_rate_limit')).toBeInTheDocument();
  });
});
