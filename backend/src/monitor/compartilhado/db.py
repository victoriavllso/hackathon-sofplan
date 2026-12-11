from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row

from monitor.compartilhado.config import obter_settings

Conexao = psycopg.Connection[dict]


@contextmanager
def conectar() -> Iterator[Conexao]:
    """Abre uma conexão com app.data_referencia definida (usada por v_convenio_metricas)."""
    settings = obter_settings()
    with psycopg.connect(
        settings.database_url.get_secret_value(),
        row_factory=dict_row,
        prepare_threshold=None,  # pooler do Supabase não suporta prepared statements
    ) as conn:
        conn.execute(
            "SELECT set_config('app.data_referencia', %s, false)",
            (settings.data_referencia.isoformat(),),
        )
        # Sem o commit, um rollback posterior desfaria o set_config de sessão.
        conn.commit()
        yield conn


def obter_conexao() -> Iterator[Conexao]:
    """Dependência do FastAPI: uma conexão por requisição."""
    with conectar() as conn:
        yield conn
