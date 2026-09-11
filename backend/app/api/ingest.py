"""Endpoints de ingestão e gestão de documentos."""

import logging
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse

from app import repository
from app.config import get_settings
from app.ingestion.embedder import build_embedder
from app.ingestion.service import ingest_document
from app.schemas import ChunkItem, DocumentItem, IngestResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["documentos"])


@router.post("/ingest", response_model=IngestResponse)
async def ingest(file: UploadFile = File(...), partition: str = Form("")) -> IngestResponse:
    """Recebe um documento (PDF/TXT/MD), divide em parágrafos e indexa com embeddings."""
    settings = get_settings()
    if not settings.openrouter_api_key:
        raise HTTPException(status_code=500, detail="OPENROUTER_API_KEY não configurada no backend.")
    if not file.filename:
        raise HTTPException(status_code=400, detail="Nenhum arquivo enviado.")

    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Arquivo vazio.")

    try:
        embedder = build_embedder(settings)
        doc = await ingest_document(settings, embedder, file.filename, data, partition)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        logger.exception("Falha ao ingerir documento '%s'.", file.filename)
        raise HTTPException(status_code=500, detail=f"Falha na ingestão: {exc}") from exc

    return IngestResponse(
        document=_document_item(doc),
        message=f"Documento '{file.filename}' ingerido com sucesso.",
    )


@router.get("/documents", response_model=list[DocumentItem])
async def list_documents() -> list[DocumentItem]:
    """Lista os documentos enviados com contagem de chunks."""
    docs = await repository.list_documents()
    return [_document_item(d) for d in docs]


@router.delete("/documents/{doc_id}")
async def delete_document(doc_id: str) -> JSONResponse:
    """Exclui um documento e seus chunks (cascade)."""
    doc = await repository.delete_document(doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Documento não encontrado.")
    file_path = doc.get("file_path")
    if file_path:
        try:
            Path(file_path).unlink(missing_ok=True)
        except OSError:
            logger.warning("Não foi possível remover o arquivo %s", file_path)
    return JSONResponse({"message": f"Documento '{doc['filename']}' removido."})


@router.get("/documents/{doc_id}/chunks", response_model=list[ChunkItem])
async def list_chunks(doc_id: str) -> list[ChunkItem]:
    """Lista os chunks (parágrafos) e metadados de um documento."""
    doc = await repository.get_document(doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Documento não encontrado.")
    chunks = await repository.list_chunks(doc_id)
    return [ChunkItem(id=str(c["id"]), content=c["content"], metadata=c["metadata"]) for c in chunks]


def _document_item(row: dict) -> DocumentItem:
    return DocumentItem(
        id=str(row["id"]),
        filename=row["filename"],
        partition=row["partition"],
        content_type=row["content_type"],
        status=row["status"],
        chunk_count=row["chunk_count"],
        uploaded_at=_as_datetime(row["uploaded_at"]),
    )


def _as_datetime(value) -> datetime:
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(value) if isinstance(value, str) else datetime.now()