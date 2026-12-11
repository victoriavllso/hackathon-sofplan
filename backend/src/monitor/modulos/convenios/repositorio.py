from datetime import date

from monitor.compartilhado.db import Conexao


def contar(conn: Conexao) -> int:
    return conn.execute("SELECT count(*) AS total FROM convenio").fetchone()["total"]


def listar_por_ente(conn: Conexao, cod_siafi: str) -> list[dict]:
    return conn.execute(
        "SELECT * FROM v_convenio_metricas WHERE cod_siafi_municipio = %s ORDER BY nr_convenio",
        (cod_siafi,),
    ).fetchall()


def buscar(conn: Conexao, nr_convenio: str) -> dict | None:
    return conn.execute(
        "SELECT * FROM v_convenio_metricas WHERE nr_convenio = %s",
        (nr_convenio,),
    ).fetchone()


def kpis_do_ente(conn: Conexao, cod_siafi: str, data_referencia: date) -> dict | None:
    return conn.execute(
        "SELECT cod_siafi_municipio, data_referencia, valor_sob_risco,"
        " qtd_vermelho, qtd_amarelo, qtd_verde, antecedencia_media_dias"
        " FROM v_kpis_ente WHERE cod_siafi_municipio = %s AND data_referencia = %s",
        (cod_siafi, data_referencia),
    ).fetchone()


def avaliacoes_do_ente(conn: Conexao, cod_siafi: str, data_referencia: date) -> list[dict]:
    """Uma avaliação por convênio: a mais recente da data, mesmo com várias regra_versao."""
    return conn.execute(
        "SELECT DISTINCT ON (a.nr_convenio)"
        " a.nr_convenio, a.id AS avaliacao_id, a.cor, a.regra, a.motivo, a.dias_para_vencer,"
        " a.pct_liberado, a.pct_tempo, a.dias_sem_liberacao, a.valor_sob_risco,"
        " c.objeto, c.orgao_superior, c.orgao_concedente, c.situacao,"
        " c.valor_global, c.valor_liberado, c.inicio_vigencia, c.fim_vigencia"
        " FROM avaliacao_risco a JOIN convenio c USING (nr_convenio)"
        " WHERE c.cod_siafi_municipio = %s AND a.data_referencia = %s"
        " ORDER BY a.nr_convenio, a.calculado_em DESC, a.id DESC",
        (cod_siafi, data_referencia),
    ).fetchall()


def avaliacao_do_convenio(conn: Conexao, nr_convenio: str, data_referencia: date) -> dict | None:
    return conn.execute(
        "SELECT id, data_referencia, regra_versao, cor, regra, motivo, dias_para_vencer,"
        " pct_liberado, pct_tempo, dias_sem_liberacao, valor_sob_risco, calculado_em"
        " FROM avaliacao_risco WHERE nr_convenio = %s AND data_referencia = %s"
        " ORDER BY calculado_em DESC, id DESC LIMIT 1",
        (nr_convenio, data_referencia),
    ).fetchone()

def datas_do_ente(conn: Conexao, cod_siafi: str) -> list[dict]:
    """Última liberação e prazo estimado de prestação de contas (v_convenio_metricas)."""
    return conn.execute(
        "SELECT nr_convenio, data_ultima_liberacao, limite_prestacao_estimado"
        " FROM v_convenio_metricas WHERE cod_siafi_municipio = %s",
        (cod_siafi,),
    ).fetchall()
