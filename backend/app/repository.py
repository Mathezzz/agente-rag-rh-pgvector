"""Acesso a dados de documentos e chunks usando SQL direto sobre o pool de conexões."""

import logging
from datetime import datetime
from typing import Any

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app import db

logger = logging.getLogger(__name__)

# Formato da coluna JSONB de metadados do chunk
# Exemplo:
#   {
#     "filename": "politica.pdf",
#     "partition": "rh",
#     "content_type": "pdf",
#     "page": 2,
#     "total_pages": 10,
#     "chunk_index": 14,
#     "paragraph_index": 3,
#     "uploaded_at": "2026-09-10T12:00:00"
#   }


async def create_document(
    filename: str,
    partition: str,
    content_type: str,
    file_path: str | None,
) -> str:
    """Insere um documento em status 'processing' e retorna o id UUID."""
    async with db.get_pool().connection() as conn:
        async with conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(
                """
                INSERT INTO documents (filename, partition, content_type, status, file_path)
                VALUES (%s, %s, %s, 'processing', %s)
                RETURNING id
                """,
                (filename, partition, content_type, file_path),
            )
            row = await cur.fetchone()
        return row["id"]


async def update_document_status(doc_id: str, status: str, chunk_count: int) -> None:
    """Atualiza o status e a quantidade de chunks de um documento."""
    async with db.get_pool().connection() as conn:
        await conn.execute(
            "UPDATE documents SET status = %s, chunk_count = %s WHERE id = %s",
            (status, chunk_count, doc_id),
        )


async def list_documents() -> list[dict[str, Any]]:
    """Lista todos os documentos, do mais recente para o mais antigo."""
    async with db.get_pool().connection() as conn:
        async with conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(
                """
                SELECT id, filename, partition, content_type, status, chunk_count, uploaded_at
                FROM documents
                ORDER BY uploaded_at DESC
                """
            )
            return await cur.fetchall()


async def get_document(doc_id: str) -> dict[str, Any] | None:
    async with db.get_pool().connection() as conn:
        async with conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(
                """
                SELECT id, filename, partition, content_type, status, chunk_count, uploaded_at, file_path
                FROM documents
                WHERE id = %s
                """,
                (doc_id,),
            )
            return await cur.fetchone()


async def delete_document(doc_id: str) -> dict[str, Any] | None:
    """Exclui um documento (os chunks são removidos em cascata pelo FK). Retorna o registro excluído."""
    async with db.get_pool().connection() as conn:
        async with conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(
                "DELETE FROM documents WHERE id = %s RETURNING id, filename, partition, file_path",
                (doc_id,),
            )
            return await cur.fetchone()


async def insert_chunks(doc_id: str, rows: list[tuple[str, dict[str, Any], str]]) -> None:
    """Insere chunks em lote: (content, metadata, embedding_em_texto).

    O embedding é passado como string no formato "[0.1,0.2,...]" e convertido
    para o tipo vector pelo Postgres. Os metadados (dict) são serializados como JSONB.
    """
    if not rows:
        return
    async with db.get_pool().connection() as conn:
        async with conn.cursor() as cur:
            await cur.executemany(
                """
                INSERT INTO chunks (doc_id, content, metadata, embedding)
                VALUES (%s, %s, %s::jsonb, %s::vector)
                """,
                [
                    (doc_id, content, Jsonb(metadata), embedding_text)
                    for content, metadata, embedding_text in rows
                ],
            )


async def insert_chunks_batched(doc_id: str, rows: list[tuple[str, dict[str, Any], str]], batch_size: int = 100) -> None:
    """Insere chunks em lote, dividindo em blocos para não estourar parâmetros."""
    for i in range(0, len(rows), batch_size):
        await insert_chunks(doc_id, rows[i : i + batch_size])


async def list_chunks(doc_id: str) -> list[dict[str, Any]]:
    """Lista os chunks de um documento na ordem de criação."""
    async with db.get_pool().connection() as conn:
        async with conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(
                """
                SELECT id, content, metadata
                FROM chunks
                WHERE doc_id = %s
                ORDER BY (metadata->>'chunk_index')::int ASC
                """,
                (doc_id,),
            )
            return await cur.fetchall()


async def count_documents() -> int:
    async with db.get_pool().connection() as conn:
        async with conn.cursor(row_factory=dict_row) as cur:
            await cur.execute("SELECT count(*) AS n FROM documents")
            row = await cur.fetchone()
        return row["n"]


def embedding_to_text(vector: list[float]) -> str:
    """Converte vetor de floats em texto literal para o tipo vector do pgvector."""
    return "[" + ",".join(repr(float(v)) for v in vector) + "]"


def normalize_uploaded_at(meta: dict[str, Any]) -> dict[str, Any]:
    """Converte datas para string antes de gravar no JSONB (que não tem tipo datetime)."""
    out = dict(meta)
    uploaded_at = out.get("uploaded_at")
    if isinstance(uploaded_at, datetime):
        out["uploaded_at"] = uploaded_at.isoformat()
    return out