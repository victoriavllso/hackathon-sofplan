"""Validação linha a linha dos convênios: rejeita o que é inválido, preserva o resto."""

from datetime import date
from decimal import Decimal

import pytest
from ajudantes_extracao import FILTRO, criar_par, linha_conv

from monitor.modulos.extracao.servico import extrair


def _extrair(tmp_path, convenios, **kw):
    conv, ob = criar_par(tmp_path, convenios)
    return extrair(arquivo_convenios=conv, arquivo_ordens=ob, filtro=FILTRO, **kw)


# ------------------------------------------------------------- caso feliz
def test_converte_tipos_corretamente(tmp_path):
    convenio = _extrair(tmp_path, [linha_conv()]).convenios[0]

    assert convenio.nr_convenio == "953035"
    assert convenio.cod_siafi_municipio == "8105"
    assert convenio.cnpj_convenente == "82892282000143"
    assert convenio.valor_global == Decimal("2875000.00")
    assert convenio.valor_liberado == Decimal("2070000.00")
    assert convenio.valor_contrapartida == Decimal("0.00")
    assert convenio.valor_ultima_liberacao == Decimal("100000.00")
    assert convenio.inicio_vigencia == date(2024, 3, 1)
    assert convenio.fim_vigencia == date(2026, 12, 31)
    assert convenio.data_ultima_liberacao == date(2026, 5, 15)
    assert convenio.data_publicacao == date(2024, 3, 1)
    assert convenio.situacao == "EM EXECUÇÃO"
    assert convenio.orgao_superior == "MINISTERIO DAS CIDADES"


def test_valores_monetarios_sao_decimal_e_exatos(tmp_path):
    convenio = _extrair(
        tmp_path, [linha_conv(global_="1.000.000,10", liberado="333.333,33")]
    ).convenios[0]

    assert isinstance(convenio.valor_global, Decimal)
    assert convenio.valor_global - convenio.valor_liberado == Decimal("666666.77")


def test_campos_opcionais_vazios_viram_none_ou_zero(tmp_path):
    convenio = _extrair(
        tmp_path,
        [
            linha_conv(
                original="",
                processo="",
                concedente="",
                instrumento="",
                contrapartida="",
                valor_ultima="",
                publicacao="",
                ultima="",
                liberado="0,00",
            )
        ],
    ).convenios[0]

    assert convenio.numero_original is None
    assert convenio.numero_processo is None
    assert convenio.orgao_concedente is None
    assert convenio.tipo_instrumento is None
    assert convenio.valor_contrapartida == Decimal("0.00")
    assert convenio.valor_ultima_liberacao is None
    assert convenio.data_publicacao is None
    assert convenio.data_ultima_liberacao is None


# ------------------------------------------------- rejeição de linha inválida
CASOS_INVALIDOS = [
    ("global_", "abc", "valor_global_invalido"),
    ("global_", "-10,00", "valor_global_negativo"),
    ("global_", "10,005", "valor_global_invalido"),
    ("global_", "", "campo_obrigatorio_ausente:valor_global"),
    ("liberado", "1.2.3", "valor_liberado_invalido"),
    ("liberado", "-1,00", "valor_liberado_negativo"),
    ("liberado", "", "campo_obrigatorio_ausente:valor_liberado"),
    ("contrapartida", "x", "valor_contrapartida_invalido"),
    ("contrapartida", "-1,00", "valor_contrapartida_negativo"),
    ("inicio", "31/02/2026", "data_inicio_vigencia_invalida"),
    ("inicio", "", "campo_obrigatorio_ausente:inicio_vigencia"),
    ("fim", "2026-12-31", "data_fim_vigencia_invalida"),
    ("fim", "", "campo_obrigatorio_ausente:fim_vigencia"),
    ("nr", "", "campo_obrigatorio_ausente:nr_convenio"),
    ("nr", "12 34; DROP TABLE convenio", "numero_convenio_invalido"),
    ("situacao", "", "campo_obrigatorio_ausente:situacao"),
    ("objeto", "", "campo_obrigatorio_ausente:objeto"),
    ("orgao_sup", "", "campo_obrigatorio_ausente:orgao_superior"),
    ("tipo", "", "campo_obrigatorio_ausente:tipo_convenente"),
    ("codigo", "8289228200014", "cnpj_invalido"),  # 13 dígitos
    ("codigo", "", "cnpj_invalido"),
]


@pytest.mark.parametrize(("campo", "valor", "motivo"), CASOS_INVALIDOS)
def test_linha_invalida_e_rejeitada_sem_derrubar_as_outras(tmp_path, campo, valor, motivo):
    convenios = [
        linha_conv(nr="OK1"),
        linha_conv(**{"nr": "RUIM", campo: valor}),
        linha_conv(nr="OK2"),
    ]

    resultado = _extrair(tmp_path, convenios)

    assert [c.nr_convenio for c in resultado.convenios] == ["OK1", "OK2"]
    (rejeitada,) = resultado.relatorio.rejeitadas
    assert rejeitada.motivo == motivo
    assert rejeitada.linha == 3  # cabeçalho é a linha 1; a "RUIM" é a segunda de dados


