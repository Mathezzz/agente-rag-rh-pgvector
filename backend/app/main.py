"""Aplicação FastAPI do agente RAG de RH."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import db
from app.api import chat as chat_api
from app.api import ingest as ingest_api
from app.config import get_settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Inicializa o pool de conexões e o schema do banco ao subir a aplicação."""
    await db.init_pool()
    await db.init_schema()
    logger.info("Backend pronto. Schema do banco verificado.")
    yield
    await db.close_pool()


settings = get_settings()
app = FastAPI(
    title="Agente RAG de RH",
    description="Agente Deep Agents do LangChain respondendo perguntas de RH com base em documentos.",
    version="1.0.0",
    lifespan=lifespan,
)

# Origem permitida (em desenvolvimento o frontend roda em outra porta)
origins = [origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ingest_api.router)
app.include_router(chat_api.router)


@app.get("/api/health")
async def health() -> dict:
    from app import repository

    doc_count = await repository.count_documents()
    return {
        "status": "ok",
        "documentos": doc_count,
        "modelo_llm": settings.llm_model,
        "modelo_embedding": settings.embedding_model,
    }