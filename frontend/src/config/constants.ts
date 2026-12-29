export const APP_NAME = 'DEADLOCK AI';
export const APP_TAGLINE = 'Intelligence Behind The Story.';
export const DOCUMENT_TITLE = 'The Digital Deadlock';

export const SUGGESTED_QUESTIONS: string[] = [
  'Who is Satyam and what role does he play?',
  'Why did KC betray TechFusion?',
  'What is Digital Dominion?',
  'How did Satyam stop the AI transfer?',
  'What happened to TechFusion one year later?',
];

export const STORAGE_KEY = 'deadlock_ai_conversations_v1';

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') ?? '';

export function getWebSocketUrl(): string {
  const configured = import.meta.env.VITE_WS_URL as string | undefined;
  if (configured && configured.trim().length > 0) {
    return configured.trim();
  }
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${protocol}//${window.location.host}/ws/chat`;
}
