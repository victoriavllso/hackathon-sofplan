"""PATCH /api/convenios/{nr}/revisao: autorização, mass assignment e validação."""

import logging

import pytest
from apoio_monitor import cabecalho, montar_ambiente

from monitor.modulos.convenios.servico import Revisao


@pytest.fixture
def amb():
    return montar_ambiente()


def _patch(amb, nr="953035", corpo=None, **kw):
    headers = kw.pop("headers", cabecalho())
    return amb.cliente.patch(
        f"/api/convenios/{nr}/revisao", json=corpo or {"status": "revisado"}, headers=headers
    )


def test_marca_como_revisado(amb):
    resposta = _patch(amb, corpo={"status": "em_acao", "observacao": "Pedido de prorrogação"})

    assert resposta.status_code == 200
    assert resposta.json() == {
        "nr_convenio": "953035",
        "status": "em_acao",
        "observacao": "Pedido de prorrogação",
        "revisado_em": "2026-12-11T12:00:00Z",
        "revisado_por": "gestor.demo",
    }
    assert amb.revisoes.registros == [("953035", "gestor.demo", "em_acao", "Pedido de prorrogação")]


def test_quem_revisou_vem_do_token_e_nao_do_corpo(amb):
    _patch(amb, headers=cabecalho(login="outro.gestor"))

    assert amb.revisoes.registros[0][1] == "outro.gestor"


def test_revisao_aparece_no_detalhe_e_na_lista(amb):
    from dataclasses import replace

    from apoio_monitor import AGORA, dados_painel

    revisao = Revisao("953035", "revisado", None, AGORA, "gestor.demo")
    amb.painel.dados = replace(dados_painel(), revisoes={"953035": revisao})

    detalhe = amb.cliente.get("/api/convenios/953035", headers=cabecalho()).json()
    lista = amb.cliente.get("/api/convenios", headers=cabecalho()).json()

    assert detalhe["revisao"]["status"] == "revisado"
    assert lista["itens"][0]["revisao_status"] == "revisado"


@pytest.mark.parametrize(
    "campo_extra",
    [
        {"nr_convenio": "597670"},
        {"revisado_por": "admin"},
        {"revisado_em": "2020-01-01T00:00:00Z"},
        {"cor": "VERDE"},
        {"valor_sob_risco": "0"},
        {"usuario_id": 1},
        {"id": 99},
    ],
)
def test_campos_nao_autorizados_sao_recusados(amb, campo_extra):
    resposta = _patch(amb, corpo={"status": "revisado", **campo_extra})

    assert resposta.status_code == 422
    assert amb.revisoes.registros == []


@pytest.mark.parametrize(
    "corpo",
    [
        {},
        {"status": "aprovado"},
        {"status": "REVISADO"},
        {"status": None},
        {"status": "revisado", "observacao": "x" * 501},
        {"status": "revisado", "observacao": 123},
        {"status": ["revisado"]},
    ],
)
def test_corpo_invalido_da_422(amb, corpo):
    resposta = amb.cliente.patch("/api/convenios/953035/revisao", json=corpo, headers=cabecalho())

    assert resposta.status_code == 422
    assert amb.revisoes.registros == []


def test_observacao_no_limite_de_500_e_aceita(amb):
    assert _patch(amb, corpo={"status": "revisado", "observacao": "a" * 500}).status_code == 200


def test_observacao_e_sanitizada_antes_de_gravar(amb):
    _patch(
        amb,
        corpo={"status": "revisado", "observacao": "  Falar com 123.456.789-09\x00 amanhã  "},
    )

    assert amb.revisoes.registros[0][3] == "Falar com [removido] amanhã"


def test_observacao_vazia_vira_nula(amb):
    _patch(amb, corpo={"status": "revisado", "observacao": "   "})

    assert amb.revisoes.registros[0][3] is None


def test_sql_injection_na_observacao_e_so_texto(amb):
    texto = "'); DELETE FROM revisao; --"

    resposta = _patch(amb, corpo={"status": "revisado", "observacao": texto})

    assert resposta.status_code == 200
    assert amb.revisoes.registros[0][3] == texto


def test_convenio_inexistente_da_404_e_nao_grava(amb):
    resposta = _patch(amb, nr="000000")

    assert resposta.status_code == 404
    assert amb.revisoes.registros == []


def test_perfil_secretario_nao_pode_revisar(amb):
    resposta = _patch(amb, headers=cabecalho(perfil="secretario"))

    assert resposta.status_code == 403
    assert resposta.json()["codigo"] == "sem_permissao"
    assert amb.revisoes.registros == []


@pytest.mark.parametrize("perfil", ["gestor", "admin"])
def test_gestor_e_admin_podem_revisar(amb, perfil):
    assert _patch(amb, headers=cabecalho(perfil=perfil)).status_code == 200


def test_secretario_pode_ler(amb):
    assert (
        amb.cliente.get("/api/convenios", headers=cabecalho(perfil="secretario")).status_code == 200
    )


def test_corpo_que_nao_e_json_da_415(amb):
    resposta = amb.cliente.patch(
        "/api/convenios/953035/revisao",
        content="status=revisado",
        headers={**cabecalho(), "content-type": "application/x-www-form-urlencoded"},
    )

    assert resposta.status_code == 415


def test_observacao_nao_vai_para_o_log(amb, caplog):
    caplog.set_level(logging.DEBUG)

    _patch(amb, corpo={"status": "revisado", "observacao": "conteudo-da-observacao"})

    assert "conteudo-da-observacao" not in caplog.text


def test_falha_ao_gravar_nao_vaza_detalhe(amb):
    amb.revisoes.falha = RuntimeError("insert violou fk com senha=abc")

    resposta = _patch(amb)

    assert resposta.status_code == 500
    assert "senha" not in resposta.text
