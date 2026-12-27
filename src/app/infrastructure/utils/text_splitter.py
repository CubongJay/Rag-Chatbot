import logging
from functools import lru_cache
from typing import Dict, List, Optional, Tuple

import tiktoken
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config.settings import get_settings
from app.domain.entities.document import Document

logger = logging.getLogger(__name__)

# Encoding used by text-embedding-3-small.
ENCODING_NAME = "cl100k_base"
SEPARATORS = ["\n\n", "\n", ". ", "? ", "! ", " ", ""]

Page = Tuple[Optional[int], str]


@lru_cache(maxsize=1)
def _get_encoder() -> tiktoken.Encoding:
    try:
        return tiktoken.get_encoding(ENCODING_NAME)
    except Exception:
        logger.error(
            "Could not load the %s tokenizer. It is downloaded on first use; "
            "pre-warm TIKTOKEN_CACHE_DIR in offline environments.",
            ENCODING_NAME,
            exc_info=True,
        )
        raise


def count_tokens(text: str) -> int:
    return len(_get_encoder().encode(text, disallowed_special=()))


@lru_cache(maxsize=8)
def _get_splitter(
    chunk_size: int, overlap: int
) -> RecursiveCharacterTextSplitter:
    return RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=overlap,
        length_function=count_tokens,
        separators=SEPARATORS,
        keep_separator="end",
        strip_whitespace=True,
    )


def split_text_into_documents(
    text: str,
    chunk_size: Optional[int] = None,
    overlap: Optional[int] = None,
    metadata: Optional[Dict] = None,
) -> List[Document]:
    """Split text into token-sized chunks, preferring natural boundaries.

    Sizes are in tokens and default to the CHUNK_*_TOKENS settings.
    """
    if chunk_size is None or overlap is None:
        settings = get_settings()
        chunk_size = chunk_size or settings.chunk_size_tokens
        overlap = settings.chunk_overlap_tokens if overlap is None else overlap
    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")

    splitter = _get_splitter(chunk_size, overlap)
    return [
        Document(content=piece, metadata=dict(metadata) if metadata else None)
        for piece in splitter.split_text(text)
        if piece.strip()
    ]


def split_pages_into_chunks(
    pages: List[Page],
    metadata: Optional[Dict] = None,
    chunk_size: Optional[int] = None,
    overlap: Optional[int] = None,
) -> List[Document]:
    """Chunk each page on its own, numbering chunks across the document.

    A sentence that crosses a page break is split at the break. Each chunk
    carries `page_number` (None for plain text) and a running `chunk_index`.
    """
    chunks: List[Document] = []
    for page_number, text in pages:
        for doc in split_text_into_documents(text, chunk_size, overlap):
            chunks.append(
                Document(
                    content=doc.content,
                    metadata={
                        **(metadata or {}),
                        "page_number": page_number,
                        "chunk_index": len(chunks),
                    },
                )
            )
    return chunks
