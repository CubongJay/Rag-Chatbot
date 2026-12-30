from uuid import uuid4

from app.domain.interfaces.file_storage import document_storage_key


def test_key_is_built_from_session_document_and_extension():
    session_id, document_id = uuid4(), uuid4()

    key = document_storage_key(session_id, document_id, "Report.pdf")

    assert key == f"documents/{session_id}/{document_id}.pdf"


def test_key_lowercases_the_extension():
    key = document_storage_key(uuid4(), uuid4(), "NOTES.TXT")

    assert key.endswith(".txt")


def test_key_never_contains_the_client_file_name():
    key = document_storage_key(uuid4(), uuid4(), "../../secret name.pdf")

    assert "secret" not in key
    assert ".." not in key
