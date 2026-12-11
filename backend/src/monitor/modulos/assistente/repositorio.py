"""Único acesso direto do assistente ao banco: os próprios logs."""

from psycopg.types.json import Jsonb

from monitor.compartilhado.db import Conexao


def gravar_chat_log(conn: Conexao, registro: dict) -> None:
    conn.execute(
        "INSERT INTO chat_log (cod_siafi_ente, data_referencia, pergunta, convenios_contexto,"
        " convenios_citados, saida_texto, gerado_por, descartado_motivo, latencia_ms)"
        " VALUES (%(cod_siafi_ente)s, %(data_referencia)s, %(pergunta)s, %(convenios_contexto)s,"
        " %(convenios_citados)s, %(saida_texto)s, %(gerado_por)s, %(descartado_motivo)s,"
        " %(latencia_ms)s)",
        registro,
    )


def gravar_nota_log(conn: Conexao, registro: dict) -> None:
    conn.execute(
        "INSERT INTO nota_log (nr_convenio, avaliacao_id, entrada_json, saida_texto, gerado_por,"
        " descartado_motivo, latencia_ms)"
        " VALUES (%(nr_convenio)s, %(avaliacao_id)s, %(entrada_json)s, %(saida_texto)s,"
        " %(gerado_por)s, %(descartado_motivo)s, %(latencia_ms)s)",
        {**registro, "entrada_json": Jsonb(registro["entrada_json"])},
    )
