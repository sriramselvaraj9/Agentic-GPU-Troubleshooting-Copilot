"""Shared Pydantic schemas (pagination, enums)."""

from pydantic import BaseModel, Field


class PaginatedResponse[T](BaseModel):
    """Standard paginated list envelope."""

    items: list[T]
    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)
