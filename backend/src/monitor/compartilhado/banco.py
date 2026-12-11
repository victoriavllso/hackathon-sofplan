"""Conexão com o Postgres (Supabase), uma por requisição.

- `prepare_threshold=None`: o pooler do Supabase em modo transação (porta 6543)
  não suporta prepared statements automáticas.
- Uma conexão por chamada: função serverless não mantém pool entre invocações.
- Timeout de conexão de 5 s e de consulta de 5 s. O timeout de consulta usa
  `set_config(..., true)`, o mesmo que `SET LOCAL` (que não aceita parâmetro
  ligado): vale na transação corrente e funciona pelo pooler (parâmetros de
  inicialização da conexão não funcionam nele).
- Falha do banco vira `DadosIndisponiveis` (503). O log guarda só o tipo do erro,
  porque a mensagem do driver pode trazer host, usuário ou trecho de consulta.
- Todas as consultas são parametrizadas (`%s`). Nenhum valor é interpolado no SQL.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row
from pydantic import SecretStr

from .erros import DadosIndisponiveis

logger = logging.getLogger("monitor.banco")

TIMEOUT_CONEXAO_S: Final = 5
TIMEOUT_CONSULTA: Final = "5s"

Conectar = Callable[[], AbstractContextManager[Any]]


@contextmanager
def conexao(url: SecretStr) -> Iterator[psycopg.Connection[dict[str, Any]]]:
    """Abre a conexão, roda tudo numa transação e fecha. Commit só se não houver erro."""
    try:
        with psycopg.connect(
            url.get_secret_value(),
            prepare_threshold=None,
            connect_timeout=TIMEOUT_CONEXAO_S,
            row_factory=dict_row,
        ) as conn:
            # `SET` não aceita parâmetro ligado ($1): set_config(..., true) equivale ao SET LOCAL.
            conn.execute("SELECT set_config('statement_timeout', %s, true)", (TIMEOUT_CONSULTA,))
            yield conn
    except psycopg.Error as erro:
        logger.error("falha no banco (%s)", type(erro).__name__)
        raise DadosIndisponiveis() from None


def fabrica_de_conexao(url: SecretStr) -> Conectar:
    def conectar() -> AbstractContextManager[Any]:
        return conexao(url)

    return conectar
