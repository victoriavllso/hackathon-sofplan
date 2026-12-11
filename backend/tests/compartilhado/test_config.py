"""Configuração por variáveis de ambiente (pydantic-settings)."""

from datetime import date

import pytest
from pydantic import ValidationError

from monitor.compartilhado.config import Configuracao


def _config(**env: str) -> Configuracao:
    return Configuracao(_env_file=None, **env)  # type: ignore[call-arg]


def test_padroes_seguros_sem_nenhuma_variavel():
    config = _config()

    assert config.municipio_padrao_siafi == "8105"
    assert config.municipio_padrao_ibge == "4205407"
    assert config.llm_modelo == "claude-haiku-5-5"
    assert config.database_url is None
    assert config.anthropic_api_key is None
    assert config.data_referencia is None
    assert config.auth_configurada is False


def test_le_as_variaveis_do_ambiente(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@host:6543/db?sslmode=require")
    monkeypatch.setenv("DATA_REFERENCIA", "2026-12-11")
    monkeypatch.setenv("MUNICIPIO_PADRAO_SIAFI", "8105")
    monkeypatch.setenv("LLM_MODELO", "outro-modelo")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "chave-secreta")

    config = _config()

    assert config.data_referencia == date(2026, 12, 11)
    assert config.llm_modelo == "outro-modelo"
    assert config.database_url.get_secret_value().startswith("postgresql://")
    assert config.anthropic_api_key.get_secret_value() == "chave-secreta"


@pytest.mark.parametrize("vazio", ["", "   "])
def test_variavel_vazia_vale_como_ausente(monkeypatch, vazio):
    # a Vercel pode entregar a variável cadastrada, porém vazia
    for nome in ("DATABASE_URL", "DATA_REFERENCIA", "ANTHROPIC_API_KEY", "AUTH_SEGREDO"):
        monkeypatch.setenv(nome, vazio)

    config = _config()

    assert config.database_url is None
    assert config.data_referencia is None
    assert config.anthropic_api_key is None
    assert config.auth_segredo is None


def test_segredos_nao_aparecem_em_repr_nem_em_str():
    config = _config(
        database_url="postgresql://usuario:senha-do-banco@host/db",
        anthropic_api_key="sk-chave-anthropic",
        auth_segredo="s" * 40,
        auth_senha_demo="senha-da-demo",
    )

    texto = repr(config) + str(config) + str(config.model_dump())
    for segredo in ("senha-do-banco", "sk-chave-anthropic", "s" * 40, "senha-da-demo"):
        assert segredo not in texto


def test_erro_de_validacao_nao_vaza_o_valor_recebido():
    with pytest.raises(ValidationError) as erro:
        _config(database_url="mysql://usuario:senha-vazada@host/db")

    assert "senha-vazada" not in str(erro.value)


@pytest.mark.parametrize(
    "campo, valor",
    [
        ("data_referencia", "11/12/2026"),
        ("data_referencia", "2026-02-31"),
        ("municipio_padrao_siafi", "81 05; DROP"),
        ("municipio_padrao_siafi", "abc"),
        ("llm_modelo", "modelo com espaco"),
        ("llm_modelo", "x" * 100),
        ("auth_expira_minutos", "0"),
        ("auth_expira_minutos", "100000"),
        ("ambiente", "producao-estranha"),
    ],
)
def test_valores_invalidos_sao_recusados(campo, valor):
    with pytest.raises(ValidationError):
        _config(**{campo: valor})


def test_autenticacao_so_vale_com_segredo_forte_e_senha_da_demo():
    assert _config(auth_segredo="curto", auth_senha_demo="x").auth_configurada is False
    assert _config(auth_segredo="s" * 32).auth_configurada is False  # falta a senha da demo
    assert _config(auth_segredo="s" * 32, auth_senha_demo="x").auth_configurada is True


def test_producao_e_reconhecida():
    assert _config(ambiente="prod").em_producao is True
    assert _config().em_producao is False
