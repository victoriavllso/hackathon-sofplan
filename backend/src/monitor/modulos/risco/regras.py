"""Regras de risco R1 a R6 + R1b (banco-final.md). Funções puras, sem I/O.

A data de referência entra sempre como parâmetro. Este módulo não lê o relógio
do sistema, e um teste garante isso.

Ordem de avaliação (vale a primeira que bater):
  R1   vermelho  situação inadimplente ou com prestação de contas pendente
  R1b  amarelo   vigência encerrada, dentro do prazo estimado de prestação
       vermelho  vigência encerrada, prazo estimado vencido
  R2   vermelho  vence em até 60 dias e menos de 80% liberado
  R3   vermelho  mais de 180 dias sem liberação (convênio com algo liberado e não concluído)
  R4   amarelo   vence em até 120 dias e menos de 50% liberado
  R5   amarelo   tempo decorrido menos % liberado maior que 30 pontos
  R6   verde     o restante

Ausência de evidência não é evidência de ausência de risco: uma regra que não
pode ser verificada por falta de dado não conta como "não disparou". Se nenhuma
regra dispara e alguma não pôde ser verificada, o resultado é INDETERMINADO.

Execução é medida pelo valor liberado pela União (proxy), não pelo pagamento.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_DOWN, Decimal
from typing import Final

from .modelos import Avaliacao, ConvenioRisco, Cor, exigir_data

REGRA_VERSAO: Final = "v1-2026-12-11"
ORDEM_REGRAS: Final = ("R1", "R1b", "R2", "R3", "R4", "R5", "R6")

PRAZO_PRESTACAO_DIAS: Final = 60  # estimativa: fim da vigência + 60 dias
R2_DIAS: Final = 60
R2_PCT_MINIMO: Final = Decimal("0.80")
R3_DIAS_SEM_LIBERACAO: Final = 180
R4_DIAS: Final = 120
R4_PCT_MINIMO: Final = Decimal("0.50")
R5_DIFERENCA_MAXIMA: Final = Decimal("0.30")


def _normalizar(texto: str | None) -> str:
    """Maiúsculas, sem acento e com espaços colapsados, para comparar situações."""
    if not texto:
        return ""
    decomposto = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(c for c in decomposto if not unicodedata.combining(c))
    return " ".join(sem_acento.upper().split())


SITUACOES_R1: Final = frozenset(
    _normalizar(s)
    for s in (
        "INADIMPLENTE",
        "AGUARDANDO PRESTAÇÃO DE CONTAS",
        "PRESTAÇÃO DE CONTAS REJEITADA",
        "PRESTAÇÃO DE CONTAS EM COMPLEMENTAÇÃO",
    )
)
_PRESTACAO: Final = "PRESTACAO"


# ------------------------------------------------------------------ métricas
@dataclass(frozen=True, slots=True)
class _Metricas:
    dias_para_vencer: int | None
    limite_prestacao: date | None
    pct_tempo: Decimal | None
    saldo: Decimal | None
    pct_liberado: Decimal | None
    dias_sem_liberacao: int | None


def _pct_tempo(inicio: date, fim: date, ref: date) -> Decimal:
    if ref >= fim:
        return Decimal(1)
    if ref <= inicio:
        return Decimal(0)
    return Decimal((ref - inicio).days) / Decimal((fim - inicio).days)


def _calcular(c: ConvenioRisco, ref: date) -> _Metricas:
    inicio, fim = c.inicio_vigencia, c.fim_vigencia
    vigencia_incoerente = inicio is not None and fim is not None and fim < inicio

    dias = None
    limite = None
    if fim is not None and not vigencia_incoerente:
        dias = (fim - ref).days
        limite = fim + timedelta(days=PRAZO_PRESTACAO_DIAS)
    pct_tempo = (
        _pct_tempo(inicio, fim, ref)
        if inicio is not None and fim is not None and not vigencia_incoerente
        else None
    )

    bruto, liberado = c.valor_global, c.valor_liberado
    saldo = None
    if bruto is not None and liberado is not None and 0 <= liberado <= bruto:
        saldo = bruto - liberado
    pct_liberado = liberado / bruto if saldo is not None and bruto and bruto > 0 else None

    ultima = c.data_ultima_liberacao
    dias_sem = (ref - ultima).days if ultima is not None and ultima <= ref else None

    return _Metricas(dias, limite, pct_tempo, saldo, pct_liberado, dias_sem)


# ------------------------------------------------------------------- regras
@dataclass(frozen=True, slots=True)
class _Contexto:
    convenio: ConvenioRisco
    ref: date
    sit: str  # situação normalizada
    m: _Metricas


@dataclass(frozen=True, slots=True)
class _Veredito:
    cor: Cor
    motivo: str


@dataclass(frozen=True, slots=True)
class _NaoAvaliavel:
    motivo: str


_Resultado = _Veredito | _NaoAvaliavel | None


def _dias(n: int) -> str:
    return f"{n} dia" if abs(n) == 1 else f"{n} dias"


def _pct(valor: Decimal) -> str:
    """Percentual inteiro truncado, para nunca aparentar mais do que foi liberado."""
    return f"{(valor * 100).to_integral_value(rounding=ROUND_DOWN)}%"


def _data(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def _r1(x: _Contexto) -> _Resultado:
    if not x.sit:
        return _NaoAvaliavel("situação do convênio ausente")
    if x.sit in SITUACOES_R1:
        situacao = (x.convenio.situacao or "").strip()
        return _Veredito(
            Cor.VERMELHO,
            f"Situação do convênio exige ação imediata: {situacao}.",
        )
    return None


def _r1b(x: _Contexto) -> _Resultado:
    m = x.m
    if m.dias_para_vencer is None or m.limite_prestacao is None:
        return _NaoAvaliavel("fim da vigência ausente ou incoerente")
    if m.dias_para_vencer >= 0:
        return None
    if not x.sit:
        return _NaoAvaliavel("situação do convênio ausente")
    if _PRESTACAO in x.sit:
        return None  # prestação já entregue ou em análise
    restantes = (m.limite_prestacao - x.ref).days
    if restantes >= 0:
        return _Veredito(
            Cor.AMARELO,
            f"Vigência encerrada. O prazo de prestação de contas vence em "
            f"{_dias(restantes)} (estimado em {_data(m.limite_prestacao)}).",
        )
    return _Veredito(
        Cor.VERMELHO,
        f"Vigência encerrada. O prazo estimado de prestação de contas venceu há "
        f"{_dias(-restantes)} (estimado em {_data(m.limite_prestacao)}).",
    )


def _r2(x: _Contexto) -> _Resultado:
    m = x.m
    if m.dias_para_vencer is None:
        return _NaoAvaliavel("fim da vigência ausente ou incoerente")
    if not 0 <= m.dias_para_vencer <= R2_DIAS:
        return None
    if m.pct_liberado is None:
        return _NaoAvaliavel("valores financeiros ausentes ou incoerentes")
    if m.pct_liberado < R2_PCT_MINIMO:
        return _Veredito(
            Cor.VERMELHO,
            f"A vigência termina em {_dias(m.dias_para_vencer)} e apenas "
            f"{_pct(m.pct_liberado)} do valor foi liberado (mínimo de 80%).",
        )
    return None


def _r3(x: _Contexto) -> _Resultado:
    m = x.m
    if not x.sit:
        return _NaoAvaliavel("situação do convênio ausente")
    if _PRESTACAO in x.sit:
        return None
    liberado = x.convenio.valor_liberado
    if m.saldo is None or liberado is None:
        return _NaoAvaliavel("valores financeiros ausentes ou incoerentes")
    if liberado <= 0 or (m.pct_liberado is not None and m.pct_liberado >= 1):
        return None
    if m.dias_sem_liberacao is None:
        return _NaoAvaliavel("data da última liberação ausente ou posterior à referência")
    if m.dias_sem_liberacao > R3_DIAS_SEM_LIBERACAO:
        return _Veredito(
            Cor.VERMELHO,
            f"Há {_dias(m.dias_sem_liberacao)} sem nova liberação (limite de "
            f"{R3_DIAS_SEM_LIBERACAO} dias), com saldo ainda a liberar.",
        )
    return None


def _r4(x: _Contexto) -> _Resultado:
    m = x.m
    if m.dias_para_vencer is None:
        return _NaoAvaliavel("fim da vigência ausente ou incoerente")
    if not 0 <= m.dias_para_vencer <= R4_DIAS:
        return None
    if m.pct_liberado is None:
        return _NaoAvaliavel("valores financeiros ausentes ou incoerentes")
    if m.pct_liberado < R4_PCT_MINIMO:
        return _Veredito(
            Cor.AMARELO,
            f"A vigência termina em {_dias(m.dias_para_vencer)} e apenas "
            f"{_pct(m.pct_liberado)} do valor foi liberado (mínimo de 50%).",
        )
    return None


def _r5(x: _Contexto) -> _Resultado:
    m = x.m
    if m.pct_tempo is None:
        return _NaoAvaliavel("início ou fim da vigência ausente ou incoerente")
    if m.pct_liberado is None:
        return _NaoAvaliavel("valores financeiros ausentes ou incoerentes")
    if m.pct_tempo - m.pct_liberado > R5_DIFERENCA_MAXIMA:
        return _Veredito(
            Cor.AMARELO,
            f"{_pct(m.pct_tempo)} do tempo da vigência já passou, mas só "
            f"{_pct(m.pct_liberado)} do valor foi liberado (diferença acima de 30 pontos).",
        )
    return None


_REGRAS: Final[tuple[tuple[str, Callable[[_Contexto], _Resultado]], ...]] = (
    ("R1", _r1),
    ("R1b", _r1b),
    ("R2", _r2),
    ("R3", _r3),
    ("R4", _r4),
    ("R5", _r5),
)


# --------------------------------------------------------------- API pública
def _montar(
    x: _Contexto, regra: str, cor: Cor, motivo: str, ressalvas: tuple[str, ...]
) -> Avaliacao:
    m, c = x.m, x.convenio
    if cor is Cor.VERDE:
        valor_sob_risco: Decimal | None = Decimal(0)
    elif cor is Cor.INDETERMINADO:
        valor_sob_risco = None
    else:
        valor_sob_risco = m.saldo
    return Avaliacao(
        nr_convenio=c.nr_convenio,
        data_referencia=x.ref,
        regra_versao=REGRA_VERSAO,
        cor=cor,
        regra=regra,
        motivo=motivo,
        dias_para_vencer=m.dias_para_vencer,
        pct_liberado=m.pct_liberado,
        pct_tempo=m.pct_tempo,
        dias_sem_liberacao=m.dias_sem_liberacao,
        valor_global=c.valor_global,
        valor_liberado=c.valor_liberado,
        saldo_a_liberar=m.saldo,
        valor_sob_risco=valor_sob_risco,
        limite_prestacao_estimado=m.limite_prestacao,
        ressalvas=ressalvas,
    )


def classificar(convenio: ConvenioRisco, data_referencia: date) -> Avaliacao:
    """Classifica o convênio na data de referência. Nunca lança por dado ausente."""
    exigir_data("data_referencia", data_referencia)
    contexto = _Contexto(
        convenio=convenio,
        ref=data_referencia,
        sit=_normalizar(convenio.situacao),
        m=_calcular(convenio, data_referencia),
    )
    pendencias: list[str] = []
    for codigo, regra in _REGRAS:
        resultado = regra(contexto)
        if isinstance(resultado, _NaoAvaliavel):
            pendencias.append(f"{codigo}: {resultado.motivo}")
        elif resultado is not None:
            return _montar(contexto, codigo, resultado.cor, resultado.motivo, tuple(pendencias))
    if pendencias:
        motivo = "Dados insuficientes para classificar. " + "; ".join(pendencias) + "."
        return _montar(contexto, "ND", Cor.INDETERMINADO, motivo, tuple(pendencias))
    return _montar(contexto, "R6", Cor.VERDE, "Nenhuma regra de risco foi acionada.", ())


def avaliacao_indisponivel(nr_convenio: str, data_referencia: date) -> Avaliacao:
    """Reserva para quando a avaliação de um convênio falhou de forma inesperada.

    Permite isolar o erro: o convênio aparece como INDETERMINADO, sem valores, e os
    demais seguem normalmente. Nunca vira VERDE.
    """
    exigir_data("data_referencia", data_referencia)
    return Avaliacao(
        nr_convenio=nr_convenio,
        data_referencia=data_referencia,
        regra_versao=REGRA_VERSAO,
        cor=Cor.INDETERMINADO,
        regra="ND",
        motivo="Não foi possível avaliar este convênio. Confira os dados de origem.",
        dias_para_vencer=None,
        pct_liberado=None,
        pct_tempo=None,
        dias_sem_liberacao=None,
        valor_global=None,
        valor_liberado=None,
        saldo_a_liberar=None,
        valor_sob_risco=None,
        limite_prestacao_estimado=None,
        ressalvas=("avaliação indisponível",),
    )


def em_escopo(convenio: ConvenioRisco, data_referencia: date) -> bool:
    """Convênios que entram na tela (banco-final.md).

    Entram os vigentes, os vencidos há até 60 dias (janela de prestação de contas)
    e os de situação crítica (R1), qualquer que seja a data. Sem fim de vigência,
    o convênio fica no escopo: sumir da lista esconderia o problema.
    """
    exigir_data("data_referencia", data_referencia)
    fim = convenio.fim_vigencia
    if fim is None:
        return True
    if _normalizar(convenio.situacao) in SITUACOES_R1:
        return True
    return data_referencia <= fim + timedelta(days=PRAZO_PRESTACAO_DIAS)
