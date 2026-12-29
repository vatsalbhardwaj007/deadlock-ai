export type ConnectionStatus = 'connecting' | 'connected' | 'disconnected' | 'reconnecting';

export interface SourceCitation {
  chunk_id: string;
  document_name: string;
  chapter_number: number;
  chapter_name: string;
  page_number: number;
  similarity_score: number;
  excerpt: string;
  label: string;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
  sources?: SourceCitation[];
  sectionFilter?: string | null;
  chapterFilter?: number | null;
  isStreaming?: boolean;
  isError?: boolean;
  errorCode?: string;
  insufficientContext?: boolean;
  bestScore?: number;
}

export interface Conversation {
  id: string;
  title: string;
  createdAt: string;
  updatedAt: string;
  sectionFilter: string | null;
  messages: ChatMessage[];
}

export interface ChapterInfo {
  chapter_number: number;
  chapter_name: string;
  display_title: string;
  page_numbers: number[];
  chunk_count: number;
  word_count: number;
  preview: string;
  section_type: string;
  section_key: string;
}

export interface IngestionStatus {
  state: 'idle' | 'running' | 'ready' | 'failed';
  document_name: string;
  pdf_path: string;
  document_hash: string | null;
  total_pages: number;
  total_chapters: number;
  total_chunks: number;
  last_ingested_at: string | null;
  skipped_duplicate: boolean;
  error: string | null;
  message: string;
}

export interface DocumentInfo {
  document_name: string;
  file_name: string;
  file_exists: boolean;
  file_size_bytes: number;
  total_pages: number;
  total_chapters: number;
  total_chunks: number;
  embedding_model: string;
  collection_name: string;
  ingestion_status: IngestionStatus;
  chapters: ChapterInfo[];
}

export interface HealthInfo {
  status: string;
  app_name: string;
  tagline: string;
  version: string;
  document_name: string;
  document_ready: boolean;
  chunk_count: number;
  ingestion_state: string;
  groq_configured: boolean;
  groq_model: string;
  embedding_model: string;
  retrieval_threshold: number;
  retrieval_top_k: number;
  active_connections: number;
}

export interface ClientChatEvent {
  type: 'message' | 'ping' | 'clear_conversation';
  conversation_id?: string;
  message_id?: string;
  content?: string;
  section_filter?: string | null;
  chapter_filter?: number | null;
  history?: Array<{ role: string; content: string }>;
}

export type ServerEventType =
  | 'connected'
  | 'pong'
  | 'status'
  | 'token'
  | 'sources'
  | 'complete'
  | 'error'
  | 'cleared';

export interface ServerEvent {
  type: ServerEventType;
  conversation_id?: string | null;
  message_id?: string | null;
  content?: string | null;
  stage?: string | null;
  sources?: SourceCitation[] | null;
  metadata?: Record<string, unknown> | null;
  error_code?: string | null;
  timestamp?: string;
}
