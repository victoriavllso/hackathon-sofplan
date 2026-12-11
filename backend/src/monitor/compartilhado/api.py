"""Peças comuns da API: tratamento central de erros, paginação e rota de saúde."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Annotated, Any, Final

from fastapi import APIRouter, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as HTTPExceptionStarlette
from starlette.responses import JSONResponse

from .erros import ErroDeAplicacao, resposta_erro

TAMANHO_PAGINA_PADRAO: Final = 20
TAMANHO_PAGINA_MAXIMO: Final = 100

_MENSAGENS_HTTP: Final[dict[int, tuple[str, str]]] = {
    400: ("requisicao_malformada", "Requisição malformada."),
    401: ("nao_autenticado", "Autenticação necessária ou inválida."),
    403: ("sem_permissao", "Sem permissão para esta operação."),
    404: ("nao_encontrado", "Recurso não encontrado."),
    405: ("metodo_nao_permitido", "Método não permitido para este recurso."),
    413: ("corpo_grande_demais", "Corpo da requisição acima do limite permitido."),
    415: ("tipo_de_conteudo_nao_suportado", "Envie o corpo como application/json."),
    429: ("muitas_tentativas", "Muitas tentativas. Aguarde alguns minutos e tente de novo."),
}


class ErroSaida(BaseModel):
    """Formato de todas as respostas de erro."""

    detail: str = Field(description="Mensagem fixa em português, sem dados internos.")
    codigo: str = Field(description="Código estável para o front tratar o erro.")


class ErroCampo(BaseModel):
    campo: str
    mensagem: str


class ErroValidacao(ErroSaida):
    erros: list[ErroCampo]


RESPOSTAS_COMUNS: Final[dict[int | str, dict[str, Any]]] = {
    401: {"model": ErroSaida, "description": "Token ausente, inválido ou expirado."},
    422: {"model": ErroValidacao, "description": "Parâmetros ou corpo inválidos."},
    503: {"model": ErroSaida, "description": "Dados ou serviço indisponíveis."},
}


def instalar_tratamento_de_erros(app: FastAPI) -> None:
    @app.exception_handler(ErroDeAplicacao)
    async def _erro_de_aplicacao(_: Request, erro: ErroDeAplicacao) -> JSONResponse:
        cabecalhos = {"WWW-Authenticate": "Bearer"} if erro.status == 401 else None
        return resposta_erro(erro.status, erro.codigo, erro.mensagem, headers=cabecalhos)

    @app.exception_handler(HTTPExceptionStarlette)
    async def _erro_http(_: Request, erro: HTTPExceptionStarlette) -> JSONResponse:
        codigo, mensagem = _MENSAGENS_HTTP.get(
            erro.status_code, ("erro_http", "Requisição não atendida.")
        )
        cabecalhos = {"WWW-Authenticate": "Bearer"} if erro.status_code == 401 else None
        return resposta_erro(erro.status_code, codigo, mensagem, headers=cabecalhos)

    @app.exception_handler(RequestValidationError)
    async def _erro_de_validacao(_: Request, erro: RequestValidationError) -> JSONResponse:
        # `input` e `ctx` ficam de fora de propósito: ecoariam o que o cliente enviou.
        campos = [
            {
                "campo": ".".join(str(parte) for parte in item["loc"]),
                "mensagem": str(item["msg"]),
            }
            for item in erro.errors()
        ]
        return resposta_erro(422, "validacao", "Parâmetros inválidos.", extras={"erros": campos})


# ----------------------------------------------------------------- paginação
@dataclass(frozen=True, slots=True)
class ParametrosPagina:
    pagina: int
    tamanho: int


def parametros_pagina(
    pagina: Annotated[int, Query(ge=1, le=10_000, description="Página, a partir de 1.")] = 1,
    tamanho: Annotated[
        int,
        Query(ge=1, le=TAMANHO_PAGINA_MAXIMO, description="Itens por página (máximo 100)."),
    ] = TAMANHO_PAGINA_PADRAO,
) -> ParametrosPagina:
    return ParametrosPagina(pagina=pagina, tamanho=tamanho)


class Pagina[T](BaseModel):
    itens: list[T]
    total: int = Field(description="Total de itens depois dos filtros.")
    pagina: int
    tamanho: int
    total_paginas: int


def paginar[T](itens: Sequence[T], parametros: ParametrosPagina) -> Pagina[T]:
    total = len(itens)
    inicio = (parametros.pagina - 1) * parametros.tamanho
    return Pagina[T](
        itens=list(itens[inicio : inicio + parametros.tamanho]),
        total=total,
        pagina=parametros.pagina,
        tamanho=parametros.tamanho,
        total_paginas=math.ceil(total / parametros.tamanho) if total else 0,
    )


# -------------------------------------------------------------------- saúde
class Saude(BaseModel):
    status: str


saude = APIRouter(tags=["saúde"])


@saude.get("/health", response_model=Saude, summary="Verifica a disponibilidade da API")
def health() -> Saude:
    return Saude(status="ok")
