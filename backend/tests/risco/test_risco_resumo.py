"""KPIs do painel, valor sob risco, ordenação e escopo da tela."""

from datetime import date, timedelta
from decimal import Decimal

from monitor.modulos.risco.servico import (
    Cor,
    classificar,
    em_escopo,
    ordenar,
    resumir,
)

REF = date(2026, 12, 11)


def _carteira(fabricar):
    """2 vermelhos, 1 amarelo, 3 verdes e 1 indeterminado, com saldos conhecidos."""
    convenios = [
        # vermelho R1: saldo 400.000,00
        fabricar(nr_convenio="V1", situacao="INADIMPLENTE"),
        # vermelho R2: vence em 22 dias, liberado 72% -> saldo 280.000,00
        fabricar(nr_convenio="V2", dias=22, decorrido=100, pct="0.72"),
        # amarelo R4: vence em 100 dias, liberado 30% -> saldo 700.000,00
        fabricar(nr_convenio="A1", dias=100, decorrido=100, pct="0.30"),
        fabricar(nr_convenio="G1"),
        fabricar(nr_convenio="G2", pct="0.90"),
        fabricar(nr_convenio="G3", pct="0.50"),
        # indeterminado: sem fim de vigência
        fabricar(nr_convenio="I1", fim_vigencia=None),
    ]
    return [classificar(c, REF) for c in convenios]


def test_valor_sob_risco_soma_so_vermelhos_e_amarelos(fabricar):
    resumo = resumir(_carteira(fabricar))

    assert resumo.valor_sob_risco == Decimal("1380000.00")
    assert isinstance(resumo.valor_sob_risco, Decimal)


def test_contagens_por_cor_incluem_indeterminado_a_parte(fabricar):
    resumo = resumir(_carteira(fabricar))

    assert resumo.qtd_vermelho == 2
    assert resumo.qtd_amarelo == 1
    assert resumo.qtd_verde == 3
    assert resumo.qtd_indeterminado == 1
    assert resumo.total == 7


def test_antecedencia_media_usa_so_risco_com_vigencia_em_curso(fabricar):
    # vermelhos: V1 com 172 dias e V2 com 22; amarelo A1 com 100 -> média 98,0
    resumo = resumir(_carteira(fabricar))

    assert resumo.antecedencia_media_dias == Decimal("98.0")


def test_antecedencia_ignora_vencidos(fabricar):
    avaliacoes = [
        classificar(fabricar(nr_convenio="X", dias=-10), REF),  # amarelo, já vencido
        classificar(fabricar(nr_convenio="Y", dias=30, decorrido=100, pct="0.1"), REF),
    ]

    assert resumir(avaliacoes).antecedencia_media_dias == Decimal("30.0")


def test_sem_nada_em_risco_valor_zero_e_antecedencia_nula(fabricar):
    resumo = resumir([classificar(fabricar(nr_convenio="G"), REF)])

    assert resumo.valor_sob_risco == Decimal(0)
    assert resumo.antecedencia_media_dias is None
    assert resumo.qtd_verde == 1


def test_carteira_vazia_nao_quebra():
    resumo = resumir([])

    assert resumo.total == 0
    assert resumo.valor_sob_risco == Decimal(0)
    assert resumo.antecedencia_media_dias is None


def test_risco_sem_saldo_calculavel_e_contado_a_parte(fabricar):
    avaliacoes = [
        classificar(
            fabricar(
                nr_convenio="S",
                situacao="INADIMPLENTE",
                valor_global=Decimal("10.00"),
                valor_liberado=Decimal("20.00"),
            ),
            REF,
        ),
        classificar(fabricar(nr_convenio="T", situacao="INADIMPLENTE"), REF),
    ]

    resumo = resumir(avaliacoes)

    assert resumo.qtd_vermelho == 2
    assert resumo.qtd_sem_saldo == 1
    assert resumo.valor_sob_risco == Decimal("400000.00")


def test_valor_sob_risco_nao_depende_da_ordem_nem_repete_convenio(fabricar):
    avaliacoes = _carteira(fabricar)

    assert resumir(avaliacoes).valor_sob_risco == resumir(reversed(avaliacoes)).valor_sob_risco


# --------------------------------------------------------------- ordenação
def test_ordenar_vermelho_amarelo_indeterminado_verde_e_menos_dias_primeiro(fabricar):
    ordenadas = ordenar(_carteira(fabricar))

    assert [a.nr_convenio for a in ordenadas] == ["V2", "V1", "A1", "I1", "G1", "G2", "G3"]
    assert [a.cor for a in ordenadas][:2] == [Cor.VERMELHO, Cor.VERMELHO]


def test_ordenar_e_estavel_para_o_mesmo_prazo(fabricar):
    avaliacoes = [
        classificar(fabricar(nr_convenio="B"), REF),
        classificar(fabricar(nr_convenio="A"), REF),
    ]

    assert [a.nr_convenio for a in ordenar(avaliacoes)] == ["A", "B"]


# ------------------------------------------------------------------ escopo
def test_escopo_inclui_vigentes(fabricar):
    assert em_escopo(fabricar(dias=0), REF)
    assert em_escopo(fabricar(dias=500), REF)


def test_escopo_inclui_vencido_com_situacao_critica_de_qualquer_data(fabricar):
    assert em_escopo(fabricar(dias=-400, situacao="AGUARDANDO PRESTAÇÃO DE CONTAS"), REF)


def test_escopo_inclui_vencidos_nos_ultimos_60_dias(fabricar):
    assert em_escopo(fabricar(dias=-60), REF)
    assert not em_escopo(fabricar(dias=-61), REF)


def test_escopo_mantem_convenio_sem_fim_de_vigencia_para_nao_esconder_o_problema(fabricar):
    assert em_escopo(fabricar(fim_vigencia=None), REF)


def test_escopo_usa_a_data_de_referencia_recebida(fabricar):
    convenio = fabricar(dias=-61)

    assert em_escopo(convenio, REF - timedelta(days=10))
