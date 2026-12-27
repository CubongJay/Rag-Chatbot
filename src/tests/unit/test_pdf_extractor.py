from unittest.mock import Mock, patch

import pypdf

from app.infrastructure.utils.pdf_extractor import extract_pages


def _page(text):
    page = Mock()
    page.extract_text.return_value = text
    return page


def test_pdf_pages_are_numbered_from_one_and_empty_pages_skipped(tmp_path):
    path = tmp_path / "doc.pdf"
    path.write_bytes(b"%PDF")
    reader = Mock(
        pages=[_page("First"), _page(None), _page("  "), _page(" Last ")]
    )
    with patch(
        "app.infrastructure.utils.pdf_extractor.pypdf.PdfReader",
        return_value=reader,
    ):
        assert extract_pages(str(path)) == [(1, "First"), (4, "Last")]


def test_blank_pdf_has_no_extractable_pages(tmp_path):
    path = tmp_path / "blank.pdf"
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=200, height=200)
    with open(path, "wb") as f:
        writer.write(f)
    assert extract_pages(str(path)) == []


def test_text_file_is_a_single_unnumbered_page(tmp_path):
    path = tmp_path / "notes.txt"
    path.write_text("hello\nworld", encoding="utf-8")
    assert extract_pages(str(path)) == [(None, "hello\nworld")]


def test_blank_text_file_has_no_pages(tmp_path):
    path = tmp_path / "empty.txt"
    path.write_text("  \n", encoding="utf-8")
    assert extract_pages(str(path)) == []


def _text_pdf(page_texts):
    """Build a minimal valid PDF whose pages contain the given strings."""
    objects = []

    def add(body):
        objects.append(body)
        return len(objects)

    catalog = add("")
    pages = add("")
    font = add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    kids = []
    for text in page_texts:
        stream = f"BT /F1 12 Tf 20 100 Td ({text}) Tj ET"
        content = add(
            f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream"
        )
        page = add(
            f"<< /Type /Page /Parent {pages} 0 R /MediaBox [0 0 300 200] "
            f"/Contents {content} 0 R /Resources << /Font << /F1 {font} 0 R >> >> >>"
        )
        kids.append(f"{page} 0 R")
    objects[catalog - 1] = f"<< /Type /Catalog /Pages {pages} 0 R >>"
    objects[pages - 1] = (
        f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"
    )

    out = "%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out.encode("latin-1")))
        out += f"{number} 0 obj\n{body}\nendobj\n"
    xref_at = len(out.encode("latin-1"))
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n"
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root {catalog} 0 R >>\n"
        f"startxref\n{xref_at}\n%%EOF\n"
    )
    return out.encode("latin-1")


def test_real_pdf_pages_keep_their_numbers_and_text(tmp_path):
    path = tmp_path / "real.pdf"
    path.write_bytes(_text_pdf(["Jupiter is huge", "", "Saturn has rings"]))

    pages = extract_pages(str(path))

    assert [number for number, _ in pages] == [1, 3]
    assert "Jupiter is huge" in pages[0][1]
    assert "Saturn has rings" in pages[1][1]
