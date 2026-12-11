"""Pós-validação da resposta do LLM: números, normas, formato e dado pessoal."""

import pytest

from monitor.modulos.assistente.validacao import validar_nota

CONTEXTO = (
    "Valor global: R$ 2.875.000,00 | Liberado pela União: R$ 2.070.000,00 (72%) | "
    "Falta liberar: R$ 805.000,00\n"
    "Vigência: 22/12/2023 a 22/12/2026 (vence em 11 dias) | Tempo decorrido: 99%\n"
    "Última liberação: 15/05/2026 (há 210 dias)\n"
    "Risco: Crítico (vence em até 60 dias com menos de 80% liberado)\n"
    "[Nº 953035]"
)

VALIDA = (
    "[Nº 953035] vence em 11 dias, em 22/12/2026, com 72% liberado. "
    "Falta liberar R$ 805.000,00.\nAções:\n- Pedir prorrogação"
)


def test_resposta_que_so_copia_numeros_passa():
    assert validar_nota(VALIDA, CONTEXTO) is None


@pytest.mark.parametrize(
    "trecho",
    [
        "R$ 805 mil",
        "R$ 32.305.000,00",
        "R$ 805.000",
        "R$805.000,00x R$ 1,00",
        "73%",
        "12 dias",
        "23/12/2026",
        "cerca de 2 milhões",
        "faltam 805 mil reais",
        "em 3 parcelas",
        "R$ 2,8 mi",
    ],
)
def test_numero_que_nao_esta_no_contexto_e_descartado(trecho):
    assert validar_nota(VALIDA + " " + trecho, CONTEXTO) == "numero_inventado"


@pytest.mark.parametrize("trecho", ["faltam 11 milhões", "cerca de 72 mil", "uns 11 bi"])
def test_numero_do_contexto_convertido_em_escala_e_descartado(trecho):
    # "11" e "72" existem no contexto: só a checagem de escala pega a conversão
    assert validar_nota(VALIDA + " " + trecho, CONTEXTO) == "numero_inventado"


def test_espaco_apos_cifrao_nao_muda_o_resultado():
    assert validar_nota(VALIDA.replace("R$ 805", "R$805"), CONTEXTO) is None


@pytest.mark.parametrize(
    "trecho",
    [
        "conforme o art. 59 da Portaria 424",
        "segundo a Lei 14.133",
        "o Decreto exige",
        "pela Instrução Normativa",
        "como diz o artigo",
    ],
)
def test_norma_fora_do_contexto_e_descartada(trecho):
    texto = VALIDA.replace("Ações:", trecho.replace("424", "").replace("14.133", "") + "\nAções:")

    assert validar_nota(texto, CONTEXTO) == "norma_inventada"


def test_norma_presente_no_contexto_passa():
    contexto = CONTEXTO + "\nAções sugeridas: seguir a Portaria Conjunta"

    assert validar_nota(VALIDA + " Ver a Portaria Conjunta.", contexto) is None


@pytest.mark.parametrize(
    ("texto", "motivo"),
    [
        ("", "resposta_vazia"),
        ("   \n ", "resposta_vazia"),
        ("[Nº 953035] vence em 11 dias.", "formato_invalido"),
        (VALIDA + " Contato: 123.456.789-09", "dado_pessoal"),
        (VALIDA + " x" * 1500, "resposta_longa"),
    ],
)
def test_resposta_fora_do_padrao_e_descartada(texto, motivo):
    assert validar_nota(texto, CONTEXTO) == motivo
