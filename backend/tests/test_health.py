from fastapi.testclient import TestClient

from monitor.main import app


def test_health_responde_ok_sob_o_prefixo_api():
    resposta = TestClient(app).get("/api/health")

    assert resposta.status_code == 200
    assert resposta.json() == {"status": "ok"}


def test_health_sem_prefixo_nao_existe():
    resposta = TestClient(app).get("/health")

    assert resposta.status_code == 404
    assert resposta.json()["codigo"] == "nao_encontrado"


def test_prefixo_nao_fica_duplicado():
    assert TestClient(app).get("/api/api/health").status_code == 404


def test_documentacao_fica_sob_o_prefixo_api():
    cliente = TestClient(app)

    assert cliente.get("/api/docs").status_code == 200
    assert cliente.get("/api/openapi.json").status_code == 200
    assert cliente.get("/docs").status_code == 404
    assert cliente.get("/openapi.json").status_code == 404
