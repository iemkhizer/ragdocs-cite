"""PDF loader (PyMuPDF).

Extracts clean text from a PDF with layout awareness: it inspects font sizes to
detect headings, splits each page into heading-delimited sections, and tags each
section with its page number so citations can point at a specific page.
"""

from __future__ import annotations

import os

import fitz  # PyMuPDF

from app.models.schemas import Document, SourceType


def _line_text(line: dict) -> str:
    """Join the spans of a single text line into one string."""

    return "".join(span.get("text", "") for span in line.get("spans", [])).strip()


def _line_max_size(line: dict) -> float:
    """Largest font size among the spans on a line (0 if empty)."""

    sizes = [span.get("size", 0.0) for span in line.get("spans", [])]
    return max(sizes) if sizes else 0.0


def _line_is_bold(line: dict) -> bool:
    """Heuristic: a line is bold if any span flags it bold or names a bold font."""

    for span in line.get("spans", []):
        flags = span.get("flags", 0)
        font = span.get("font", "").lower()
        if flags & 16 or "bold" in font:  # bit 4 of PyMuPDF span flags => bold
            return True
    return False


def load_pdf(path: str, source_name: str | None = None) -> list[Document]:
    """Parse a PDF into heading-delimited `Document` sections.

    Args:
        path: Filesystem path to the PDF.
        source_name: Optional display name; defaults to the file's base name.

    Returns:
        A list of `Document` objects, one per detected section.
    """

    if not os.path.exists(path):
        raise FileNotFoundError(f"PDF not found: {path}")

    name = source_name or os.path.basename(path)
    documents: list[Document] = []

    with fitz.open(path) as pdf:
        # A document-wide body size estimate helps decide what counts as a heading.
        all_sizes: list[float] = []
        for page in pdf:
            data = page.get_text("dict")
            for block in data.get("blocks", []):
                for line in block.get("lines", []):
                    size = _line_max_size(line)
                    if size:
                        all_sizes.append(round(size, 1))
        body_size = _median(all_sizes) if all_sizes else 0.0
        heading_threshold = body_size * 1.15 if body_size else 0.0

        for page_index, page in enumerate(pdf):
            page_no = page_index + 1
            data = page.get_text("dict")

            current_title = ""
            current_lines: list[str] = []

            def flush() -> None:
                text = "\n".join(current_lines).strip()
                if text:
                    documents.append(
                        Document(
                            source_type=SourceType.pdf,
                            source_name=name,
                            section_title=current_title or f"Page {page_no}",
                            url_or_page=f"p.{page_no}",
                            text=text,
                            extra={"page": page_no},
                        )
                    )

            for block in data.get("blocks", []):
                for line in block.get("lines", []):
                    text = _line_text(line)
                    if not text:
                        continue
                    size = _line_max_size(line)
                    is_heading = (
                        heading_threshold
                        and size >= heading_threshold
                        and len(text) <= 120
                    ) or (_line_is_bold(line) and len(text) <= 80 and len(current_lines) > 0)

                    if is_heading:
                        flush()
                        current_title = text
                        current_lines = []
                    else:
                        current_lines.append(text)

            flush()

    return documents


def _median(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2
