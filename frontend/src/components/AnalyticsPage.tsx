import { useEffect, useMemo, useRef, useState } from "react";

import { fetchAnalytics } from "../api";
import type { AnalyticsResponse, DailyCount } from "../types";
import { IconChart, IconChevronDown, IconTrendDown, IconTrendUp } from "./icons";

const EMPTY: AnalyticsResponse = {
  total_queries: 0,
  answered: 0,
  refused: 0,
  refusal_rate: 0,
  top_questions: [],
  unanswered_questions: [],
  top_sources: [],
  over_time: [],
};

const SOURCE_COLORS = ["var(--chart-1)", "var(--chart-2)", "var(--chart-3)", "var(--chart-4)", "var(--chart-5)"];
const POLL_MS = 8000;

function pct(part: number, whole: number): string {
  if (!whole) return "0%";
  return `${Math.round((part / whole) * 100)}%`;
}

export default function AnalyticsPage() {
  const [data, setData] = useState<AnalyticsResponse>(EMPTY);
  const [status, setStatus] = useState<"loading" | "ok" | "error">("loading");
  const firstLoad = useRef(true);

  useEffect(() => {
    let alive = true;
    const load = () => {
      fetchAnalytics(8)
        .then((res) => {
          if (!alive) return;
          setData(res);
          setStatus("ok");
        })
        .catch(() => {
          if (!alive) return;
          if (firstLoad.current) setStatus("error");
        })
        .finally(() => {
          firstLoad.current = false;
        });
    };
    load();
    const id = setInterval(load, POLL_MS); // real-time-ish polling
    return () => {
      alive = false;
      clearInterval(id);
    };
  }, []);

  const sourceTotal = data.top_sources.reduce((s, x) => s + x.count, 0);
  const hasData = data.total_queries > 0;

  if (status === "error") {
    return (
      <div className="analytics">
        <AnalyticsHeader live={false} />
        <div className="empty-panel">
          <IconChart size={28} />
          <h3>Analytics unavailable</h3>
          <p>
            Could not reach the backend. Start it and the dashboard will populate live as
            questions are asked.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="analytics">
      <AnalyticsHeader live={status === "ok"} />

      <div className="stat-grid">
        <StatCard label="Total questions" value={data.total_queries.toLocaleString()} trend={trend(data.over_time, "total")} />
        <StatCard label="Answered" value={data.answered.toLocaleString()} trend={trend(data.over_time, "answered")} accent="good" />
        <StatCard label="Refused (doc gaps)" value={data.refused.toLocaleString()} trend={trend(data.over_time, "refused")} accent="warn" invert />
        <StatCard label="Refusal rate" value={`${(data.refusal_rate * 100).toFixed(1)}%`} />
      </div>

      {!hasData ? (
        <div className="empty-panel">
          <IconChart size={28} />
          <h3>No questions yet</h3>
          <p>Ask questions in the chat and analytics will appear here in real time.</p>
        </div>
      ) : (
        <>
          <div className="analytics-row">
            <section className="panel">
              <div className="panel-head">
                <h2 className="panel-title">Top sources</h2>
                <span className="panel-hint">contribution to answers</span>
              </div>
              <div className="source-bars">
                {data.top_sources.length === 0 && <p className="panel-empty">No answered questions yet.</p>}
                {data.top_sources.map((s, i) => (
                  <div className="source-row" key={s.source_name}>
                    <span className="source-dot" style={{ background: SOURCE_COLORS[i % SOURCE_COLORS.length] }} />
                    <span className="source-name">{s.source_name}</span>
                    <div className="source-track">
                      <div
                        className="source-fill"
                        style={{
                          width: pct(s.count, data.top_sources[0]?.count ?? 1),
                          background: SOURCE_COLORS[i % SOURCE_COLORS.length],
                        }}
                      />
                    </div>
                    <span className="source-pct">{pct(s.count, sourceTotal)}</span>
                  </div>
                ))}
              </div>
            </section>

            <section className="panel panel-chart">
              <div className="panel-head">
                <h2 className="panel-title">Questions by day</h2>
                <div className="legend">
                  <span className="legend-item"><i className="dot answered" /> Answered</span>
                  <span className="legend-item"><i className="dot refused" /> Refused</span>
                </div>
              </div>
              <LineChart series={data.over_time} />
            </section>
          </div>

          <div className="analytics-row">
            <QuestionList title="Most common questions" items={data.top_questions} accent="brand" />
            <QuestionList
              title="Documentation gaps"
              subtitle="Questions the bot could not answer"
              items={data.unanswered_questions}
              accent="warn"
            />
          </div>
        </>
      )}
    </div>
  );
}

function AnalyticsHeader({ live }: { live: boolean }) {
  return (
    <div className="analytics-head">
      <div>
        <h1 className="dash-title">Dashboard</h1>
        <p className="dash-sub">
          Usage insights for your documentation assistant
          {live && (
            <span className="live-badge">
              <span className="live-dot" /> live
            </span>
          )}
        </p>
      </div>
      <div className="time-period">
        Last 30 days <IconChevronDown size={14} />
      </div>
    </div>
  );
}

function trend(series: DailyCount[], key: "total" | "answered" | "refused"): number | null {
  if (series.length < 2) return null;
  const curr = series[series.length - 1][key];
  const prev = series[series.length - 2][key];
  if (!prev) return null;
  return ((curr - prev) / prev) * 100;
}

function StatCard({
  label,
  value,
  trend,
  accent,
  invert,
}: {
  label: string;
  value: string;
  trend?: number | null;
  accent?: "good" | "warn";
  invert?: boolean;
}) {
  const hasTrend = trend !== null && trend !== undefined && Number.isFinite(trend);
  const up = (trend ?? 0) >= 0;
  const positive = invert ? !up : up;
  return (
    <div className="stat-card">
      <span className="stat-label">{label}</span>
      <div className="stat-value-row">
        <span className={`stat-value ${accent ? `accent-${accent}` : ""}`}>{value}</span>
        {hasTrend && (
          <span className={`stat-trend ${positive ? "trend-up" : "trend-down"}`}>
            {up ? <IconTrendUp size={13} /> : <IconTrendDown size={13} />}
            {Math.abs(trend as number).toFixed(1)}%
          </span>
        )}
      </div>
    </div>
  );
}

function QuestionList({
  title,
  subtitle,
  items,
  accent,
}: {
  title: string;
  subtitle?: string;
  items: { question: string; count: number }[];
  accent: "brand" | "warn";
}) {
  const max = items.reduce((m, x) => Math.max(m, x.count), 0) || 1;
  return (
    <section className="panel">
      <div className="panel-head">
        <h2 className="panel-title">{title}</h2>
        {subtitle && <span className="panel-hint">{subtitle}</span>}
      </div>
      <ul className="q-list">
        {items.length === 0 && <li className="panel-empty">Nothing yet.</li>}
        {items.map((q, i) => (
          <li className="q-item" key={`${q.question}-${i}`}>
            <span className="q-rank">{i + 1}</span>
            <span className="q-text" title={q.question}>{q.question}</span>
            <span className="q-bar">
              <span className={`q-fill ${accent}`} style={{ width: `${(q.count / max) * 100}%` }} />
            </span>
            <span className="q-count">{q.count}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

function LineChart({ series }: { series: DailyCount[] }) {
  const W = 560;
  const H = 220;
  const pad = { top: 16, right: 16, bottom: 26, left: 34 };

  const geom = useMemo(() => {
    if (series.length === 0) return null;
    const maxY = Math.max(1, ...series.map((d) => d.total));
    const innerW = W - pad.left - pad.right;
    const innerH = H - pad.top - pad.bottom;
    const x = (i: number) =>
      pad.left + (series.length === 1 ? innerW / 2 : (i / (series.length - 1)) * innerW);
    const y = (v: number) => pad.top + innerH - (v / maxY) * innerH;
    const line = (key: "answered" | "refused" | "total") =>
      series.map((d, i) => `${i === 0 ? "M" : "L"}${x(i).toFixed(1)},${y(d[key]).toFixed(1)}`).join(" ");
    const area = (key: "answered" | "refused" | "total") =>
      `${line(key)} L${x(series.length - 1).toFixed(1)},${(pad.top + innerH).toFixed(1)} L${x(0).toFixed(
        1
      )},${(pad.top + innerH).toFixed(1)} Z`;
    const ticks = [0, 0.25, 0.5, 0.75, 1].map((f) => ({
      yv: Math.round(maxY * (1 - f)),
      y: pad.top + innerH * f,
    }));
    return { x, line, area, ticks };
  }, [series]);

  if (!geom) return <div className="panel-empty">No activity yet.</div>;

  const labelEvery = Math.ceil(series.length / 6);

  return (
    <svg className="line-chart" viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img">
      <defs>
        <linearGradient id="areaAnswered" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="var(--chart-area)" />
          <stop offset="100%" stopColor="transparent" />
        </linearGradient>
      </defs>

      {geom.ticks.map((t, i) => (
        <g key={i}>
          <line className="grid-line" x1={pad.left} y1={t.y} x2={W - pad.right} y2={t.y} />
          <text className="axis-label" x={pad.left - 8} y={t.y + 3} textAnchor="end">
            {t.yv}
          </text>
        </g>
      ))}

      <path className="area-answered" d={geom.area("answered")} fill="url(#areaAnswered)" />
      <path className="series-answered" d={geom.line("answered")} />
      <path className="series-refused" d={geom.line("refused")} />

      {series.map((d, i) =>
        i % labelEvery === 0 || i === series.length - 1 ? (
          <text key={i} className="axis-label" x={geom.x(i)} y={H - 8} textAnchor="middle">
            {d.date.slice(5)}
          </text>
        ) : null
      )}
    </svg>
  );
}
