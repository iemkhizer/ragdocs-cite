// PREMIUM: confidence indicator. Shows how strongly the answer is supported by
// retrieved content, derived from the top re-rank score.

interface Props {
  label?: string;
  score?: number;
}

const LABELS: Record<string, string> = {
  high: "High confidence",
  medium: "Medium confidence",
  low: "Low confidence",
  none: "Not covered",
};

export default function ConfidenceBadge({ label, score }: Props) {
  if (!label) return null;
  const text = LABELS[label] ?? label;
  const pct = typeof score === "number" ? ` · ${Math.round(score * 100)}%` : "";
  return (
    <span className={`confidence-badge confidence-${label}`} title="Support from retrieved sources">
      <span className="confidence-dot" />
      {text}
      {label !== "none" && pct}
    </span>
  );
}
