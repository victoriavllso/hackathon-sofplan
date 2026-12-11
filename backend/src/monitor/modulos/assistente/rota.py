"""POST /assistente/nota/{nr_convenio}. O chat (/assistente/perguntar) não entra nesta entrega."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Request
from pydantic import BaseModel, Field

from monitor.compartilhado.api import RESPOSTAS_COMUNS, ErroSaida
from monitor.compartilhado.erros import ErroDeAplicacao
from monitor.modulos.convenios.servico import Painel, obter_item, painel_do_usuario

from .llm import ClienteLLM
from .servico import GravadorNota, gerar_nota, obter_cliente_llm, obter_gravador_nota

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
