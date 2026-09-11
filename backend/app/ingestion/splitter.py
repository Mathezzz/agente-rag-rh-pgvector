"""Divisão de documentos em parágrafos, preservando metadados por chunk."""

import re

# Fragmentos menores que este valor (caracteres) são fundidos ao próximo parágrafo.
MIN_PARAGRAPH_CHARS = 120

# Parágrafos maiores que este valor são quebrados por frases.
MAX_PARAGRAPH_CHARS = 1200

_BLANK_LINE_RE = re.compile(r"\n\s*\n")
_SENTENCE_RE = re.compile(r"(?<=[.!?…])\s+")


def split_into_paragraphs(
    text: str,
    min_chars: int = MIN_PARAGRAPH_CHARS,
    max_chars: int = MAX_PARAGRAPH_CHARS,
) -> list[str]:
    """Divide o texto em parágrafos.

    Estratégia:
      1. Divide por linhas em branco (parágrafos).
      2. Remove espaçamentos desnecessários.
      3. Funde fragmentos muito curtos com o parágrafo seguinte.
      4. Quebra parágrafos muito longos por frases.
    """
    raw_paragraphs = [p.strip() for p in _BLANK_LINE_RE.split(text)]
    raw_paragraphs = [p for p in raw_paragraphs if p]

    # Funde fragmentos curtos com o parágrafo seguinte
    merged: list[str] = []
    for paragraph in raw_paragraphs:
        if merged and len(paragraph) < min_chars and len(merged[-1]) < min_chars:
            merged[-1] = f"{merged[-1]} {paragraph}"
        elif merged and len(merged[-1]) < min_chars:
            merged[-1] = f"{merged[-1]} {paragraph}"
        else:
            merged.append(paragraph)

    # Quebra parágrafos longos por frases
    paragraphs: list[str] = []
    for paragraph in merged:
        if len(paragraph) <= max_chars:
            paragraphs.append(paragraph)
            continue
        paragraphs.extend(_split_by_sentences(paragraph, max_chars))

    return [p.strip() for p in paragraphs if p.strip()]


def _split_by_sentences(text: str, max_chars: int) -> list[str]:
    sentences = _SENTENCE_RE.split(text)
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        if not sentence:
            continue
        if current and len(current) + len(sentence) + 1 <= max_chars:
            current = f"{current} {sentence}"
        elif len(sentence) > max_chars:
            if current:
                chunks.append(current)
                current = ""
            # Frase isoladamente maior que o limite: quebra por caracteres
            chunks.extend(_hard_wrap(sentence, max_chars))
        else:
            if current:
                chunks.append(current)
            current = sentence
    if current:
        chunks.append(current)
    return chunks


def _hard_wrap(text: str, max_chars: int) -> list[str]:
    return [text[i : i + max_chars] for i in range(0, len(text), max_chars)]