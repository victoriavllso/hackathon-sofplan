"""Cliente LLM (Anthropic). Qualquer falha vira exceção; o serviço troca pelo template."""

from typing import Protocol

import anthropic

from monitor.compartilhado.config import obter_settings

TIMEOUT_S = 10.0
MAX_TOKENS = 500
EFFORT = "low"
# Sem raciocínio: o modelo só redige o que o sistema já calculou. Ligado, ele consumia os 500
# tokens e cortava a resposta (spec p3, medido em 11/12: 9 de 24 casos).
THINKING = {"type": "disabled"}
# Qualquer outro stop_reason (refusal, max_tokens, model_context_window_exceeded...) é falha.
STOP_OK = frozenset({"end_turn"})


class ClienteLLM(Protocol):
    modelo: str

    def __call__(self, sistema: str, mensagem: str) -> str:
        """Devolve o texto da resposta. Qualquer falha deve virar exceção."""
        ...


class RespostaDescartada(Exception):
    """O modelo respondeu, mas a resposta não serve (recusa, corte ou sem texto)."""


class ClienteAnthropic:
    def __init__(self, chave: str, modelo: str, sdk: anthropic.Anthropic | None = None):
        self.modelo = modelo
        # max_retries=0: o padrão do SDK repete 2 vezes, inclusive em timeout (mais de 30 s).
        self._sdk = sdk or anthropic.Anthropic(api_key=chave, timeout=TIMEOUT_S, max_retries=0)

    def __call__(self, sistema: str, mensagem: str) -> str:
        # Sem temperature/top_p/top_k: o Sonnet 5.5 recusa com 400 e o Haiku 5.5 manda omitir.
        resposta = self._sdk.messages.create(
            model=self.modelo,
            max_tokens=MAX_TOKENS,
            thinking=THINKING,
            output_config={"effort": EFFORT},
            system=sistema,
            messages=[{"role": "user", "content": mensagem}],
        )
        if resposta.stop_reason not in STOP_OK:
            raise RespostaDescartada(f"stop_reason={resposta.stop_reason}")
        # Só blocos de texto, nunca content[0]: o primeiro bloco pode não ser texto.
        texto = "".join(b.text for b in resposta.content if b.type == "text").strip()
        if not texto:
            raise RespostaDescartada("resposta sem bloco de texto")
        return texto


def cliente_padrao() -> ClienteLLM | None:
    """None sem ANTHROPIC_API_KEY. Sem essa checagem, o SDK só falharia na chamada (TypeError)."""
    settings = obter_settings()
    chave = settings.anthropic_api_key.get_secret_value().strip() if settings.anthropic_api_key else ""
    if not chave:
        return None
    return ClienteAnthropic(chave, settings.llm_modelo)
