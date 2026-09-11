"""Retriever híbrido: combina busca vetorial (pgvector/cosseno) com busca textual
(tsvector em espanhol) usando fusão RRF (Reciprocal Rank Fusion)."""

import asyncio
import logging

from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from langchain_openai import OpenAIEmbeddings
from pydantic import BaseModel

from app.config import Settings
from app.db import get_pool
from app.repository import embedding_to_text

logger = logging.getLogger(__name__)

_SEARCH_SQL = """
WITH vector_candidates AS (
    SELECT id, ROW_NUMBER() OVER (ORDER BY embedding <=> %(embedding)s::vector) AS rank
    FROM chunks
    WHERE (%(partition)s::text IS NULL OR metadata->>'partition' = %(partition)s::text)
    ORDER BY embedding <=> %(embedding)s::vector
    LIMIT %(k)s
),
text_candidates AS (
    SELECT id, ROW_NUMBER() OVER (ORDER BY ts_rank(search_vector, plainto_tsquery('spanish_unaccent', %(query)s)) DESC) AS rank
    FROM chunks
    WHERE (%(partition)s::text IS NULL OR metadata->>'partition' = %(partition)s::text)
      AND search_vector @@ plainto_tsquery('spanish_unaccent', %(query)s)
    ORDER BY ts_rank(search_vector, plainto_tsquery('spanish_unaccent', %(query)s)) DESC
    LIMIT %(k)s
),
combined AS (
    SELECT id, rank FROM vector_candidates
    UNION ALL
    SELECT id, rank FROM text_candidates
),
rrf AS (
    SELECT
        id,
        SUM(1.0 / (%(rrf_const)s + rank)) AS score,
        COUNT(*) AS matched
    FROM combined
    GROUP BY id
)
SELECT c.id, c.content, c.metadata, r.score
FROM rrf r
JOIN chunks c ON c.id = r.id
ORDER BY r.score DESC
LIMIT %(top_k)s;
"""


class HybridRetriever(BaseRetriever):
    """Retriever LangChain que consulta Postgres com busca híbrida e retorna `Document`s."""

    settings: Settings
    embedder: OpenAIEmbeddings

    async def _asearch(self, query: str) -> list[Document]:
        try:
            query_embedding = await self.embedder.aembed_query(query)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Falha ao gerar embedding da pergunta: %s", exc)
            query_embedding = None

        embedding_text = embedding_to_text(query_embedding) if query_embedding is not None else None

        # Quando não há embedding (falha na API, por exemplo) usa-se um vetor de zeros.
        # Assim a busca textual (tsvector) continua devolvendo resultados.
        params = {
            "embedding": embedding_text or embedding_to_text([0.0] * self.settings.embedding_dim),
            "query": query,
            "partition": None,  # filtro opcional de partição pode ser passado por subclasse/atributo
            "k": self.settings.vector_candidates_k,
            "rrf_const": self.settings.rrf_constant,
            "top_k": self.settings.top_k,
        }

        async with get_pool().connection() as conn:
            rows = await conn.execute(_SEARCH_SQL, params)
            results = await rows.fetchall()

        documents: list[Document] = []
        for row in results:
            row_id, content, metadata, score = row
            documents.append(
                Document(
                    page_content=content,
                    metadata={**metadata, "score": float(score)},
                    id=str(row_id),
                )
            )
        return documents

    def _get_relevant_documents(self, query: str, *, run_manager=None) -> list[Document]:
        # Chamada síncrona: executa o fluxo assíncrono num novo event loop.
        return asyncio.run(self._asearch(query))

    async def _aget_relevant_documents(self, query: str, *, run_manager=None) -> list[Document]:
        return await self._asearch(query)

    # Configuração simples usada pelo pydantic BaseModel do LangChain.
    class Config:
        arbitrary_types_allowed = True