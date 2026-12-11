"""Interface pública da extração: lê os CSVs, valida, remove dado pessoal e entrega o recorte.

`extrair` é pura em relação ao banco: só lê arquivos e devolve o resultado.
`executar_carga` entrega o resultado a um repositório, que precisa ser:
  - atômico: tudo ou nada; uma falha no meio não deixa estado parcial;
  - idempotente: gravar o mesmo recorte duas vezes não duplica nada
    (convênios por `nr_convenio`, ordens por `(nr_convenio, numero_ob)`);
  - não destrutivo: nada que já estava gravado some por causa de uma nova carga.
A implementação com Postgres fica para quando o banco existir.
"""

from __future__ import annotations

import logging
import re
from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Final, Protocol

import pandas as pd

from .erros import ErroDeArquivo, ErroDeCarga, ErroDeEsquema, ErroDeExtracao
from .esquema import COLUNAS_CONVENIOS, COLUNAS_ORDENS
from .leitura import abrir_blocos
from .modelos import (
    ConvenioExtraido,
    Divergencia,
    FiltroMunicipio,
    OrdemExtraida,
    Rejeicao,
    RelatorioQualidade,
    ResultadoExtracao,
    ResumoCarga,
)
from .transformacao import (
    LinhaInvalida,
    avisos_derivados,
    construir_convenio,
    construir_ordem,
    eh_pessoa_fisica,
    identificador_ou_none,
    so_digitos,
)

__all__ = [
    "ErroDeArquivo",
    "ErroDeCarga",
    "ErroDeEsquema",
    "ErroDeExtracao",
    "FiltroMunicipio",
    "RepositorioCarga",
    "ResultadoExtracao",
    "ResumoCarga",
    "executar_carga",
    "extrair",
]

logger = logging.getLogger("monitor.extracao")

TAMANHO_BLOCO_PADRAO: Final = 50_000
_DATA_NO_NOME: Final = re.compile(r"(\d{4})(\d{2})(\d{2})_")


class RepositorioCarga(Protocol):
    def gravar_carga(self, resultado: ResultadoExtracao) -> int:
        """Grava o recorte e devolve o id da carga. Atômico, idempotente e não destrutivo."""
        ...


# ------------------------------------------------------------ data do recorte
def _resolver_data_recorte(arquivo: Path, informada: date | None) -> date:
    if informada is not None:
        if isinstance(informada, datetime):
            raise TypeError("data_recorte deve ser date, sem hora")
        return informada
    partes = _DATA_NO_NOME.match(arquivo.name)
    if partes:
        ano, mes, dia = (int(p) for p in partes.groups())
        try:
            return date(ano, mes, dia)
        except ValueError:
            pass
    raise ErroDeExtracao(
        "não foi possível determinar a data do recorte: informe `data_recorte` "
        "ou use o nome AAAAMMDD_*.csv no arquivo de convênios",
        codigo="data_recorte",
    )


# ------------------------------------------------------------------ convênios
@dataclass(slots=True)
class _Convenios:
    vistos: dict[str, tuple[ConvenioExtraido, list[str]]] = field(default_factory=dict)
    rejeitadas: list[Rejeicao] = field(default_factory=list)
    lidas: int = 0
    municipio: int = 0
    pessoa_fisica: int = 0
    fora_do_cnpj: int = 0
    identicas: int = 0


def _processar_convenios(
    blocos: Iterator[pd.DataFrame], filtro: FiltroMunicipio, arquivo: str
) -> _Convenios:
    acc = _Convenios()
    primeira_linha: dict[str, int] = {}
    conflitos: dict[str, list[int]] = {}

    for bloco in blocos:
        acc.lidas += len(bloco)
        do_municipio = bloco[bloco["cod_siafi_municipio"].str.strip() == filtro.cod_siafi]
        acc.municipio += len(do_municipio)
        for linha in do_municipio.to_dict("records"):
            numero_linha = int(linha["_linha"])
            codigo = linha["codigo_convenente"]

            # Pessoa física sai primeiro e nada dela é guardado: nem CPF, nem nome.
            if eh_pessoa_fisica(linha["tipo_convenente"], codigo):
                acc.pessoa_fisica += 1
                continue
            digitos = so_digitos(codigo)
            if len(digitos) == 14 and digitos[:8] != filtro.cnpj_raiz:
                acc.fora_do_cnpj += 1
                continue

            try:
                convenio, avisos = construir_convenio(linha)
            except LinhaInvalida as erro:
                nr = identificador_ou_none(linha["nr_convenio"])
                acc.rejeitadas.append(Rejeicao(arquivo, numero_linha, nr, erro.motivo))
                continue

            nr = convenio.nr_convenio
            if nr in conflitos:
                conflitos[nr].append(numero_linha)
            elif nr not in acc.vistos:
                acc.vistos[nr] = (convenio, avisos)
                primeira_linha[nr] = numero_linha
            elif acc.vistos[nr][0] == convenio:
                acc.identicas += 1
            else:
                # Mesmo número com conteúdo diferente: não dá para escolher uma das
                # versões sem inventar. As duas saem.
                conflitos[nr] = [primeira_linha[nr], numero_linha]
                del acc.vistos[nr]

    for nr, linhas in conflitos.items():
        acc.rejeitadas.extend(
            Rejeicao(arquivo, n, nr, "numero_duplicado_conflitante") for n in linhas
        )
    acc.rejeitadas.sort(key=lambda r: r.linha)
    return acc


