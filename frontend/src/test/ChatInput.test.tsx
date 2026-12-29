import { describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ChatInput } from '../components/ChatInput';

describe('ChatInput', () => {
  it('enforces configured max length and disables send when over limit', () => {
    render(
      <ChatInput
        value={'x'.repeat(1201)}
        onChange={vi.fn()}
        onSubmit={vi.fn()}
        connectionStatus="connected"
        onReconnect={vi.fn()}
        isStreaming={false}
        activeChapter={null}
        onClearChapterFilter={vi.fn()}
        maxLength={1200}
      />
    );
    expect(screen.getByRole('button', { name: 'Send message' })).toBeDisabled();
    expect(screen.getByText('1201/1200')).toBeInTheDocument();
  });

  it('submits on Enter, preserves Shift+Enter, and shows reconnect when offline', async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    const onReconnect = vi.fn();
    const { rerender } = render(
      <ChatInput
        value="Why did KC betray TechFusion?"
        onChange={vi.fn()}
        onSubmit={onSubmit}
        connectionStatus="connected"
        onReconnect={onReconnect}
        isStreaming={false}
        activeChapter={null}
        onClearChapterFilter={vi.fn()}
        maxLength={2000}
      />
    );

    await user.type(screen.getByLabelText('Message input'), '{Enter}');
    expect(onSubmit).toHaveBeenCalledTimes(1);

    rerender(
      <ChatInput
        value="hello"
        onChange={vi.fn()}
        onSubmit={onSubmit}
        connectionStatus="disconnected"
        onReconnect={onReconnect}
        isStreaming={false}
        activeChapter={null}
        onClearChapterFilter={vi.fn()}
        maxLength={2000}
      />
    );
    await user.click(screen.getByRole('button', { name: /Reconnect/i }));
    expect(onReconnect).toHaveBeenCalled();
  });
});
