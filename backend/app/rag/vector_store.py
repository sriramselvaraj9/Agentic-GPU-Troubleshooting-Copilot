"""Qdrant vector store wrapper supporting upsert, delete-by-document, and cosine search."""

import uuid
from dataclasses import dataclass
from typing import Any

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    FilterSelector,
    MatchValue,
    PointStruct,
    VectorParams,
)


@dataclass(frozen=True, slots=True)
class VectorSearchHit:
    point_id: str
    score: float
    payload: dict[str, Any]


class KnowledgeVectorStore:
    def __init__(self, client: AsyncQdrantClient, collection_name: str, dimension: int) -> None:
        self._client = client
        self._collection = collection_name
        self._dimension = dimension

    async def ensure_collection(self) -> None:
        exists = await self._client.collection_exists(self._collection)
        if not exists:
            await self._client.create_collection(
                collection_name=self._collection,
                vectors_config=VectorParams(size=self._dimension, distance=Distance.COSINE),
            )

    async def upsert_chunks(
        self,
        *,
        document_id: str,
        vectors: list[list[float]],
        payloads: list[dict[str, Any]],
    ) -> int:
        await self.ensure_collection()
        points = [
            PointStruct(
                id=str(uuid.uuid5(uuid.NAMESPACE_URL, f"{document_id}:{i}")),
                vector=vec,
                payload=payload,
            )
            for i, (vec, payload) in enumerate(zip(vectors, payloads, strict=True))
        ]
        if points:
            await self._client.upsert(collection_name=self._collection, points=points, wait=True)
        return len(points)

    async def delete_document(self, document_id: str) -> None:
        exists = await self._client.collection_exists(self._collection)
        if not exists:
            return
        await self._client.delete(
            collection_name=self._collection,
            points_selector=FilterSelector(
                filter=Filter(
                    must=[
                        FieldCondition(
                            key="document_id",
                            match=MatchValue(value=document_id),
                        )
                    ]
                )
            ),
            wait=True,
        )

    async def search(self, query_vector: list[float], *, top_k: int = 5) -> list[VectorSearchHit]:
        exists = await self._client.collection_exists(self._collection)
        if not exists:
            return []
        results = await self._client.search(
            collection_name=self._collection,
            query_vector=query_vector,
            limit=top_k,
            with_payload=True,
        )
        return [
            VectorSearchHit(
                point_id=str(hit.id),
                score=round(float(hit.score), 4),
                payload=dict(hit.payload or {}),
            )
            for hit in results
        ]
