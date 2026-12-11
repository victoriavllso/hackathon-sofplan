"""Uma bateria por regra, com os limites exatos (banco-final.md, R1 a R6 + R1b).

Data de referência fixa: 11/12/2026. Nenhum teste usa a data do sistema.
"""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from monitor.modulos.risco.servico import Cor, classificar

REF = date(2026, 12, 11)


def _resultado(avaliacao: object) -> tuple[Cor, str]:
    return avaliacao.cor, avaliacao.regra  # type: ignore[attr-defined]


# ---------------------------------------------------------------- R1
@pytest.mark.parametrize(
    "situacao",
    [
        "INADIMPLENTE",
        "AGUARDANDO PRESTAÇÃO DE CONTAS",
        "PRESTAÇÃO DE CONTAS REJEITADA",
        "PRESTAÇÃO DE CONTAS EM COMPLEMENTAÇÃO",
        "inadimplente",
        "  Aguardando   Prestacao de Contas ",
    ],
)
def test_r1_situacao_critica_e_vermelha(fabricar, situacao):
    avaliacao = classificar(fabricar(situacao=situacao), REF)

    assert _resultado(avaliacao) == (Cor.VERMELHO, "R1")
    assert avaliacao.valor_sob_risco == Decimal("400000.00")


def test_r1_nao_dispara_para_prestacao_ja_enviada(fabricar):
    avaliacao = classificar(fabricar(situacao="PRESTAÇÃO DE CONTAS ENVIADA PARA ANÁLISE"), REF)

    assert avaliacao.regra != "R1"


# ---------------------------------------------------------------- R1b
def test_r1b_vigencia_encerrada_dentro_do_prazo_estimado_e_amarela(fabricar):
    avaliacao = classificar(fabricar(dias=-10), REF)

    assert _resultado(avaliacao) == (Cor.AMARELO, "R1b")
    assert avaliacao.limite_prestacao_estimado == REF + timedelta(days=50)
    assert "50 dias" in avaliacao.motivo
    assert "estimad" in avaliacao.motivo


def test_r1b_no_ultimo_dia_do_prazo_ainda_e_amarela(fabricar):
    avaliacao = classificar(fabricar(dias=-60), REF)

    assert _resultado(avaliacao) == (Cor.AMARELO, "R1b")
    assert avaliacao.limite_prestacao_estimado == REF


def test_r1b_um_dia_apos_o_prazo_estimado_e_vermelha(fabricar):
    avaliacao = classificar(fabricar(dias=-61), REF)

    assert _resultado(avaliacao) == (Cor.VERMELHO, "R1b")
    assert "1 dia" in avaliacao.motivo


def test_r1b_ignora_convenio_com_prestacao_ja_entregue(fabricar):
    convenio = fabricar(dias=-10, pct="1.00", situacao="PRESTAÇÃO DE CONTAS APROVADA")

    assert _resultado(classificar(convenio, REF)) == (Cor.VERDE, "R6")


# ---------------------------------------------------------------- R2
def test_r2_vence_em_60_dias_com_79_por_cento_e_vermelho(fabricar):
    avaliacao = classificar(fabricar(dias=60, decorrido=100, pct="0.79"), REF)

    assert _resultado(avaliacao) == (Cor.VERMELHO, "R2")
    assert "60 dias" in avaliacao.motivo
    assert "79%" in avaliacao.motivo


def test_r2_com_exatamente_80_por_cento_nao_e_vermelho(fabricar):
    avaliacao = classificar(fabricar(dias=60, decorrido=100, pct="0.80"), REF)

    assert _resultado(avaliacao) == (Cor.VERDE, "R6")


def test_r2_vence_hoje_ainda_conta(fabricar):
    avaliacao = classificar(fabricar(dias=0, decorrido=100, pct="0.10"), REF)

    assert _resultado(avaliacao) == (Cor.VERMELHO, "R2")


def test_r2_nao_vale_para_vigencia_ja_vencida(fabricar):
    avaliacao = classificar(fabricar(dias=-1, decorrido=100, pct="0.10"), REF)

    assert avaliacao.regra == "R1b"


# ---------------------------------------------------------------- R3
def test_r3_181_dias_sem_liberacao_e_vermelho(fabricar):
    avaliacao = classificar(fabricar(sem_lib=181), REF)

    assert _resultado(avaliacao) == (Cor.VERMELHO, "R3")
    assert "181 dias" in avaliacao.motivo


def test_r3_180_dias_sem_liberacao_ainda_nao_dispara(fabricar):
    assert _resultado(classificar(fabricar(sem_lib=180), REF)) == (Cor.VERDE, "R6")


