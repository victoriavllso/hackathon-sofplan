"""KPIs do painel e ordenação da lista. Funções puras."""

from __future__ import annotations

from collections.abc import Iterable
from decimal import ROUND_HALF_UP, Decimal
from typing import Final

from .modelos import Avaliacao, Cor, ResumoRisco

_ORDEM_COR: Final = {
    Cor.VERMELHO: 0,
    Cor.AMARELO: 1,
    Cor.INDETERMINADO: 2,
    Cor.VERDE: 3,
}
_SEM_PRAZO: Final = 10**9


def resumir(avaliacoes: Iterable[Avaliacao]) -> ResumoRisco:
    """Contagens por cor, valor sob risco e antecedência média do alerta.

    Valor sob risco: soma do saldo dos vermelhos e amarelos. Os que não têm saldo
    calculável ficam fora da soma e são contados em `qtd_sem_saldo`.
    Antecedência: média de dias para vencer dos vermelhos e amarelos ainda vigentes.
    """
    lista = list(avaliacoes)
    em_risco = [a for a in lista if a.cor in (Cor.VERMELHO, Cor.AMARELO)]

    valor = sum(
        (a.valor_sob_risco for a in em_risco if a.valor_sob_risco is not None),
        start=Decimal(0),
    )
    prazos = [
        a.dias_para_vencer
        for a in em_risco
        if a.dias_para_vencer is not None and a.dias_para_vencer >= 0
    ]
    antecedencia = (
        (Decimal(sum(prazos)) / Decimal(len(prazos))).quantize(Decimal("0.1"), ROUND_HALF_UP)
        if prazos
        else None
    )
    return ResumoRisco(
        total=len(lista),
        qtd_vermelho=sum(a.cor is Cor.VERMELHO for a in lista),
        qtd_amarelo=sum(a.cor is Cor.AMARELO for a in lista),
        qtd_verde=sum(a.cor is Cor.VERDE for a in lista),
        qtd_indeterminado=sum(a.cor is Cor.INDETERMINADO for a in lista),
        valor_sob_risco=valor,
        qtd_sem_saldo=sum(a.valor_sob_risco is None for a in em_risco),
        antecedencia_media_dias=antecedencia,
    )


def ordenar(avaliacoes: Iterable[Avaliacao]) -> list[Avaliacao]:
    """Vermelho, amarelo, indeterminado, verde. Dentro da cor, menos dias primeiro."""
    return sorted(
        avaliacoes,
        key=lambda a: (
            _ORDEM_COR[a.cor],
            a.dias_para_vencer if a.dias_para_vencer is not None else _SEM_PRAZO,
            a.nr_convenio,
        ),
    )
