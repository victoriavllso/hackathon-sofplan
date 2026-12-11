"""Ordens bancárias: relacionamento com os convênios, duplicadas e conferência dos valores."""

from datetime import date
from decimal import Decimal

import pytest
from ajudantes_extracao import (
    CAB_OB,
    FILTRO,
    criar_ob,
    criar_par,
    escrever_csv,
    linha_conv,
    linha_ob,
)

from monitor.modulos.extracao.servico import ErroDeArquivo, ErroDeEsquema, extrair


def _extrair(tmp_path, convenios, ordens=None, **kw):
    conv, ob = criar_par(tmp_path, convenios, ordens)
    return extrair(arquivo_convenios=conv, arquivo_ordens=ob, filtro=FILTRO, **kw)


CONV = linha_conv(nr="A", global_="1.000,00", liberado="300,00")


def test_ordem_e_convertida_e_ligada_ao_convenio(tmp_path):
    resultado = _extrair(tmp_path, [CONV], [linha_ob(nr="A", valor="300,00")])

    (ordem,) = resultado.ordens
    assert ordem.nr_convenio == "A"
    assert ordem.numero_ob == "2026OB800001"
    assert ordem.data_emissao == date(2026, 5, 15)
    assert ordem.valor == Decimal("300.00")


def test_ordem_de_convenio_de_fora_do_recorte_e_ignorada_e_contada(tmp_path):
    resultado = _extrair(
        tmp_path,
        [CONV],
        [
            linha_ob(nr="A", numero="1"),
            linha_ob(nr="OUTRO", numero="2"),
            linha_ob(nr="Z", numero="3"),
        ],
    )

    assert [o.nr_convenio for o in resultado.ordens] == ["A"]
    assert resultado.relatorio.linhas_lidas_ordens == 3
    assert resultado.relatorio.ordens_de_outros_convenios == 2


def test_ordem_de_convenio_rejeitado_tambem_e_ignorada(tmp_path):
    convenios = [CONV, linha_conv(nr="RUIM", global_="abc")]

    resultado = _extrair(tmp_path, convenios, [linha_ob(nr="RUIM", numero="9")])

    assert resultado.ordens == ()


# ------------------------------------------------------------------ duplicadas
def test_ordem_duplicada_identica_nao_e_somada_duas_vezes(tmp_path):
    ordens = [linha_ob(nr="A", valor="300,00"), linha_ob(nr="A", valor="300,00")]

    resultado = _extrair(tmp_path, [CONV], ordens)

    assert len(resultado.ordens) == 1
    assert resultado.relatorio.ordens_duplicadas_identicas == 1
    assert resultado.relatorio.divergencias_ob == ()


def test_ordem_duplicada_conflitante_rejeita_as_duas(tmp_path):
    ordens = [linha_ob(nr="A", valor="100,00"), linha_ob(nr="A", valor="200,00")]

    resultado = _extrair(tmp_path, [CONV], ordens)

    assert resultado.ordens == ()
    assert [r.motivo for r in resultado.relatorio.ordens_rejeitadas] == [
        "ordem_duplicada_conflitante",
        "ordem_duplicada_conflitante",
    ]


def test_mesmo_numero_de_ob_em_convenios_diferentes_e_mantido_e_sinalizado(tmp_path):
    convenios = [CONV, linha_conv(nr="B", global_="1.000,00", liberado="100,00")]
    ordens = [
        linha_ob(nr="A", numero="2026OB1", valor="300,00"),
        linha_ob(nr="B", numero="2026OB1", valor="100,00"),
    ]

    resultado = _extrair(tmp_path, convenios, ordens)

    assert len(resultado.ordens) == 2
    assert resultado.relatorio.ordens_numero_repetido_entre_convenios == 1


def test_numeros_de_ob_diferentes_nao_sinalizam_repeticao(tmp_path):
    ordens = [
        linha_ob(nr="A", numero="1", valor="100,00"),
        linha_ob(nr="A", numero="2", valor="200,00"),
    ]

    resultado = _extrair(tmp_path, [CONV], ordens)

    assert resultado.relatorio.ordens_numero_repetido_entre_convenios == 0


