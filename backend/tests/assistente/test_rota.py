import psycopg
import pytest
from fastapi.testclient import TestClient

from monitor.main import app
from monitor.modulos.assistente import rota


class LLMFalso:
    modelo = "claude-haiku-5-5"

    def __init__(self, resposta: str):
        self.resposta = resposta

    def __call__(self, sistema: str, mensagem: str) -> str:
        return self.resposta


@pytest.fixture
def logs():
    return {"chat": [], "nota": []}


@pytest.fixture
def cliente(dados, logs):
    app.dependency_overrides = {
        rota.obter_dados_painel: lambda: dados,
        rota.obter_cliente_llm: lambda: None,
        rota.obter_gravador_chat: lambda: logs["chat"].append,
        rota.obter_gravador_nota: lambda: logs["nota"].append,
    }
    yield TestClient(app)
    app.dependency_overrides = {}


def test_perguntar_com_template(cliente, logs):
    resposta = cliente.post("/assistente/perguntar", json={"pergunta": "Como está o convênio 597670?"})
    assert resposta.status_code == 200
    corpo = resposta.json()
    assert set(corpo) == {"texto", "convenios", "fonte", "gerado_por"}
    assert corpo["gerado_por"] == "template"
    assert corpo["fonte"] == "Fonte: Portal da Transparência (Convênios), recorte de 04/12/2026."
    card = corpo["convenios"][0]
    assert card["nr_convenio"] == "597670"
    assert card["cor"] == "VERMELHO"
    assert card["valor_sob_risco"] == 31500000.0
    assert card["falta_liberar"] == 31500000.0
    assert len(logs["chat"]) == 1


def test_perguntar_com_llm(cliente):
    app.dependency_overrides[rota.obter_cliente_llm] = lambda: LLMFalso(
        "O [Nº 953035] vence em 11 dias e faltam R$ 805.000,00."
    )
    corpo = cliente.post("/assistente/perguntar", json={"pergunta": "o que vence primeiro?"}).json()
    assert corpo["gerado_por"] == "llm:claude-haiku-5-5"
    assert [c["nr_convenio"] for c in corpo["convenios"]] == ["953035"]


@pytest.mark.parametrize("pergunta", ["oi", "  a  ", "x" * 501])
def test_pergunta_curta_ou_longa_da_422(cliente, pergunta):
    assert cliente.post("/assistente/perguntar", json={"pergunta": pergunta}).status_code == 422


def test_sem_pergunta_da_422(cliente):
    assert cliente.post("/assistente/perguntar", json={}).status_code == 422


def test_nota(cliente, logs):
    resposta = cliente.post("/assistente/nota/953035")
    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["gerado_por"] == "template"
    assert corpo["texto"].startswith("[Nº 953035] está Crítico")
    assert logs["nota"][0]["nr_convenio"] == "953035"


def test_nota_de_convenio_fora_do_painel_da_404(cliente):
    assert cliente.post("/assistente/nota/000000").status_code == 404


# ---- 503: a dependência real, com o banco trocado

@pytest.fixture
def cliente_sem_override_de_dados(cliente):
    del app.dependency_overrides[rota.obter_dados_painel]
    app.dependency_overrides[rota.obter_cod_siafi_ente] = lambda: "8105"
    return cliente


def test_banco_fora_do_ar_da_503(cliente_sem_override_de_dados, monkeypatch):
    def falhar(cod_siafi):
        raise psycopg.OperationalError("connection refused")

    monkeypatch.setattr(rota, "carregar_dados", falhar)
    for url, corpo in [("/assistente/perguntar", {"pergunta": "Qual o mais urgente?"}),
                       ("/assistente/nota/953035", None)]:
        resposta = cliente_sem_override_de_dados.post(url, json=corpo)
        assert resposta.status_code == 503
        assert resposta.json() == {"detail": "Dados do recorte indisponíveis"}


def test_sem_avaliacao_de_risco_da_503(cliente_sem_override_de_dados, monkeypatch):
    monkeypatch.setattr(rota, "carregar_dados", lambda cod_siafi: None)
    resposta = cliente_sem_override_de_dados.post(
        "/assistente/perguntar", json={"pergunta": "Qual o mais urgente?"}
    )
    assert resposta.status_code == 503
    assert resposta.json() == {"detail": "Dados do recorte indisponíveis"}


def test_log_que_falha_nao_derruba_a_rota(cliente):
    def quebrado(registro):
        raise psycopg.OperationalError("chat_log não existe")

    app.dependency_overrides[rota.obter_gravador_chat] = lambda: quebrado
    resposta = cliente.post("/assistente/perguntar", json={"pergunta": "Qual o mais urgente?"})
    assert resposta.status_code == 200
