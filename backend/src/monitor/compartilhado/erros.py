"""Erros da aplicação e o formato único de resposta de erro.

Toda resposta de erro tem a forma `{"detail": "<mensagem>", "codigo": "<codigo>"}`
(mais `erros` nos 422). A mensagem é sempre uma frase fixa em português. Nunca
inclui valor recebido, trecho de consulta, stack trace nem detalhe de conexão.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, ClassVar

from starlette.responses import JSONResponse


def resposta_erro(
    status: int,
    codigo: str,
    detail: str,
    *,
    extras: Mapping[str, Any] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    corpo: dict[str, Any] = {"detail": detail, "codigo": codigo}
    if extras:
        corpo.update(extras)
    return JSONResponse(corpo, status_code=status, headers=dict(headers or {}))


class ErroDeAplicacao(Exception):
    """Base dos erros esperados. Os serviços levantam estes, as rotas não tratam."""

    status: ClassVar[int] = 500
    codigo: ClassVar[str] = "erro_interno"
    mensagem: ClassVar[str] = "Erro interno. Tente novamente em instantes."


class NaoAutenticado(ErroDeAplicacao):
    status = 401
    codigo = "nao_autenticado"
    mensagem = "Autenticação necessária ou inválida."


class SemPermissao(ErroDeAplicacao):
    status = 403
    codigo = "sem_permissao"
    mensagem = "Sem permissão para esta operação."


class NaoEncontrado(ErroDeAplicacao):
    status = 404
    codigo = "nao_encontrado"
    mensagem = "Recurso não encontrado."


class MuitasTentativas(ErroDeAplicacao):
    status = 429
    codigo = "muitas_tentativas"
    mensagem = "Muitas tentativas. Aguarde alguns minutos e tente de novo."


class DadosIndisponiveis(ErroDeAplicacao):
    status = 503
    codigo = "dados_indisponiveis"
    mensagem = "Dados do recorte indisponíveis."


class ServicoNaoConfigurado(ErroDeAplicacao):
    status = 503
    codigo = "nao_configurado"
    mensagem = "Funcionalidade não configurada neste ambiente."
