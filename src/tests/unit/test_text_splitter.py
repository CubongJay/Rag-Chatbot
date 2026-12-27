import re
from unittest.mock import Mock, patch

import pytest

from app.infrastructure.utils import text_splitter
from app.infrastructure.utils.text_splitter import (
    count_tokens,
    split_pages_into_chunks,
    split_text_into_documents,
)


def _sentences(count):
    return " ".join(
        f"Sentence number {i} is right here." for i in range(count)
    )


def test_every_chunk_is_within_the_token_limit():
    docs = split_text_into_documents(
        _sentences(200), chunk_size=60, overlap=10
    )
    assert len(docs) > 3
    assert all(count_tokens(d.content) <= 60 for d in docs)


def test_chunks_end_on_sentence_boundaries():
    docs = split_text_into_documents(
        _sentences(200), chunk_size=60, overlap=10
    )
    assert all(d.content.endswith("right here.") for d in docs)


def test_consecutive_chunks_overlap():
    docs = split_text_into_documents(
        _sentences(200), chunk_size=60, overlap=15
    )
    pattern = r"Sentence number \d+ is right here\."
    first = set(re.findall(pattern, docs[0].content))
    second = set(re.findall(pattern, docs[1].content))
    assert first & second


def test_no_redundant_tail_chunk():
    docs = split_text_into_documents(_sentences(40), chunk_size=60, overlap=10)
    contents = [d.content for d in docs]
    for i, chunk in enumerate(contents):
        assert not any(
            chunk in other for j, other in enumerate(contents) if j != i
        )


def test_short_text_is_a_single_chunk():
    docs = split_text_into_documents("Just one sentence.", 60, 10)
    assert [d.content for d in docs] == ["Just one sentence."]


@pytest.mark.parametrize("text", ["", "   ", "\n\n\n"])
def test_blank_text_gives_no_chunks(text):
    assert split_text_into_documents(text, 60, 10) == []


def test_special_token_text_does_not_raise():
    docs = split_text_into_documents("a <|endoftext|> b. " * 20, 20, 2)
    assert docs


def test_long_unbroken_string_is_still_split():
    docs = split_text_into_documents("a" * 5000, chunk_size=50, overlap=5)
    assert len(docs) > 1
    assert all(count_tokens(d.content) <= 50 for d in docs)


def test_metadata_is_copied_not_shared():
    meta = {"k": "v"}
    docs = split_text_into_documents(_sentences(100), 60, 10, metadata=meta)
    docs[0].metadata["k"] = "changed"
    assert meta == {"k": "v"}
    assert docs[1].metadata == {"k": "v"}


def test_overlap_must_be_smaller_than_chunk_size():
    with pytest.raises(ValueError):
        split_text_into_documents("text", chunk_size=10, overlap=10)


def test_sizes_default_from_settings():
    settings = Mock(chunk_size_tokens=40, chunk_overlap_tokens=5)
    with patch.object(text_splitter, "get_settings", return_value=settings):
        docs = split_text_into_documents(_sentences(100))
    assert all(count_tokens(d.content) <= 40 for d in docs)


def test_pages_carry_page_number_and_continuous_chunk_index():
    pages = [(1, _sentences(40)), (3, _sentences(40))]
    docs = split_pages_into_chunks(
        pages, metadata={"document_id": "d"}, chunk_size=60, overlap=10
    )
    assert [d.metadata["chunk_index"] for d in docs] == list(range(len(docs)))
    assert {d.metadata["page_number"] for d in docs} == {1, 3}
    assert all(d.metadata["document_id"] == "d" for d in docs)
    page_numbers = [d.metadata["page_number"] for d in docs]
    assert page_numbers == sorted(page_numbers)


def test_plain_text_has_no_page_number():
    docs = split_pages_into_chunks([(None, _sentences(10))], None, 60, 10)
    assert all(d.metadata["page_number"] is None for d in docs)


def test_no_pages_gives_no_chunks():
    assert split_pages_into_chunks([], None, 60, 10) == []
