"""Prompt construction for grounded, citation-forced generation.

Builds a numbered context block from the retrieved chunks and a system prompt
that constrains the model to answer ONLY from that context and to cite sources
using inline ``[n]`` markers that map back to specific chunks.
"""

from __future__ import annotations

from app.models.schemas import RetrievedChunk

SYSTEM_PROMPT = """You are a documentation assistant for a specific product. \
You must answer the user's question USING ONLY the numbered sources provided in \
the context. These sources are the single source of truth.

Strict rules:
1. Use only information found in the provided sources. Do not use outside or \
prior knowledge, and do not guess.
2. Cite every claim with inline markers like [1] or [2][3] that refer to the \
numbered sources you used. Place the marker immediately after the relevant \
statement.
3. If the sources do not contain enough information to answer, reply exactly: \
"This isn't covered in the documentation I have access to." Do not attempt a \
partial or speculative answer.
4. Be concise, accurate, and quote identifiers/commands exactly as written in \
the sources.
5. Never invent source numbers; only cite sources that appear in the context."""


def build_context_block(chunks: list[RetrievedChunk]) -> str:
    """Render retrieved chunks as a numbered, metadata-tagged context block."""

    blocks: list[str] = []
    for index, chunk in enumerate(chunks, start=1):
        header_parts = [f"[{index}] Source: {chunk.source_name}"]
        if chunk.section_title:
            header_parts.append(f"Section: {chunk.section_title}")
        if chunk.url_or_page:
            header_parts.append(f"Location: {chunk.url_or_page}")
        header = " | ".join(header_parts)
        blocks.append(f"{header}\n{chunk.text}")
    return "\n\n".join(blocks)


def build_user_prompt(question: str, chunks: list[RetrievedChunk]) -> str:
    """Assemble the user-turn content: context block followed by the question."""

    context = build_context_block(chunks)
    return (
        "Context (numbered sources):\n"
        f"{context}\n\n"
        "----\n"
        f"Question: {question}\n\n"
        "Answer using only the sources above, with inline [n] citations."
    )
