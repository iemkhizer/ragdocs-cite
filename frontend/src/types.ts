// Types mirroring the backend chat API contracts (see backend/app/models/schemas.py).

export type SourceType = "pdf" | "web" | "openapi";

export interface Citation {
  marker: number;
  chunk_id: string;
  source_type: SourceType;
  source_name: string;
  section_title: string;
  url_or_page: string;
  score: number | null;
  snippet: string;
}

export interface TraceStep {
  step: string;
  info: Record<string, unknown>;
}

export interface RetrievedChunk {
  chunk_id: string;
  source_type: SourceType;
  source_name: string;
  section_title: string;
  url_or_page: string;
  text: string;
  position: number;
  vector_score: number;
  rerank_score: number | null;
}

export interface ChatResponse {
  question: string;
  answer: string;
  refused: boolean;
  confidence: number;
  confidence_label: string;
  citations: Citation[];
  retrieved_chunks: RetrievedChunk[];
  trace: TraceStep[];
}

// Top-level views the app can switch between (sidebar navigation).
export type AppView = "chat" | "analytics" | "sources";

// Theme + user account contracts (see backend/app/models/schemas.py).
export type ThemeMode = "light" | "dark";

export interface UserSettings {
  show_citations: boolean;
  show_trace: boolean;
  stream_responses: boolean;
  compact_density: boolean;
}

export interface UserOut {
  id: number;
  email: string;
  name: string;
  plan: string;
  theme: ThemeMode;
  settings: UserSettings;
}

export interface UserUpdate {
  name?: string;
  plan?: string;
  theme?: ThemeMode;
  settings?: UserSettings;
}

export interface Suggestion {
  title: string;
  question: string;
  icon: string;
  source_type?: SourceType | null;
}

export interface SuggestionsResponse {
  suggestions: Suggestion[];
  origin: string;
}

// Analytics contracts (see backend/app/models/schemas.py: AnalyticsResponse).
export interface QuestionCount {
  question: string;
  count: number;
}

export interface SourceCount {
  source_name: string;
  count: number;
}

export interface DailyCount {
  date: string;
  answered: number;
  refused: number;
  total: number;
}

export interface AnalyticsResponse {
  total_queries: number;
  answered: number;
  refused: number;
  refusal_rate: number;
  top_questions: QuestionCount[];
  unanswered_questions: QuestionCount[];
  top_sources: SourceCount[];
  over_time: DailyCount[];
}

// UI-side message model.
export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  streaming?: boolean;
  error?: string;
  refused?: boolean;
  confidence?: number;
  confidenceLabel?: string;
  citations?: Citation[];
  retrievedChunks?: RetrievedChunk[];
  trace?: TraceStep[];
}
