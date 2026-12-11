"""Dados ausentes, valores inconsistentes, Decimal e pureza das regras.

Princípio: ausência de evidência não é evidência de ausência de risco. Se uma
regra não pode ser verificada e nenhuma outra dispara, o resultado é
INDETERMINADO, nunca VERDE.
"""

import inspect
from dataclasses import FrozenInstanceError, replace
from datetime import date, datetime
from decimal import Decimal

import pytest

import monitor.modulos.risco.regras as modulo_regras
from monitor.modulos.risco.servico import ConvenioRisco, Cor, classificar

REF = date(2026, 12, 11)


# ------------------------------------------------------------ dados ausentes
def test_sem_fim_de_vigencia_nao_vira_verde(fabricar):
    avaliacao = classificar(fabricar(fim_vigencia=None), REF)

    assert (avaliacao.cor, avaliacao.regra) == (Cor.INDETERMINADO, "ND")
    assert avaliacao.dias_para_vencer is None
    assert avaliacao.valor_sob_risco is None
    assert avaliacao.ressalvas
    assert "R2" in avaliacao.motivo


def test_situacao_critica_vale_mesmo_sem_as_datas(fabricar):
    avaliacao = classificar(fabricar(situacao="INADIMPLENTE", fim_vigencia=None), REF)

    assert (avaliacao.cor, avaliacao.regra) == (Cor.VERMELHO, "R1")


def test_situacao_ausente_nao_vira_verde(fabricar):
    for situacao in (None, "", "   "):
        avaliacao = classificar(fabricar(situacao=situacao), REF)
        assert avaliacao.cor == Cor.INDETERMINADO


def test_liberado_sem_data_da_ultima_liberacao_nao_vira_verde(fabricar):
    avaliacao = classificar(fabricar(sem_lib=None), REF)

    assert avaliacao.cor == Cor.INDETERMINADO
    assert any(item.startswith("R3") for item in avaliacao.ressalvas)


def test_regra_amarela_registra_que_uma_regra_vermelha_nao_pode_ser_verificada(fabricar):
    avaliacao = classificar(fabricar(dias=120, decorrido=40, pct="0.49", sem_lib=None), REF)

    assert (avaliacao.cor, avaliacao.regra) == (Cor.AMARELO, "R4")
    assert any(item.startswith("R3") for item in avaliacao.ressalvas)


def test_data_da_ultima_liberacao_no_futuro_e_inconsistente(fabricar):
    avaliacao = classificar(fabricar(data_ultima_liberacao=date(2027, 1, 1)), REF)

    assert avaliacao.cor == Cor.INDETERMINADO
    assert avaliacao.dias_sem_liberacao is None


def test_sem_inicio_de_vigencia_nao_calcula_pct_tempo(fabricar):
    avaliacao = classificar(fabricar(inicio_vigencia=None), REF)

    assert avaliacao.pct_tempo is None
    assert avaliacao.cor == Cor.INDETERMINADO


# ------------------------------------------------------ valores inconsistentes
def test_fim_antes_do_inicio_e_indeterminado(fabricar):
    avaliacao = classificar(
        fabricar(inicio_vigencia=date(2027, 1, 1), fim_vigencia=date(2026, 1, 1)), REF
    )

    assert avaliacao.cor == Cor.INDETERMINADO
    assert avaliacao.dias_para_vencer is None


def test_valor_global_zero_nao_inventa_percentual(fabricar):
    avaliacao = classificar(fabricar(valor_global=Decimal("0"), valor_liberado=Decimal("0")), REF)

    assert avaliacao.pct_liberado is None
    assert avaliacao.cor == Cor.INDETERMINADO


@pytest.mark.parametrize(
    ("global_", "liberado"),
    [
        (Decimal("-1.00"), Decimal("0.00")),
        (Decimal("100.00"), Decimal("-0.01")),
        (Decimal("100.00"), Decimal("100.01")),
    ],
    ids=["global negativo", "liberado negativo", "liberado maior que o global"],
)
def test_valores_negativos_ou_incoerentes_nao_geram_saldo(fabricar, global_, liberado):
    avaliacao = classificar(fabricar(valor_global=global_, valor_liberado=liberado), REF)

    assert avaliacao.cor == Cor.INDETERMINADO
    assert avaliacao.saldo_a_liberar is None
    assert avaliacao.pct_liberado is None


