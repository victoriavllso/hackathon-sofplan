"""Fábrica de convênios fictícios para os testes de risco.

Convênio-base (data de referência 11/12/2026): cai na regra R6 (verde).
Cada teste altera só o que precisa:

- dias:       dias que faltam para o fim da vigência (negativo = já venceu)
- decorrido:  dias já decorridos desde o início da vigência
- pct:        fração liberada do valor global (texto, ex.: "0.79")
- sem_lib:    dias desde a última liberação (None = sem data)
"""

from collections.abc import Callable
from datetime import date, timedelta
from decimal import Decimal

import pytest

from monitor.modulos.risco.servico import ConvenioRisco

REF = date(2026, 12, 11)
GLOBAL = Decimal("1000000.00")


def _fabricar(
    *,
    dias: int = 172,
    decorrido: int = 193,
    pct: str = "0.60",
    sem_lib: int | None = 30,
    **extras: object,
) -> ConvenioRisco:
    dados: dict[str, object] = {
        "nr_convenio": "000001",
        "situacao": "EM EXECUÇÃO",
        "valor_global": GLOBAL,
        "valor_liberado": (GLOBAL * Decimal(pct)).quantize(Decimal("0.01")),
        "inicio_vigencia": REF - timedelta(days=decorrido),
        "fim_vigencia": REF + timedelta(days=dias),
        "data_ultima_liberacao": None if sem_lib is None else REF - timedelta(days=sem_lib),
    }
    dados.update(extras)
    return ConvenioRisco(**dados)  # type: ignore[arg-type]


@pytest.fixture
def fabricar() -> Callable[..., ConvenioRisco]:
    return _fabricar
