import pytest

from monitor.modulos.convenios import repositorio

pytestmark = pytest.mark.integracao


def test_lista_os_300_convenios_de_florianopolis(conn):
    convenios = repositorio.listar_por_ente(conn, "8105")

    assert len(convenios) == 300
    assert {c["cod_siafi_municipio"] for c in convenios} == {"8105"}


def test_metricas_usam_a_data_de_referencia(conn):
    convenio = repositorio.buscar(conn, "953035")

    assert convenio["dias_para_vencer"] == 11


def test_conta_os_convenios(conn):
    assert repositorio.contar(conn) == 300
