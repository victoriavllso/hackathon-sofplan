from types import SimpleNamespace

import pytest
from pydantic import SecretStr

from monitor.modulos.assistente import llm


def _bloco(tipo: str, texto: str = "") -> SimpleNamespace:
    return SimpleNamespace(type=tipo, text=texto)


class SDKFalso:
    def __init__(self, conteudo, stop_reason="end_turn"):
        self.resposta = SimpleNamespace(content=conteudo, stop_reason=stop_reason)
        self.kwargs: dict = {}
        self.messages = self

    def create(self, **kwargs):
        self.kwargs = kwargs
        return self.resposta


def test_parametros_da_chamada():
    sdk = SDKFalso([_bloco("text", "oi")])
    cliente = llm.ClienteAnthropic("chave", "claude-haiku-5-5", sdk=sdk)
    assert cliente("sistema", "mensagem") == "oi"
    assert sdk.kwargs == {
        "model": "claude-haiku-5-5",
        "max_tokens": 500,
        "thinking": {"type": "disabled"},
        "output_config": {"effort": "low"},
        "system": "sistema",
        "messages": [{"role": "user", "content": "mensagem"}],
    }
    assert "temperature" not in sdk.kwargs


def test_le_so_os_blocos_de_texto():
    sdk = SDKFalso([_bloco("thinking"), _bloco("text", "parte 1 "), _bloco("text", "parte 2")])
    assert llm.ClienteAnthropic("c", "m", sdk=sdk)("s", "u") == "parte 1 parte 2"


@pytest.mark.parametrize("stop", ["refusal", "max_tokens", "stop_sequence", "model_context_window_exceeded"])
def test_stop_reason_ruim_vira_excecao(stop):
    sdk = SDKFalso([_bloco("text", "meia resposta")], stop_reason=stop)
    with pytest.raises(llm.RespostaDescartada):
        llm.ClienteAnthropic("c", "m", sdk=sdk)("s", "u")


def test_resposta_so_com_thinking_vira_excecao():
    sdk = SDKFalso([_bloco("thinking")])
    with pytest.raises(llm.RespostaDescartada):
        llm.ClienteAnthropic("c", "m", sdk=sdk)("s", "u")


def test_cliente_real_sem_novas_tentativas_e_com_timeout():
    sdk = llm.ClienteAnthropic("chave-falsa", "claude-haiku-5-5")._sdk
    assert sdk.max_retries == 0
    assert sdk.timeout == 10.0


def _settings(chave):
    return SimpleNamespace(
        anthropic_api_key=SecretStr(chave) if chave is not None else None,
        llm_modelo="claude-sonnet-5-5",
    )


@pytest.mark.parametrize("chave", [None, "", "   "])
def test_cliente_padrao_sem_chave_e_none(monkeypatch, chave):
    monkeypatch.setattr(llm, "obter_settings", lambda: _settings(chave))
    assert llm.cliente_padrao() is None


def test_cliente_padrao_com_chave_usa_o_modelo_do_env(monkeypatch):
    monkeypatch.setattr(llm, "obter_settings", lambda: _settings("sk-teste"))
    cliente = llm.cliente_padrao()
    assert cliente.modelo == "claude-sonnet-5-5"
