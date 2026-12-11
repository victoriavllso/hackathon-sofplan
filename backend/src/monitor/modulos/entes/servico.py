from monitor.compartilhado.db import Conexao
from monitor.modulos.entes import repositorio


def obter(conn: Conexao, cod_siafi: str) -> dict | None:
    return repositorio.buscar_por_siafi(conn, cod_siafi)
