"""Pós-validação das respostas do LLM (nota de ação e chat).

A resposta é comparada com a **mensagem de dados** enviada ao LLM, sem o system
prompt: ele contém palavras como "lei" e "portaria" e números como "3" e "80", que
legitimariam uma norma ou um número inventado.

Devolve `None` se a resposta pode ser usada, ou o motivo do descarte.
"""

from __future__ import annotations

import re
from typing import Final

from monitor.compartilhado.texto import normalizar_texto

MAX_CARACTERES: Final = 2000

_CPF: Final = re.compile(r"(?<!\d)\d{3}\.?\d{3}\.?\d{3}-?\d{2}(?!\d)|\*{3}\.?\d{3}")
_DINHEIRO: Final = re.compile(r"R\$\s*\d[\d.]*(?:,\d+)?")
_PERCENTUAL: Final = re.compile(r"\d+(?:,\d+)?\s*%")
_DATA: Final = re.compile(r"\d{1,2}/\d{1,2}/\d{2,4}")
_DIAS: Final = re.compile(r"\d+\s+dias?\b")
_NUMERO: Final = re.compile(r"\d+(?:[.,]\d+)*")
_ESCALA: Final = re.compile(r"\d\s*(?:mil|mi|milh[aãoõ]+(?:es)?|bi|bilh[aãoõ]+(?:es)?)\b", re.I)
_NORMA: Final = re.compile(
    r"\b(?:lei|portaria|decreto|instru[cç][aã]o normativa|resolu[cç][aã]o|artigo)\b|\bart\.",
    re.I,
)


def _compacto(texto: str) -> str:
    return re.sub(r"\s+", "", texto)


def _mencoes(padrao: re.Pattern[str], texto: str) -> set[str]:
    return {_compacto(m) for m in padrao.findall(texto)}


def _numeros_ok(texto: str, contexto: str) -> bool:
    if _ESCALA.search(texto):
        return False
    for padrao in (_DINHEIRO, _PERCENTUAL, _DATA, _DIAS):
        if not _mencoes(padrao, texto) <= _mencoes(padrao, contexto):
            return False
    return set(_NUMERO.findall(texto)) <= set(_NUMERO.findall(contexto))


def _normas_ok(texto: str, contexto: str) -> bool:
    contexto_normalizado = normalizar_texto(contexto)
    return all(normalizar_texto(m.group(0)) in contexto_normalizado for m in _NORMA.finditer(texto))


def _validar(texto: str, contexto: str, *, exige_acoes: bool) -> str | None:
    if not texto or not texto.strip():
        return "resposta_vazia"
    if len(texto) > MAX_CARACTERES:
        return "resposta_longa"
    if _CPF.search(texto):
        return "dado_pessoal"
    if exige_acoes and "Ações:" not in texto:
        return "formato_invalido"
    if not _normas_ok(texto, contexto):
        return "norma_inventada"
    if not _numeros_ok(texto, contexto):
        return "numero_inventado"
    return None


def validar_nota(texto: str, contexto: str) -> str | None:
    return _validar(texto, contexto, exige_acoes=True)


def validar_chat(texto: str, contexto: str) -> str | None:
    """Mesmas regras da nota, sem exigir o bloco "Ações:"."""
    return _validar(texto, contexto, exige_acoes=False)
