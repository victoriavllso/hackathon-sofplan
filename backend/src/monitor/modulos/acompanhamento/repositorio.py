from monitor.compartilhado.db import Conexao


def listar_checklist(conn: Conexao, nr_convenio: str) -> list[dict]:
    return conn.execute(
        "SELECT id, nr_convenio, regra, descricao, concluido, concluido_em, usuario_id"
        " FROM checklist_item WHERE nr_convenio = %s ORDER BY id",
        (nr_convenio,),
    ).fetchall()
