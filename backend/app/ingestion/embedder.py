"""Embeddings via OpenRouter (endpoint compatível com a API da OpenAI)."""

from langchain_openai import OpenAIEmbeddings

from app.config import Settings


def build_embedder(settings: Settings) -> OpenAIEmbeddings:
    """Cria o cliente de embeddings apontando para o OpenRouter."""
    return OpenAIEmbeddings(
        model=settings.embedding_model,
        openai_api_key=settings.openrouter_api_key,
        openai_api_base=settings.openrouter_base_url,
        check_embedding_ctx_length=False,
        # OpenRouter aceita o parâmetro "dimensions" para reduzir o vetor
        # (ex.: gemini-embedding-001 retorna 3072 por padrão -> cortamos para EMBEDDING_DIM).
        dimensions=settings.embedding_dim,
    )