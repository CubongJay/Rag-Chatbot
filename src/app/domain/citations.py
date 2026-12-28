import re
from dataclasses import dataclass
from typing import Any, Dict, List

from app.domain.entities.document import DocumentChunk

REFUSAL_PHRASE = "I don't know based on the provided documents."
SNIPPET_LENGTH = 200

_MARKER = re.compile(r"\[(\d+(?:\s*[,;]\s*\d+)*)\]")


@dataclass
class CitationResult:
    """An answer with its markers renumbered and the sources they point to.

    `markers` holds the block numbers the model originally cited, before
    renumbering. Marker [n] in `content` matches `citations[n - 1]`.
    """

    content: str
    citations: List[Dict[str, Any]]
    markers: List[int]


def build_context(chunks: List[DocumentChunk]) -> str:
    """Number the chunks so the model can cite them as [1], [2], ..."""
    blocks = []
    for number, chunk in enumerate(chunks, start=1):
        source = chunk.metadata.get("file_name") or "document"
        page = chunk.metadata.get("page_number")
        label = f"{source}, p.{page}" if page else source
        blocks.append(f"[{number}] ({label})\n{chunk.content}")
    return "\n\n".join(blocks)


def parse_citation_indices(answer: str, source_count: int) -> List[int]:
    """Return the valid 1-based block numbers cited in the answer, in order."""
    seen: List[int] = []
    for match in _MARKER.finditer(answer):
        for raw in re.split(r"[,;]", match.group(1)):
            number = int(raw)
            if 1 <= number <= source_count and number not in seen:
                seen.append(number)
    return seen


def make_snippet(text: str, limit: int = SNIPPET_LENGTH) -> str:
    """Collapse whitespace and cut at a word boundary, ending with an ellipsis."""
    collapsed = " ".join(text.split())
    if len(collapsed) <= limit:
        return collapsed
    cut = collapsed[:limit]
    boundary = cut.rfind(" ")
    if boundary > limit // 2:
        cut = cut[:boundary]
    return cut.rstrip(" ,;:.") + "…"


def _is_refusal(answer: str) -> bool:
    normalized = answer.replace("’", "'").lower()
    return REFUSAL_PHRASE.lower() in normalized


def _to_citation(chunk: DocumentChunk) -> Dict[str, Any]:
    return {
        "document_id": chunk.metadata.get("document_id"),
        "file_name": chunk.metadata.get("file_name"),
        "page": chunk.metadata.get("page_number"),
        "chunk_index": chunk.metadata.get("chunk_index"),
        "snippet": make_snippet(chunk.content),
    }


def _renumber_markers(answer: str, mapping: Dict[int, int]) -> str:
    """Rewrite cited block numbers in one pass; unmapped numbers stay as is."""

    def rewrite(match: "re.Match[str]") -> str:
        inner = re.sub(
            r"\d+",
            lambda n: str(mapping.get(int(n.group()), n.group())),
            match.group(1),
        )
        return f"[{inner}]"

    return _MARKER.sub(rewrite, answer)


def resolve_citations(
    answer: str, chunks: List[DocumentChunk]
) -> CitationResult:
    """Pick the sources to show for an answer and renumber its markers.

    Cited blocks win: markers are renumbered 1, 2, 3 in order of first
    appearance, and the citations are listed in the same order. If the model
    cited nothing, a refusal shows no sources and any other answer falls back
    to everything that was retrieved. The server maps block numbers to chunks,
    so the model cannot invent sources.
    """
    if not chunks:
        return CitationResult(answer, [], [])

    markers = parse_citation_indices(answer, len(chunks))
    if markers:
        mapping = {old: new for new, old in enumerate(markers, start=1)}
        return CitationResult(
            content=_renumber_markers(answer, mapping),
            citations=[_to_citation(chunks[i - 1]) for i in markers],
            markers=markers,
        )
    if _is_refusal(answer):
        return CitationResult(answer, [], [])
    return CitationResult(answer, [_to_citation(c) for c in chunks], [])
