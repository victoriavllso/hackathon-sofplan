from monitor.compartilhado.db import Conexao
from monitor.modulos.acompanhamento import repositorio


def listar_checklist(conn: Conexao, nr_convenio: str) -> list[dict]:
    return repositorio.listar_checklist(conn, nr_convenio)
