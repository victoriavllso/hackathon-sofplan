from monitor.compartilhado.db import Conexao


def buscar_por_siafi(conn: Conexao, cod_siafi: str) -> dict | None:
    return conn.execute(
        "SELECT cod_siafi, cod_ibge, cnpj_raiz, nome, uf, populacao"
        " FROM ente WHERE cod_siafi = %s",
        (cod_siafi,),
    ).fetchone()
