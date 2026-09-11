from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configurações do backend, carregadas de variáveis de ambiente ou de um arquivo .env."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Banco de dados
    database_url: str = "postgresql://rag:rag@localhost:5432/rag"

    # OpenRouter (LLM e embeddings)
    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    llm_model: str = "google/gemini-2.0-flash"
    embedding_model: str = "google/gemini-embedding-001"
    embedding_dim: int = 768

    # Diretório de arquivos enviados
    uploads_dir: str = "/app/uploads"

    # Parâmetros do retriever híbrido (RRF)
    top_k: int = 6
    vector_candidates_k: int = 20
    rrf_constant: int = 60

    # Partição padrão usada na ingestão
    partition_default: str = "rh"

    # CORS
    cors_origins: str = "*"

    # Limites
    max_upload_bytes: int = 20 * 1024 * 1024  # 20 MB


@lru_cache
def get_settings() -> Settings:
    return Settings()