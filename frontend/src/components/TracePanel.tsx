// PREMIUM: visible retrieval trace. An expandable panel showing every chunk that
// was retrieved, its source/section, and both its vector and re-rank scores -
// letting anyone audit why the bot answered the way it did.

import type { Citation, RetrievedChunk, TraceStep } from "../types";
import { IconChevronRight } from "./icons";

const SOURCE_LABEL: Record<string, string> = {
  pdf: "PDF",
  web: "Docs",
  openapi: "API",
};

function score(n: number | null | undefined): string {
  return typeof n === "number" ? n.toFixed(3) : "-";
}

/** Cited sources used in the answer (chunk-level citations). */
export function SourcesList({
  citations,
  onSelect,
}: {
  citations: Citation[];
  onSelect: (chunkId: string) => void;
}) {
  if (citations.length === 0) return null;
  return (
    <div className="sources-list">
      <div className="sources-label">Sources</div>
      {citations.map((c) => (
        <button key={c.chunk_id} className="source-item" onClick={() => onSelect(c.chunk_id)}>
          <span className={`source-tag tag-${c.source_type}`}>{SOURCE_LABEL[c.source_type]}</span>
          <span className="source-marker">[{c.marker}]</span>
          <span className="source-name">{c.source_name}</span>
          {c.section_title && <span className="source-section">· {c.section_title}</span>}
          {c.url_or_page && <span className="source-loc">{c.url_or_page}</span>}
        </button>
      ))}
    </div>
  );
}

interface TracePanelProps {
  open: boolean;
  onToggle: () => void;
  retrievedChunks: RetrievedChunk[];
  trace: TraceStep[];
  highlightChunkId?: string | null;
}

export default function TracePanel({
  open,
  onToggle,
  retrievedChunks,
  trace,
  highlightChunkId,
}: TracePanelProps) {
  if (retrievedChunks.length === 0 && trace.length === 0) return null;
  return (
    <div className="trace-panel">
      <button className="trace-toggle" onClick={onToggle} aria-expanded={open}>
        <span className={`chevron ${open ? "open" : ""}`}>
          <IconChevronRight size={14} />
        </span>
        Retrieval trace ({retrievedChunks.length} chunk{retrievedChunks.length === 1 ? "" : "s"})
      </button>

      {open && (
        <div className="trace-body">
          {trace.length > 0 && (
            <div className="trace-steps">
              {trace.map((s, i) => (
                <span key={i} className="trace-step">
                  {s.step}
                  {i < trace.length - 1 ? " → " : ""}
                </span>
              ))}
            </div>
          )}

          {retrievedChunks.map((chunk, i) => (
            <div
              key={chunk.chunk_id + i}
              className={`trace-chunk ${highlightChunkId === chunk.chunk_id ? "highlight" : ""}`}
            >
              <div className="trace-chunk-head">
                <span className={`source-tag tag-${chunk.source_type}`}>
                  {SOURCE_LABEL[chunk.source_type]}
                </span>
                <span className="trace-chunk-name">{chunk.source_name}</span>
                {chunk.section_title && (
                  <span className="trace-chunk-section">· {chunk.section_title}</span>
                )}
                {chunk.url_or_page && <span className="trace-chunk-loc">{chunk.url_or_page}</span>}
              </div>
              <div className="trace-scores">
                <span className="score-pill" title="Vector similarity score">
                  vec {score(chunk.vector_score)}
                </span>
                <span className="score-pill rerank" title="Cross-encoder re-rank score">
                  rerank {score(chunk.rerank_score)}
                </span>
              </div>
              <p className="trace-chunk-text">{chunk.text}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
