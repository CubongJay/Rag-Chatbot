import secrets

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

from app.config.settings import get_settings

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def verify_api_key(api_key: str = Security(api_key_header)) -> str:
    """Reject the request unless a valid X-API-Key header is present."""
    if not api_key:
        raise HTTPException(status_code=401, detail="API key required")

    expected = get_settings().api_key
    if not secrets.compare_digest(api_key.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Invalid API key")

    return api_key


__all__ = ["verify_api_key", "api_key_header"]
