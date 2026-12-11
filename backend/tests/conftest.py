"""Isola os testes do ambiente da máquina.

Nenhum teste pode depender de segredo real nem de variável de ambiente do
desenvolvedor. Os testes também precisam passar sem `ANTHROPIC_API_KEY`.
"""

import pytest

VARIAVEIS = (
    "AMBIENTE",
    "DATABASE_URL",
    "DATA_REFERENCIA",
    "MUNICIPIO_PADRAO_SIAFI",
    "MUNICIPIO_PADRAO_IBGE",
    "ANTHROPIC_API_KEY",
    "LLM_MODELO",
    "AUTH_SEGREDO",
    "AUTH_SENHA_DEMO",
    "AUTH_EXPIRA_MINUTOS",
    "PORTAL_TRANSPARENCIA_DOWNLOAD_BASE",
)


@pytest.fixture(autouse=True)
def _ambiente_limpo(monkeypatch):
    for nome in VARIAVEIS:
        monkeypatch.delenv(nome, raising=False)