# --------------------------------------------------------------- linhas inválidas
CASOS_OB_INVALIDAS = [
    ("data", "31/02/2026", "data_emissao_invalida"),
    ("data", "", "campo_obrigatorio_ausente:data_emissao"),
    ("valor", "x", "valor_invalido"),
    ("valor", "-5,00", "valor_negativo"),
    ("valor", "", "campo_obrigatorio_ausente:valor"),
    ("numero", "", "campo_obrigatorio_ausente:numero_ob"),
    ("numero", "OB 1; DROP TABLE", "numero_ob_invalido"),
]


@pytest.mark.parametrize(("campo", "valor", "motivo"), CASOS_OB_INVALIDAS)
def test_ordem_invalida_e_rejeitada_sem_derrubar_as_outras(tmp_path, campo, valor, motivo):
    ordens = [
        linha_ob(nr="A", numero="OK1", valor="100,00"),
        linha_ob(nr="A", **{"numero": "RUIM", campo: valor}),
        linha_ob(nr="A", numero="OK2", valor="200,00"),
    ]

    resultado = _extrair(tmp_path, [CONV], ordens)

    assert [o.numero_ob for o in resultado.ordens] == ["OK1", "OK2"]
    (rejeitada,) = resultado.relatorio.ordens_rejeitadas
    assert rejeitada.motivo == motivo
    assert rejeitada.nr_convenio == "A"
    assert rejeitada.linha == 3


# ---------------------------------------------------------------- divergência
def test_divergencia_entre_ordens_e_valor_liberado_e_reportada(tmp_path):
    resultado = _extrair(tmp_path, [CONV], [linha_ob(nr="A", valor="250,00")])

    (divergencia,) = resultado.relatorio.divergencias_ob
    assert divergencia.nr_convenio == "A"
    assert divergencia.valor_liberado == Decimal("300.00")
    assert divergencia.soma_ordens == Decimal("250.00")
    assert divergencia.diferenca == Decimal("50.00")


def test_sem_divergencia_quando_a_soma_das_ordens_bate(tmp_path):
    ordens = [
        linha_ob(nr="A", numero="1", valor="100,00"),
        linha_ob(nr="A", numero="2", valor="200,00"),
    ]

    assert _extrair(tmp_path, [CONV], ordens).relatorio.divergencias_ob == ()


def test_convenio_com_liberado_e_sem_nenhuma_ordem_diverge(tmp_path):
    resultado = _extrair(tmp_path, [CONV], [])

    assert resultado.relatorio.divergencias_ob[0].soma_ordens == Decimal("0.00")


def test_divergencia_nao_altera_o_valor_liberado_do_convenio(tmp_path):
    resultado = _extrair(tmp_path, [CONV], [linha_ob(nr="A", valor="250,00")])

    assert resultado.convenios[0].valor_liberado == Decimal("300.00")


# ----------------------------------------------------------------- arquivo
def test_ordens_sem_coluna_obrigatoria(tmp_path):
    conv, _ = criar_par(tmp_path, [CONV])
    ob = escrever_csv(tmp_path / "ob.csv", [c for c in CAB_OB if c != "VALOR LIBERADO"], [])

    with pytest.raises(ErroDeEsquema):
        extrair(arquivo_convenios=conv, arquivo_ordens=ob, filtro=FILTRO)


def test_ordens_corrompido(tmp_path):
    conv, _ = criar_par(tmp_path, [CONV])
    ob = criar_ob(tmp_path, [linha_ob(nr="A")])
    with ob.open("a", encoding="latin-1", newline="") as f:
        f.write('"1"' + ';"x"' * 40 + "\n")

    with pytest.raises(ErroDeArquivo, match="corrompido"):
        extrair(arquivo_convenios=conv, arquivo_ordens=ob, filtro=FILTRO)
