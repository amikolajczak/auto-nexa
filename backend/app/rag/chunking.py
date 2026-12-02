"""Structure-aware chunking of knowledge-base Markdown.

1. Split on headings (#, ##, ###): a chunk never spans two sections.
2. A section longer than `max_chars` is split on paragraphs, then on sentences, and only as
   a last resort on whitespace, so words are never cut. Consecutive chunks of one section
   share one unit (sentence or paragraph) of overlap, so an answer straddling the boundary
   is still found in one piece.
3. The text that gets embedded is prefixed with "document title > section heading". A short
   FAQ answer such as "You have 30 days" is meaningless without that context. The stored
   chunk content stays clean for display in citations.
"""

import re
from dataclasses import dataclass

DEFAULT_MAX_CHARS = 800  # ~200 tokens: well inside e5's 512-token input limit
# Bump when chunk boundaries or embedding_text() change: part of each document's content
# hash, so the next reindex re-embeds everything.
CHUNKER_VERSION = 2

_HEADING = re.compile(r"^(#{1,3})\s+(.+?)\s*$")
_PARAGRAPH_BREAK = re.compile(r"\n\s*\n")
_SENTENCE_END = re.compile(r"(?<=[.!?…])\s+")


@dataclass(frozen=True)
class Chunk:
    heading: str | None
    content: str


def chunk_markdown(text: str, max_chars: int = DEFAULT_MAX_CHARS) -> list[Chunk]:
    chunks: list[Chunk] = []
    heading: str | None = None
    lines: list[str] = []

    def flush() -> None:
        body = "\n".join(lines).strip()
        if body:
            chunks.extend(Chunk(heading, part) for part in _split_section(body, max_chars))

    for line in text.splitlines():
        match = _HEADING.match(line)
        if match:
            flush()
            heading, lines = match.group(2), []
        else:
            lines.append(line)
    flush()
    return chunks


def embedding_text(title: str, chunk: Chunk) -> str:
    """Text sent to the embedding model: the chunk with its place in the document."""
    path = title if not chunk.heading or chunk.heading == title else f"{title} > {chunk.heading}"
    return f"{path}\n\n{chunk.content}"


def _split_section(body: str, max_chars: int) -> list[str]:
    if len(body) <= max_chars:
        return [body]
    units = [unit for paragraph in _PARAGRAPH_BREAK.split(body) for unit in _units(paragraph.strip(), max_chars)]
    return _pack(units, max_chars)


def _units(paragraph: str, max_chars: int) -> list[str]:
    """A paragraph that fits, else its sentences; an oversized sentence is split on whitespace."""
    if len(paragraph) <= max_chars:
        return [paragraph] if paragraph else []
    units: list[str] = []
    for sentence in _SENTENCE_END.split(paragraph):
        if len(sentence) <= max_chars:
            units.append(sentence)
            continue
        current = ""
        for word in sentence.split():
            if current and len(current) + 1 + len(word) > max_chars:
                units.append(current)
                current = word
            else:
                current = f"{current} {word}".strip()
        if current:
            units.append(current)
    return units


def _pack(units: list[str], max_chars: int) -> list[str]:
    """Greedily join units up to max_chars; each new chunk repeats the previous chunk's last unit if it fits."""
    chunks: list[list[str]] = [[]]
    for unit in units:
        current = chunks[-1]
        if current and len(" ".join([*current, unit])) > max_chars:
            overlap = current[-1] if len(current) > 1 and len(current[-1]) + 1 + len(unit) <= max_chars else None
            chunks.append([overlap, unit] if overlap else [unit])
        else:
            current.append(unit)
    return [" ".join(chunk) for chunk in chunks if chunk]
