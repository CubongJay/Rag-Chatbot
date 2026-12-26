from unittest.mock import Mock, patch

import pytest

from app.config import database


@pytest.fixture(autouse=True)
def fresh_caches():
    database.get_database_engine.cache_clear()
    database.get_async_database_session.cache_clear()
    yield
    database.get_database_engine.cache_clear()
    database.get_async_database_session.cache_clear()


def test_engine_and_session_factory_are_shared():
    settings = Mock(database_url="sqlite+aiosqlite:///:memory:")
    with patch.object(database, "get_settings", return_value=settings):
        assert database.get_database_engine() is database.get_database_engine()
        assert (
            database.get_async_database_session()
            is database.get_async_database_session()
        )
        assert (
            database.get_async_database_session().kw["bind"]
            is database.get_database_engine()
        )
