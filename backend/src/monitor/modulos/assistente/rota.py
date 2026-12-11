"""POST /assistente/perguntar e POST /assistente/nota/{nr_convenio}."""

import logging
from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, StringConstraints

from monitor.compartilhado.config import obter_settings
from monitor.compartilhado.db import conectar
from monitor.modulos.assistente import llm, repositorio, servico
from monitor.modulos.convenios import servico as convenios
from monitor.modulos.entes import servico as entes
from monitor.modulos.extracao import servico as extracao

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/assistente", tags=["assistente"])

DADOS_INDISPONIVEIS = "Dados do recorte indisponíveis"


class Pergunta(BaseModel):
    pergunta: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


def obter_cod_siafi_ente() -> str:
    """Login mock: o gestor da demo enxerga o município padrão."""
    return obter_settings().municipio_padrao_siafi


def carregar_dados(cod_siafi: str) -> dict | None:
    """Lê tudo pelos serviços dos outros módulos. None se faltar ente, avaliação ou carga."""
    with conectar() as conn:
        ente = entes.obter(conn, cod_siafi)
        painel = convenios.painel_para_assistente(conn, cod_siafi)
        data_recorte = extracao.data_recorte(conn)
    if ente is None or painel is None or not painel["convenios"] or data_recorte is None:
        return None
    return {
        "ente": ente,
        "convenios": painel["convenios"],
        "kpis": painel["kpis"],
        "data_recorte": data_recorte,
        "data_referencia": obter_settings().data_referencia,
    }


def obter_dados_painel(cod_siafi: Annotated[str, Depends(obter_cod_siafi_ente)]) -> dict:
    try:
        dados = carregar_dados(cod_siafi)
    except psycopg.Error:
        logger.exception("Banco indisponível ao montar o contexto do assistente")
        raise HTTPException(status_code=503, detail=DADOS_INDISPONIVEIS) from None
    if dados is None:
        raise HTTPException(status_code=503, detail=DADOS_INDISPONIVEIS)
    return dados


def obter_cliente_llm() -> llm.ClienteLLM | None:
    return llm.cliente_padrao()


def _gravar_chat_log(registro: dict) -> None:
    with conectar() as conn:
        repositorio.gravar_chat_log(conn, registro)


def _gravar_nota_log(registro: dict) -> None:
    with conectar() as conn:
        repositorio.gravar_nota_log(conn, registro)


def obter_gravador_chat() -> servico.GravarLog:
    return _gravar_chat_log


def obter_gravador_nota() -> servico.GravarLog:
    return _gravar_nota_log


DadosDep = Annotated[dict, Depends(obter_dados_painel)]
LLMDep = Annotated[llm.ClienteLLM | None, Depends(obter_cliente_llm)]


@router.post("/perguntar")
def perguntar(
    corpo: Pergunta,
    dados: DadosDep,
    cliente: LLMDep,
    gravar_log: Annotated[servico.GravarLog, Depends(obter_gravador_chat)],
):
    return servico.responder_chat(corpo.pergunta, dados, cliente, gravar_log)


@router.post("/nota/{nr_convenio}")
def nota(
    nr_convenio: str,
    dados: DadosDep,
    cliente: LLMDep,
    gravar_log: Annotated[servico.GravarLog, Depends(obter_gravador_nota)],
):
    convenio = next((c for c in dados["convenios"] if c["nr_convenio"] == nr_convenio), None)
    if convenio is None:
        raise HTTPException(status_code=404, detail="Convênio não encontrado no painel")
    return servico.gerar_nota(convenio, dados, cliente, gravar_log)
