"""Token assinado do login mockado: emissão, validação e adulteração."""

import base64
import json
from datetime import UTC, datetime, timedelta

import pytest

from monitor.modulos.acesso.servico import (
    TokenInvalido,
    Usuario,
    emitir_token,
    validar_token,
)

SEGREDO = "s" * 40
AGORA = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)
USUARIO = Usuario(login="gestor.demo", perfil="gestor", cod_siafi_ente="8105")


def _token(**kw):
    parametros = {"segredo": SEGREDO, "agora": AGORA, "validade": timedelta(minutes=60)}
    parametros.update(kw)
    return emitir_token(USUARIO, **parametros)[0]


def _b64(dados: dict) -> str:
    return base64.urlsafe_b64encode(json.dumps(dados).encode()).rstrip(b"=").decode()


def test_token_valido_devolve_o_usuario():
    assert validar_token(_token(), segredo=SEGREDO, agora=AGORA) == USUARIO


def test_emissao_devolve_a_expiracao():
    _, expira = emitir_token(USUARIO, segredo=SEGREDO, agora=AGORA, validade=timedelta(minutes=60))

    assert expira == AGORA + timedelta(minutes=60)


def test_token_expirado_e_recusado():
    with pytest.raises(TokenInvalido):
        validar_token(_token(), segredo=SEGREDO, agora=AGORA + timedelta(minutes=60))


def test_token_emitido_no_futuro_e_recusado():
    with pytest.raises(TokenInvalido):
        validar_token(_token(agora=AGORA + timedelta(hours=2)), segredo=SEGREDO, agora=AGORA)


def test_assinatura_com_outro_segredo_e_recusada():
    with pytest.raises(TokenInvalido):
        validar_token(_token(segredo="o" * 40), segredo=SEGREDO, agora=AGORA)


def test_payload_adulterado_e_recusado():
    versao, _, assinatura = _token().split(".")
    falso = _b64(
        {"sub": "gestor.demo", "perfil": "admin", "ente": "8105", "iat": 1, "exp": 9999999999}
    )

    with pytest.raises(TokenInvalido):
        validar_token(f"{versao}.{falso}.{assinatura}", segredo=SEGREDO, agora=AGORA)


@pytest.mark.parametrize(
    "token",
    [
        "",
        "abc",
        "v1.abc",
        "v2.abc.def",
        "v1.abc.def.ghi",
        "v1.!!!.???",
        "v1." + "a" * 2000 + ".b",
        "v1.ção.x",
    ],
)
def test_token_malformado_e_recusado(token):
    with pytest.raises(TokenInvalido):
        validar_token(token, segredo=SEGREDO, agora=AGORA)


def test_validade_acima_do_maximo_e_recusada():
    with pytest.raises(TokenInvalido):
        validar_token(_token(validade=timedelta(days=30)), segredo=SEGREDO, agora=AGORA)


def test_token_nao_carrega_segredo_nem_senha():
    payload = _token().split(".")[1]
    conteudo = base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)).decode()

    assert set(json.loads(conteudo)) == {"sub", "perfil", "ente", "iat", "exp"}
    assert SEGREDO not in conteudo


def test_perfil_desconhecido_nao_pode_ser_emitido():
    with pytest.raises(ValueError):
        Usuario(login="x.y", perfil="root", cod_siafi_ente="8105")
