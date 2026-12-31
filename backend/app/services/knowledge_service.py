"""Knowledge ingestion, deduplication, re-indexing, deletion, and retrieval service."""

import hashlib
import uuid
from dataclasses import asdict
from pathlib import Path
from typing import Any

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import AppError
from app.models.knowledge import KnowledgeDocument
from app.rag.chunker import chunk_text
from app.rag.embeddings import EmbeddingProvider
from app.rag.extractors import (
    detect_content_type,
    extract_text,
    has_prompt_injection_pattern,
)
from app.rag.retriever import KnowledgeRetriever
from app.rag.vector_store import KnowledgeVectorStore
from app.repositories.knowledge_repo import KnowledgeRepository
from app.schemas.knowledge import (
    CitationResponse,
    KnowledgeDocumentResponse,
    KnowledgeSearchResponse,
)


class KnowledgeService:
    def __init__(
        self,
        session: AsyncSession,
        vector_store: KnowledgeVectorStore,
        embedder: EmbeddingProvider,
        settings: Settings,
    ) -> None:
        self._session = session
        self._store = vector_store
        self._embedder = embedder
        self._settings = settings
        self._repo = KnowledgeRepository(session)

    async def _index_document(
        self,
        doc: KnowledgeDocument,
        *,
        chunk_size: int,
        chunk_overlap: int,
    ) -> int:
        chunks = chunk_text(doc.raw_text, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        if not chunks:
            raise AppError(
                "Document produced zero indexable chunks.",
                code="empty_chunks",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        vectors = self._embedder.embed_texts(
            [f"{doc.title}\n{chunk.text}" for chunk in chunks]
        )
        payloads: list[dict[str, Any]] = [
            {
                "document_id": str(doc.id),
                "title": doc.title,
                "filename": doc.filename,
                "content_type": doc.content_type,
                "chunk_index": chunk.index,
                "text": chunk.text,
                "is_sample": doc.is_sample,
                "injection_suspected": doc.injection_suspected,
            }
            for chunk in chunks
        ]
        await self._store.delete_document(str(doc.id))
        return await self._store.upsert_chunks(
            document_id=str(doc.id),
            vectors=vectors,
            payloads=payloads,
        )

    async def ingest_bytes(
        self,
        *,
        filename: str,
        content: bytes,
        title: str | None = None,
        uploaded_by_id: uuid.UUID | None = None,
        is_sample: bool = False,
        chunk_size: int | None = None,
        chunk_overlap: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> tuple[KnowledgeDocumentResponse, bool]:
        """Ingest a document; returns (document_response, is_duplicate)."""
        max_bytes = self._settings.max_upload_size_mb * 1024 * 1024
        if len(content) > max_bytes:
            raise AppError(
                f"File exceeds maximum allowed size of {self._settings.max_upload_size_mb} MB.",
                code="file_too_large",
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            )

        try:
            content_type = detect_content_type(filename)
            extracted = extract_text(content, content_type)
        except ValueError as exc:
            raise AppError(
                str(exc),
                code="invalid_document",
                status_code=status.HTTP_400_BAD_REQUEST,
            ) from exc

        content_hash = hashlib.sha256(extracted.encode("utf-8")).hexdigest()
        existing = await self._repo.get_by_hash(content_hash)
        if existing is not None:
            return KnowledgeDocumentResponse.model_validate(existing), True

        c_size = chunk_size or self._settings.rag_chunk_size
        c_overlap = chunk_overlap if chunk_overlap is not None else self._settings.rag_chunk_overlap
        safe_title = (title or Path(filename).stem.replace("_", " ").replace("-", " ")).strip()
        injection_flag = has_prompt_injection_pattern(extracted)

        doc = KnowledgeDocument(
            title=safe_title[:200] or filename,
            filename=Path(filename).name[:255],
            content_type=content_type,
            content_hash=content_hash,
            raw_text=extracted,
            file_size_bytes=len(content),
            chunk_count=0,
            chunk_size=c_size,
            chunk_overlap=c_overlap,
            status="pending",
            is_sample=is_sample,
            injection_suspected=injection_flag,
            metadata_json={
                **(metadata or {}),
                "embedding_provider": self._embedder.provider_name,
                "source_label": "sample_documentation" if is_sample else "user_upload",
            },
            uploaded_by_id=uploaded_by_id,
        )
        await self._repo.create(doc)

        try:
            chunk_count = await self._index_document(
                doc, chunk_size=c_size, chunk_overlap=c_overlap
            )
            doc.chunk_count = chunk_count
            doc.status = "indexed"
            doc.error_message = None
        except Exception as exc:
            doc.status = "failed"
            doc.error_message = str(exc)
            await self._session.commit()
            raise AppError(
                f"Failed to index document into vector store: {exc}",
                code="indexing_failed",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            ) from exc

        await self._session.commit()
        await self._session.refresh(doc)
        return KnowledgeDocumentResponse.model_validate(doc), False

    async def reindex_document(
        self,
        document_id: uuid.UUID,
        *,
        chunk_size: int | None = None,
        chunk_overlap: int | None = None,
    ) -> KnowledgeDocumentResponse:
        doc = await self._repo.get_by_id(document_id)
        if doc is None:
            raise AppError(
                f"Document '{document_id}' not found.",
                code="document_not_found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        c_size = chunk_size or doc.chunk_size
        c_overlap = chunk_overlap if chunk_overlap is not None else doc.chunk_overlap
        try:
            count = await self._index_document(doc, chunk_size=c_size, chunk_overlap=c_overlap)
            doc.chunk_size = c_size
            doc.chunk_overlap = c_overlap
            doc.chunk_count = count
            doc.status = "indexed"
            doc.error_message = None
            await self._session.commit()
            await self._session.refresh(doc)
        except Exception as exc:
            doc.status = "failed"
            doc.error_message = str(exc)
            await self._session.commit()
            raise AppError(
                f"Re-indexing failed: {exc}",
                code="reindex_failed",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            ) from exc
        return KnowledgeDocumentResponse.model_validate(doc)

    async def list_documents(
        self, *, limit: int = 50, offset: int = 0
    ) -> tuple[list[KnowledgeDocumentResponse], int]:
        rows, total = await self._repo.list_documents(limit=limit, offset=offset)
        return [KnowledgeDocumentResponse.model_validate(row) for row in rows], total

    async def get_document(self, document_id: uuid.UUID) -> KnowledgeDocumentResponse:
        doc = await self._repo.get_by_id(document_id)
        if doc is None:
            raise AppError(
                f"Document '{document_id}' not found.",
                code="document_not_found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return KnowledgeDocumentResponse.model_validate(doc)

    async def delete_document(self, document_id: uuid.UUID) -> None:
        doc = await self._repo.get_by_id(document_id)
        if doc is None:
            raise AppError(
                f"Document '{document_id}' not found.",
                code="document_not_found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        await self._store.delete_document(str(doc.id))
        await self._repo.delete(doc)
        await self._session.commit()

    async def search(self, query: str, *, top_k: int = 5) -> KnowledgeSearchResponse:
        retriever = KnowledgeRetriever(
            self._store,
            self._embedder,
            min_relevance_score=self._settings.rag_min_relevance_score,
        )
        result = await retriever.retrieve(query, top_k=top_k)
        return KnowledgeSearchResponse(
            query=result.query,
            citations=[CitationResponse(**asdict(c)) for c in result.citations],
            evidence_sufficient=result.evidence_sufficient,
            min_score_threshold=result.min_score_threshold,
            message=result.message,
            embedding_provider=self._embedder.provider_name,
        )
