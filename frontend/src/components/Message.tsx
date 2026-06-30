import { useState } from "react";

import type { ChatMessage } from "../types";
import AnswerText from "./AnswerText";
import ConfidenceBadge from "./ConfidenceBadge";
import TracePanel, { SourcesList } from "./TracePanel";

export default function Message({
  message,
  showCitations = true,
  showTrace = true,
}: {
  message: ChatMessage;
  showCitations?: boolean;
  showTrace?: boolean;
}) {
  const [traceOpen, setTraceOpen] = useState(false);
  const [highlightId, setHighlightId] = useState<string | null>(null);

  if (message.role === "user") {
    return (
      <div className="msg msg-user">
        <div className="bubble bubble-user">{message.content}</div>
      </div>
    );
  }

  const citations = showCitations ? message.citations ?? [] : [];

  const focusCitation = (marker: number) => {
    const c = citations.find((x) => x.marker === marker);
    if (c) {
      setHighlightId(c.chunk_id);
      setTraceOpen(true);
    }
  };

  const focusChunk = (chunkId: string) => {
    setHighlightId(chunkId);
    setTraceOpen(true);
  };

  const bubbleClass = message.refused ? "bubble bubble-assistant refused" : "bubble bubble-assistant";

  return (
    <div className="msg msg-assistant">
      <div className={bubbleClass}>
        {message.error ? (
          <div className="msg-error">⚠ {message.error}</div>
        ) : citations.length > 0 ? (
          <AnswerText text={message.content} citations={citations} onCitationClick={focusCitation} />
        ) : (
          <div className="answer-text">
            {message.content}
            {message.streaming && <span className="cursor">▍</span>}
          </div>
        )}

        {!message.streaming && !message.error && (
          <div className="msg-meta">
            <ConfidenceBadge label={message.confidenceLabel} score={message.confidence} />
          </div>
        )}

        {!message.streaming && (
          <>
            <SourcesList citations={citations} onSelect={focusChunk} />
            {showTrace && (
              <TracePanel
                open={traceOpen}
                onToggle={() => setTraceOpen((o) => !o)}
                retrievedChunks={message.retrievedChunks ?? []}
                trace={message.trace ?? []}
                highlightChunkId={highlightId}
              />
            )}
          </>
        )}
      </div>
    </div>
  );
}
