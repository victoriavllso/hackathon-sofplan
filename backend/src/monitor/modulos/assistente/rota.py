"""POST /assistente/perguntar (chat) e POST /assistente/nota/{nr_convenio}."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Request
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from monitor.compartilhado.api import RESPOSTAS_COMUNS, ErroSaida
from monitor.compartilhado.erros import ErroDeAplicacao
from monitor.modulos.convenios.servico import (
    ConvenioAvaliado,
    ConvenioResumoSaida,
    Painel,
    obter_item,
    painel_do_usuario,
)

from .llm import ClienteLLM
from .servico import (
    GravadorChat,
    GravadorNota,
    gerar_nota,
    obter_cliente_llm,
    obter_gravador_chat,
    obter_gravador_nota,
    responder_chat,
)

roteador = APIRouter(prefix="/assistente", tags=["assistente"], responses=RESPOSTAS_COMUNS)


class CorpoNaoPermitido(ErroDeAplicacao):
    status = 422
    codigo = "validacao"
    mensagem = "Esta rota não aceita corpo."


async def exigir_corpo_vazio(request: Request) -> None:
    if await request.body():
        raise CorpoNaoPermitido()


class NotaSaida(BaseModel):
    nr_convenio: str
    texto: str
    fonte: str
    gerado_por: str = Field(description="`llm:<modelo>` ou `template`.")
    requer_revisao: bool = Field(
        True, description="A nota é uma sugestão: o gestor revisa antes de agir."
    )


@roteador.post(
    "/nota/{nr_convenio}",
    response_model=NotaSaida,
    summary="Gera a nota de ação de um convênio",
    description=(
        "O LLM só redige a partir de números já calculados. Se ele estiver indisponível, "
        "demorar mais de 10 s ou devolver número ou norma fora dos dados, a nota sai por "
        "template. A cor e a regra nunca mudam. Sem corpo."
    ),
    responses={404: {"model": ErroSaida, "description": "Convênio fora do painel."}},
)
def nota_de_acao(
    _sem_corpo: Annotated[None, Depends(exigir_corpo_vazio)],
    nr_convenio: Annotated[str, Path(pattern=r"^[0-9A-Za-z.\-]{1,30}$")],
    painel: Annotated[Painel, Depends(painel_do_usuario)],
    cliente: Annotated[ClienteLLM | None, Depends(obter_cliente_llm)],
    gravar: Annotated[GravadorNota, Depends(obter_gravador_nota)],
) -> NotaSaida:
    # Rota síncrona de propósito: a chamada ao LLM bloqueia até 10 s e roda no
    # threadpool do FastAPI, sem travar o event loop.
    item = obter_item(painel, nr_convenio)
    nota = gerar_nota(
        item,
        data_referencia=painel.data_referencia,
        data_recorte=painel.data_recorte,
        cliente=cliente,
        gravar=gravar,
    )
    return NotaSaida(
        nr_convenio=nota.nr_convenio,
        texto=nota.texto,
        fonte=nota.fonte,
        gerado_por=nota.gerado_por,
    )


# ---------------------------------------------------------------------- chat
class PerguntaEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pergunta: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)
    ] = Field(description="Pergunta do gestor, de 3 a 500 caracteres.")


class CardChatSaida(ConvenioResumoSaida):
    dias_sem_liberacao: int | None

    @classmethod
    def do_item(cls, item: ConvenioAvaliado) -> CardChatSaida:
        resumo = ConvenioResumoSaida.de(item)
        return cls(**resumo.model_dump(), dias_sem_liberacao=item.avaliacao.dias_sem_liberacao)


class RespostaChatSaida(BaseModel):
    texto: str
    convenios: list[CardChatSaida] = Field(
        description="Cards dos convênios citados (ou achados pela busca), na ordem do texto."
    )
    fonte: str
    gerado_por: str = Field(description="`llm:<modelo>` ou `template`.")
    requer_revisao: bool = Field(
        True, description="A resposta é uma sugestão: o gestor confere antes de agir."
    )


@roteador.post(
    "/perguntar",
    response_model=RespostaChatSaida,
    summary="Pergunta ao assistente sobre os convênios do painel",
    description=(
        "Busca BM25 nos convênios do painel do usuário; todos vão ao LLM, os achados "
        "primeiro. O LLM só redige a partir dos números já calculados. Se ele estiver "
        "indisponível, demorar mais de 10 s ou devolver número ou norma fora dos dados, a "
        "resposta sai por template."
    ),
)
def perguntar(
    corpo: PerguntaEntrada,
    painel: Annotated[Painel, Depends(painel_do_usuario)],
    cliente: Annotated[ClienteLLM | None, Depends(obter_cliente_llm)],
    gravar: Annotated[GravadorChat, Depends(obter_gravador_chat)],
) -> RespostaChatSaida:
    resposta = responder_chat(painel, corpo.pergunta, cliente=cliente, gravar=gravar)
    return RespostaChatSaida(
        texto=resposta.texto,
        convenios=[CardChatSaida.do_item(item) for item in resposta.convenios],
        fonte=resposta.fonte,
        gerado_por=resposta.gerado_por,
    )
