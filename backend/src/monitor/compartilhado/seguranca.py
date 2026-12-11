"""Middleware de segurança HTTP (ASGI puro).

- Cabeçalhos de segurança em todas as respostas, inclusive nas de erro.
- Corpo de requisição limitado e restrito a JSON.
- Qualquer exceção não tratada vira 500 genérico. O log guarda só o tipo da exceção.

CORS fica fechado de propósito: front e back são servidos do mesmo domínio e, no
desenvolvimento, o Vite faz proxy. Não há `CORSMiddleware` e nenhum cabeçalho
`Access-Control-*` é enviado.
"""

from __future__ import annotations

import logging
from typing import Final

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .erros import resposta_erro

logger = logging.getLogger("monitor.api")

LIMITE_CORPO_BYTES: Final = 16 * 1024
_METODOS_COM_CORPO: Final = frozenset({"POST", "PUT", "PATCH"})
_CABECALHOS: Final = {
    "x-content-type-options": "nosniff",
    "cache-control": "no-store",
    "x-frame-options": "DENY",
    "referrer-policy": "no-referrer",
}


class MiddlewareSeguranca:
    def __init__(self, app: ASGIApp, *, limite_corpo: int = LIMITE_CORPO_BYTES) -> None:
        self.app = app
        self.limite_corpo = limite_corpo

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        iniciou = False

        async def enviar(mensagem: Message) -> None:
            nonlocal iniciou
            if mensagem["type"] == "http.response.start":
                iniciou = True
                cabecalhos = MutableHeaders(scope=mensagem)
                for nome, valor in _CABECALHOS.items():
                    cabecalhos.setdefault(nome, valor)
            await send(mensagem)

        recusa = self._recusar(scope)
        if recusa is not None:
            await recusa(scope, receive, enviar)
            return
        try:
            await self.app(scope, receive, enviar)
        except Exception as erro:
            rota = getattr(scope.get("route"), "path", "-")
            # Só o tipo da exceção: a mensagem pode trazer segredo, host ou consulta.
            logger.error(
                "erro não tratado (%s) em %s %s", type(erro).__name__, scope["method"], rota
            )
            if iniciou:
                raise
            resposta = resposta_erro(
                500, "erro_interno", "Erro interno. Tente novamente em instantes."
            )
            await resposta(scope, receive, enviar)

    def _recusar(self, scope: Scope) -> JSONResponse | None:
        if scope["method"] not in _METODOS_COM_CORPO:
            return None
        cabecalhos = Headers(scope=scope)
        if "transfer-encoding" in cabecalhos:
            return resposta_erro(
                411, "tamanho_obrigatorio", "Informe o Content-Length da requisição."
            )
        tamanho_bruto = cabecalhos.get("content-length")
        if tamanho_bruto is None:
            return None
        if not tamanho_bruto.isascii() or not tamanho_bruto.isdigit():
            return resposta_erro(400, "requisicao_malformada", "Requisição malformada.")
        tamanho = int(tamanho_bruto)
        if tamanho > self.limite_corpo:
            return resposta_erro(
                413, "corpo_grande_demais", "Corpo da requisição acima do limite permitido."
            )
        tipo = cabecalhos.get("content-type", "").split(";", 1)[0].strip().lower()
        if tamanho > 0 and tipo != "application/json":
            return resposta_erro(
                415,
                "tipo_de_conteudo_nao_suportado",
                "Envie o corpo como application/json.",
            )
        return None