def test_valores_sem_valor_financeiro_nao_quebram(fabricar):
    avaliacao = classificar(fabricar(valor_global=None, valor_liberado=None), REF)

    assert avaliacao.cor == Cor.INDETERMINADO


def test_situacao_critica_com_valores_incoerentes_e_vermelha_sem_valor_sob_risco(fabricar):
    avaliacao = classificar(
        fabricar(
            situacao="INADIMPLENTE",
            valor_global=Decimal("10.00"),
            valor_liberado=Decimal("20.00"),
        ),
        REF,
    )

    assert avaliacao.cor == Cor.VERMELHO
    assert avaliacao.saldo_a_liberar is None
    assert avaliacao.valor_sob_risco is None


# ----------------------------------------------------------------- Decimal
def test_saldo_e_exato_sem_ponto_flutuante(fabricar):
    avaliacao = classificar(
        fabricar(valor_global=Decimal("1000000.10"), valor_liberado=Decimal("333333.33")),
        REF,
    )

    assert avaliacao.saldo_a_liberar == Decimal("666666.77")
    assert isinstance(avaliacao.saldo_a_liberar, Decimal)


def test_valor_monetario_em_float_e_rejeitado(fabricar):
    with pytest.raises(TypeError):
        fabricar(valor_global=1000.5)


def test_valor_monetario_nao_finito_e_rejeitado(fabricar):
    with pytest.raises(ValueError):
        fabricar(valor_global=Decimal("NaN"))


def test_data_com_hora_e_rejeitada(fabricar):
    with pytest.raises(TypeError):
        fabricar(fim_vigencia=datetime(2027, 1, 1, 10, 0))


def test_data_de_referencia_com_hora_e_rejeitada(fabricar):
    with pytest.raises(TypeError):
        classificar(fabricar(), datetime(2026, 12, 11, 10, 0))  # type: ignore[arg-type]


def test_numero_do_convenio_vazio_e_rejeitado(fabricar):
    with pytest.raises(ValueError):
        fabricar(nr_convenio="  ")


# ------------------------------------------------- data de referência variável
def test_mesmo_convenio_muda_de_cor_conforme_a_data_de_referencia(fabricar):
    convenio = ConvenioRisco(
        nr_convenio="777",
        situacao="EM EXECUÇÃO",
        valor_global=Decimal("1000000.00"),
        valor_liberado=Decimal("300000.00"),
        inicio_vigencia=date(2026, 1, 10),
        fim_vigencia=date(2027, 1, 10),
        data_ultima_liberacao=date(2026, 5, 1),
    )

    cenarios = [
        (date(2026, 6, 1), "R6"),
        (date(2026, 10, 1), "R4"),
        (date(2026, 12, 11), "R2"),
        (date(2027, 1, 20), "R1b"),
    ]
    for referencia, regra_esperada in cenarios:
        avaliacao = classificar(convenio, referencia)
        assert avaliacao.regra == regra_esperada, referencia
        assert avaliacao.data_referencia == referencia
        assert avaliacao.dias_para_vencer == (convenio.fim_vigencia - referencia).days


# ------------------------------------------------------------------ pureza
def test_regras_nao_leem_o_relogio_do_sistema():
    fonte = inspect.getsource(modulo_regras)

    for proibido in ("today(", "now(", "utcnow(", "time.time"):
        assert proibido not in fonte


def test_classificar_e_deterministico_e_nao_altera_a_entrada(fabricar):
    convenio = fabricar(dias=30, decorrido=100, pct="0.50")
    copia = replace(convenio)

    primeira = classificar(convenio, REF)
    segunda = classificar(convenio, REF)

    assert primeira == segunda
    assert convenio == copia


def test_estruturas_sao_imutaveis(fabricar):
    avaliacao = classificar(fabricar(), REF)

    with pytest.raises(FrozenInstanceError):
        avaliacao.cor = Cor.VERMELHO  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        fabricar().situacao = "X"  # type: ignore[misc]
