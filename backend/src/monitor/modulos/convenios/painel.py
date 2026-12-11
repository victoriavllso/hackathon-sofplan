"""Montagem do painel: escopo, classificação, ações, revisão, filtros e KPIs.

Funções puras: recebem os dados já lidos e a data de referência. Uma falha ao
avaliar um convênio é isolada: ele aparece como INDETERMINADO e os outros seguem.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from typing import Final

from monitor.compartilhado.erros import DadosIndisponiveis, NaoEncontrado
from monitor.compartilhado.texto import normalizar_texto, sanitizar_texto_livre
from monitor.modulos.risco.servico import (
    ConvenioRisco,
    Cor,
    acoes_sugeridas,
    avaliacao_indisponivel,
    classificar,
    em_escopo,
    ordenar,
    resumir,
)

from .modelos import ConvenioAvaliado, ConvenioRegistro, DadosPainel, Painel

logger = logging.getLogger("monitor.convenios")

MAX_OBJETO: Final = 1000

ROTULO_COR: Final = {
    Cor.VERMELHO: "Crítico",
    Cor.AMARELO: "Atenção",
    Cor.VERDE: "No prazo",
    Cor.INDETERMINADO: "Dados insuficientes",
}

LIMITACAO: Final = (
    "O valor liberado mede o repasse da União, não o pagamento nem o avanço físico da "
    "obra. O prazo de prestação de contas é estimado (fim da vigência + 60 dias)."
)


def fonte_recorte(data_recorte: date) -> str:
    return (
        "Fonte: Portal da Transparência (Convênios), "
        f"recorte de {data_recorte.strftime('%d/%m/%Y')}."
    )


def _para_risco(registro: ConvenioRegistro) -> ConvenioRisco:
    return ConvenioRisco(
        nr_convenio=registro.nr_convenio,
        situacao=registro.situacao,
        valor_global=registro.valor_global,
        valor_liberado=registro.valor_liberado,
        inicio_vigencia=registro.inicio_vigencia,
        fim_vigencia=registro.fim_vigencia,
        data_ultima_liberacao=registro.data_ultima_liberacao,
    )


def _avaliar(
    registro: ConvenioRegistro, referencia: date, dados: DadosPainel
) -> ConvenioAvaliado | None:
    try:
        convenio = _para_risco(registro)
        if not em_escopo(convenio, referencia):
            return None
        avaliacao = classificar(convenio, referencia)
    except Exception as erro:
        # Só o tipo: a mensagem pode conter dado do convênio.
        logger.error("falha ao avaliar um convênio (%s)", type(erro).__name__)
        avaliacao = avaliacao_indisponivel(registro.nr_convenio, referencia)
    limpo = replace(registro, objeto=sanitizar_texto_livre(registro.objeto, MAX_OBJETO))
    return ConvenioAvaliado(
        registro=limpo,
        avaliacao=avaliacao,
        acoes=acoes_sugeridas(avaliacao),
        revisao=dados.revisoes.get(registro.nr_convenio),
    )


def montar_painel(dados: DadosPainel, *, data_referencia: date | None) -> Painel:
    """Classifica os convênios em escopo. Sem carga registrada, os dados estão indisponíveis."""
    if dados.carga is None:
        raise DadosIndisponiveis()
    referencia = data_referencia or dados.carga.data_recorte
    avaliados = [
        item
        for registro in dados.convenios
        if (item := _avaliar(registro, referencia, dados)) is not None
    ]
    por_numero = {item.registro.nr_convenio: item for item in avaliados}
    ordem = ordenar(item.avaliacao for item in avaliados)
    itens = tuple(por_numero[a.nr_convenio] for a in ordem)
    return Painel(
        ente=dados.ente,
        data_referencia=referencia,
        data_recorte=dados.carga.data_recorte,
        itens=itens,
        resumo=resumir(item.avaliacao for item in itens),
        valor_global_total=sum(
            (i.registro.valor_global for i in itens if i.registro.valor_global is not None),
            start=Decimal(0),
        ),
    )


def obter_item(painel: Painel, nr_convenio: str) -> ConvenioAvaliado:
    for item in painel.itens:
        if item.registro.nr_convenio == nr_convenio:
            return item
    raise NaoEncontrado()


@dataclass(frozen=True, slots=True)
class FiltroConvenios:
    cores: frozenset[Cor] = frozenset()
    regra: str | None = None
    busca: str | None = None
    vence_em_ate_dias: int | None = None
    revisado: bool | None = None


def _casa_busca(item: ConvenioAvaliado, termo: str) -> bool:
    registro = item.registro
    campos = (
        registro.nr_convenio,
        registro.objeto,
        registro.orgao_superior,
        registro.orgao_concedente,
        registro.situacao,
    )
    return any(termo in normalizar_texto(campo) for campo in campos if campo)


def filtrar(
    itens: Iterable[ConvenioAvaliado], filtro: FiltroConvenios
) -> Sequence[ConvenioAvaliado]:
    """Filtros em memória, sobre o painel já montado. Não há SQL dinâmico."""
    termo = normalizar_texto(filtro.busca) if filtro.busca else ""
    resultado = []
    for item in itens:
        avaliacao = item.avaliacao
        if filtro.cores and avaliacao.cor not in filtro.cores:
            continue
        if filtro.regra and avaliacao.regra != filtro.regra:
            continue
        if filtro.vence_em_ate_dias is not None and (
            avaliacao.dias_para_vencer is None
            or not 0 <= avaliacao.dias_para_vencer <= filtro.vence_em_ate_dias
        ):
            continue
        if filtro.revisado is not None and (item.revisao is not None) != filtro.revisado:
            continue
        if termo and not _casa_busca(item, termo):
            continue
        resultado.append(item)
    return resultado
