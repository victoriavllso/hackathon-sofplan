"""Estruturas internas do módulo de convênios. Não saem diretamente na API."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from monitor.modulos.risco.servico import Avaliacao, ResumoRisco


@dataclass(frozen=True, slots=True)
class Ente:
    cod_siafi: str
    nome: str
    uf: str


@dataclass(frozen=True, slots=True)
class ConvenioRegistro:
    """Colunas do convênio que o painel usa. CNPJ e número do processo ficam de fora."""

    nr_convenio: str
    objeto: str
    orgao_superior: str
    orgao_concedente: str | None
    situacao: str
    tipo_instrumento: str | None
    valor_global: Decimal | None
    valor_liberado: Decimal | None
    valor_contrapartida: Decimal | None
    inicio_vigencia: date | None
    fim_vigencia: date | None
    data_ultima_liberacao: date | None


@dataclass(frozen=True, slots=True)
class Carga:
    id: int
    fonte: str
    arquivo: str
    data_recorte: date
    linhas_lidas: int | None
    linhas_gravadas: int | None
    linhas_descartadas_pf: int | None
    carregado_em: datetime


@dataclass(frozen=True, slots=True)
class Revisao:
    """Última revisão do gestor sobre um convênio."""

    nr_convenio: str
    status: str
    observacao: str | None
    revisado_em: datetime
    revisado_por: str


@dataclass(frozen=True, slots=True)
class DadosPainel:
    """Tudo que o painel precisa, lido numa única ida ao banco."""

    ente: Ente | None
    convenios: tuple[ConvenioRegistro, ...]
    carga: Carga | None  # carga mais recente com convênios do ente
    revisoes: Mapping[str, Revisao]  # a mais recente de cada convênio


@dataclass(frozen=True, slots=True)
class ConvenioAvaliado:
    registro: ConvenioRegistro
    avaliacao: Avaliacao
    acoes: tuple[str, ...]
    revisao: Revisao | None


@dataclass(frozen=True, slots=True)
class Painel:
    ente: Ente | None
    data_referencia: date
    data_recorte: date
    itens: tuple[ConvenioAvaliado, ...]  # já ordenados por risco
    resumo: ResumoRisco
    valor_global_total: Decimal
