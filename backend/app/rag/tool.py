"""Ferramenta de recuperação usada pelo agente.

A ferramenta registra os documentos resgatados a cada chamada para que o
endpoint de chat possa devolvê-los ao frontend (dropdown de fontes).
"""

from typing import Any

from langchain_core.documents import Document
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from app.rag.retriever import HybridRetriever


class BuscaInput(BaseModel):
    """Argumento esperado pela ferramenta de busca."""

    query: str = Field(description="Pergunta ou tema a buscar na base de documentações de RH.")


class RetrieveHrDocs:
    """Wrapper da ferramenta de busca que captura as fontes de cada requisição."""

    def __init__(self, retriever: HybridRetriever, max_chars_per_source: int = 2500):
        self.retriever = retriever
        self.max_chars_per_source = max_chars_per_source
        self.last_results: list[Document] = []

    async def _execute(self, query: str) -> str:
        """Executa o retriever híbrido e formata o resultado para o modelo."""
        documents = await self.retriever.ainvoke(query)
        self.last_results = documents

        if not documents:
            return "Nenhum trecho relevante foi encontrado na base de documentações de RH."

        lines: list[str] = []
        for position, doc in enumerate(documents, start=1):
            header = _format_header(position, doc.metadata)
            lines.append(f"{header}\n{doc.page_content}")
        return "\n\n".join(lines)

    def as_tool(self) -> StructuredTool:
        """Constrói a StructuredTool LangChain vinculada a esta instância."""

        async def _run(query: str) -> str:
            return await self._execute(query)

        return StructuredTool.from_function(
            coroutine=_run,
            name="buscar_documentos_rh",
            description=(
                "Busca na base de documentações de RH por trechos relevantes a uma pergunta. "
                "Use SEMPRE esta ferramenta antes de responder qualquer assunto de RH "
                "(políticas, benefícios, férias, licenças, normas, processos etc.)."
            ),
            args_schema=BuscaInput,
        )

    def sources_payload(self) -> list[dict[str, Any]]:
        """Converte os documentos recuperados em itens prontos para o frontend."""
        sources: list[dict[str, Any]] = []
        for doc in self.last_results:
            meta = doc.metadata
            sources.append(
                {
                    "content": doc.page_content,
                    "filename": meta.get("filename"),
                    "partition": meta.get("partition"),
                    "page": meta.get("page"),
                    "chunk_index": meta.get("chunk_index"),
                    "paragraph_index": meta.get("paragraph_index"),
                    "score": meta.get("score"),
                }
            )
        return sources


def _format_header(position: int, metadata: dict) -> str:
    filename = metadata.get("filename") or "arquivo desconhecido"
    header = f"[{position}] {filename}"
    page = metadata.get("page")
    if page is not None:
        header += f" (página {page})"
    score = metadata.get("score")
    if score is not None:
        header += f" — score {score:.3f}"
    return header