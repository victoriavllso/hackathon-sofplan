"""System prompt igual ao `prompts.md` e cliente Anthropic com os parâmetros da spec."""

import re
from pathlib import Path
from types import SimpleNamespace

from apoio_monitor import configuracao

from monitor.modulos.assistente.llm import (
    MAX_TOKENS,
    TIMEOUT_S,
    cliente_padrao,
    criar_cliente_anthropic,
)
from monitor.modulos.assistente.prompts import SISTEMA_NOTA, VERSAO_PROMPT

PROMPTS = Path(__file__).parents[3] / "docs" / "specs" / "assistente-ia" / "prompts.md"


def test_system_prompt_da_nota_e_o_do_prompts_md():
    texto = PROMPTS.read_text(encoding="utf-8")
    secao = texto.split("## B. Nota de ação: system prompt", 1)[1]
    bloco = re.search(r"```text\n(.*?)```", secao, re.S).group(1)

    assert bloco.strip() == SISTEMA_NOTA.strip()
    assert VERSAO_PROMPT == "p3"


def test_sem_chave_nao_ha_cliente():
    assert cliente_padrao(configuracao(anthropic_api_key=None)) is None


def test_sem_sdk_instalado_nao_ha_cliente(monkeypatch):
    import builtins

    original = builtins.__import__

    def importar(nome, *args, **kwargs):
        if nome == "anthropic":
            raise ImportError("ausente")
        return original(nome, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", importar)

    assert cliente_padrao(configuracao(anthropic_api_key="sk-teste")) is None


class _SdkFalso:
    def __init__(self, resposta):
        self.chamadas = []
        self.messages = SimpleNamespace(create=self._create)
        self._resposta = resposta

    def _create(self, **kwargs):
        self.chamadas.append(kwargs)
        return self._resposta


def test_cliente_usa_os_parametros_da_spec():
    resposta = SimpleNamespace(
        content=[SimpleNamespace(type="text", text="Olá"), SimpleNamespace(type="text", text="!")],
        stop_reason="end_turn",
    )
    sdk = _SdkFalso(resposta)

    resultado = criar_cliente_anthropic(sdk, "claude-haiku-5-5")("sistema", "mensagem")

    (chamada,) = sdk.chamadas
    assert chamada == {
        "model": "claude-haiku-5-5",
        "max_tokens": 500,
        "system": "sistema",
        "messages": [{"role": "user", "content": "mensagem"}],
        "thinking": {"type": "disabled"},
        "output_config": {"effort": "low"},
    }
    assert "temperature" not in chamada
    assert (resultado.texto, resultado.stop_reason, resultado.modelo) == (
        "Olá!",
        "end_turn",
        "claude-haiku-5-5",
    )
    assert MAX_TOKENS == 500
    assert TIMEOUT_S == 10


def test_cliente_ignora_blocos_que_nao_sao_texto():
    resposta = SimpleNamespace(
        content=[
            SimpleNamespace(type="thinking", thinking="x"),
            SimpleNamespace(type="text", text="ok"),
        ],
        stop_reason="end_turn",
    )

    assert criar_cliente_anthropic(_SdkFalso(resposta), "m")("s", "u").texto == "ok"


def test_system_prompt_do_chat_e_o_do_prompts_md():
    from monitor.modulos.assistente.prompts import SISTEMA_CHAT

    texto = PROMPTS.read_text(encoding="utf-8")
    secao = texto.split("## A. Chat (RAG): system prompt", 1)[1]
    bloco = re.search(r"```text\n(.*?)```", secao, re.S).group(1)

    assert bloco.strip() == SISTEMA_CHAT.strip()
