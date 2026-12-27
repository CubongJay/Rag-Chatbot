import re
from typing import Any, Dict, List

from app.domain.entities.document import DocumentChunk

REFUSAL_PHRASE = "I don't know based on the provided documents."

_MARKER = re.compile(r"\[(\d+(?:\s*[,;]\s*\d+)*)\]")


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


def _is_refusal(answer: str) -> bool:
    normalized = answer.replace("’", "'").lower()
    return REFUSAL_PHRASE.lower() in normalized


def _to_citation(chunk: DocumentChunk) -> Dict[str, Any]:
    return {
        "document_id": chunk.metadata.get("document_id"),
        "file_name": chunk.metadata.get("file_name"),
        "page": chunk.metadata.get("page_number"),
        "chunk_index": chunk.metadata.get("chunk_index"),
    }


def select_citations(
    answer: str, chunks: List[DocumentChunk]
) -> List[Dict[str, Any]]:
    """Pick the sources to show for an answer.

    Cited blocks win. If the model cited nothing, a refusal shows no sources
    and any other answer falls back to everything that was retrieved. The
    server maps block numbers to chunks, so the model cannot invent sources.
    """
    if not chunks:
        return []

    indices = parse_citation_indices(answer, len(chunks))
    if indices:
        return [_to_citation(chunks[i - 1]) for i in indices]
    if _is_refusal(answer):
        return []
    return [_to_citation(chunk) for chunk in chunks]
