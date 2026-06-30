"""Generate the sample changelog PDF used by the demo.

Run:
    python sample_data/generate_changelog_pdf.py

Produces `sample_data/changelog.pdf` with headings (larger font) and body text so
the layout-aware PDF loader has real structure to extract.
"""

from __future__ import annotations

import os

import fitz  # PyMuPDF

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "changelog.pdf")

SECTIONS = [
    (
        "Release 2.4.0 - June 2026",
        [
            "Added an endpoint to rotate API keys without downtime.",
            "Streaming responses are now available on the chat API.",
            "Improved rate-limit headers on all endpoints.",
        ],
    ),
    (
        "Release 2.3.0 - April 2026",
        [
            "Introduced refresh tokens for longer-lived sessions.",
            "Projects can now be filtered by status via a query parameter.",
            "Fixed a bug where masked API key secrets were occasionally cached.",
        ],
    ),
    (
        "Release 2.2.0 - February 2026",
        [
            "Launched the public OpenAPI specification.",
            "Added pagination to the list projects endpoint.",
            "Deprecated the legacy v1 authentication flow.",
        ],
    ),
]


def main() -> None:
    doc = fitz.open()
    page = doc.new_page()
    y = 60
    page.insert_text((60, y), "Acme Cloud Changelog", fontsize=24)
    y += 40
    for title, items in SECTIONS:
        page.insert_text((60, y), title, fontsize=16)
        y += 26
        for item in items:
            page.insert_text((72, y), f"- {item}", fontsize=11)
            y += 20
        y += 16
        if y > 740:
            page = doc.new_page()
            y = 60
    doc.save(OUT)
    doc.close()
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
