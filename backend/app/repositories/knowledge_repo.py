"""Repository for KnowledgeDocument persistence."""

import uuid

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.knowledge import KnowledgeDocument


class KnowledgeRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, document_id: uuid.UUID) -> KnowledgeDocument | None:
        result = await self._session.execute(
            select(KnowledgeDocument).where(KnowledgeDocument.id == document_id)
        )
        return result.scalar_one_or_none()

    async def get_by_hash(self, content_hash: str) -> KnowledgeDocument | None:
        result = await self._session.execute(
            select(KnowledgeDocument).where(KnowledgeDocument.content_hash == content_hash)
        )
        return result.scalar_one_or_none()

    async def list_documents(
        self, *, limit: int = 50, offset: int = 0
    ) -> tuple[list[KnowledgeDocument], int]:
        total = int(
            (await self._session.execute(select(func.count(KnowledgeDocument.id)))).scalar_one()
        )
        rows = list(
            (
                await self._session.execute(
                    select(KnowledgeDocument)
                    .order_by(desc(KnowledgeDocument.created_at))
                    .limit(limit)
                    .offset(offset)
                )
            )
            .scalars()
            .all()
        )
        return rows, total

    async def create(self, doc: KnowledgeDocument) -> KnowledgeDocument:
        self._session.add(doc)
        await self._session.flush()
        return doc

    async def delete(self, doc: KnowledgeDocument) -> None:
        await self._session.delete(doc)
        await self._session.flush()
