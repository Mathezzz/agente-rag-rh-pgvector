import asyncio
import logging
from contextlib import asynccontextmanager

from psycopg_pool import AsyncConnectionPool

logger = logging.getLogger(__name__)

_pool: AsyncConnectionPool | None = None


def _init_sql(embedding_dim: int) -> str:
    """SQL de inicialização do schema (extensões, busca textual e tabelas)."""
    return f"""
-- Extensões necessárias: pgvector (vetores) e unaccent (remoção de acentuação)
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS unaccent;

-- Configuração de busca textual em espanhol sem acentuação
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_ts_config WHERE cfgname = 'spanish_unaccent') THEN
        CREATE TEXT SEARCH CONFIGURATION spanish_unaccent (COPY = spanish);
    END IF;
END
$$;
ALTER TEXT SEARCH CONFIGURATION spanish_unaccent
    ALTER MAPPING FOR hword, hword_part, word WITH unaccent, spanish_stem;

-- Documentos enviados
CREATE TABLE IF NOT EXISTS documents (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    filename    TEXT NOT NULL,
    partition   TEXT NOT NULL DEFAULT 'rh',
    content_type TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'processing',
    chunk_count INT NOT NULL DEFAULT 0,
    file_path   TEXT,
    uploaded_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Chunks (parágrafos) com embedding e vetor de busca textual
CREATE TABLE IF NOT EXISTS chunks (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    doc_id       UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    content      TEXT NOT NULL,
    metadata     JSONB NOT NULL DEFAULT '{{}}'::jsonb,
    embedding    vector({embedding_dim}) NOT NULL,
    search_vector tsvector GENERATED ALWAYS AS (to_tsvector('spanish_unaccent', content)) STORED
);

-- Índices: HNSW para busca vetorial por similaridade de cosseno,
-- GIN para busca textual e índices de apoio para filtragem.
CREATE INDEX IF NOT EXISTS idx_chunks_embedding
    ON chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS idx_chunks_search
    ON chunks USING gin (search_vector);
CREATE INDEX IF NOT EXISTS idx_chunks_partition
    ON chunks ((metadata->>'partition'));
CREATE INDEX IF NOT EXISTS idx_chunks_doc_id
    ON chunks (doc_id);
"""


async def init_pool(max_retries: int = 30, retry_seconds: float = 2.0) -> AsyncConnectionPool:
    """Cria o pool de conexões, aguardando o Postgres ficar disponível."""
    global _pool
    if _pool is None:
        from app.config import get_settings

        settings = get_settings()
        _pool = AsyncConnectionPool(
            settings.database_url,
            min_size=1,
            max_size=10,
            open=False,
            kwargs={"autocommit": True},
        )

        # Aguarda a base de dados aceitar conexões
        for attempt in range(1, max_retries + 1):
            try:
                await _pool.open(wait=True, timeout=retry_seconds)
                logger.info("Conexão com o Postgres estabelecida após %s tentativa(s).", attempt)
                break
            except Exception as exc:  # noqa: BLE001
                logger.warning("Tentativa %s/%s de conectar ao Postgres: %s", attempt, max_retries, exc)
                if attempt == max_retries:
                    raise
                await asyncio.sleep(retry_seconds)

    return _pool


async def init_schema() -> None:
    """Cria (idempotentemente) extensões, configuração textual e tabelas."""
    from app.config import get_settings

    settings = get_settings()
    async with get_pool().connection() as conn:
        await conn.execute(_init_sql(settings.embedding_dim))


async def close_pool() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


def get_pool() -> AsyncConnectionPool:
    if _pool is None:
        raise RuntimeError("Pool de conexões ainda não inicializado.")
    return _pool


@asynccontextmanager
async def connection():
    """Context manager que entrega uma conexão do pool para executar queries."""
    pool = get_pool()
    async with pool.connection() as conn:
        yield conn