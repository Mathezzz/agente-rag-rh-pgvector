"""Carregamento de documentos: PDF e texto (TXT/Markdown)."""

import io
from dataclasses import dataclass

import pypdf

SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md", ".markdown"}


@dataclass
class PageText:
    """Texto extraído de uma página (page é None para documentos de texto puro)."""

    page_number: int | None
    text: str


def detect_content_type(filename: str) -> str:
    name = filename.lower()
    if name.endswith(".pdf"):
        return "pdf"
    if name.endswith((".txt", ".md", ".markdown")):
        return "text"
    raise ValueError(f"Formato de arquivo não suportado: {filename}. Use PDF, TXT ou Markdown.")


def load_document(filename: str, data: bytes) -> list[PageText]:
    """Carrega o conteúdo do documento e retorna lista de páginas/segmentos de texto."""
    content_type = detect_content_type(filename)
    if content_type == "pdf":
        return _load_pdf(data)
    return _load_text(data)


def _load_pdf(data: bytes) -> list[PageText]:
    reader = pypdf.PdfReader(io.BytesIO(data))
    pages: list[PageText] = []
    for index, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        pages.append(PageText(page_number=index, text=text))
    return pages


def _load_text(data: bytes) -> list[PageText]:
    text = data.decode("utf-8", errors="replace")
    return [PageText(page_number=None, text=text)]