"""Mensagem enviada ao LLM: idêntica aos casos da spec e só com a lista branca."""

import json
from dataclasses import replace
from pathlib import Path

import pytest
from apoio_monitor import C_912480, RECORTE, REF, dados_painel

from monitor.modulos.assistente.contexto import (
    entrada_log,
    formatar_real,
    mensagem_nota,
    template_nota,
)
from monitor.modulos.convenios.servico import montar_painel, obter_item

CASOS = Path(__file__).parents[3] / "docs" / "specs" / "assistente-ia" / "casos-avaliacao.json"


def _caso(identificador: str) -> str:
    casos = json.loads(CASOS.read_text(encoding="utf-8"))
    return next(c["mensagem"] for c in casos if c["id"] == identificador)


def _item(nr: str, **dados):
    return obter_item(montar_painel(dados_painel(**dados), data_referencia=REF), nr)


@pytest.mark.parametrize(
    ("caso", "nr"),
    [("B01", "953035"), ("B02", "597670"), ("B03", "912480")],
)
def test_mensagem_e_identica_ao_caso_da_spec(caso, nr):
    mensagem = mensagem_nota(_item(nr), data_referencia=REF, data_recorte=RECORTE)

    assert mensagem.splitlines() == _caso(caso).splitlines()


def test_objeto_com_sublinhados_e_cortado_e_limitado_a_200():
    item = _item(
        "912480",
        convenios=(replace(C_912480, objeto="Obra boa_____NOME DE PESSOA"),),
    )
    longo = _item("912480", convenios=(replace(C_912480, objeto="y" * 900),))

    assert "[Nº 912480] Obra boa\n" in mensagem_nota(
        item, data_referencia=REF, data_recorte=RECORTE
    )
    primeira = mensagem_nota(longo, data_referencia=REF, data_recorte=RECORTE).splitlines()[2]
    assert primeira == "[Nº 912480] " + "y" * 200


def test_so_campos_da_lista_branca_entram_na_mensagem():
    mensagem = mensagem_nota(_item("953035"), data_referencia=REF, data_recorte=RECORTE)

    for proibido in ("82892282", "cnpj", "processo", "CONVENIO", "contrapartida"):
        assert proibido not in mensagem


def test_convenio_indeterminado_omite_linhas_sem_dado():
    mensagem = mensagem_nota(_item("777777"), data_referencia=REF, data_recorte=RECORTE)

    assert "Risco: Dados insuficientes (" in mensagem
    assert "Falta liberar" not in mensagem
    assert "None" not in mensagem


def test_formatar_real():
    from decimal import Decimal

    assert formatar_real(Decimal("805000.00")) == "R$ 805.000,00"
    assert formatar_real(Decimal("1234567.89")) == "R$ 1.234.567,89"
    assert formatar_real(Decimal("0")) == "R$ 0,00"
    assert formatar_real(Decimal("12.5")) == "R$ 12,50"


def test_template_da_nota_usa_so_numeros_do_contexto():
    texto = template_nota(_item("953035"))

    assert texto == (
        "[Nº 953035] está Crítico: vence em até 60 dias com menos de 80% liberado. "
        "Falta liberar R$ 805.000,00; vigência até 22/12/2026 (vence em 11 dias).\n"
        "Ações:\n"
        "- Solicitar ao concedente a prorrogação da vigência antes de 22/12/2026\n"
        "- Cobrar do concedente a liberação do valor restante\n"
        "- Organizar a documentação da prestação de contas"
    )


def test_template_sem_acoes_e_sem_valores():
    assert template_nota(_item("912480")).endswith(
        "Ações:\n- Sem ação urgente; acompanhar no próximo recorte."
    )
    indeterminado = template_nota(_item("777777"))
    assert "Falta liberar" not in indeterminado
    assert "None" not in indeterminado


def test_entrada_do_log_nao_tem_objeto_nem_identificadores_pessoais():
    entrada = entrada_log(_item("934512"), data_referencia=REF, data_recorte=RECORTE)

    texto = json.dumps(entrada, ensure_ascii=False)
    assert "MARIA" not in texto
    assert "objeto" not in entrada
    assert entrada["nr_convenio"] == "934512"
    assert entrada["versao_prompt"] == "p3"
    assert entrada["cor"] == "AMARELO"
