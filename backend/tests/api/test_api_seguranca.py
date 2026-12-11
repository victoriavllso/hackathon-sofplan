"""Segurança transversal na aplicação real: CORS, limites, documentação e vazamentos."""

import json
import re

import pytest
from apoio_monitor import SEGREDO, SENHA, cabecalho, configuracao, montar_ambiente

CPF = re.compile(r"\d{3}\.?\d{3}\.?\d{3}-?\d{2}")


@pytest.fixture
def amb():
    return montar_ambiente(
        configuracao(
            database_url="postgresql://usuario:senha-do-banco@db.interno:6543/postgres",
            anthropic_api_key="sk-ant-chave-secreta",
        )
    )


def test_cors_fechado_na_aplicacao_real(amb):
    preflight = amb.cliente.options(
        "/api/convenios",
        headers={"Origin": "https://atacante.example", "Access-Control-Request-Method": "GET"},
    )
    simples = amb.cliente.get(
        "/api/convenios", headers={**cabecalho(), "Origin": "https://atacante.example"}
    )

    for resposta in (preflight, simples):
        assert "access-control-allow-origin" not in resposta.headers


def test_corpo_gigante_no_login_da_413(amb):
    resposta = amb.cliente.post(
        "/api/auth/login", json={"login": "gestor.demo", "senha": "x" * 20_000}
    )

    assert resposta.status_code == 413


def test_cabecalhos_de_seguranca_na_aplicacao_real(amb):
    resposta = amb.cliente.get("/api/health")

    assert resposta.headers["x-content-type-options"] == "nosniff"
    assert resposta.headers["cache-control"] == "no-store"


def test_nenhuma_resposta_vaza_segredo_da_configuracao(amb):
    respostas = [
        amb.cliente.get("/api/health"),
        amb.cliente.get("/api/openapi.json"),
        amb.cliente.post("/api/auth/login", json={"login": "gestor.demo", "senha": SENHA}),
        amb.cliente.get("/api/indicadores", headers=cabecalho()),
        amb.cliente.get("/api/convenios", headers=cabecalho()),
        amb.cliente.get("/api/convenios/953035", headers=cabecalho()),
        amb.cliente.get("/api/rota-inexistente"),
    ]

    for resposta in respostas:
        for segredo in ("senha-do-banco", "db.interno", "sk-ant-chave-secreta", SEGREDO, SENHA):
            assert segredo not in resposta.text


def test_openapi_documenta_todas_as_rotas_sob_api(amb):
    esquema = amb.cliente.get("/api/openapi.json").json()

    assert set(esquema["paths"]) == {
        "/api/health",
        "/api/auth/login",
        "/api/indicadores",
        "/api/convenios",
        "/api/convenios/{nr_convenio}",
        "/api/convenios/{nr_convenio}/revisao",
        "/api/alertas",
        "/api/atualizacoes",
        "/api/assistente/nota/{nr_convenio}",
        "/api/assistente/perguntar",
    }
    for caminho, operacoes in esquema["paths"].items():
        for operacao in operacoes.values():
            assert operacao.get("summary"), caminho


def test_rotas_protegidas_declaram_seguranca_bearer_no_openapi(amb):
    esquema = amb.cliente.get("/api/openapi.json").json()

    protegidas = [
        op
        for caminho, ops in esquema["paths"].items()
        if caminho not in ("/api/health", "/api/auth/login")
        for op in ops.values()
    ]
    assert all(op.get("security") for op in protegidas)


def test_openapi_nao_documenta_campos_pessoais(amb):
    texto = json.dumps(amb.cliente.get("/api/openapi.json").json())

    for proibido in ("cnpj_convenente", "nome_convenente", "cpf", "numero_processo"):
        assert proibido not in texto


def test_nenhuma_resposta_do_painel_tem_padrao_de_cpf(amb):
    for caminho in ("/api/indicadores", "/api/convenios", "/api/alertas", "/api/convenios/934512"):
        assert not CPF.search(amb.cliente.get(caminho, headers=cabecalho()).text)


@pytest.mark.parametrize(
    "caminho",
    [
        "/api/convenios?busca=%27%20OR%201%3D1%20--",
        "/api/convenios?busca=%3Cscript%3Ealert(1)%3C%2Fscript%3E",
        "/api/convenios?busca=%00%01%02",
    ],
)
def test_busca_maliciosa_e_tratada_como_texto(amb, caminho):
    resposta = amb.cliente.get(caminho, headers=cabecalho())

    assert resposta.status_code == 200
    assert resposta.json()["itens"] == []
    assert resposta.headers["content-type"].startswith("application/json")
