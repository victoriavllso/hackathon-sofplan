"""PATCH /convenios/{nr_convenio}/revisao."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Path
from pydantic import BaseModel, ConfigDict, Field

from monitor.compartilhado.api import RESPOSTAS_COMUNS, ErroSaida
from monitor.modulos.acesso.servico import Usuario, exigir_perfil
from monitor.modulos.convenios.servico import Painel, painel_do_usuario

from .servico import (
    MAX_OBSERVACAO,
    PERFIS_QUE_REVISAM,
    RepositorioRevisao,
    StatusRevisao,
    obter_repositorio_revisao,
    registrar_revisao,
)

roteador = APIRouter(tags=["acompanhamento"], responses=RESPOSTAS_COMUNS)


class RevisaoEntrada(BaseModel):
    """Só estes dois campos podem ser enviados. Qualquer outro é recusado (422)."""

    model_config = ConfigDict(extra="forbid")

    status: StatusRevisao
    observacao: str | None = Field(None, max_length=MAX_OBSERVACAO)


class RevisaoSaida(BaseModel):
    nr_convenio: str
    status: str
    observacao: str | None
    revisado_em: str
    revisado_por: str


@roteador.patch(
    "/convenios/{nr_convenio}/revisao",
    response_model=RevisaoSaida,
    summary="Marca o convênio como revisado pelo gestor",
    description=(
        "Registra a revisão (histórico: cada chamada cria um registro). Quem revisou vem "
        "do token. Perfis permitidos: gestor e admin."
    ),
    responses={
        403: {"model": ErroSaida, "description": "Perfil sem permissão."},
        404: {"model": ErroSaida, "description": "Convênio fora do painel."},
    },
)
def revisar(
    nr_convenio: Annotated[str, Path(pattern=r"^[0-9A-Za-z.\-]{1,30}$")],
    entrada: RevisaoEntrada,
    usuario: Annotated[Usuario, Depends(exigir_perfil(*PERFIS_QUE_REVISAM))],
    painel: Annotated[Painel, Depends(painel_do_usuario)],
    repositorio: Annotated[RepositorioRevisao, Depends(obter_repositorio_revisao)],
) -> RevisaoSaida:
    revisao = registrar_revisao(
        painel,
        nr_convenio,
        status=entrada.status,
        observacao=entrada.observacao,
        usuario=usuario,
        repositorio=repositorio,
    )
    return RevisaoSaida(
        nr_convenio=revisao.nr_convenio,
        status=revisao.status,
        observacao=revisao.observacao,
        revisado_em=revisao.revisado_em.isoformat().replace("+00:00", "Z"),
        revisado_por=revisao.revisado_por,
    )
