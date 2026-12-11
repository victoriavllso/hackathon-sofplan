"""Serviço do painel: escopo, classificação, isolamento de falhas, filtros e KPIs."""

import logging
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from apoio_monitor import (
    C_597670,
    C_912480,
    C_934512,
    C_953035,
    CARGA,
    RECORTE,
    REF,
    dados_painel,
)

from monitor.compartilhado.erros import DadosIndisponiveis, NaoEncontrado
from monitor.modulos.convenios.servico import (
    FiltroConvenios,
    Revisao,
    filtrar,
    montar_painel,
    obter_item,
)
from monitor.modulos.risco.servico import Cor


def _painel(**kw):
    return montar_painel(dados_painel(**kw), data_referencia=REF)


def test_classifica_e_ordena_por_risco():
    painel = _painel()

    assert [(i.registro.nr_convenio, i.avaliacao.cor, i.avaliacao.regra) for i in painel.itens] == [
        ("953035", Cor.VERMELHO, "R2"),
        ("597670", Cor.VERMELHO, "R3"),
        ("934512", Cor.AMARELO, "R5"),
        ("777777", Cor.INDETERMINADO, "ND"),
        ("912480", Cor.VERDE, "R6"),
    ]


def test_convenio_fora_do_escopo_nao_aparece():
    assert "100001" not in {i.registro.nr_convenio for i in _painel().itens}


def test_kpis_do_painel():
    painel = _painel()

    assert painel.resumo.qtd_vermelho == 2
    assert painel.resumo.qtd_amarelo == 1
    assert painel.resumo.qtd_verde == 1
    assert painel.resumo.qtd_indeterminado == 1
    assert painel.resumo.valor_sob_risco == Decimal("32890000.00")
    assert painel.resumo.antecedencia_media_dias == Decimal("131.0")
    assert painel.valor_global_total == Decimal("59355100.00")


def test_data_de_referencia_informada_e_usada():
    painel = montar_painel(dados_painel(), data_referencia=date(2026, 6, 1))

    assert painel.data_referencia == date(2026, 6, 1)
    assert painel.itens[0].avaliacao.data_referencia == date(2026, 6, 1)


def test_sem_data_de_referencia_usa_a_data_do_recorte():
    painel = montar_painel(dados_painel(), data_referencia=None)

    assert painel.data_referencia == RECORTE
    assert painel.data_recorte == RECORTE


def test_sem_carga_os_dados_estao_indisponiveis():
    with pytest.raises(DadosIndisponiveis):
        _painel(carga=None)


def test_carga_sem_convenios_gera_painel_vazio():
    painel = _painel(convenios=())

    assert painel.itens == ()
    assert painel.resumo.total == 0


def test_falha_num_convenio_nao_derruba_os_outros(monkeypatch, caplog):
    import monitor.modulos.convenios.painel as servico

    original = servico.classificar

    def classificar_com_falha(convenio, referencia):
        if convenio.nr_convenio == "597670":
            raise RuntimeError("dado corrompido com segredo-interno")
        return original(convenio, referencia)

    monkeypatch.setattr(servico, "classificar", classificar_com_falha)
    caplog.set_level(logging.DEBUG)

    painel = _painel()

    item = obter_item(painel, "597670")
    assert item.avaliacao.cor is Cor.INDETERMINADO
    assert item.avaliacao.valor_sob_risco is None
    assert len(painel.itens) == 5
    assert "segredo-interno" not in caplog.text
    assert "RuntimeError" in caplog.text


def test_objeto_e_sanitizado_antes_de_sair_do_servico():
    sujo = replace(C_912480, objeto="Obra de 123.456.789-09\x00 ok_____FULANO DE TAL")

    item = obter_item(_painel(convenios=(sujo,)), "912480")

    assert item.registro.objeto == "Obra de [removido] ok"


def test_acoes_sugeridas_vem_da_regra():
    painel = _painel()

    assert obter_item(painel, "953035").acoes == (
        "Solicitar ao concedente a prorrogação da vigência antes de 22/12/2026",
        "Cobrar do concedente a liberação do valor restante",
        "Organizar a documentação da prestação de contas",
    )
    assert obter_item(painel, "912480").acoes == ()


def test_revisao_mais_recente_vai_junto_do_item():
    revisao = Revisao("953035", "em_acao", "Pedido enviado", CARGA.carregado_em, "gestor.demo")

    item = obter_item(_painel(revisoes={"953035": revisao}), "953035")

    assert item.revisao == revisao


def test_item_inexistente_ou_fora_do_escopo_da_404():
    painel = _painel()

    for nr in ("000000", "100001"):
        with pytest.raises(NaoEncontrado):
            obter_item(painel, nr)


# -------------------------------------------------------------------- filtros
@pytest.mark.parametrize(
    ("filtro", "esperado"),
    [
        (FiltroConvenios(), ["953035", "597670", "934512", "777777", "912480"]),
        (FiltroConvenios(cores=frozenset({Cor.VERMELHO})), ["953035", "597670"]),
        (FiltroConvenios(cores=frozenset({Cor.AMARELO, Cor.VERDE})), ["934512", "912480"]),
        (FiltroConvenios(regra="R3"), ["597670"]),
        (FiltroConvenios(busca="educacao"), ["912480"]),
        (FiltroConvenios(busca="CIDADES"), ["953035", "597670"]),
        (FiltroConvenios(busca="953035"), ["953035"]),
        (FiltroConvenios(busca="' OR 1=1 --"), []),
        (FiltroConvenios(vence_em_ate_dias=150), ["953035", "597670"]),
        (FiltroConvenios(revisado=True), ["953035"]),
        (FiltroConvenios(revisado=False), ["597670", "934512", "777777", "912480"]),
    ],
)
def test_filtros(filtro, esperado):
    revisao = Revisao("953035", "revisado", None, CARGA.carregado_em, "gestor.demo")
    painel = _painel(revisoes={"953035": revisao})

    assert [i.registro.nr_convenio for i in filtrar(painel.itens, filtro)] == esperado


def test_painel_usa_somente_dados_da_entrada():
    dados = dados_painel(convenios=(C_953035, C_597670, C_934512))

    assert {i.registro.nr_convenio for i in montar_painel(dados, data_referencia=REF).itens} == {
        "953035",
        "597670",
        "934512",
    }
