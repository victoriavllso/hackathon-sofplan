from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row

from monitor.compartilhado.config import obter_settings

Conexao = psycopg.Connection[dict]


@contextmanager
def conectar() -> Iterator[Conexao]:
    """Abre uma conexão com uma transação já aberta e app.data_referencia definida.

    O Transaction pooler do Supabase (porta 6543) pode trocar a conexão do servidor a
    cada transação, então um SET de sessão se perde. A data vai com SET LOCAL na mesma
    transação das consultas a v_convenio_metricas. Dentro do bloco, conn.commit() é
    proibido pelo psycopg; para gravar, use `with conn.transaction():` (vira savepoint).
    """
    settings = obter_settings()
    with psycopg.connect(
        settings.database_url.get_secret_value(),
        row_factory=dict_row,
        prepare_threshold=None,  # o modo transação do pooler não suporta prepared statements
    ) as conn:
        with conn.transaction():
            conn.execute(
                "SELECT set_config('app.data_referencia', %s, true)",
                (settings.data_referencia.isoformat(),),
            )
            yield conn


def obter_conexao() -> Iterator[Conexao]:
    """Dependência do FastAPI: uma conexão e uma transação por requisição."""
    with conectar() as conn:
        yield conn
