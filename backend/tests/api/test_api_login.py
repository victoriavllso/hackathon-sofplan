"""POST /api/auth/login e proteção das rotas (login mockado da demonstração)."""

import logging
from datetime import timedelta

import pytest
from apoio_monitor import AGORA, SENHA, cabecalho, configuracao, montar_ambiente

ROTAS_PROTEGIDAS = [
    ("get", "/api/indicadores"),
    ("get", "/api/convenios"),
    ("get", "/api/convenios/953035"),
    ("get", "/api/alertas"),
    ("get", "/api/atualizacoes"),
    ("patch", "/api/convenios/953035/revisao"),
    ("post", "/api/assistente/nota/953035"),
]


@pytest.fixture
def amb():
    return montar_ambiente()


def _login(amb, login="gestor.demo", senha=SENHA, **extras):
    return amb.cliente.post("/api/auth/login", json={"login": login, "senha": senha, **extras})


def test_login_correto_devolve_token_bearer(amb):
    resposta = _login(amb)

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["token_type"] == "bearer"
    assert corpo["usuario"] == {
        "login": "gestor.demo",
        "perfil": "gestor",
        "cod_siafi_ente": "8105",
    }
    assert corpo["expira_em"].startswith("2026-12-11T13:00:00")
    assert SENHA not in resposta.text


def test_token_do_login_abre_as_rotas_protegidas(amb):
    token = _login(amb).json()["access_token"]

    resposta = amb.cliente.get("/api/indicadores", headers={"Authorization": f"Bearer {token}"})

    assert resposta.status_code == 200


@pytest.mark.parametrize(
    ("login", "senha"),
    [("gestor.demo", "senha-errada"), ("outro.usuario", SENHA), ("gestor.demo", SENHA + "x")],
)
def test_credencial_errada_da_401_com_mensagem_unica(amb, login, senha):
    resposta = _login(amb, login=login, senha=senha)

    assert resposta.status_code == 401
    assert resposta.json() == {
        "detail": "Autenticação necessária ou inválida.",
        "codigo": "nao_autenticado",
    }


def test_muitas_falhas_bloqueiam_o_login(amb):
    for _ in range(5):
        assert _login(amb, senha="errada").status_code == 401

    assert _login(amb).status_code == 429  # bloqueado mesmo com a senha certa


@pytest.mark.parametrize(
    "corpo",
    [
        {"login": "gestor.demo"},
        {"senha": SENHA},
        {"login": "ge", "senha": SENHA},
        {"login": "x" * 51, "senha": SENHA},
        {"login": "gestor demo; DROP", "senha": SENHA},
        {"login": "gestor.demo", "senha": "x" * 129},
        {"login": "gestor.demo", "senha": SENHA, "perfil": "admin"},
        {"login": 123, "senha": SENHA},
    ],
)
def test_corpo_invalido_da_422_sem_ecoar(amb, corpo):
    resposta = amb.cliente.post("/api/auth/login", json=corpo)

    assert resposta.status_code == 422
    assert SENHA not in resposta.text
    assert "admin" not in resposta.text


def test_login_sem_autenticacao_configurada_da_503(amb):
    amb.config = configuracao(auth_segredo=None)

    assert _login(amb).json()["codigo"] == "nao_configurado"
    assert _login(amb).status_code == 503


def test_senha_e_token_nunca_vao_para_o_log(amb, caplog):
    caplog.set_level(logging.DEBUG)

    _login(amb, senha="tentativa-errada-123")
    token = _login(amb).json()["access_token"]
    amb.cliente.get("/api/indicadores", headers={"Authorization": f"Bearer {token}"})

    assert "tentativa-errada-123" not in caplog.text
    assert SENHA not in caplog.text
    assert token not in caplog.text


# ------------------------------------------------------------- proteção
@pytest.mark.parametrize(("metodo", "caminho"), ROTAS_PROTEGIDAS)
def test_rotas_exigem_token(amb, metodo, caminho):
    resposta = getattr(amb.cliente, metodo)(caminho)

    assert resposta.status_code == 401
    assert resposta.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize(
    "autorizacao",
    [
        "Bearer token-falso",
        "Basic Z2VzdG9yOnNlbmhh",
        "Bearer ",
        "bearer v1.abc.def",
    ],
)
@pytest.mark.parametrize(("metodo", "caminho"), ROTAS_PROTEGIDAS)
def test_token_invalido_da_401(amb, metodo, caminho, autorizacao):
    resposta = getattr(amb.cliente, metodo)(caminho, headers={"Authorization": autorizacao})

    assert resposta.status_code == 401


def test_token_expirado_da_401(amb):
    velho = cabecalho(agora=AGORA - timedelta(hours=2))

    assert amb.cliente.get("/api/indicadores", headers=velho).status_code == 401


def test_token_assinado_com_outro_segredo_da_401(amb):
    falso = cabecalho(segredo="outro-segredo-" + "y" * 40)

    assert amb.cliente.get("/api/indicadores", headers=falso).status_code == 401


def test_rotas_protegidas_sem_autenticacao_configurada_dao_503(amb):
    amb.config = configuracao(auth_segredo=None)

    resposta = amb.cliente.get("/api/indicadores", headers=cabecalho())

    assert resposta.status_code == 503


def test_health_e_login_sao_publicos(amb):
    assert amb.cliente.get("/api/health").status_code == 200
    assert _login(amb).status_code == 200
