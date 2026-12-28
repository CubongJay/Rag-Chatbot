from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.domain.entities.message import MessageType


class CitationResponse(BaseModel):
    """A source an assistant answer was based on."""

    document_id: str
    file_name: Optional[str] = None
    page: Optional[int] = None
    chunk_index: Optional[int] = None
    snippet: Optional[str] = None


class MessageResponse(BaseModel):
    """Schema for message response."""

    id: UUID
    session_id: UUID
    sender: str
    content: str
    message_type: MessageType
    timestamp: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    citations: list[CitationResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True, use_enum_values=True)

    @field_validator("citations", mode="before")
    @classmethod
    def _none_means_no_citations(cls, value):
        return [] if value is None else value


class MessageListResponse(BaseModel):
    """Schema for listing messages in a session."""

    messages: list[MessageResponse]
    total_count: int
    session_id: UUID


class MessagePairResponse(BaseModel):
    """Schema for conversation pair (user message + AI response)."""

    user_message: MessageResponse
    assistant_message: MessageResponse
