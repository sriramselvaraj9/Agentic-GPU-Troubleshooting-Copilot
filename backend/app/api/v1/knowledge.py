"""Knowledge base upload, list, re-index, delete, and semantic search endpoints."""

import uuid

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_app_settings, get_current_user, require_roles
from app.core.config import Settings
from app.core.database import get_db_session
from app.core.qdrant_client import get_qdrant_client
from app.models.user import User, UserRole
from app.rag.embeddings import get_embedding_provider
from app.rag.vector_store import KnowledgeVectorStore
from app.schemas.common import PaginatedResponse
from app.schemas.knowledge import (
    KnowledgeDocumentResponse,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
)
from app.services.knowledge_service import KnowledgeService

router = APIRouter(prefix="/knowledge", tags=["Knowledge Base"])


def _build_service(
    request: Request, session: AsyncSession, settings: Settings
) -> KnowledgeService:
    embedder = getattr(request.app.state, "embedder", None) or get_embedding_provider(settings)
    qdrant = getattr(request.app.state, "qdrant_client", None) or get_qdrant_client(settings)
    store = KnowledgeVectorStore(qdrant, settings.qdrant_collection, embedder.dimension)
    return KnowledgeService(session, store, embedder, settings)


@router.post(
    "/upload",
    response_model=KnowledgeDocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    is_sample: bool = Form(default=False),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ENGINEER)),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> KnowledgeDocumentResponse:
    content = await file.read()
    service = _build_service(request, session, settings)
    doc, _ = await service.ingest_bytes(
        filename=file.filename or "upload.txt",
        content=content,
        title=title,
        uploaded_by_id=current_user.id,
        is_sample=is_sample,
    )
    return doc


@router.get("/documents", response_model=PaginatedResponse[KnowledgeDocumentResponse])
async def list_documents(
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> PaginatedResponse[KnowledgeDocumentResponse]:
    items, total = await _build_service(request, session, settings).list_documents(
        limit=limit, offset=offset
    )
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/documents/{document_id}", response_model=KnowledgeDocumentResponse)
async def get_document(
    document_id: uuid.UUID,
    request: Request,
    _: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> KnowledgeDocumentResponse:
    return await _build_service(request, session, settings).get_document(document_id)


@router.post("/documents/{document_id}/reindex", response_model=KnowledgeDocumentResponse)
async def reindex_document(
    document_id: uuid.UUID,
    request: Request,
    chunk_size: int | None = Query(default=None, ge=100, le=4000),
    chunk_overlap: int | None = Query(default=None, ge=0, le=1000),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ENGINEER)),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> KnowledgeDocumentResponse:
    return await _build_service(request, session, settings).reindex_document(
        document_id, chunk_size=chunk_size, chunk_overlap=chunk_overlap
    )


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: uuid.UUID,
    request: Request,
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ENGINEER)),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> None:
    await _build_service(request, session, settings).delete_document(document_id)


@router.post("/search", response_model=KnowledgeSearchResponse)
async def search_knowledge(
    payload: KnowledgeSearchRequest,
    request: Request,
    _: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> KnowledgeSearchResponse:
    return await _build_service(request, session, settings).search(
        payload.query, top_k=payload.top_k
    )
