"""Analytics API router.

  - GET /analytics            -> aggregated usage JSON (AnalyticsResponse)
  - GET /analytics/dashboard  -> a simple self-contained HTML dashboard

The dashboard highlights the most common questions and, importantly, the
questions the bot could not answer -- a direct signal of documentation gaps.
"""

from __future__ import annotations

import html

from fastapi import APIRouter, Query
from fastapi.responses import HTMLResponse

from app.analytics.store import get_analytics
from app.models.schemas import AnalyticsResponse

router = APIRouter(tags=["analytics"])


@router.get("/analytics", response_model=AnalyticsResponse)
def analytics(limit: int = Query(default=10, ge=1, le=100)) -> AnalyticsResponse:
    """Return aggregated usage analytics."""

    return get_analytics(limit=limit)


def _rows(items: list, cols: tuple[str, str]) -> str:
    if not items:
        return '<tr><td colspan="2" class="empty">No data yet.</td></tr>'
    out = []
    for it in items:
        label = html.escape(str(getattr(it, cols[0])))
        count = getattr(it, cols[1])
        out.append(f"<tr><td>{label}</td><td class='num'>{count}</td></tr>")
    return "".join(out)


@router.get("/analytics/dashboard", response_class=HTMLResponse)
def dashboard() -> HTMLResponse:
    """Render a minimal analytics dashboard."""

    data = get_analytics(limit=10)
    pct = round(data.refusal_rate * 100, 1)

    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Analytics - RAG Citations Chatbot</title>
<style>
  body {{ font-family: system-ui, sans-serif; margin: 0; background: #0b1120; color: #e6ecf7; }}
  .wrap {{ max-width: 880px; margin: 0 auto; padding: 32px 20px; }}
  h1 {{ font-size: 22px; }}
  .cards {{ display: flex; gap: 14px; flex-wrap: wrap; margin: 20px 0; }}
  .card {{ background: #111c34; border: 1px solid rgba(148,163,184,.18); border-radius: 12px;
           padding: 16px 20px; flex: 1; min-width: 140px; }}
  .card .v {{ font-size: 28px; font-weight: 700; }}
  .card .l {{ color: #94a3b8; font-size: 13px; }}
  h2 {{ font-size: 15px; margin: 26px 0 8px; color: #cbd5e1; }}
  table {{ width: 100%; border-collapse: collapse; background: #111c34;
           border: 1px solid rgba(148,163,184,.18); border-radius: 12px; overflow: hidden; }}
  td {{ padding: 10px 14px; border-bottom: 1px solid rgba(148,163,184,.12); font-size: 14px; }}
  tr:last-child td {{ border-bottom: none; }}
  td.num {{ text-align: right; color: #a5b4fc; font-variant-numeric: tabular-nums; width: 80px; }}
  td.empty {{ color: #94a3b8; text-align: center; }}
  .warn {{ color: #fbbf24; }}
</style></head>
<body><div class="wrap">
  <h1>Usage analytics</h1>
  <div class="cards">
    <div class="card"><div class="v">{data.total_queries}</div><div class="l">Total questions</div></div>
    <div class="card"><div class="v">{data.answered}</div><div class="l">Answered</div></div>
    <div class="card"><div class="v warn">{data.refused}</div><div class="l">Refused</div></div>
    <div class="card"><div class="v">{pct}%</div><div class="l">Refusal rate</div></div>
  </div>

  <h2>Most common questions</h2>
  <table>{_rows(data.top_questions, ("question", "count"))}</table>

  <h2 class="warn">Unanswered questions (documentation gaps)</h2>
  <table>{_rows(data.unanswered_questions, ("question", "count"))}</table>

  <h2>Most-used sources</h2>
  <table>{_rows(data.top_sources, ("source_name", "count"))}</table>
</div></body></html>"""

    return HTMLResponse(content=page)
