"""Pós-validação: todo número e toda norma do texto do LLM precisa estar no contexto enviado."""

import re

_ESPACOS = re.compile(r"\s+")
_REAIS_COLADO = re.compile(r"R\$\s*")

_ESCALA = r"(?:mil|mi|milh(?:ão|ao|ões|oes)|bi|bilh(?:ão|ao|ões|oes))\b"
_PADROES_NUMERO = [
    re.compile(rf"R\$ \d[\d.,]*(?: {_ESCALA})?", re.I),  # R$ 805.000,00 | R$ 805 mil
    re.compile(rf"\b\d[\d.,]* {_ESCALA}", re.I),  # 805 mil, 1,2 milhão
    re.compile(r"\b\d{1,3}(?:\.\d{3})+(?:,\d+)?"),  # 32.305.000,00 sem R$
    re.compile(r"\b\d+(?:,\d+)? ?%"),  # 72% | 72,5 %
    re.compile(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b"),  # 22/12/2026
    re.compile(r"\b\d+ dias?\b", re.I),  # 11 dias | 1 dia
]

# A palavra não pode continuar em letra: "lei" não casa em "leilão" nem em "leis".
_NORMA = re.compile(
    r"\b(portaria|lei|decreto|artigo|art\.?)(?![^\W\d_])"
    r"(?:\s*(?:n[º°o]\.?\s*)?(\d[\d./-]*\d|\d))?",
    re.I,
)
_PCT_SEPARADO = re.compile(r"(\d) %")


def _normalizar(texto: str) -> str:
    texto = _REAIS_COLADO.sub("R$ ", _ESPACOS.sub(" ", texto))
    return _PCT_SEPARADO.sub(r"\1%", texto)


def _aparece(trecho: str, contexto: str) -> bool:
    """O trecho existe no contexto sem estar colado a outro número (1 dias em 11 dias)."""
    padrao = rf"(?<![\d.,]){re.escape(trecho)}(?![\d]|[.,]\d)"
    return re.search(padrao, contexto, re.I) is not None


def numeros_fora_do_contexto(texto: str, contexto: str) -> list[str]:
    texto, contexto = _normalizar(texto), _normalizar(contexto)
    faltando = []
    for padrao in _PADROES_NUMERO:
        for m in padrao.finditer(texto):
            trecho = m.group(0).rstrip(".,")
            if not _aparece(trecho, contexto) and trecho not in faltando:
                faltando.append(trecho)
    return faltando


def numeros_ok(texto: str, contexto: str) -> bool:
    return not numeros_fora_do_contexto(texto, contexto)


def _chave(palavra: str) -> str:
    palavra = palavra.lower().rstrip(".")
    return "art" if palavra in ("art", "artigo") else palavra


def _referencias(texto: str) -> set[tuple[str, str | None]]:
    return {(_chave(m.group(1)), m.group(2)) for m in _NORMA.finditer(_normalizar(texto))}


def normas_ok(texto: str, contexto: str) -> bool:
    """Norma com número só passa se a mesma referência estiver no contexto; sem número,
    basta a palavra aparecer no contexto."""
    no_contexto = _referencias(contexto)
    palavras_no_contexto = {chave for chave, _ in no_contexto}
    for chave, numero in _referencias(texto):
        if numero is None:
            if chave not in palavras_no_contexto:
                return False
        elif (chave, numero) not in no_contexto:
            return False
    return True
