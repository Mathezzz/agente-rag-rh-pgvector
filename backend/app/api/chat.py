"""Endpoint de chat: executa o agente Deep Agent sobre a base de RH."""

import logging

from fastapi import APIRouter, HTTPException

from app.config import get_settings
from app.ingestion.embedder import build_embedder
from app.rag.agent import build_agent
from app.rag.retriever import HybridRetriever
from app.rag.tool import RetrieveHrDocs
from app.schemas import ChatRequest, ChatResponse, SourceItem

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    """Processa uma mensagem com o agente e devolve a resposta mais as fontes usadas."""
    settings = get_settings()

    if not settings.openrouter_api_key:
        raise HTTPException(status_code=500, detail="OPENROUTER_API_KEY não configurada no backend.")

    try:
        # Cada requisição monta um agente com uma instância própria da ferramenta,
        # garantindo que as fontes resgatadas sejam exclusivas desta chamada.
        embedder = build_embedder(settings)
        retriever = HybridRetriever(settings=settings, embedder=embedder)
        retrieve_tool = RetrieveHrDocs(retriever)
        agent = build_agent(settings, retrieve_tool.as_tool())

        result = await agent.ainvoke({"messages": [{"role": "user", "content": request.message}]})
        last_message = result["messages"][-1]
        answer = _extract_text(last_message.content)

        sources = [SourceItem(**item) for item in retrieve_tool.sources_payload()]
        return ChatResponse(answer=answer, sources=sources)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.exception("Falha ao processar mensagem do chat.")
        raise HTTPException(status_code=500, detail=f"Falha ao processar a mensagem: {exc}") from exc


def _extract_text(content) -> str:
    """Normaliza o conteúdo da mensagem final (string ou lista de blocos)."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict):
                text = block.get("text") or block.get("content") or ""
                parts.append(text)
        return "".join(parts)
    return str(content)