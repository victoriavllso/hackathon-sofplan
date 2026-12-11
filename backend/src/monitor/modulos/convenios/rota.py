"""Rotas de leitura: indicadores, convênios, detalhe, alertas e atualizações."""

from __future__ import annotations

from typing import Annotated, Final, Literal

from fastapi import APIRouter, Depends, Path, Query
from pydantic import BaseModel, ConfigDict, Field

from monitor.compartilhado.api import (
    RESPOSTAS_COMUNS,
    TAMANHO_PAGINA_MAXIMO,
    TAMANHO_PAGINA_PADRAO,
    ErroSaida,
    Pagina,
    ParametrosPagina,
    paginar,
)
from monitor.modulos.acesso.servico import Usuario, usuario_atual
from monitor.modulos.risco.servico import Cor

from .esquemas import (
    AtualizacoesSaida,
    CargaSaida,
    ConvenioDetalheSaida,
    ConvenioResumoSaida,
    IndicadoresSaida,
)
from .painel import FiltroConvenios, filtrar, obter_item
from .repositorio import RepositorioPainel, obter_repositorio_painel
from .servico import Painel, painel_do_usuario

PADRAO_NR_CONVENIO: Final = r"^[0-9A-Za-z.\-]{1,30}$"

NrConvenio = Annotated[
    str, Path(pattern=PADRAO_NR_CONVENIO, description="Número do convênio no Portal.")
]

roteador = APIRouter(tags=["convênios"], responses=RESPOSTAS_COMUNS)

Regra = Literal["R1", "R1b", "R2", "R3", "R4", "R5", "R6", "ND"]


class _FiltrosBase(BaseModel):
    """Parâmetros de consulta. Parâmetro desconhecido é recusado (422)."""

    model_config = ConfigDict(extra="forbid")

    pagina: int = Field(1, ge=1, le=10_000, description="Página, a partir de 1.")
    tamanho: int = Field(
        TAMANHO_PAGINA_PADRAO, ge=1, le=TAMANHO_PAGINA_MAXIMO, description="Itens por página."
    )
    regra: Regra | None = None
    busca: str | None = Field(
        None,
        min_length=1,
        max_length=100,
        description="Texto em número, objeto, órgão ou situação. Ignora acento e caixa.",
    )
    vence_em_ate_dias: int | None = Field(None, ge=0, le=3650)
    revisado: bool | None = None

    def para_filtro(self, cores: frozenset[Cor]) -> FiltroConvenios:
        return FiltroConvenios(
            cores=cores,
            regra=self.regra,
            busca=self.busca,
            vence_em_ate_dias=self.vence_em_ate_dias,
            revisado=self.revisado,
        )

    def pagina_pedida(self) -> ParametrosPagina:
        return ParametrosPagina(pagina=self.pagina, tamanho=self.tamanho)


class FiltrosConvenios(_FiltrosBase):
    cor: list[Cor] = Field(default_factory=list, description="Uma ou mais cores.")


CorAlerta = Literal["VERMELHO", "AMARELO", "INDETERMINADO"]
CORES_ALERTA: Final = frozenset({Cor.VERMELHO, Cor.AMARELO, Cor.INDETERMINADO})


class FiltrosAlertas(_FiltrosBase):
    cor: list[CorAlerta] = Field(
        default_factory=list, description="Padrão: vermelho, amarelo e indeterminado."
    )


def _listar(
    painel: Painel, filtros: _FiltrosBase, cores: frozenset[Cor]
) -> Pagina[ConvenioResumoSaida]:
    itens = filtrar(painel.itens, filtros.para_filtro(cores))
    pagina = paginar(itens, filtros.pagina_pedida())
    return Pagina[ConvenioResumoSaida](
        itens=[ConvenioResumoSaida.de(i) for i in pagina.itens],
        total=pagina.total,
        pagina=pagina.pagina,
        tamanho=pagina.tamanho,
        total_paginas=pagina.total_paginas,
    )


PainelUsuario = Annotated[Painel, Depends(painel_do_usuario)]


@roteador.get(
    "/indicadores",
    response_model=IndicadoresSaida,
    summary="KPIs do município",
    description="Contagem por cor, valor sob risco, total e antecedência média do alerta.",
)
def indicadores(painel: PainelUsuario) -> IndicadoresSaida:
    return IndicadoresSaida.de(painel)


@roteador.get(
    "/convenios",
    response_model=Pagina[ConvenioResumoSaida],
    summary="Lista os convênios do painel, ordenados por risco",
    description=(
        "Ordem: vermelho, amarelo, indeterminado e verde; na mesma cor, menos dias para "
        "vencer primeiro. Filtros combinam com E."
    ),
)
def listar_convenios(
    painel: PainelUsuario, filtros: Annotated[FiltrosConvenios, Query()]
) -> Pagina[ConvenioResumoSaida]:
    return _listar(painel, filtros, frozenset(filtros.cor))


@roteador.get(
    "/convenios/{nr_convenio}",
    response_model=ConvenioDetalheSaida,
    summary="Detalhe de um convênio",
    responses={404: {"model": ErroSaida, "description": "Convênio fora do painel."}},
)
def detalhar_convenio(nr_convenio: NrConvenio, painel: PainelUsuario) -> ConvenioDetalheSaida:
    return ConvenioDetalheSaida.de_detalhe(obter_item(painel, nr_convenio), painel)


@roteador.get(
    "/alertas",
    response_model=Pagina[ConvenioResumoSaida],
    summary="Convênios que pedem atenção",
    description=(
        "Vermelhos, amarelos e indeterminados (dados insuficientes não são tratados como "
        "ausência de risco)."
    ),
)
def listar_alertas(
    painel: PainelUsuario, filtros: Annotated[FiltrosAlertas, Query()]
) -> Pagina[ConvenioResumoSaida]:
    cores = frozenset(Cor(c) for c in filtros.cor) or CORES_ALERTA
    return _listar(painel, filtros, cores)


@roteador.get(
    "/atualizacoes",
    response_model=AtualizacoesSaida,
    summary="Histórico das cargas de dados",
    description="Cargas que trouxeram convênios do município, da mais recente para a mais antiga.",
)
def listar_atualizacoes(
    usuario: Annotated[Usuario, Depends(usuario_atual)],
    repositorio: Annotated[RepositorioPainel, Depends(obter_repositorio_painel)],
    limite: Annotated[int, Query(ge=1, le=50)] = 10,
) -> AtualizacoesSaida:
    cargas = repositorio.listar_cargas(usuario.cod_siafi_ente, limite)
    return AtualizacoesSaida(itens=[CargaSaida.de(c) for c in cargas])
