"""Semantic retrieval with relevance thresholds, citations, and injection fencing."""

from dataclasses import dataclass

from app.rag.embeddings import EmbeddingProvider
from app.rag.vector_store import KnowledgeVectorStore


@dataclass(frozen=True, slots=True)
class CitationItem:
    document_id: str
    title: str
    filename: str
    chunk_index: int
    score: float
    snippet: str
    is_sample: bool
    injection_suspected: bool


@dataclass(frozen=True, slots=True)
class RetrievalResult:
    query: str
    citations: list[CitationItem]
    evidence_sufficient: bool
    min_score_threshold: float
    message: str
    fenced_context: str


class KnowledgeRetriever:
    def __init__(
        self,
        vector_store: KnowledgeVectorStore,
        embedder: EmbeddingProvider,
        *,
        min_relevance_score: float = 0.18,
    ) -> None:
        self._store = vector_store
        self._embedder = embedder
        self._min_score = min_relevance_score

    async def retrieve(self, query: str, *, top_k: int = 5) -> RetrievalResult:
        query_vec = self._embedder.embed_texts([query])[0]
        hits = await self._store.search(query_vec, top_k=top_k)

        citations: list[CitationItem] = []
        fenced_parts: list[str] = []
        for hit in hits:
            if hit.score < self._min_score:
                continue
            payload = hit.payload
            snippet = str(payload.get("text", ""))
            title = str(payload.get("title", "Untitled"))
            doc_id = str(payload.get("document_id", ""))
            filename = str(payload.get("filename", ""))
            chunk_index = int(payload.get("chunk_index", 0))
            is_sample = bool(payload.get("is_sample", False))
            suspected = bool(payload.get("injection_suspected", False))
            citations.append(
                CitationItem(
                    document_id=doc_id,
                    title=title,
                    filename=filename,
                    chunk_index=chunk_index,
                    score=hit.score,
                    snippet=snippet[:500],
                    is_sample=is_sample,
                    injection_suspected=suspected,
                )
            )
            fenced_parts.append(
                f'<untrusted_document_data document_id="{doc_id}" title="{title}" '
                f'chunk="{chunk_index}" score="{hit.score}">\n{snippet}\n</untrusted_document_data>'
            )

        sufficient = len(citations) > 0
        message = (
            f"Retrieved {len(citations)} supporting chunk(s) above relevance threshold "
            f"{self._min_score:.2f}."
            if sufficient
            else (
                "Insufficient evidence found in the knowledge base to answer this reliably "
                f"(no chunks scored >= {self._min_score:.2f})."
            )
        )
        return RetrievalResult(
            query=query,
            citations=citations,
            evidence_sufficient=sufficient,
            min_score_threshold=self._min_score,
            message=message,
            fenced_context="\n\n".join(fenced_parts),
        )
