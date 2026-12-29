import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { DeadlockWebSocketClient } from '../services/wsClient';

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
  }

  send(data: string) {
    this.sent.push(data);
  }

  close() {
    this.readyState = MockWebSocket.CLOSED;
    this.onclose?.();
  }

  open() {
    this.readyState = MockWebSocket.OPEN;
    this.onopen?.();
  }

  drop() {
    this.readyState = MockWebSocket.CLOSED;
    this.onclose?.();
  }
}

describe('DeadlockWebSocketClient', () => {
  beforeEach(() => {
    MockWebSocket.instances = [];
    vi.stubGlobal('WebSocket', MockWebSocket);
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('ignores a stale socket close after manual reconnect', () => {
    const client = new DeadlockWebSocketClient();
    client.connect();
    const first = MockWebSocket.instances[0];
    first.open();
    expect(client.getStatus()).toBe('connected');

    client.reconnect();
    const second = MockWebSocket.instances[1];
    second.open();

    first.drop();
    expect(client.getStatus()).toBe('connected');
    expect(client.send({ type: 'ping' })).toBe(true);
    expect(second.sent.length).toBe(1);
  });

  it('sends heartbeat pings while connected and stops on disconnect', () => {
    vi.useFakeTimers();
    const client = new DeadlockWebSocketClient();
    client.connect();
    const socket = MockWebSocket.instances[0];
    socket.open();

    vi.advanceTimersByTime(25000);
    expect(socket.sent.map((s) => JSON.parse(s).type)).toContain('ping');

    client.disconnect();
    vi.advanceTimersByTime(50000);
    expect(socket.sent.length).toBe(1);
    expect(client.getStatus()).toBe('disconnected');
  });

  it('reconnects with exponential backoff after unexpected close', () => {
    vi.useFakeTimers();
    const client = new DeadlockWebSocketClient();
    client.connect();
    const first = MockWebSocket.instances[0];
    first.open();

    first.drop();
    expect(client.getStatus()).toBe('reconnecting');
    vi.advanceTimersByTime(1000);
    expect(MockWebSocket.instances.length).toBe(2);
  });
});