def test_rejeicao_identifica_o_convenio_mas_nunca_o_valor_ruim(tmp_path):
    resultado = _extrair(tmp_path, [linha_conv(nr="OK1"), linha_conv(nr="RUIM", global_="segredo")])

    (rejeitada,) = resultado.relatorio.rejeitadas
    assert rejeitada.nr_convenio == "RUIM"
    assert "segredo" not in repr(resultado)


def test_vigencia_incoerente_e_rejeitada(tmp_path):
    resultado = _extrair(
        tmp_path,
        [linha_conv(nr="OK1"), linha_conv(nr="RUIM", inicio="01/01/2027", fim="01/01/2026")],
    )

    assert [c.nr_convenio for c in resultado.convenios] == ["OK1"]
    assert resultado.relatorio.rejeitadas[0].motivo == "vigencia_incoerente"


def test_vigencia_de_um_dia_e_aceita(tmp_path):
    resultado = _extrair(tmp_path, [linha_conv(inicio="01/01/2026", fim="01/01/2026")])

    assert len(resultado.convenios) == 1


# --------------------------------------- aceita, mas avisa (o risco trata)
def test_liberado_maior_que_global_e_mantido_com_aviso(tmp_path):
    resultado = _extrair(tmp_path, [linha_conv(global_="1.000,00", liberado="1.500,00")])

    assert len(resultado.convenios) == 1
    assert resultado.relatorio.avisos["liberado_maior_que_global"] == 1


def test_liberado_sem_data_da_ultima_liberacao_e_mantido_com_aviso(tmp_path):
    resultado = _extrair(tmp_path, [linha_conv(liberado="500,00", ultima="")])

    assert resultado.convenios[0].data_ultima_liberacao is None
    assert resultado.relatorio.avisos["liberado_sem_data_ultima_liberacao"] == 1


def test_data_opcional_invalida_vira_none_e_avisa(tmp_path):
    resultado = _extrair(tmp_path, [linha_conv(publicacao="99/99/2024", ultima="31/04/2026")])

    convenio = resultado.convenios[0]
    assert convenio.data_publicacao is None
    assert convenio.data_ultima_liberacao is None
    assert resultado.relatorio.avisos["data_publicacao_invalida"] == 1
    assert resultado.relatorio.avisos["data_ultima_liberacao_invalida"] == 1


def test_sem_avisos_quando_tudo_esta_certo(tmp_path):
    assert _extrair(tmp_path, [linha_conv()]).relatorio.avisos == {}


# ---------------------------------------------------------------- duplicados
def test_duplicata_identica_conta_uma_vez(tmp_path):
    resultado = _extrair(tmp_path, [linha_conv(), linha_conv(), linha_conv(nr="2")])

    assert [c.nr_convenio for c in resultado.convenios] == ["2", "953035"]
    assert resultado.relatorio.duplicadas_identicas == 1
    assert resultado.relatorio.rejeitadas == ()


def test_duplicata_conflitante_rejeita_as_duas_sem_escolher_uma(tmp_path):
    resultado = _extrair(
        tmp_path,
        [linha_conv(nr="X"), linha_conv(nr="X", liberado="1,00"), linha_conv(nr="OK")],
    )

    assert [c.nr_convenio for c in resultado.convenios] == ["OK"]
    motivos = [(r.nr_convenio, r.linha, r.motivo) for r in resultado.relatorio.rejeitadas]
    assert motivos == [
        ("X", 2, "numero_duplicado_conflitante"),
        ("X", 3, "numero_duplicado_conflitante"),
    ]


def test_tres_copias_com_uma_conflitante_nao_deixam_nenhuma(tmp_path):
    resultado = _extrair(
        tmp_path,
        [
            linha_conv(nr="X"),
            linha_conv(nr="X"),
            linha_conv(nr="X", liberado="1,00"),
            linha_conv(nr="OK"),
        ],
    )

    assert [c.nr_convenio for c in resultado.convenios] == ["OK"]
    assert {r.nr_convenio for r in resultado.relatorio.rejeitadas} == {"X"}


# --------------------------------------------------------------- relatório
def test_relatorio_conta_cada_etapa(tmp_path):
    convenios = [
        linha_conv(nr="1"),
        linha_conv(nr="2", siafi="9999"),
        linha_conv(nr="3", codigo="123.456.789-09", tipo="Pessoa Física"),
        linha_conv(nr="4", codigo="11222333000181"),
        linha_conv(nr="5", global_="abc"),
        linha_conv(nr="1"),
    ]

    relatorio = _extrair(tmp_path, convenios).relatorio

    assert relatorio.linhas_lidas_convenios == 6
    assert relatorio.linhas_municipio == 5
    assert relatorio.linhas_descartadas_pf == 1
    assert relatorio.linhas_fora_do_cnpj == 1
    assert relatorio.duplicadas_identicas == 1
    assert [r.nr_convenio for r in relatorio.rejeitadas] == ["5"]
