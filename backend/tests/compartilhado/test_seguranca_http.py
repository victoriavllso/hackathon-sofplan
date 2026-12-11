"""Middleware de segurança e tratamento central de erros, num app mínimo de teste."""

import logging

import pytest
from fastapi import APIRouter, FastAPI, Query
from fastapi.testclient import TestClient
from pydantic import BaseModel, ConfigDict

from monitor.compartilhado.api import instalar_tratamento_de_erros
from monitor.compartilhado.erros import (
    DadosIndisponiveis,
    NaoAutenticado,
    NaoEncontrado,
    SemPermissao,
)
from monitor.compartilhado.seguranca import LIMITE_CORPO_BYTES, MiddlewareSeguranca


class Corpo(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nome: str


def _app() -> FastAPI:
    app = FastAPI()
    app.add_middleware(MiddlewareSeguranca)
    instalar_tratamento_de_erros(app)
    rota = APIRouter()

    @rota.get("/numero")
    def numero(n: int = Query(...)) -> dict[str, int]:
        return {"n": n}

    @rota.post("/eco")
    def eco(corpo: Corpo) -> dict[str, str]:
        return {"nome": corpo.nome}

    @rota.post("/vazio")
    def vazio() -> dict[str, bool]:
        return {"ok": True}

    @rota.get("/explode")
    def explode() -> None:
        raise RuntimeError("falha com senha-secreta-123 em postgresql://u:p@host")

    @rota.get("/nao-encontrado")
    def nao_encontrado() -> None:
        raise NaoEncontrado()

    @rota.get("/sem-login")
    def sem_login() -> None:
        raise NaoAutenticado()

    @rota.get("/proibido")
    def proibido() -> None:
        raise SemPermissao()

    @rota.get("/indisponivel")
    def indisponivel() -> None:
        raise DadosIndisponiveis()

    app.include_router(rota)
    return app


@pytest.fixture
def cliente() -> TestClient:
    return TestClient(_app(), raise_server_exceptions=False)


# ------------------------------------------------------------------ cabeçalhos
def test_resposta_leva_cabecalhos_de_seguranca(cliente):
    resposta = cliente.get("/numero", params={"n": 1})

    assert resposta.headers["x-content-type-options"] == "nosniff"
    assert resposta.headers["cache-control"] == "no-store"
    assert resposta.headers["x-frame-options"] == "DENY"
    assert resposta.headers["referrer-policy"] == "no-referrer"


def test_cabecalhos_tambem_vao_nas_respostas_de_erro(cliente):
    resposta = cliente.get("/explode")

    assert resposta.status_code == 500
    assert resposta.headers["x-content-type-options"] == "nosniff"


# ------------------------------------------------------------------ corpo
def test_corpo_json_pequeno_passa(cliente):
    assert cliente.post("/eco", json={"nome": "ok"}).json() == {"nome": "ok"}


def test_corpo_acima_do_limite_da_413(cliente):
    resposta = cliente.post("/eco", json={"nome": "x" * (LIMITE_CORPO_BYTES + 1)})

    assert resposta.status_code == 413
    assert resposta.json()["codigo"] == "corpo_grande_demais"


def test_content_length_mentiroso_ou_invalido_da_400(cliente):
    resposta = cliente.post(
        "/eco",
        content=b'{"nome":"a"}',
        headers={"content-type": "application/json", "content-length": "abc"},
    )

    assert resposta.status_code == 400


def test_corpo_que_nao_e_json_da_415(cliente):
    resposta = cliente.post("/eco", content="nome=x", headers={"content-type": "text/plain"})

    assert resposta.status_code == 415
    assert resposta.json()["codigo"] == "tipo_de_conteudo_nao_suportado"


def test_form_urlencoded_tambem_e_recusado(cliente):
    resposta = cliente.post("/eco", data={"nome": "x"})

    assert resposta.status_code == 415


def test_envio_em_pedacos_sem_tamanho_da_411(cliente):
    def pedacos():
        yield b'{"nome":'
        yield b'"x"}'

    resposta = cliente.post("/eco", content=pedacos(), headers={"content-type": "application/json"})

    assert resposta.status_code == 411


def test_post_sem_corpo_nao_exige_content_type(cliente):
    assert cliente.post("/vazio").status_code == 200


def test_get_com_content_type_estranho_nao_e_barrado(cliente):
    assert (
        cliente.get("/numero", params={"n": 2}, headers={"content-type": "text/plain"}).status_code
        == 200
    )


# --------------------------------------------------------------- erros
def test_excecao_inesperada_vira_500_generico_sem_detalhes(cliente, caplog):
    caplog.set_level(logging.DEBUG)

    resposta = cliente.get("/explode")

    assert resposta.status_code == 500
    assert resposta.json() == {
        "detail": "Erro interno. Tente novamente em instantes.",
        "codigo": "erro_interno",
    }
    assert "senha-secreta-123" not in resposta.text
    assert "postgresql" not in resposta.text
    assert "Traceback" not in resposta.text
    # o log guarda só o tipo da exceção, nunca a mensagem (que pode ter segredo)
    assert "senha-secreta-123" not in caplog.text
    assert "RuntimeError" in caplog.text


def test_validacao_422_nao_ecoa_o_valor_enviado(cliente):
    resposta = cliente.get("/numero", params={"n": "abc-valor-sensivel"})

    assert resposta.status_code == 422
    corpo = resposta.json()
    assert corpo["codigo"] == "validacao"
    assert "abc-valor-sensivel" not in resposta.text
    assert corpo["erros"][0]["campo"] == "query.n"
    assert set(corpo["erros"][0]) == {"campo", "mensagem"}


def test_campo_inesperado_no_corpo_e_recusado_e_nao_ecoado(cliente):
    resposta = cliente.post("/eco", json={"nome": "a", "perfil": "admin-secreto"})

    assert resposta.status_code == 422
    assert "admin-secreto" not in resposta.text


def test_json_malformado_da_422_sem_ecoar(cliente):
    resposta = cliente.post(
        "/eco",
        content='{"nome": "x", "token": "abc-xyz"',
        headers={"content-type": "application/json"},
    )

    assert resposta.status_code == 422
    assert "abc-xyz" not in resposta.text


@pytest.mark.parametrize(
    ("caminho", "status", "codigo"),
    [
        ("/nao-encontrado", 404, "nao_encontrado"),
        ("/sem-login", 401, "nao_autenticado"),
        ("/proibido", 403, "sem_permissao"),
        ("/indisponivel", 503, "dados_indisponiveis"),
        ("/rota-que-nao-existe", 404, "nao_encontrado"),
    ],
)
def test_erros_de_aplicacao_tem_formato_unico(cliente, caminho, status, codigo):
    resposta = cliente.get(caminho)

    assert resposta.status_code == status
    corpo = resposta.json()
    assert set(corpo) == {"detail", "codigo"}
    assert corpo["codigo"] == codigo
    assert isinstance(corpo["detail"], str)


def test_401_pede_autenticacao_bearer(cliente):
    assert cliente.get("/sem-login").headers["www-authenticate"] == "Bearer"


def test_metodo_nao_permitido_tem_formato_unico(cliente):
    resposta = cliente.delete("/numero")

    assert resposta.status_code == 405
    assert resposta.json()["codigo"] == "metodo_nao_permitido"


# ----------------------------------------------------------------- CORS
def test_cors_fica_fechado_sem_cabecalhos_de_liberacao(cliente):
    preflight = cliente.options(
        "/eco",
        headers={"Origin": "https://site-qualquer.com", "Access-Control-Request-Method": "POST"},
    )
    simples = cliente.get(
        "/numero", params={"n": 1}, headers={"Origin": "https://site-qualquer.com"}
    )

    for resposta in (preflight, simples):
        assert "access-control-allow-origin" not in resposta.headers
        assert "access-control-allow-credentials" not in resposta.headers