def test_r3_sem_nada_liberado_nao_dispara_mesmo_sem_data(fabricar):
    convenio = fabricar(decorrido=40, pct="0", sem_lib=None)

    assert _resultado(classificar(convenio, REF)) == (Cor.VERDE, "R6")


def test_r3_ignora_convenio_100_por_cento_liberado(fabricar):
    assert _resultado(classificar(fabricar(pct="1.00", sem_lib=400), REF)) == (Cor.VERDE, "R6")


def test_r3_ignora_prestacao_de_contas_em_analise(fabricar):
    convenio = fabricar(situacao="PRESTAÇÃO DE CONTAS EM ANÁLISE", sem_lib=400)

    assert _resultado(classificar(convenio, REF)) == (Cor.VERDE, "R6")


# ---------------------------------------------------------------- R4
def test_r4_120_dias_e_49_por_cento_e_amarelo(fabricar):
    avaliacao = classificar(fabricar(dias=120, decorrido=40, pct="0.49"), REF)

    assert _resultado(avaliacao) == (Cor.AMARELO, "R4")
    assert "120 dias" in avaliacao.motivo


def test_r4_121_dias_nao_dispara(fabricar):
    assert _resultado(classificar(fabricar(dias=121, decorrido=40, pct="0.49"), REF)) == (
        Cor.VERDE,
        "R6",
    )


def test_r4_com_exatamente_50_por_cento_nao_dispara(fabricar):
    assert _resultado(classificar(fabricar(dias=120, decorrido=40, pct="0.50"), REF)) == (
        Cor.VERDE,
        "R6",
    )


def test_r4_61_dias_com_10_por_cento_e_amarelo(fabricar):
    assert _resultado(classificar(fabricar(dias=61, decorrido=100, pct="0.10"), REF)) == (
        Cor.AMARELO,
        "R4",
    )


# ---------------------------------------------------------------- R5
def test_r5_tempo_90_por_cento_e_execucao_50_por_cento_e_amarelo(fabricar):
    # 1089 dias decorridos de 1210 totais = 0,90 do tempo; faltam 121 dias (fora da R4)
    avaliacao = classificar(fabricar(dias=121, decorrido=1089, pct="0.50"), REF)

    assert _resultado(avaliacao) == (Cor.AMARELO, "R5")
    assert avaliacao.pct_tempo == Decimal("0.9")


def test_r5_diferenca_de_exatamente_30_pontos_nao_dispara(fabricar):
    # tempo 800/1000 = 0,80; liberado 0,50 -> diferença 0,30 (não é "maior que")
    assert _resultado(classificar(fabricar(dias=200, decorrido=800, pct="0.50"), REF)) == (
        Cor.VERDE,
        "R6",
    )


def test_r5_diferenca_de_31_pontos_dispara(fabricar):
    assert _resultado(classificar(fabricar(dias=200, decorrido=800, pct="0.49"), REF)) == (
        Cor.AMARELO,
        "R5",
    )


def test_pct_tempo_fica_em_zero_antes_do_inicio_e_em_um_depois_do_fim(fabricar):
    antes = classificar(fabricar(decorrido=-10), REF)
    depois = classificar(fabricar(dias=-5), REF)

    assert antes.pct_tempo == Decimal(0)
    assert depois.pct_tempo == Decimal(1)


# ---------------------------------------------------------------- R6
def test_r6_convenio_em_dia_e_verde_e_nao_conta_como_risco(fabricar):
    avaliacao = classificar(fabricar(), REF)

    assert _resultado(avaliacao) == (Cor.VERDE, "R6")
    assert avaliacao.valor_sob_risco == Decimal(0)
    assert avaliacao.ressalvas == ()


# ------------------------------------------------- campos devolvidos pela API
def test_avaliacao_traz_todos_os_campos_calculados(fabricar):
    avaliacao = classificar(fabricar(nr_convenio="953035"), REF)

    assert avaliacao.nr_convenio == "953035"
    assert avaliacao.data_referencia == REF
    assert avaliacao.dias_para_vencer == 172
    assert avaliacao.pct_liberado == Decimal("0.6")
    assert avaliacao.dias_sem_liberacao == 30
    assert avaliacao.valor_global == Decimal("1000000.00")
    assert avaliacao.valor_liberado == Decimal("600000.00")
    assert avaliacao.saldo_a_liberar == Decimal("400000.00")
    assert avaliacao.limite_prestacao_estimado == date(2027, 6, 1) + timedelta(days=60)
    assert avaliacao.regra_versao
