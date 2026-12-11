import pytest

from monitor.modulos.entes import repositorio

pytestmark = pytest.mark.integracao


def test_busca_florianopolis_pelo_siafi(conn):
    ente = repositorio.buscar_por_siafi(conn, "8105")

    assert ente["nome"] == "Florianópolis"
    assert ente["uf"] == "SC"
    assert ente["cod_ibge"] == "4205407"


def test_siafi_inexistente_retorna_none(conn):
    assert repositorio.buscar_por_siafi(conn, "0000") is None
