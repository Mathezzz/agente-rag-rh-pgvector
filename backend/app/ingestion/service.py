"""Pipeline de ingestão: salvar arquivo, dividir em parágrafos, gerar embeddings e persistir."""

import logging
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from langchain_openai import OpenAIEmbeddings

from app import repository
from app.config import Settings
from app.ingestion import loader, splitter

logger = logging.getLogger(__name__)


async def ingest_document(
    settings: Settings,
    embedder: OpenAIEmbeddings,
    filename: str,
    data: bytes,
    partition: str,
) -> dict[str, Any]:
    """Executa o pipeline completo de ingestão de um documento.

    Passos:
      1. Valida o tamanho e o formato do arquivo.
      2. Salva o arquivo no diretório de uploads.
      3. Cria o registro de documento (status 'processing').
      4. Extrai o texto por página e divide cada página em parágrafos.
      5. Gera embeddings em lote via OpenRouter.
      6. Insere os chunks com seus metadados.
      7. Atualiza o documento para status 'ready'.
    """
    if len(data) > settings.max_upload_bytes:
        raise ValueError(f"Arquivo excede o limite de {settings.max_upload_bytes // (1024 * 1024)} MB.")

    content_type = loader.detect_content_type(filename)
    partition = partition.strip().lower() or settings.partition_default

    # 1) Salva o arquivo em disco
    os.makedirs(settings.uploads_dir, exist_ok=True)
    file_stem = uuid.uuid4().hex
    save_path = Path(settings.uploads_dir) / f"{file_stem}_{filename}"
    save_path.write_bytes(data)

    # 2) Cria o documento
    doc_id = await repository.create_document(filename=filename, partition=partition, content_type=content_type, file_path=str(save_path))

    try:
        pages = loader.load_document(filename, data)

        # 3) Divide em parágrafos e monta os chunks com metadados
        chunks: list[tuple[str, dict[str, Any]]] = []
        chunk_index = 0
        for page in pages:
            paragraphs = splitter.split_into_paragraphs(page.text)
            for paragraph_index, paragraph in enumerate(paragraphs):
                metadata = _build_chunk_metadata(
                    filename=filename,
                    partition=partition,
                    content_type=content_type,
                    page=page.page_number,
                    total_pages=len(pages),
                    chunk_index=chunk_index,
                    paragraph_index=paragraph_index,
                    doc_id=doc_id,
                )
                chunks.append((paragraph, metadata))
                chunk_index += 1

        # 4) Gera embeddings em lote
        texts = [content for content, _ in chunks]
        vectors = await embedder.aembed_documents(texts)

        # 5) Persiste os chunks (cada vetor convertido em texto literal para o tipo vector)
        batch: list[tuple[str, dict[str, Any], str]] = []
        for (content, metadata), vector in zip(chunks, vectors):
            batch.append((content, repository.normalize_uploaded_at(metadata), repository.embedding_to_text(vector)))
        await repository.insert_chunks_batched(doc_id, batch)

        await repository.update_document_status(doc_id, "ready", len(batch))
        logger.info("Documento '%s' ingerido com %d chunks.", filename, len(batch))
        return await repository.get_document(doc_id) or {"id": doc_id}
    except Exception:
        # Em caso de falha, marca como erro e limpa arquivo
        await repository.update_document_status(doc_id, "error", 0)
        if save_path.exists():
            save_path.unlink()
        raise


def _build_chunk_metadata(
    *,
    filename: str,
    partition: str,
    content_type: str,
    page: int | None,
    total_pages: int,
    chunk_index: int,
    paragraph_index: int,
    doc_id: str,
) -> dict[str, Any]:
    """Monta os metadados salvos no JSONB de cada chunk."""
    return {
        "filename": filename,
        "partition": partition,
        "content_type": content_type,
        "page": page,
        "total_pages": total_pages,
        "chunk_index": chunk_index,
        "paragraph_index": paragraph_index,
        "uploaded_at": datetime.now().isoformat(),
        "doc_id": str(doc_id),
    }