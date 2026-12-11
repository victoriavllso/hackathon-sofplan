from datetime import date

from monitor.compartilhado.db import Conexao
from monitor.modulos.extracao import repositorio


def data_recorte(conn: Conexao) -> date | None:
    """Data do recorte da carga mais recente; None se ainda não houve carga."""
    carga = repositorio.ultima_carga(conn)
    return carga["data_recorte"] if carga else None
