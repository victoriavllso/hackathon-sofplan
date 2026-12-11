"""Estruturas de dados do módulo de risco.

Tudo é imutável e validado na criação. Valores monetários são sempre `Decimal`
(nunca `float`) e datas são `date` puras (sem hora).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum


class Cor(StrEnum):
    VERMELHO = "VERMELHO"
    AMARELO = "AMARELO"
    VERDE = "VERDE"
    # Só existe na resposta da API. Nunca é gravado em `avaliacao_risco`, cujo
    # CHECK aceita apenas as três cores acima.
    INDETERMINADO = "INDETERMINADO"


def exigir_data(nome: str, valor: date | None) -> None:
    """Aceita `date` ou `None`. Rejeita `datetime`, que quebraria a aritmética de dias."""
    if valor is None:
        return
    if not isinstance(valor, date) or isinstance(valor, datetime):
        raise TypeError(f"{nome} deve ser date (sem hora), não {type(valor).__name__}")


def _exigir_decimal(nome: str, valor: Decimal | None) -> None:
    if valor is None:
        return
    if not isinstance(valor, Decimal):
        raise TypeError(f"{nome} deve ser Decimal, não {type(valor).__name__}")
    if not valor.is_finite():
        raise ValueError(f"{nome} deve ser um número finito")


@dataclass(frozen=True, slots=True)
class ConvenioRisco:
    """Campos de um convênio de que as regras precisam. `None` significa dado ausente."""

    nr_convenio: str
    situacao: str | None
    valor_global: Decimal | None
    valor_liberado: Decimal | None
    inicio_vigencia: date | None
    fim_vigencia: date | None
    data_ultima_liberacao: date | None

    def __post_init__(self) -> None:
        if not isinstance(self.nr_convenio, str) or not self.nr_convenio.strip():
            raise ValueError("nr_convenio é obrigatório")
        _exigir_decimal("valor_global", self.valor_global)
        _exigir_decimal("valor_liberado", self.valor_liberado)
        exigir_data("inicio_vigencia", self.inicio_vigencia)
        exigir_data("fim_vigencia", self.fim_vigencia)
        exigir_data("data_ultima_liberacao", self.data_ultima_liberacao)


@dataclass(frozen=True, slots=True)
class Avaliacao:
    """Resultado da classificação de um convênio, pronto para a API.

    `valor_sob_risco` é o saldo (global menos liberado) para vermelho e amarelo,
    zero para verde e `None` quando não dá para calcular (indeterminado, ou
    valores ausentes ou incoerentes).
    `ressalvas` lista as regras mais prioritárias que não puderam ser verificadas
    por falta de dado. Vazia quando todas foram avaliadas.
    """

    nr_convenio: str
    data_referencia: date
    regra_versao: str
    cor: Cor
    regra: str
    motivo: str
    dias_para_vencer: int | None
    pct_liberado: Decimal | None
    pct_tempo: Decimal | None
    dias_sem_liberacao: int | None
    valor_global: Decimal | None
    valor_liberado: Decimal | None
    saldo_a_liberar: Decimal | None
    valor_sob_risco: Decimal | None
    limite_prestacao_estimado: date | None
    ressalvas: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ResumoRisco:
    """KPIs do painel. A soma monetária usa só avaliações com saldo calculável."""

    total: int
    qtd_vermelho: int
    qtd_amarelo: int
    qtd_verde: int
    qtd_indeterminado: int
    valor_sob_risco: Decimal
    qtd_sem_saldo: int
    antecedencia_media_dias: Decimal | None
