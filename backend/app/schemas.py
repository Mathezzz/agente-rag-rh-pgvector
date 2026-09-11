from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """Corpo da requisição de chat."""

    message: str = Field(..., min_length=1, max_length=8000, description="Mensagem do usuário ao agente")


class SourceItem(BaseModel):
    """Um trecho (chunk) resgatado pelo retriever para exibição no frontend."""

    content: str
    filename: str | None = None
    partition: str | None = None
    page: int | None = None
    chunk_index: int | None = None
    paragraph_index: int | None = None
    score: float | None = None


class ChatResponse(BaseModel):
    """Resposta do agente, incluindo as fontes recuperadas."""

    answer: str
    sources: list[SourceItem] = Field(default_factory=list)


class DocumentItem(BaseModel):
    """Visão de um documento na página de gestão."""

    id: str
    filename: str
    partition: str
    content_type: str
    status: str
    chunk_count: int
    uploaded_at: datetime


class ChunkItem(BaseModel):
    """Visão de um chunk/metadados usada na página de gestão."""

    id: str
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class IngestResponse(BaseModel):
    """Retorno da operação de ingestão."""

    document: DocumentItem
    message: str