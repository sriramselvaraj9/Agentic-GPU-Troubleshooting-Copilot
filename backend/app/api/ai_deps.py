"""Shared helper constructing AIService from FastAPI request state."""

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.qdrant_client import get_qdrant_client
from app.infrastructure.factory import get_gpu_provider
from app.llm.factory import get_llm_provider
from app.rag.embeddings import get_embedding_provider
from app.rag.retriever import KnowledgeRetriever
from app.rag.vector_store import KnowledgeVectorStore
from app.services.ai_service import AIService


def build_ai_service(
    request: Request,
    session: AsyncSession,
    settings: Settings,
) -> AIService:
    llm = getattr(request.app.state, "llm_provider", None) or get_llm_provider(settings)
    gpu_provider = getattr(request.app.state, "gpu_provider", None) or get_gpu_provider(settings)
    embedder = getattr(request.app.state, "embedder", None) or get_embedding_provider(settings)
    qdrant = getattr(request.app.state, "qdrant_client", None) or get_qdrant_client(settings)
    store = KnowledgeVectorStore(qdrant, settings.qdrant_collection, embedder.dimension)
    retriever = KnowledgeRetriever(
        store,
        embedder,
        min_relevance_score=settings.rag_min_relevance_score,
    )
    return AIService(
        session,
        llm=llm,
        gpu_provider=gpu_provider,
        retriever=retriever,
        settings=settings,
    )
