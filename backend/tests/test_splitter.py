"""Testes do divisor de parágrafos."""

from app.ingestion.splitter import split_into_paragraphs


def test_conta_paragrafos_corretamente():
    texto = (
        "Política de férias.\n\n"
        "Os colaboradores têm direito a 30 dias após 12 meses.\n\n"
        "Regras: faixa A e faixa B."
    )
    paragrafos = split_into_paragraphs(texto, min_chars=1)
    assert len(paragrafos) == 3


def test_funde_fragmentos_curtos():
    texto = "Título curto.\n\nParágrafo longo com bastante conteúdo para validar a mescla de trechos pequenos."
    paragrafos = split_into_paragraphs(texto)
    assert len(paragrafos) == 1
    assert len(paragrafos[0]) > len("Título curto.")


def test_quebra_paragrafo_longo_por_frases():
    frase = "Esta é uma frase com algum conteúdo informativo."
    texto = " ".join([frase] * 200)
    paragrafos = split_into_paragraphs(texto, max_chars=300)
    assert len(paragrafos) > 1
    for p in paragrafos:
        assert len(p) <= 310


def test_nao_retorna_paragrafos_vazios():
    texto = "   \n\n  \n\nParágrafo único.  \n\n   "
    paragrafos = split_into_paragraphs(texto)
    assert paragrafos == ["Parágrafo único."]


def test_ignora_texto_vazio():
    assert split_into_paragraphs("") == []


def test_linhas_com_quebras_crlf():
    texto = "Linha um.\r\n\r\nLinha dois.\r\n\r\nLinha três."
    paragrafos = split_into_paragraphs(texto, min_chars=1)
    assert len(paragrafos) == 3