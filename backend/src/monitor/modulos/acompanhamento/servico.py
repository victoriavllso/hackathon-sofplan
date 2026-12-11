from monitor.compartilhado.db import Conexao
from monitor.modulos.acompanhamento import repositorio


def listar_checklist(conn: Conexao, nr_convenio: str) -> list[dict]:
    return repositorio.listar_checklist(conn, nr_convenio)

def acoes_pendentes_do_ente(conn: Conexao, cod_siafi: str) -> dict[str, list[str]]:
    """Descrições dos itens de checklist não concluídos, por convênio, na ordem de criação."""
    acoes: dict[str, list[str]] = {}
    for item in repositorio.acoes_pendentes_do_ente(conn, cod_siafi):
        acoes.setdefault(item["nr_convenio"], []).append(item["descricao"])
    return acoes
