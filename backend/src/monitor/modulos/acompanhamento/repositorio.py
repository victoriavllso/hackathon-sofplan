from monitor.compartilhado.db import Conexao


def listar_checklist(conn: Conexao, nr_convenio: str) -> list[dict]:
    return conn.execute(
        "SELECT id, nr_convenio, regra, descricao, concluido, concluido_em, usuario_id"
        " FROM checklist_item WHERE nr_convenio = %s ORDER BY id",
        (nr_convenio,),
    ).fetchall()

def acoes_pendentes_do_ente(conn: Conexao, cod_siafi: str) -> list[dict]:
    return conn.execute(
        "SELECT ci.nr_convenio, ci.descricao"
        " FROM checklist_item ci JOIN convenio c USING (nr_convenio)"
        " WHERE c.cod_siafi_municipio = %s AND NOT ci.concluido"
        " ORDER BY ci.nr_convenio, ci.id",
        (cod_siafi,),
    ).fetchall()
