"""Cliente do LLM (Anthropic), com os parâmetros da spec p3.

O SDK `anthropic` é importado só quando há chave. Ele ainda não está nas
dependências do projeto: sem o SDK ou sem `ANTHROPIC_API_KEY`, `cliente_padrao`
devolve `None` e a nota sai por template. A chave nunca vai para log nem resposta.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Final

from monitor.compartilhado.config import Configuracao

logger = logging.getLogger("monitor.assistente")

TIMEOUT_S: Final = 10
MAX_TOKENS: Final = 500


@dataclass(frozen=True, slots=True)
class RespostaLLM:
    texto: str
    stop_reason: str | None
    modelo: str


ClienteLLM = Callable[[str, str], RespostaLLM]


def criar_cliente_anthropic(sdk: Any, modelo: str) -> ClienteLLM:
    """Sem `temperature` (o SDK atual não aceita) e sem thinking (consome os 500 tokens)."""

    def chamar(sistema: str, mensagem: str) -> RespostaLLM:
        resposta = sdk.messages.create(
            model=modelo,
            max_tokens=MAX_TOKENS,
            system=sistema,
            messages=[{"role": "user", "content": mensagem}],
            thinking={"type": "disabled"},
            output_config={"effort": "low"},
        )
        texto = "".join(
            bloco.text for bloco in resposta.content if getattr(bloco, "type", None) == "text"
        )
        return RespostaLLM(texto=texto, stop_reason=resposta.stop_reason, modelo=modelo)

    return chamar


def cliente_padrao(config: Configuracao) -> ClienteLLM | None:
    if config.anthropic_api_key is None:
        return None
    try:
        import anthropic
    except ImportError:
        logger.warning("SDK anthropic não instalado; a nota será gerada por template")
        return None
    sdk = anthropic.Anthropic(
        api_key=config.anthropic_api_key.get_secret_value(),
        timeout=TIMEOUT_S,
        max_retries=0,
    )
    return criar_cliente_anthropic(sdk, config.llm_modelo)
