import { beforeEach, describe, expect, it, vi } from 'vitest';
import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import App from '../App';

class MockWebSocket {
  static instances: MockWebSocket[] = [];
  static CONNECTING = 0;
  static OPEN = 1;
  static CLOSING = 2;
  static CLOSED = 3;

  readyState = MockWebSocket.CONNECTING;
  sent: string[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((event: MessageEvent<string>) => void) | null = null;
  onerror: (() => void) | null = null;
  onclose: (() => void) | null = null;

  constructor(_url: string) {
    MockWebSocket.instances.push(this);
    queueMicrotask(() => {
      this.readyState = MockWebSocket.OPEN;
      this.onopen?.();
      this.emit({
        type: 'connected',
        metadata: {
          document_ready: true,
          chunk_count: 24,
          groq_configured: true,
          groq_model: 'openai/gpt-oss-120b',
        },
      });
    });
  }

  send(data: string) {
    this.sent.push(data);
  }

  close() {
    this.readyState = MockWebSocket.CLOSED;
    this.onclose?.();
  }

  emit(payload: Record<string, unknown>) {
    this.onmessage?.(new MessageEvent('message', { data: JSON.stringify(payload) }));
  }
}

describe('App integration', () => {
  beforeEach(() => {
    MockWebSocket.instances = [];
    window.localStorage.clear();
    vi.stubGlobal('WebSocket', MockWebSocket);
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes('/api/health')) {
          return {
            ok: true,
            json: async () => ({
              status: 'ok',
              app_name: 'DEADLOCK AI',
              tagline: 'Intelligence Behind The Story.',
              version: '1.0.0',
              document_name: 'The Digital Deadlock',
              document_ready: true,
              chunk_count: 24,
              ingestion_state: 'ready',
              groq_configured: true,
              groq_model: 'openai/gpt-oss-120b',
              embedding_model: 'all-MiniLM-L6-v2',
              retrieval_threshold: 0.28,
              retrieval_top_k: 6,
              active_connections: 1,
            }),
          };
        }
        return {
          ok: true,
          json: async () => ({
            document_name: 'The Digital Deadlock',
            file_name: 'the-digital-deadlock.pdf',
            file_exists: true,
            file_size_bytes: 203604,
            total_pages: 12,
            total_chapters: 10,
            total_chunks: 24,
            embedding_model: 'all-MiniLM-L6-v2',
            collection_name: 'the_digital_deadlock',
            ingestion_status: {
              state: 'ready',
              document_name: 'The Digital Deadlock',
              pdf_path: 'the-digital-deadlock.pdf',
              document_hash: 'abc',
              total_pages: 12,
              total_chapters: 10,
              total_chunks: 24,
              last_ingested_at: new Date().toISOString(),
              skipped_duplicate: false,
              error: null,
              message: 'Ready',
            },
            chapters: [
              {
                chapter_number: 4,
                chapter_name: 'The Betrayal',
                display_title: 'Chapter 4: The Betrayal',
                page_numbers: [5],
                chunk_count: 2,
                word_count: 210,
                preview: 'The laptop screen displayed something that made Satyam’s blood run cold.',
                section_type: 'chapter',
                section_key: 'chapter:4',
              },
            ],
          }),
        };
      })
    );
  });

  it('loads welcome screen with all five suggested questions', async () => {
    render(<App />);
    expect(screen.getByRole('heading', { name: 'DEADLOCK AI' })).toBeInTheDocument();
    expect(screen.getByText('Who is Satyam and what role does he play?')).toBeInTheDocument();
    expect(screen.getByText('Why did KC betray TechFusion?')).toBeInTheDocument();
    expect(screen.getByText('What is Digital Dominion?')).toBeInTheDocument();
    expect(screen.getByText('How did Satyam stop the AI transfer?')).toBeInTheDocument();
    expect(screen.getByText('What happened to TechFusion one year later?')).toBeInTheDocument();
    await waitFor(() => expect(screen.getByText('10 Chapters · 12 Pages')).toBeInTheDocument());
    await waitFor(() => expect(screen.getByText('WebSocket: Live')).toBeInTheDocument());
  });

  it('submits a message, streams tokens, shows citations, and switches conversations', async () => {
    const user = userEvent.setup();
    render(<App />);

    await waitFor(() => expect(screen.getByText('WebSocket: Live')).toBeInTheDocument());

    const input = screen.getByLabelText('Message input');
    await user.type(input, 'Why did KC betray TechFusion?{Enter}');

    expect(screen.getAllByText('Why did KC betray TechFusion?').length).toBeGreaterThanOrEqual(2);

    const ws = MockWebSocket.instances[0];
    expect(ws.sent.length).toBeGreaterThan(0);
    const payload = JSON.parse(ws.sent[ws.sent.length - 1]) as {
      conversation_id: string;
      message_id: string;
    };

    act(() => {
      ws.emit({
        type: 'token',
        conversation_id: payload.conversation_id,
        message_id: payload.message_id,
        content: 'KC believed ',
      });
      ws.emit({
        type: 'token',
        conversation_id: payload.conversation_id,
        message_id: payload.message_id,
        content: 'privacy was an illusion.',
      });
      ws.emit({
        type: 'complete',
        conversation_id: payload.conversation_id,
        message_id: payload.message_id,
        content: 'KC believed privacy was an illusion.',
        sources: [
          {
            chunk_id: 'ch04_p05_00',
            document_name: 'The Digital Deadlock',
            chapter_number: 4,
            chapter_name: 'The Betrayal',
            page_number: 5,
            similarity_score: 0.88,
            excerpt: 'Privacy is an illusion in the digital age.',
            label: 'Chapter 4 — The Betrayal | Page 5',
          },
        ],
        metadata: { insufficient_context: false, best_score: 0.88 },
      });
    });

    await waitFor(() =>
      expect(screen.getByText('KC believed privacy was an illusion.')).toBeInTheDocument()
    );
    expect(screen.getByRole('button', { name: /Ch 4 · p\.5/i })).toBeInTheDocument();

    // Start a new conversation and verify welcome screen returns
    await user.click(screen.getByRole('button', { name: /New conversation/i }));
    expect(screen.getByRole('heading', { name: 'DEADLOCK AI' })).toBeInTheDocument();
  });

  it('recovers the active assistant placeholder when an error event has no IDs', async () => {
    const user = userEvent.setup();
    render(<App />);
    await waitFor(() => expect(screen.getByText('WebSocket: Live')).toBeInTheDocument());

    await user.type(screen.getByLabelText('Message input'), 'What is Digital Dominion?{Enter}');
    const ws = MockWebSocket.instances[0];
    expect(ws.sent.length).toBeGreaterThan(0);

    act(() => {
      ws.emit({
        type: 'error',
        error_code: 'payload_too_large',
        content: 'Message payload exceeds the maximum allowed size.',
      });
    });

    await waitFor(() =>
      expect(screen.getByRole('alert')).toHaveTextContent(
        'Message payload exceeds the maximum allowed size.'
      )
    );
    expect(screen.getByLabelText('Message input')).toBeEnabled();
  });
});
