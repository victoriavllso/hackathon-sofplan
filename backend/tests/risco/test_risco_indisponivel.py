"""Avaliação de reserva, usada quando um convênio não pôde ser avaliado."""

from datetime import date
from decimal import Decimal

from monitor.modulos.risco.servico import Cor, avaliacao_indisponivel, ordenar, resumir

REF = date(2026, 12, 11)


def test_avaliacao_indisponivel_nunca_vira_verde_e_nao_conta_valor():
    avaliacao = avaliacao_indisponivel("953035", REF)

    assert avaliacao.cor is Cor.INDETERMINADO
    assert avaliacao.regra == "ND"
    assert avaliacao.nr_convenio == "953035"
    assert avaliacao.data_referencia == REF
    assert avaliacao.valor_sob_risco is None
    assert avaliacao.dias_para_vencer is None
    assert avaliacao.motivo


def test_avaliacao_indisponivel_entra_no_resumo_como_indeterminada():
    resumo = resumir([avaliacao_indisponivel("1", REF)])

    assert resumo.qtd_indeterminado == 1
    assert resumo.valor_sob_risco == Decimal(0)


def test_avaliacao_indisponivel_pode_ser_ordenada():
    assert [a.nr_convenio for a in ordenar([avaliacao_indisponivel("2", REF)])] == ["2"]
