"""Section-aware overlapping text chunker for policy documents."""

import re
from dataclasses import dataclass


SECTION_HEADER_RE = re.compile(r"^(\d+\.\s+.+|#{1,3}\s+.+)$", re.MULTILINE)


@dataclass
class TextChunk:
    chunk_index: int
    section_title: str
    content: str
    token_estimate: int


def chunk_document(text: str, max_chars: int = 750, overlap_chars: int = 120) -> list[TextChunk]:
    """Split document text into section-preserving overlapping chunks."""
    if not text or not text.strip():
        return []

    lines = text.splitlines()
    sections: list[tuple[str, list[str]]] = []
    current_title = "Overview"
    current_lines: list[str] = []

    for line in lines:
        stripped = line.strip()
        if SECTION_HEADER_RE.match(stripped) and len(stripped) < 120:
            if current_lines:
                sections.append((current_title, current_lines))
            current_title = stripped.lstrip("# ").strip()
            current_lines = [stripped]
        else:
            current_lines.append(line)

    if current_lines:
        sections.append((current_title, current_lines))

    chunks: list[TextChunk] = []
    idx = 0
    for section_title, sec_lines in sections:
        block = "\n".join(sec_lines).strip()
        if not block:
            continue
        if len(block) <= max_chars:
            chunks.append(
                TextChunk(
                    chunk_index=idx,
                    section_title=section_title,
                    content=block,
                    token_estimate=max(1, len(block) // 4),
                )
            )
            idx += 1
            continue

        start = 0
        while start < len(block):
            end = min(len(block), start + max_chars)
            if end < len(block):
                newline_pos = block.rfind("\n", start + max_chars // 2, end)
                if newline_pos > start:
                    end = newline_pos
            piece = block[start:end].strip()
            if piece:
                chunks.append(
                    TextChunk(
                        chunk_index=idx,
                        section_title=section_title,
                        content=piece,
                        token_estimate=max(1, len(piece) // 4),
                    )
                )
                idx += 1
            if end >= len(block):
                break
            start = max(start + 1, end - overlap_chars)

    return chunks
