"""Command-line ingestion runner.

Examples:
    python scripts/ingest_cli.py --pdf docs/changelog.pdf
    python scripts/ingest_cli.py --web https://docs.example.com/sitemap.xml
    python scripts/ingest_cli.py --openapi https://api.example.com/openapi.json
    python scripts/ingest_cli.py --reset \
        --pdf changelog.pdf --web https://docs.example.com/sitemap.xml \
        --openapi openapi.yaml

Multiple sources of any type may be combined in a single run.
"""

from __future__ import annotations

import argparse
import os
import sys

# Allow running as a plain script: make the backend root importable.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.models.schemas import IngestRequest, IngestSource, SourceType  # noqa: E402
from app.ingestion.pipeline import ingest  # noqa: E402


def build_request(args: argparse.Namespace) -> IngestRequest:
    sources: list[IngestSource] = []
    for path in args.pdf or []:
        sources.append(IngestSource(type=SourceType.pdf, path=path))
    for path in args.web or []:
        sources.append(IngestSource(type=SourceType.web, path=path))
    for path in args.openapi or []:
        sources.append(IngestSource(type=SourceType.openapi, path=path))
    if not sources:
        raise SystemExit("No sources given. Use --pdf / --web / --openapi.")
    return IngestRequest(sources=sources, reset=args.reset)


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest documentation sources into the vector DB.")
    parser.add_argument("--pdf", action="append", help="Path to a PDF file (repeatable).")
    parser.add_argument(
        "--web", action="append", help="Sitemap URL, site root, or page URL (repeatable)."
    )
    parser.add_argument(
        "--openapi", action="append", help="OpenAPI/Swagger spec path or URL (repeatable)."
    )
    parser.add_argument(
        "--reset", action="store_true", help="Drop and recreate the collection first."
    )
    args = parser.parse_args()

    request = build_request(args)
    result = ingest(request)

    print(f"\nCollection: {result.collection} (reset={result.reset})")
    print(
        f"Totals: {result.total_documents} documents, "
        f"{result.total_chunks} chunks, {result.total_embedded} embedded\n"
    )
    for report in result.sources:
        status = f"ERROR: {report.error}" if report.error else "ok"
        print(
            f"- [{report.type.value}] {report.name}: "
            f"{report.documents} docs / {report.chunks} chunks / "
            f"{report.embedded} embedded -> {status}"
        )


if __name__ == "__main__":
    main()
