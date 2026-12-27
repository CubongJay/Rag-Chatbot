import os
from typing import List, Optional, Tuple

import pypdf

Page = Tuple[Optional[int], str]


def extract_pages(file_path: str) -> List[Page]:
    """Return (page_number, text) pairs, skipping pages with no text.

    PDFs give 1-based page numbers; plain text is one page numbered None.
    """
    if os.path.splitext(file_path)[1].lower() == ".pdf":
        reader = pypdf.PdfReader(file_path)
        pages: List[Page] = []
        for number, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if text:
                pages.append((number, text))
        return pages

    with open(file_path, "r", encoding="utf-8") as f:
        text = f.read()
    return [(None, text)] if text.strip() else []
