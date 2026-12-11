"""Mascaramento de CPF em texto livre (objeto do convênio, observação da revisão)."""

import re

import pytest

from monitor.compartilhado.texto import SUBSTITUTO_CPF, mascarar_cpf

CPF = re.compile(r"\d{3}\.?\d{3}\.?\d{3}-?\d{2}")


@pytest.mark.parametrize(
    "texto",
    [
        "Contato 123.456.789-09 hoje",
        "Contato 12345678909 hoje",
        "Contato 123456789-09 hoje",
        "Contato ***.456.789-** hoje",
        "Contato ***456789-** hoje",
    ],
)
def test_cpf_em_qualquer_formato_e_removido(texto):
    resultado = mascarar_cpf(texto)

    assert SUBSTITUTO_CPF in resultado
    assert not CPF.search(resultado)
    assert "***" not in resultado
    assert resultado.startswith("Contato")
    assert resultado.endswith("hoje")


def test_texto_sem_cpf_nao_muda():
    texto = "Pavimentação, convênio 953035, R$ 2.875.000,00 em 22/12/2026"

    assert mascarar_cpf(texto) == texto


def test_varios_cpfs_no_mesmo_texto():
    resultado = mascarar_cpf("A 111.222.333-44 e B 55566677788")

    assert resultado == f"A {SUBSTITUTO_CPF} e B {SUBSTITUTO_CPF}"


def test_numero_maior_que_cpf_nao_e_cortado_ao_meio():
    texto = "Processo 123456789012345"

    assert mascarar_cpf(texto) == texto
