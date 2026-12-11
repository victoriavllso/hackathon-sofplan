from monitor.compartilhado.db import Conexao


def ultima_carga(conn: Conexao) -> dict | None:
    return conn.execute(
        "SELECT id, fonte, arquivo, data_recorte, carregado_em"
        " FROM carga ORDER BY carregado_em DESC, id DESC LIMIT 1"
    ).fetchone()
