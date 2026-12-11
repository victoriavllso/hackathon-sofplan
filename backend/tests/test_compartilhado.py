from datetime import date
from pathlib import Path

import psycopg
import pytest

from monitor.compartilhado.config import ARQUIVO_ENV, Settings

URL_FALSA = "postgresql://usuario:senha-secreta@host:5432/banco?sslmode=require"


@pytest.fixture
def settings_de_arquivo(tmp_path, monkeypatch):
    for variavel in ("DATABASE_URL", "DATA_REFERENCIA", "MUNICIPIO_PADRAO_SIAFI"):
        monkeypatch.delenv(variavel, raising=False)
    arquivo = tmp_path / ".env"
    arquivo.write_text(
        f"DATABASE_URL={URL_FALSA}\n"
        "DATA_REFERENCIA=2026-12-11\n"
        "MUNICIPIO_PADRAO_SIAFI=8105\n"
        "MUNICIPIO_PADRAO_IBGE=4205407\n",
        encoding="utf-8",
    )
    return Settings(_env_file=arquivo)


def test_config_carrega_do_env(settings_de_arquivo):
    assert settings_de_arquivo.database_url.get_secret_value() == URL_FALSA
    assert settings_de_arquivo.data_referencia == date(2026, 12, 11)
    assert settings_de_arquivo.municipio_padrao_siafi == "8105"


def test_config_nao_expoe_database_url(settings_de_arquivo):
    assert "senha-secreta" not in repr(settings_de_arquivo)
    assert "senha-secreta" not in str(settings_de_arquivo)


def test_config_le_o_env_do_backend():
    assert ARQUIVO_ENV == Path(__file__).resolve().parents[1] / ".env"


@pytest.mark.integracao
def test_conexao_define_data_referencia(conn):
    linha = conn.execute("SELECT current_setting('app.data_referencia') AS valor").fetchone()

    assert linha["valor"] == "2026-12-11"


@pytest.mark.integracao
def test_data_referencia_sobrevive_a_erro_em_savepoint(conn):
    with pytest.raises(psycopg.errors.DivisionByZero):
        with conn.transaction():
            conn.execute("SELECT 1/0")
    linha = conn.execute("SELECT current_setting('app.data_referencia') AS valor").fetchone()

    assert linha["valor"] == "2026-12-11"


@pytest.mark.integracao
def test_commit_avulso_e_bloqueado(conn):
    # Um commit encerraria a transação e, com ela, o SET LOCAL da data.
    with pytest.raises(psycopg.ProgrammingError):
        conn.commit()
