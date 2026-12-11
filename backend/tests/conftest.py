import os
from pathlib import Path

import pytest
from dotenv import dotenv_values

ARQUIVO_ENV = Path(__file__).resolve().parents[1] / ".env"


def _database_url_configurada() -> bool:
    if os.environ.get("DATABASE_URL"):
        return True
    return ARQUIVO_ENV.exists() and bool(dotenv_values(ARQUIVO_ENV).get("DATABASE_URL"))


def pytest_collection_modifyitems(config, items):
    if _database_url_configurada():
        return
    pular = pytest.mark.skip(reason="DATABASE_URL não configurada")
    for item in items:
        if "integracao" in item.keywords:
            item.add_marker(pular)


@pytest.fixture
def conn():
    from monitor.compartilhado.db import conectar

    with conectar() as conexao:
        yield conexao
