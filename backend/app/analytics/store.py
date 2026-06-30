"""Usage analytics store (SQLite).

Logs every question, whether it was answered or refused, the confidence, and the
sources that contributed to the answer. Aggregations surface the most common
questions, the questions the bot could not answer (documentation gaps), and the
most-used sources.

Uses the Python stdlib `sqlite3` with a fresh connection per operation, which is
safe under FastAPI's threadpool. Analytics is best-effort: callers wrap writes so
a logging failure never breaks chat.
"""

from __future__ import annotations

import json
import logging
import os
import sqlite3
from collections import Counter
from datetime import datetime, timezone

from app.config import get_settings
from app.models.schemas import (
    AnalyticsResponse,
    DailyCount,
    QuestionCount,
    RetrievedChunk,
    SourceCount,
)

logger = logging.getLogger("ragdocs.analytics")

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS query_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    question TEXT NOT NULL,
    question_norm TEXT NOT NULL,
    refused INTEGER NOT NULL,
    confidence REAL,
    confidence_label TEXT,
    num_retrieved INTEGER,
    top_sources TEXT
);
"""


def _db_path() -> str:
    return get_settings().analytics_db_path


def _connect() -> sqlite3.Connection:
    path = _db_path()
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create the analytics table if it does not exist."""

    with _connect() as conn:
        conn.execute(_CREATE_TABLE)


def log_query(
    question: str,
    refused: bool,
    confidence: float,
    confidence_label: str,
    retrieved_chunks: list[RetrievedChunk],
) -> None:
    """Record one query. Best-effort: never raises to the caller."""

    try:
        # Distinct source names that were retrieved for this query.
        sources: list[str] = []
        for chunk in retrieved_chunks:
            if chunk.source_name not in sources:
                sources.append(chunk.source_name)

        with _connect() as conn:
            conn.execute(_CREATE_TABLE)
            conn.execute(
                """
                INSERT INTO query_log
                    (ts, question, question_norm, refused, confidence,
                     confidence_label, num_retrieved, top_sources)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    datetime.now(timezone.utc).isoformat(),
                    question,
                    question.strip().lower(),
                    1 if refused else 0,
                    confidence,
                    confidence_label,
                    len(retrieved_chunks),
                    json.dumps(sources),
                ),
            )
    except Exception:  # analytics must never break the chat path
        logger.exception("Failed to log query analytics")


def get_analytics(limit: int = 10) -> AnalyticsResponse:
    """Aggregate logged queries into usage analytics."""

    with _connect() as conn:
        conn.execute(_CREATE_TABLE)

        total = conn.execute("SELECT COUNT(*) AS c FROM query_log").fetchone()["c"]
        refused = conn.execute(
            "SELECT COUNT(*) AS c FROM query_log WHERE refused = 1"
        ).fetchone()["c"]
        answered = total - refused

        top_questions = [
            QuestionCount(question=row["question"], count=row["c"])
            for row in conn.execute(
                """
                SELECT MIN(question) AS question, COUNT(*) AS c
                FROM query_log GROUP BY question_norm ORDER BY c DESC, question_norm LIMIT ?
                """,
                (limit,),
            )
        ]

        unanswered = [
            QuestionCount(question=row["question"], count=row["c"])
            for row in conn.execute(
                """
                SELECT MIN(question) AS question, COUNT(*) AS c
                FROM query_log WHERE refused = 1
                GROUP BY question_norm ORDER BY c DESC, question_norm LIMIT ?
                """,
                (limit,),
            )
        ]

        # Aggregate source usage from answered queries' stored source lists.
        source_counter: Counter[str] = Counter()
        for row in conn.execute(
            "SELECT top_sources FROM query_log WHERE refused = 0 AND top_sources IS NOT NULL"
        ):
            try:
                for name in json.loads(row["top_sources"]):
                    source_counter[name] += 1
            except (json.JSONDecodeError, TypeError):
                continue

        # Daily volume (last 30 days with activity), answered vs. refused.
        over_time = [
            DailyCount(
                date=row["day"],
                answered=row["answered"],
                refused=row["refused"],
                total=row["total"],
            )
            for row in reversed(
                conn.execute(
                    """
                    SELECT date(ts) AS day,
                           SUM(CASE WHEN refused = 0 THEN 1 ELSE 0 END) AS answered,
                           SUM(CASE WHEN refused = 1 THEN 1 ELSE 0 END) AS refused,
                           COUNT(*) AS total
                    FROM query_log
                    GROUP BY day ORDER BY day DESC LIMIT 30
                    """
                ).fetchall()
            )
        ]

    top_sources = [
        SourceCount(source_name=name, count=count)
        for name, count in source_counter.most_common(limit)
    ]

    refusal_rate = round(refused / total, 4) if total else 0.0

    return AnalyticsResponse(
        total_queries=total,
        answered=answered,
        refused=refused,
        refusal_rate=refusal_rate,
        top_questions=top_questions,
        unanswered_questions=unanswered,
        top_sources=top_sources,
        over_time=over_time,
    )
