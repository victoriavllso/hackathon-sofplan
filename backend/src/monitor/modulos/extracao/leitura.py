"""Leitura de CSV do Portal da Transparência com validação do cabeçalho.

Lê em blocos, com `dtype=str` (a conversão é feita linha a linha, com validação)
e só as colunas da lista branca do `esquema`.
"""

from __future__ import annotations

import codecs
import csv
from collections.abc import Iterator, Sequence
from pathlib import Path

import pandas as pd

from monitor.compartilhado.texto import normalizar_texto

from .erros import ErroDeArquivo, ErroDeEsquema
from .esquema import Coluna

_BLOCO_DECODIFICACAO = 1 << 20  # 1 MiB
_MAX_NOMES_NA_MENSAGEM = 10


def detectar_encoding(caminho: Path) -> str:
    """UTF-8 (com ou sem BOM) se o arquivo inteiro decodificar, senão latin-1.

    O `banco-final.md` descreve os arquivos como latin-1. Tentar UTF-8 primeiro
    evita ler como latin-1 um arquivo UTF-8 (o que corromperia os acentos sem erro).
    """
    decodificador = codecs.getincrementaldecoder("utf-8-sig")()
    try:
        with caminho.open("rb") as f:
            while bloco := f.read(_BLOCO_DECODIFICACAO):
                decodificador.decode(bloco)
        decodificador.decode(b"", final=True)
    except UnicodeDecodeError:
        return "latin-1"
    return "utf-8-sig"


def _ler_cabecalho(caminho: Path, encoding: str) -> list[str]:
    try:
        with caminho.open(encoding=encoding, newline="") as f:
            return next(csv.reader(f, delimiter=";"))
    except StopIteration:
        raise ErroDeArquivo(f"arquivo vazio: {caminho.name}") from None
    except (csv.Error, UnicodeError):
        raise ErroDeArquivo(
            f"arquivo corrompido ou fora do formato esperado: {caminho.name}"
        ) from None


def mapear_cabecalho(
    cabecalho: Sequence[str], colunas: Sequence[Coluna], arquivo: str
) -> dict[str, str]:
    """Liga cada campo ao nome real da coluna no arquivo. Falha se faltar ou repetir."""
    normalizados = [normalizar_texto(nome) for nome in cabecalho]
    mapa: dict[str, str] = {}
    faltando: list[str] = []
    repetidas: list[str] = []
    for coluna in colunas:
        alvos = {normalizar_texto(n) for n in coluna.nomes}
        posicoes = [i for i, nome in enumerate(normalizados) if nome in alvos]
        if len(posicoes) > 1:
            repetidas.append(coluna.oficial)
        elif posicoes:
            mapa[coluna.campo] = cabecalho[posicoes[0]]
        elif coluna.obrigatoria:
            faltando.append(coluna.oficial)
    if repetidas:
        nomes = ", ".join(repetidas[:_MAX_NOMES_NA_MENSAGEM])
        raise ErroDeEsquema(f"colunas repetidas no cabeçalho de {arquivo}: {nomes}")
    if faltando:
        nomes = ", ".join(faltando[:_MAX_NOMES_NA_MENSAGEM])
        raise ErroDeEsquema(
            f"colunas obrigatórias ausentes em {arquivo}: {nomes}", faltando=tuple(faltando)
        )
    return mapa


def abrir_blocos(
    caminho: Path, colunas: Sequence[Coluna], tamanho_bloco: int
) -> Iterator[pd.DataFrame]:
    """Valida o arquivo e o cabeçalho agora; devolve os blocos para leitura preguiçosa.

    Cada bloco tem as colunas renomeadas para o `campo` do esquema e a coluna
    `_linha` com o número da linha no arquivo (o cabeçalho é a linha 1).
    """
    if not caminho.is_file():
        raise ErroDeArquivo(f"arquivo não encontrado: {caminho.name}")
    if caminho.stat().st_size == 0:
        raise ErroDeArquivo(f"arquivo vazio: {caminho.name}")
    encoding = detectar_encoding(caminho)
    mapa = mapear_cabecalho(_ler_cabecalho(caminho, encoding), colunas, caminho.name)
    return _gerar_blocos(caminho, encoding, mapa, tamanho_bloco)


def _gerar_blocos(
    caminho: Path, encoding: str, mapa: dict[str, str], tamanho_bloco: int
) -> Iterator[pd.DataFrame]:
    renomear = {real: campo for campo, real in mapa.items()}
    try:
        # Lê todas as colunas de propósito: com `usecols` o pandas ignora campos
        # sobrando numa linha e deixaria passar um arquivo corrompido. A lista
        # branca é aplicada logo em seguida, antes de qualquer processamento.
        leitor = pd.read_csv(
            caminho,
            sep=";",
            dtype=str,
            keep_default_na=False,
            na_filter=False,
            encoding=encoding,
            chunksize=tamanho_bloco,
            on_bad_lines="error",
        )
        for bloco in leitor:
            linhas = bloco.index + 2
            bloco = bloco[list(renomear)].rename(columns=renomear)
            bloco["_linha"] = linhas
            yield bloco
    except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeError, csv.Error, ValueError):
        raise ErroDeArquivo(
            f"arquivo corrompido ou fora do formato esperado: {caminho.name}"
        ) from None
