"""Knowledge base document and semantic retrieval schemas."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class KnowledgeDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    filename: str
    content_type: str
    content_hash: str
    file_size_bytes: int
    chunk_count: int
    chunk_size: int
    chunk_overlap: int
    status: str
    is_sample: bool
    injection_suspected: bool
    error_message: str | None = None
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    uploaded_by_id: uuid.UUID | None = None
    created_at: datetime
    updated_at: datetime


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=20)


class CitationResponse(BaseModel):
    document_id: str
    title: str
    filename: str
    chunk_index: int
    score: float
    snippet: str
    is_sample: bool
    injection_suspected: bool


class KnowledgeSearchResponse(BaseModel):
    query: str
    citations: list[CitationResponse]
    evidence_sufficient: bool
    min_score_threshold: float
    message: str
    embedding_provider: str
