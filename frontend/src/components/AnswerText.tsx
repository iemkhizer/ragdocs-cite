// BASIC: inline source citations. Renders answer text and turns [n] markers into
// clickable citation chips that resolve to the matching source.

import type { Citation } from "../types";

interface Props {
  text: string;
  citations: Citation[];
  onCitationClick: (marker: number) => void;
}

const MARKER = /\[(\d+)\]/g;

function isUrl(loc: string): boolean {
  return /^https?:\/\//i.test(loc);
}

export default function AnswerText({ text, citations, onCitationClick }: Props) {
  const byMarker = new Map(citations.map((c) => [c.marker, c]));
  const parts: (string | number)[] = [];
  let last = 0;
  let match: RegExpExecArray | null;
  MARKER.lastIndex = 0;
  while ((match = MARKER.exec(text)) !== null) {
    if (match.index > last) parts.push(text.slice(last, match.index));
    parts.push(Number(match[1]));
    last = match.index + match[0].length;
  }
  if (last < text.length) parts.push(text.slice(last));

  return (
    <div className="answer-text">
      {parts.map((part, i) => {
        if (typeof part === "string") return <span key={i}>{part}</span>;
        const citation = byMarker.get(part);
        const title = citation
          ? `${citation.source_name}${citation.section_title ? " - " + citation.section_title : ""}` +
            `${citation.url_or_page ? " (" + citation.url_or_page + ")" : ""}`
          : `Source ${part}`;
        return (
          <button
            key={i}
            className="citation-chip"
            title={title}
            onClick={() => {
              onCitationClick(part);
              if (citation && isUrl(citation.url_or_page)) {
                window.open(citation.url_or_page, "_blank", "noopener");
              }
            }}
          >
            {part}
          </button>
        );
      })}
    </div>
  );
}
