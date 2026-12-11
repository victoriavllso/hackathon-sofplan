"""Interface pública do módulo de acesso: login mockado, token e dependências.

O usuário da demonstração é fixo (`gestor.demo`, perfil gestor, município de
`MUNICIPIO_PADRAO_SIAFI`) e a senha vem de `AUTH_SENHA_DEMO`. O token é assinado
com `AUTH_SEGREDO` (32 caracteres ou mais). Sem essas duas variáveis, o login e as
rotas protegidas respondem 503. Não é um mecanismo de produção.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import threading
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated, Final

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from monitor.compartilhado.config import Configuracao, obter_configuracao
from monitor.compartilhado.erros import (
    MuitasTentativas,
    NaoAutenticado,
    SemPermissao,
    ServicoNaoConfigurado,
)

from .tokens import TokenInvalido, Usuario, emitir_token, validar_token

__all__ = [
    "LOGIN_DEMO",
    "LimitadorTentativas",
    "Sessao",
    "TokenInvalido",
    "Usuario",
    "autenticar",
    "emitir_token",
    "exigir_perfil",
    "obter_agora",
    "obter_limitador",
    "usuario_atual",
    "validar_token",
]

logger = logging.getLogger("monitor.acesso")

LOGIN_DEMO: Final = "gestor.demo"
PERFIL_DEMO: Final = "gestor"


@dataclass(frozen=True, slots=True)
class Sessao:
    token: str
    expira_em: datetime
    usuario: Usuario


class LimitadorTentativas:
    """Bloqueia o login depois de várias falhas seguidas numa janela de tempo.

    Fica em memória do processo. Em função serverless cada instância tem o seu,
    então é uma barreira contra força bruta casual, não uma garantia.
    """

    def __init__(
        self,
        maximo_falhas: int = 5,
        janela: timedelta = timedelta(minutes=5),
        maximo_chaves: int = 10_000,
    ) -> None:
        self._maximo = maximo_falhas
        self._janela = janela
        self._maximo_chaves = maximo_chaves
        self._falhas: dict[str, deque[datetime]] = {}
        self._trava = threading.Lock()

    def _recentes(self, chave: str, agora: datetime) -> deque[datetime]:
        falhas = self._falhas.get(chave, deque())
        while falhas and agora - falhas[0] > self._janela:
            falhas.popleft()
        return falhas

    def bloqueado(self, chave: str, agora: datetime) -> bool:
        with self._trava:
            return len(self._recentes(chave, agora)) >= self._maximo

    def registrar_falha(self, chave: str, agora: datetime) -> None:
        with self._trava:
            if chave not in self._falhas and len(self._falhas) >= self._maximo_chaves:
                self._falhas.clear()  # limite de memória: perde o histórico, não trava
            falhas = self._recentes(chave, agora)
            falhas.append(agora)
            self._falhas[chave] = falhas

    def limpar(self, chave: str) -> None:
        with self._trava:
            self._falhas.pop(chave, None)


_LIMITADOR: Final = LimitadorTentativas()


def obter_limitador() -> LimitadorTentativas:
    return _LIMITADOR


def obter_agora() -> datetime:
    return datetime.now(UTC)


def _iguais(a: str, b: str) -> bool:
    """Comparação em tempo constante que não revela o tamanho do valor esperado."""
    return hmac.compare_digest(
        hashlib.sha256(a.encode("utf-8")).digest(), hashlib.sha256(b.encode("utf-8")).digest()
    )


def autenticar(
    login: str,
    senha: str,
    *,
    config: Configuracao,
    limitador: LimitadorTentativas,
    agora: datetime,
) -> Sessao:
    if not config.auth_configurada or config.auth_segredo is None or config.auth_senha_demo is None:
        raise ServicoNaoConfigurado()
    chave = login.lower()
    if limitador.bloqueado(chave, agora):
        logger.warning("login bloqueado por excesso de tentativas")
        raise MuitasTentativas()

    login_ok = _iguais(login, LOGIN_DEMO)
    senha_ok = _iguais(senha, config.auth_senha_demo.get_secret_value())
    if not (login_ok and senha_ok):
        limitador.registrar_falha(chave, agora)
        logger.warning("login recusado")
        raise NaoAutenticado()

    limitador.limpar(chave)
    usuario = Usuario(LOGIN_DEMO, PERFIL_DEMO, config.municipio_padrao_siafi)
    token, expira = emitir_token(
        usuario,
        segredo=config.auth_segredo.get_secret_value(),
        agora=agora,
        validade=timedelta(minutes=config.auth_expira_minutos),
    )
    logger.info("login aceito")
    return Sessao(token=token, expira_em=expira, usuario=usuario)


_bearer: Final = HTTPBearer(auto_error=False, description="Token do POST /api/auth/login.")


def usuario_atual(
    credenciais: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    config: Annotated[Configuracao, Depends(obter_configuracao)],
    agora: Annotated[datetime, Depends(obter_agora)],
) -> Usuario:
    if not config.auth_configurada or config.auth_segredo is None:
        raise ServicoNaoConfigurado()
    if credenciais is None:
        raise NaoAutenticado()
    try:
        return validar_token(
            credenciais.credentials, segredo=config.auth_segredo.get_secret_value(), agora=agora
        )
    except TokenInvalido:
        raise NaoAutenticado() from None


def exigir_perfil(*perfis: str) -> Callable[[Usuario], Usuario]:
    permitidos = frozenset(perfis)

    def verificar(usuario: Annotated[Usuario, Depends(usuario_atual)]) -> Usuario:
        if usuario.perfil not in permitidos:
            raise SemPermissao()
        return usuario

    return verificar