# --------------------------------------------------------------------- ordens
@dataclass(slots=True)
class _Ordens:
    vistas: dict[tuple[str, str], OrdemExtraida] = field(default_factory=dict)
    rejeitadas: list[Rejeicao] = field(default_factory=list)
    lidas: int = 0
    de_outros: int = 0
    identicas: int = 0


def _processar_ordens(blocos: Iterator[pd.DataFrame], nrs: set[str], arquivo: str) -> _Ordens:
    acc = _Ordens()
    primeira_linha: dict[tuple[str, str], int] = {}
    conflitos: dict[tuple[str, str], list[int]] = {}

    for bloco in blocos:
        acc.lidas += len(bloco)
        pertence = bloco["nr_convenio"].str.strip().isin(nrs)
        acc.de_outros += int((~pertence).sum())
        for linha in bloco[pertence].to_dict("records"):
            numero_linha = int(linha["_linha"])
            try:
                ordem = construir_ordem(linha)
            except LinhaInvalida as erro:
                nr = identificador_ou_none(linha["nr_convenio"])
                acc.rejeitadas.append(Rejeicao(arquivo, numero_linha, nr, erro.motivo))
                continue

            chave = (ordem.nr_convenio, ordem.numero_ob)
            if chave in conflitos:
                conflitos[chave].append(numero_linha)
            elif chave not in acc.vistas:
                acc.vistas[chave] = ordem
                primeira_linha[chave] = numero_linha
            elif acc.vistas[chave] == ordem:
                acc.identicas += 1
            else:
                conflitos[chave] = [primeira_linha[chave], numero_linha]
                del acc.vistas[chave]

    for (nr, _), linhas in conflitos.items():
        acc.rejeitadas.extend(
            Rejeicao(arquivo, n, nr, "ordem_duplicada_conflitante") for n in linhas
        )
    acc.rejeitadas.sort(key=lambda r: r.linha)
    return acc


def _divergencias(
    convenios: tuple[ConvenioExtraido, ...], ordens: tuple[OrdemExtraida, ...]
) -> tuple[Divergencia, ...]:
    soma: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    for ordem in ordens:
        soma[ordem.nr_convenio] += ordem.valor
    resultado = []
    for convenio in convenios:
        total = soma.get(convenio.nr_convenio, Decimal("0.00"))
        diferenca = convenio.valor_liberado - total
        if diferenca != 0:
            resultado.append(
                Divergencia(convenio.nr_convenio, convenio.valor_liberado, total, diferenca)
            )
    return tuple(resultado)


def _numeros_repetidos_entre_convenios(ordens: tuple[OrdemExtraida, ...]) -> int:
    donos: dict[str, set[str]] = defaultdict(set)
    for ordem in ordens:
        donos[ordem.numero_ob].add(ordem.nr_convenio)
    return sum(1 for nrs in donos.values() if len(nrs) > 1)


