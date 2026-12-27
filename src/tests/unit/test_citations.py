import pytest

from app.domain.citations import (
    REFUSAL_PHRASE,
    build_context,
    parse_citation_indices,
    select_citations,
)
from app.domain.entities.document import DocumentChunk


def _chunk(i, file_name="solar.pdf", page=3):
    return DocumentChunk(
        content=f"text {i}",
        metadata={
            "document_id": f"doc-{i}",
            "file_name": file_name,
            "page_number": page,
            "chunk_index": i,
        },
    )


@pytest.mark.parametrize(
    "answer,expected",
    [
        ("It is big [1].", [1]),
        ("Big [1][2].", [1, 2]),
        ("Big [1, 2].", [1, 2]),
        ("Big [2,1].", [2, 1]),
        ("Big [1; 3].", [1, 3]),
        ("Big [9].", []),
        ("Big [0].", []),
        ("Big [1] and again [1].", [1]),
        ("Big [1-3].", []),
        ("No markers at all.", []),
    ],
)
def test_parse_citation_indices(answer, expected):
    assert parse_citation_indices(answer, 3) == expected


def test_build_context_numbers_blocks_with_source_and_page():
    context = build_context([_chunk(1), _chunk(2, "notes.txt", None)])
    assert context == (
        "[1] (solar.pdf, p.3)\ntext 1\n\n[2] (notes.txt)\ntext 2"
    )


def test_cited_chunks_are_returned_in_cited_order():
    chunks = [_chunk(1), _chunk(2), _chunk(3)]
    citations = select_citations("Answer [3] and [1].", chunks)
    assert [c["chunk_index"] for c in citations] == [3, 1]
    assert citations[0] == {
        "document_id": "doc-3",
        "file_name": "solar.pdf",
        "page": 3,
        "chunk_index": 3,
    }


def test_refusal_returns_no_citations():
    assert select_citations(REFUSAL_PHRASE, [_chunk(1)]) == []


def test_refusal_with_curly_apostrophe_returns_no_citations():
    answer = REFUSAL_PHRASE.replace("'", "’")
    assert select_citations(answer, [_chunk(1)]) == []


def test_uncited_answer_falls_back_to_all_retrieved_chunks():
    chunks = [_chunk(1), _chunk(2)]
    assert len(select_citations("A confident answer.", chunks)) == 2


def test_out_of_range_markers_fall_back_to_all_retrieved_chunks():
    assert len(select_citations("Answer [7].", [_chunk(1)])) == 1


def test_no_retrieved_chunks_gives_no_citations():
    assert select_citations("Answer [1].", []) == []
