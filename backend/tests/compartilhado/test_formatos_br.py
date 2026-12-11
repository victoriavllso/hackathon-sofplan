"""Conversão de números e datas no formato brasileiro, sem float e sem adivinhação."""

from datetime import date
from decimal import Decimal

import pytest

from monitor.compartilhado.formatos_br import parse_data_br, parse_decimal_br
from monitor.compartilhado.texto import normalizar_texto


# ------------------------------------------------------------------ decimal
@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("1.234,56", Decimal("1234.56")),
        ("1.234.567,89", Decimal("1234567.89")),
        ("1234,5", Decimal("1234.50")),
        ("1234", Decimal("1234.00")),
        ("0,00", Decimal("0.00")),
        ("0,5", Decimal("0.50")),
        ("12,340", Decimal("12.34")),
        ("-10,00", Decimal("-10.00")),
        ("  805.000,00  ", Decimal("805000.00")),
    ],
)
def test_decimal_br_validos(texto, esperado):
    resultado = parse_decimal_br(texto)

    assert resultado == esperado
    assert isinstance(resultado, Decimal)
    assert resultado.as_tuple().exponent == -2


@pytest.mark.parametrize("texto", [None, "", "   "])
def test_decimal_br_vazio_vira_none(texto):
    assert parse_decimal_br(texto) is None


@pytest.mark.parametrize(
    "texto",
    [
        "abc",
        "1,2,3",
        "1.2.3,4",
        "12.34",  # decimal com ponto (formato inglês) não é aceito
        "1234.56",
        "12,345",  # mais de 2 casas
        "1e5",
        "NaN",
        "Infinity",
        "R$ 10,00",
        "10,00;20,00",
        "--5,00",
        "999.999.999.999.999,99",  # acima do limite de NUMERIC(16,2)
    ],
)
def test_decimal_br_invalidos_levantam_erro_sem_ecoar_o_valor(texto):
    with pytest.raises(ValueError) as erro:
        parse_decimal_br(texto)

    assert texto.strip() not in str(erro.value)


# --------------------------------------------------------------------- data
def test_data_br_valida():
    assert parse_data_br("11/12/2026") == date(2026, 12, 11)
    assert parse_data_br(" 29/02/2028 ") == date(2028, 2, 29)


@pytest.mark.parametrize("texto", [None, "", "  "])
def test_data_br_vazia_vira_none(texto):
    assert parse_data_br(texto) is None


@pytest.mark.parametrize(
    "texto",
    [
        "31/02/2026",
        "29/02/2027",
        "00/00/0000",
        "32/01/2026",
        "01/13/2026",
        "2026-12-11",  # ISO não é o formato da fonte
        "1/1/2026",
        "11/12/26",
        "11/12/2026 10:00",
        "01/01/1900",  # fora da faixa plausível
        "01/01/2500",
        "abc",
    ],
)
def test_data_br_invalidas_levantam_erro(texto):
    with pytest.raises(ValueError):
        parse_data_br(texto)


# -------------------------------------------------------------------- texto
def test_normalizar_texto_ignora_acento_caixa_e_espacos():
    assert normalizar_texto("  Situação   Convênio ") == "SITUACAO CONVENIO"
    assert normalizar_texto("\ufeffNÚMERO CONVÊNIO") == "NUMERO CONVENIO"
    assert normalizar_texto(None) == ""
