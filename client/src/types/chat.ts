export interface ChatRequest {
  page_id: string;
  question: string;
  top_k?: number;
  temperature?: number;
  use_web_search?: boolean;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
}

export interface StreamEvent {
  type: 'content' | 'done' | 'error';
  data?: string;
  run_id?: string;
  message?: string;
}
