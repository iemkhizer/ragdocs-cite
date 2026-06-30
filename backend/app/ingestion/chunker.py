"""Semantic chunker.

Splits `Document` sections into embeddable `Chunk` objects along *meaningful*
boundaries (paragraphs and sentences) rather than arbitrary character counts,
while respecting a target size and adding a small overlap for context continuity.
Every chunk inherits the document's source-aware metadata and is assigned a
stable, deterministic id so re-ingestion updates points instead of duplicating.
"""

from __future__ import annotations

import re
import uuid

from app.config import get_settings
from app.models.schemas import Chunk, Document

# Stable namespace for deterministic chunk ids (uuid5).
_CHUNK_NAMESPACE = uuid.UUID("6f9619ff-8b86-d011-b42d-00c04fc964ff")

_PARAGRAPH_SPLIT = re.compile(r"\n\s*\n+")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


def _split_paragraphs(text: str) -> list[str]:
    parts = _PARAGRAPH_SPLIT.split(text)
    # Single-newline lines are also meaningful boundaries (e.g. PDF/section lines).
    paragraphs: list[str] = []
    for part in parts:
        for line in part.split("\n"):
            stripped = line.strip()
            if stripped:
                paragraphs.append(stripped)
    return paragraphs


def _split_long_paragraph(paragraph: str, max_chars: int) -> list[str]:
    """Break an oversized paragraph on sentence boundaries, then hard-wrap."""

    sentences = _SENTENCE_SPLIT.split(paragraph)
    pieces: list[str] = []
    buffer = ""
    for sentence in sentences:
        if len(buffer) + len(sentence) + 1 <= max_chars:
            buffer = f"{buffer} {sentence}".strip()
        else:
            if buffer:
                pieces.append(buffer)
            if len(sentence) <= max_chars:
                buffer = sentence
            else:
                # Hard-wrap a single very long sentence.
                for i in range(0, len(sentence), max_chars):
                    pieces.append(sentence[i : i + max_chars])
                buffer = ""
    if buffer:
        pieces.append(buffer)
    return pieces


def _pack(paragraphs: list[str], max_chars: int) -> list[str]:
    """Greedily merge paragraphs into chunks up to `max_chars`."""

    chunks: list[str] = []
    buffer = ""
    for paragraph in paragraphs:
        units = [paragraph] if len(paragraph) <= max_chars else _split_long_paragraph(paragraph, max_chars)
        for unit in units:
            if not buffer:
                buffer = unit
            elif len(buffer) + len(unit) + 1 <= max_chars:
                buffer = f"{buffer}\n{unit}"
            else:
                chunks.append(buffer)
                buffer = unit
    if buffer:
        chunks.append(buffer)
    return chunks


def _apply_overlap(chunks: list[str], overlap: int) -> list[str]:
    """Prepend the tail of the previous chunk to each chunk for context."""

    if overlap <= 0 or len(chunks) <= 1:
        return chunks
    result = [chunks[0]]
    for i in range(1, len(chunks)):
        prev_tail = chunks[i - 1][-overlap:]
        result.append(f"{prev_tail}\n{chunks[i]}")
    return result


def chunk_document(document: Document) -> list[Chunk]:
    """Chunk a single `Document` into `Chunk` objects with metadata."""

    settings = get_settings()
    max_chars = settings.chunk_max_chars
    overlap = settings.chunk_overlap_chars
    min_chars = settings.chunk_min_chars

    paragraphs = _split_paragraphs(document.text)
    if not paragraphs:
        return []

    raw_chunks = _pack(paragraphs, max_chars)

    # Merge a tiny trailing chunk back into its predecessor.
    if len(raw_chunks) >= 2 and len(raw_chunks[-1]) < min_chars:
        raw_chunks[-2] = f"{raw_chunks[-2]}\n{raw_chunks[-1]}"
        raw_chunks.pop()

    raw_chunks = [c for c in raw_chunks if len(c.strip()) >= min_chars or len(raw_chunks) == 1]
    raw_chunks = _apply_overlap(raw_chunks, overlap)

    chunks: list[Chunk] = []
    for position, text in enumerate(raw_chunks):
        seed = f"{document.source_name}|{document.url_or_page}|{document.section_title}|{position}"
        chunk_id = str(uuid.uuid5(_CHUNK_NAMESPACE, seed))
        chunks.append(
            Chunk(
                chunk_id=chunk_id,
                source_type=document.source_type,
                source_name=document.source_name,
                section_title=document.section_title,
                url_or_page=document.url_or_page,
                text=text.strip(),
                position=position,
                extra=document.extra,
            )
        )
    return chunks


def chunk_documents(documents: list[Document]) -> list[Chunk]:
    """Chunk many documents, preserving order."""

    chunks: list[Chunk] = []
    for document in documents:
        chunks.extend(chunk_document(document))
    return chunks
