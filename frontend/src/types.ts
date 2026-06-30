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
