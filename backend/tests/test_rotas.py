import pytest
from fastapi.testclient import TestClient

from monitor.main import app

pytestmark = pytest.mark.integracao


@pytest.fixture(scope="module")
def cliente():
    return TestClient(app)


def test_health_db_conta_300_convenios(cliente):
    resposta = cliente.get("/health/db")

    assert resposta.status_code == 200
    assert resposta.json() == {"convenios": 300}


def test_ente_florianopolis(cliente):
    resposta = cliente.get("/entes/8105")

    assert resposta.status_code == 200
    assert resposta.json()["nome"] == "Florianópolis"


def test_ente_inexistente_da_404(cliente):
    assert cliente.get("/entes/0000").status_code == 404


def test_painel_de_florianopolis(cliente):
    resposta = cliente.get("/painel/8105")

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["kpis"]["qtd_vermelho"] == 6
    assert corpo["kpis"]["qtd_amarelo"] == 8
    assert corpo["kpis"]["qtd_verde"] == 9
    assert corpo["kpis"]["valor_sob_risco"] == pytest.approx(133533825.81)
    assert len(corpo["convenios"]) == 23
    assert isinstance(corpo["convenios"][0]["pct_liberado"], float)


def test_painel_de_ente_inexistente_da_404(cliente):
    assert cliente.get("/painel/0000").status_code == 404


def test_detalhe_do_convenio(cliente):
    resposta = cliente.get("/convenios/953035")

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["convenio"]["nr_convenio"] == "953035"
    assert corpo["avaliacao"]["cor"] == "VERMELHO"
    assert isinstance(corpo["checklist"], list)


def test_convenio_inexistente_da_404(cliente):
    assert cliente.get("/convenios/nao-existe").status_code == 404
