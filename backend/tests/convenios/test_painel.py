from decimal import Decimal

import pytest

from monitor.modulos.convenios import servico

pytestmark = pytest.mark.integracao

ORDEM_COR = {"VERMELHO": 0, "AMARELO": 1, "VERDE": 2}


def test_kpis_de_florianopolis(conn):
    kpis = servico.painel(conn, "8105")["kpis"]

    assert kpis["qtd_vermelho"] == 6
    assert kpis["qtd_amarelo"] == 8
    assert kpis["qtd_verde"] == 9
    assert kpis["valor_sob_risco"] == Decimal("133533825.81")


def test_convenios_ordenados_por_cor_e_prazo(conn):
    convenios = servico.painel(conn, "8105")["convenios"]
    chaves = [(ORDEM_COR[c["cor"]], c["dias_para_vencer"]) for c in convenios]

    assert len(convenios) == 23
    assert chaves == sorted(chaves)


def test_primeiro_vermelho_com_prazo_e_o_953035(conn):
    convenios = servico.painel(conn, "8105")["convenios"]
    primeiro = next(c for c in convenios if c["cor"] == "VERMELHO" and c["dias_para_vencer"] >= 0)

    assert primeiro["nr_convenio"] == "953035"


def test_segunda_regra_versao_nao_duplica_o_painel(conn):
    with conn.transaction(force_rollback=True):
        conn.execute(
            "INSERT INTO avaliacao_risco (nr_convenio, data_referencia, regra_versao, cor, regra,"
            " motivo, dias_para_vencer, pct_liberado, pct_tempo, dias_sem_liberacao,"
            " valor_sob_risco, calculado_em)"
            " SELECT nr_convenio, data_referencia, 'teste-duplicada', cor, regra, motivo,"
            " dias_para_vencer, pct_liberado, pct_tempo, dias_sem_liberacao, valor_sob_risco,"
            " calculado_em + interval '1 second'"
            " FROM avaliacao_risco WHERE nr_convenio = '953035' AND data_referencia = '2026-12-11'"
        )
        resultado = servico.painel(conn, "8105")

    assert len(resultado["convenios"]) == 23
    assert resultado["kpis"]["qtd_vermelho"] == 6
    assert resultado["kpis"]["valor_sob_risco"] == Decimal("133533825.81")


def test_painel_de_ente_inexistente_retorna_none(conn):
    assert servico.painel(conn, "0000") is None
