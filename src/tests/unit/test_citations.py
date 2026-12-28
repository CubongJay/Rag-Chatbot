import pytest

from app.domain.citations import (
    REFUSAL_PHRASE,
    build_context,
    make_snippet,
    parse_citation_indices,
    resolve_citations,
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


def test_short_snippet_is_kept_whole():
    assert make_snippet("A short passage.") == "A short passage."


def test_snippet_collapses_whitespace():
    assert make_snippet("line one\n\n  line   two\t.") == "line one line two ."


def test_long_snippet_is_cut_at_a_word_boundary():
    snippet = make_snippet("alpha beta gamma delta " * 20, limit=50)
    assert snippet.endswith("…")
    assert len(snippet) <= 51
    assert snippet[:-1].split(" ")[-1] in {"alpha", "beta", "gamma", "delta"}


def test_long_text_without_spaces_is_cut_hard():
    snippet = make_snippet("x" * 500, limit=50)
    assert snippet == "x" * 50 + "…"


def test_citation_carries_a_snippet_of_the_chunk():
    result = resolve_citations("Answer [1].", [_chunk(1)])
    assert result.citations == [
        {
            "document_id": "doc-1",
            "file_name": "solar.pdf",
            "page": 3,
            "chunk_index": 1,
            "snippet": "text 1",
        }
    ]


def test_markers_are_renumbered_by_first_appearance():
    chunks = [_chunk(i) for i in range(1, 6)]
    answer = "PoW needs hardware [2][4]. PoS uses stake [1]."

    result = resolve_citations(answer, chunks)

    assert result.content == "PoW needs hardware [1][2]. PoS uses stake [3]."
    assert [c["chunk_index"] for c in result.citations] == [2, 4, 1]
    assert result.markers == [2, 4, 1]


def test_grouped_markers_are_renumbered_inside_the_brackets():
    result = resolve_citations(
        "Answer [3, 1].", [_chunk(i) for i in (1, 2, 3)]
    )

    assert result.content == "Answer [1, 2]."
    assert [c["chunk_index"] for c in result.citations] == [3, 1]


def test_swapped_numbers_are_not_renumbered_twice():
    result = resolve_citations("First [2] then [1].", [_chunk(1), _chunk(2)])

    assert result.content == "First [1] then [2]."
    assert [c["chunk_index"] for c in result.citations] == [2, 1]


def test_repeated_marker_maps_to_one_citation():
    result = resolve_citations("A [2]. B [2].", [_chunk(1), _chunk(2)])

    assert result.content == "A [1]. B [1]."
    assert [c["chunk_index"] for c in result.citations] == [2]


def test_numbers_already_in_order_are_unchanged():
    answer = "A [1]. B [2]."
    result = resolve_citations(answer, [_chunk(1), _chunk(2), _chunk(3)])

    assert result.content == answer


def test_out_of_range_markers_next_to_valid_ones_are_left_alone():
    result = resolve_citations("A [2] and [9].", [_chunk(1), _chunk(2)])

    assert result.content == "A [1] and [9]."
    assert [c["chunk_index"] for c in result.citations] == [2]


def test_refusal_returns_no_citations_and_unchanged_text():
    result = resolve_citations(REFUSAL_PHRASE, [_chunk(1)])

    assert result.citations == []
    assert result.content == REFUSAL_PHRASE


def test_refusal_with_curly_apostrophe_returns_no_citations():
    answer = REFUSAL_PHRASE.replace("'", "’")
    assert resolve_citations(answer, [_chunk(1)]).citations == []


def test_uncited_answer_falls_back_to_all_chunks_without_changing_text():
    result = resolve_citations("A confident answer.", [_chunk(1), _chunk(2)])

    assert result.content == "A confident answer."
    assert len(result.citations) == 2
    assert result.markers == []


def test_only_out_of_range_markers_fall_back_to_all_chunks():
    result = resolve_citations("Answer [7].", [_chunk(1)])

    assert result.content == "Answer [7]."
    assert len(result.citations) == 1


def test_no_retrieved_chunks_gives_no_citations():
    result = resolve_citations("Answer [1].", [])

    assert result.citations == []
    assert result.content == "Answer [1]."
