"""Configurable text chunking with overlap."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TextChunk:
    index: int
    text: str
    char_start: int
    char_end: int


def chunk_text(text: str, *, chunk_size: int = 700, chunk_overlap: int = 120) -> list[TextChunk]:
    """Split cleaned text into overlapping chunks respecting paragraph/word boundaries."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be > 0")
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be >= 0 and < chunk_size")

    cleaned = text.strip()
    if not cleaned:
        return []

    chunks: list[TextChunk] = []
    start = 0
    idx = 0
    length = len(cleaned)

    while start < length:
        end = min(start + chunk_size, length)
        if end < length:
            # Prefer breaking at paragraph, newline, or space near end of window
            for sep in ("\n\n", "\n", ". ", " "):
                pos = cleaned.rfind(sep, start + chunk_size // 2, end)
                if pos != -1:
                    end = pos + len(sep)
                    break
        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(TextChunk(index=idx, text=piece, char_start=start, char_end=end))
            idx += 1
        if end >= length:
            break
        start = max(start + 1, end - chunk_overlap)

    return chunks
