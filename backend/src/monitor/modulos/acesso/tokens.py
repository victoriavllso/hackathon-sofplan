"""Token assinado com HMAC-SHA256 para o login mockado da demonstração.

Formato: `v1.<payload em base64url>.<assinatura em base64url>`. O payload tem só
login, perfil, município e os instantes de emissão e expiração. Não leva senha.

Não é um mecanismo de produção: não há revogação, não há rotação de segredo e o
usuário é fixo. Para produção, usar um provedor de identidade (por exemplo gov.br).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Final

VERSAO: Final = "v1"
TAMANHO_MAXIMO: Final = 1024
VALIDADE_MAXIMA: Final = timedelta(hours=8)
TOLERANCIA_RELOGIO_S: Final = 60
PERFIS: Final = frozenset({"gestor", "secretario", "admin"})

_LOGIN: Final = re.compile(r"[A-Za-z0-9._-]{3,50}")
_SIAFI: Final = re.compile(r"\d{1,10}")
_BASE64URL: Final = re.compile(r"[A-Za-z0-9_-]+")


class TokenInvalido(Exception):
    """Token ausente, malformado, adulterado ou expirado. Sem detalhe de propósito."""


@dataclass(frozen=True, slots=True)
class Usuario:
    login: str
    perfil: str
    cod_siafi_ente: str

    def __post_init__(self) -> None:
        if not _LOGIN.fullmatch(self.login):
            raise ValueError("login inválido")
        if self.perfil not in PERFIS:
            raise ValueError("perfil inválido")
        if not _SIAFI.fullmatch(self.cod_siafi_ente):
            raise ValueError("município inválido")


def _b64(dados: bytes) -> str:
    return base64.urlsafe_b64encode(dados).rstrip(b"=").decode("ascii")


def _de_b64(texto: str) -> bytes:
    if not _BASE64URL.fullmatch(texto):
        raise TokenInvalido
    return base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))


def _assinar(segredo: str, mensagem: str) -> str:
    digest = hmac.new(segredo.encode("utf-8"), mensagem.encode("ascii"), hashlib.sha256).digest()
    return _b64(digest)


def emitir_token(
    usuario: Usuario, *, segredo: str, agora: datetime, validade: timedelta
) -> tuple[str, datetime]:
    emitido = int(agora.timestamp())
    expira = emitido + int(validade.total_seconds())
    payload = {
        "sub": usuario.login,
        "perfil": usuario.perfil,
        "ente": usuario.cod_siafi_ente,
        "iat": emitido,
        "exp": expira,
    }
    corpo = _b64(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    mensagem = f"{VERSAO}.{corpo}"
    return f"{mensagem}.{_assinar(segredo, mensagem)}", datetime.fromtimestamp(expira, UTC)


def _inteiro(valor: Any) -> int:
    if not isinstance(valor, int) or isinstance(valor, bool):
        raise TokenInvalido
    return valor


def validar_token(token: str, *, segredo: str, agora: datetime) -> Usuario:
    if not token or len(token) > TAMANHO_MAXIMO or not token.isascii():
        raise TokenInvalido
    partes = token.split(".")
    if len(partes) != 3 or partes[0] != VERSAO:
        raise TokenInvalido
    esperado = _assinar(segredo, f"{partes[0]}.{partes[1]}")
    if not hmac.compare_digest(esperado.encode("ascii"), partes[2].encode("ascii")):
        raise TokenInvalido
    try:
        payload = json.loads(_de_b64(partes[1]))
    except ValueError:
        raise TokenInvalido from None
    if not isinstance(payload, dict) or set(payload) != {"sub", "perfil", "ente", "iat", "exp"}:
        raise TokenInvalido

    emitido, expira = _inteiro(payload["iat"]), _inteiro(payload["exp"])
    instante = int(agora.timestamp())
    if expira <= instante or emitido > instante + TOLERANCIA_RELOGIO_S:
        raise TokenInvalido
    if expira - emitido > VALIDADE_MAXIMA.total_seconds():
        raise TokenInvalido
    try:
        return Usuario(
            login=payload["sub"], perfil=payload["perfil"], cod_siafi_ente=payload["ente"]
        )
    except (TypeError, ValueError):
        raise TokenInvalido from None