# ------------------------------------------------------------------ interface
def extrair(
    *,
    arquivo_convenios: Path,
    arquivo_ordens: Path,
    filtro: FiltroMunicipio,
    data_recorte: date | None = None,
    tamanho_bloco: int = TAMANHO_BLOCO_PADRAO,
) -> ResultadoExtracao:
    """Lê os dois CSVs e devolve o recorte do município, validado e sem dado pessoal.

    Levanta `ErroDeArquivo`, `ErroDeEsquema` ou `ErroDeExtracao` se o arquivo não
    for utilizável. Linhas inválidas isoladas não derrubam o processo: vão para
    `relatorio.rejeitadas` com o motivo, e as demais seguem.
    """
    # Valida os dois arquivos (existência, tamanho, cabeçalho) antes de processar.
    blocos_convenios = abrir_blocos(arquivo_convenios, COLUNAS_CONVENIOS, tamanho_bloco)
    blocos_ordens = abrir_blocos(arquivo_ordens, COLUNAS_ORDENS, tamanho_bloco)
    recorte = _resolver_data_recorte(arquivo_convenios, data_recorte)

    conv = _processar_convenios(blocos_convenios, filtro, arquivo_convenios.name)
    if conv.lidas == 0:
        raise ErroDeArquivo(f"arquivo sem linhas de dados: {arquivo_convenios.name}")
    if not conv.vistos:
        raise ErroDeExtracao(
            f"nenhum convênio válido para o município em {arquivo_convenios.name} "
            f"(linhas do município: {conv.municipio}, rejeitadas: {len(conv.rejeitadas)})",
            codigo="sem_convenios",
        )
    convenios = tuple(sorted((c for c, _ in conv.vistos.values()), key=lambda c: c.nr_convenio))

    ob = _processar_ordens(blocos_ordens, set(conv.vistos), arquivo_ordens.name)
    ordens = tuple(sorted(ob.vistas.values(), key=lambda o: (o.nr_convenio, o.numero_ob)))

    contagem_avisos: Counter[str] = Counter()
    for convenio, avisos in conv.vistos.values():
        contagem_avisos.update(avisos)
        contagem_avisos.update(avisos_derivados(convenio))

    relatorio = RelatorioQualidade(
        linhas_lidas_convenios=conv.lidas,
        linhas_municipio=conv.municipio,
        linhas_descartadas_pf=conv.pessoa_fisica,
        linhas_fora_do_cnpj=conv.fora_do_cnpj,
        duplicadas_identicas=conv.identicas,
        rejeitadas=tuple(conv.rejeitadas),
        avisos=dict(sorted(contagem_avisos.items())),
        linhas_lidas_ordens=ob.lidas,
        ordens_de_outros_convenios=ob.de_outros,
        ordens_duplicadas_identicas=ob.identicas,
        ordens_rejeitadas=tuple(ob.rejeitadas),
        ordens_numero_repetido_entre_convenios=_numeros_repetidos_entre_convenios(ordens),
        divergencias_ob=_divergencias(convenios, ordens),
    )
    # Só contagens vão para o log: nunca conteúdo de linha.
    logger.info(
        "extração concluída: lidas=%d município=%d pessoa_fisica=%d fora_do_cnpj=%d "
        "rejeitadas=%d convênios=%d ordens=%d divergências=%d",
        relatorio.linhas_lidas_convenios,
        relatorio.linhas_municipio,
        relatorio.linhas_descartadas_pf,
        relatorio.linhas_fora_do_cnpj,
        len(relatorio.rejeitadas),
        len(convenios),
        len(ordens),
        len(relatorio.divergencias_ob),
    )
    return ResultadoExtracao(
        data_recorte=recorte,
        arquivo_convenios=arquivo_convenios.name,
        arquivo_ordens=arquivo_ordens.name,
        convenios=convenios,
        ordens=ordens,
        relatorio=relatorio,
    )


def executar_carga(
    *,
    arquivo_convenios: Path,
    arquivo_ordens: Path,
    filtro: FiltroMunicipio,
    repositorio: RepositorioCarga,
    data_recorte: date | None = None,
    tamanho_bloco: int = TAMANHO_BLOCO_PADRAO,
) -> ResumoCarga:
    """Extrai e grava. Se a extração falhar, o repositório nem é chamado."""
    resultado = extrair(
        arquivo_convenios=arquivo_convenios,
        arquivo_ordens=arquivo_ordens,
        filtro=filtro,
        data_recorte=data_recorte,
        tamanho_bloco=tamanho_bloco,
    )
    try:
        carga_id = repositorio.gravar_carga(resultado)
    except Exception as erro:
        # Só o tipo do erro vai para o log: a mensagem de um driver de banco pode
        # trazer host, usuário ou trecho de consulta.
        logger.error("falha ao gravar a carga (%s)", type(erro).__name__)
        raise ErroDeCarga("falha ao gravar a carga") from erro

    relatorio = resultado.relatorio
    return ResumoCarga(
        carga_id=carga_id,
        data_recorte=resultado.data_recorte,
        linhas_lidas=relatorio.linhas_lidas_convenios,
        linhas_gravadas=len(resultado.convenios),
        linhas_descartadas_pf=relatorio.linhas_descartadas_pf,
        linhas_rejeitadas=len(relatorio.rejeitadas),
        ordens_gravadas=len(resultado.ordens),
        ordens_rejeitadas=len(relatorio.ordens_rejeitadas),
    )
