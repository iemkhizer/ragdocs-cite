"""Seed the vector index with the bundled demo sources.

Ingests the sample changelog PDF and the sample OpenAPI spec out of the box.
Optionally also ingests the sample docs site if you serve it and pass its URL.

Examples:
    # PDF + OpenAPI only (no network needed beyond OpenAI embeddings):
    python scripts/seed_demo.py --reset

    # Also include the docs site (serve it first):
    #   python -m http.server 9000 --directory sample_data/docs
    python scripts/seed_demo.py --reset --docs-url http://localhost:9000/sitemap.xml

Requires OPENAI_API_KEY (for embeddings) and a reachable Qdrant (QDRANT_URL).
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.ingestion.pipeline import ingest  # noqa: E402
from app.models.schemas import IngestRequest, IngestSource, SourceType  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLE_DIR = os.path.join(os.path.dirname(HERE), "sample_data")


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the index with demo sources.")
    parser.add_argument("--reset", action="store_true", help="Drop and recreate the collection.")
    parser.add_argument(
        "--docs-url",
        default=None,
        help="Optional sitemap/page URL for the served sample docs site.",
    )
    args = parser.parse_args()

    pdf_path = os.path.join(SAMPLE_DIR, "changelog.pdf")
    spec_path = os.path.join(SAMPLE_DIR, "openapi.yaml")

    sources = [
        IngestSource(type=SourceType.pdf, path=pdf_path, name="Acme Cloud Changelog"),
        IngestSource(type=SourceType.openapi, path=spec_path, name="Acme Cloud API"),
    ]
    if args.docs_url:
        sources.append(
            IngestSource(type=SourceType.web, path=args.docs_url, name="Acme Cloud Docs")
        )

    result = ingest(IngestRequest(sources=sources, reset=args.reset))

    print(
        f"\nSeeded '{result.collection}': {result.total_documents} docs, "
        f"{result.total_chunks} chunks, {result.total_embedded} embedded\n"
    )
    for report in result.sources:
        status = f"ERROR: {report.error}" if report.error else "ok"
        print(f"- [{report.type.value}] {report.name}: {report.chunks} chunks -> {status}")


if __name__ == "__main__":
    main()
