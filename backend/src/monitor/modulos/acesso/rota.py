"""POST /auth/login (login mockado da demonstração)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from monitor.compartilhado.api import ErroSaida, ErroValidacao
from monitor.compartilhado.config import Configuracao, obter_configuracao

from .servico import LimitadorTentativas, autenticar, obter_agora, obter_limitador

roteador = APIRouter(tags=["acesso"])


class LoginEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    login: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9._-]+$")
    senha: str = Field(min_length=1, max_length=128, repr=False)


class UsuarioSaida(BaseModel):
    login: str
    perfil: str
    cod_siafi_ente: str


class TokenSaida(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expira_em: datetime
    usuario: UsuarioSaida


@roteador.post(
    "/auth/login",
    response_model=TokenSaida,
    summary="Login mockado da demonstração",
    description=(
        "Troca login e senha da demonstração por um token Bearer assinado. "
        "**Não é um mecanismo de produção**: usuário fixo, sem revogação. "
        "Após 5 falhas seguidas o login fica bloqueado por 5 minutos."
    ),
    responses={
        401: {"model": ErroSaida, "description": "Credenciais inválidas."},
        422: {"model": ErroValidacao, "description": "Corpo inválido."},
        429: {"model": ErroSaida, "description": "Muitas tentativas."},
        503: {"model": ErroSaida, "description": "Login não configurado no ambiente."},
    },
)
def login(
    entrada: LoginEntrada,
    config: Annotated[Configuracao, Depends(obter_configuracao)],
    limitador: Annotated[LimitadorTentativas, Depends(obter_limitador)],
    agora: Annotated[datetime, Depends(obter_agora)],
) -> TokenSaida:
    sessao = autenticar(
        entrada.login, entrada.senha, config=config, limitador=limitador, agora=agora
    )
    return TokenSaida(
        access_token=sessao.token,
        expira_em=sessao.expira_em,
        usuario=UsuarioSaida(
            login=sessao.usuario.login,
            perfil=sessao.usuario.perfil,
            cod_siafi_ente=sessao.usuario.cod_siafi_ente,
        ),
    )
