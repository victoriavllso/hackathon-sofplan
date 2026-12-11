"""Indicadores, listagem, detalhe, alertas e atualizações."""

import re

import pytest
from apoio_monitor import (
    C_912480,
    CARGA,
    cabecalho,
    configuracao,
    dados_painel,
    montar_ambiente,
)

from monitor.compartilhado.erros import DadosIndisponiveis

CPF = re.compile(r"\d{3}\.?\d{3}\.?\d{3}-?\d{2}")


@pytest.fixture
def amb():
    return montar_ambiente()


def _get(amb, caminho, **params):
    return amb.cliente.get(caminho, params=params, headers=cabecalho())


# ---------------------------------------------------------------- indicadores
def test_indicadores_vem_prontos_do_backend(amb):
    resposta = _get(amb, "/api/indicadores")

    assert resposta.status_code == 200
    assert resposta.json() == {
        "municipio": {"cod_siafi": "8105", "nome": "Florianópolis", "uf": "SC"},
        "data_referencia": "2026-12-11",
        "data_recorte": "2026-12-04",
        "total": 5,
        "qtd_vermelho": 2,
        "qtd_amarelo": 1,
        "qtd_verde": 1,
        "qtd_indeterminado": 1,
        "qtd_sem_saldo": 0,
        "valor_sob_risco": "32890000.00",
        "valor_global_total": "59355100.00",
        "antecedencia_media_dias": "131.0",
        "fonte": "Fonte: Portal da Transparência (Convênios), recorte de 04/12/2026.",
        "limitacao": (
            "O valor liberado mede o repasse da União, não o pagamento nem o avanço "
            "físico da obra. O prazo de prestação de contas é estimado (fim da "
            "vigência + 60 dias)."
        ),
    }


def test_valores_monetarios_saem_como_texto_decimal_exato(amb):
    corpo = _get(amb, "/api/indicadores").json()

    assert isinstance(corpo["valor_sob_risco"], str)
    assert isinstance(corpo["valor_global_total"], str)


def test_le_os_dados_do_municipio_do_usuario(amb):
    _get(amb, "/api/indicadores")

    assert amb.painel.entes_consultados == ["8105"]


def test_usuario_de_outro_municipio_nao_ve_dados_de_floripa(amb):
    resposta = amb.cliente.get("/api/convenios/953035", headers=cabecalho(ente="9999"))

    assert resposta.status_code == 503  # sem carga para o ente dele
    assert amb.painel.entes_consultados == ["9999"]


def test_sem_data_de_referencia_usa_a_do_recorte(amb):
    amb.config = configuracao(data_referencia=None)

    assert _get(amb, "/api/indicadores").json()["data_referencia"] == "2026-12-04"


# ------------------------------------------------------------------ listagem
def test_lista_ordenada_por_risco_com_campos_prontos(amb):
    corpo = _get(amb, "/api/convenios").json()

    assert [i["nr_convenio"] for i in corpo["itens"]] == [
        "953035",
        "597670",
        "934512",
        "777777",
        "912480",
    ]
    primeiro = corpo["itens"][0]
    assert primeiro == {
        "nr_convenio": "953035",
        "objeto": "PAVIMENTAÇÃO E DRENAGEM DE VIAS URBANAS NO MUNICÍPIO",
        "orgao_superior": "Ministério das Cidades",
        "situacao": "EM EXECUÇÃO",
        "cor": "VERMELHO",
        "cor_rotulo": "Crítico",
        "regra": "R2",
        "motivo": (
            "A vigência termina em 11 dias e apenas 72% do valor foi liberado (mínimo de 80%)."
        ),
        "valor_global": "2875000.00",
        "valor_liberado": "2070000.00",
        "saldo_a_liberar": "805000.00",
        "valor_sob_risco": "805000.00",
        "pct_liberado": "72.00",
        "pct_tempo": "99.00",
        "dias_para_vencer": 11,
        "fim_vigencia": "2026-12-22",
        "revisao_status": None,
        "data_referencia": "2026-12-11",
    }


def test_pct_liberado_e_truncado_para_nunca_aparentar_mais_do_que_foi_liberado(amb):
    from dataclasses import replace
    from decimal import Decimal

    quase_80 = replace(
        C_912480, valor_global=Decimal("100000.00"), valor_liberado=Decimal("79999.99")
    )
    amb.painel.dados = dados_painel(convenios=(quase_80,))

    item = _get(amb, "/api/convenios").json()["itens"][0]

    assert item["pct_liberado"] == "79.99"  # arredondar daria "80.00", o limite da R2


def test_indeterminado_nao_traz_valores_inventados(amb):
    itens = _get(amb, "/api/convenios").json()["itens"]
    indeterminado = next(i for i in itens if i["nr_convenio"] == "777777")

    assert indeterminado["cor"] == "INDETERMINADO"
    assert indeterminado["cor_rotulo"] == "Dados insuficientes"
    assert indeterminado["saldo_a_liberar"] is None
    assert indeterminado["valor_sob_risco"] is None
    assert indeterminado["pct_liberado"] is None


def test_paginacao(amb):
    pagina_1 = _get(amb, "/api/convenios", tamanho=2).json()
    pagina_3 = _get(amb, "/api/convenios", tamanho=2, pagina=3).json()
    alem = _get(amb, "/api/convenios", tamanho=2, pagina=9).json()

    assert (pagina_1["total"], pagina_1["total_paginas"], pagina_1["pagina"]) == (5, 3, 1)
    assert [i["nr_convenio"] for i in pagina_1["itens"]] == ["953035", "597670"]
    assert [i["nr_convenio"] for i in pagina_3["itens"]] == ["912480"]
    assert alem["itens"] == []
    assert alem["total"] == 5


@pytest.mark.parametrize(
    ("params", "esperado"),
    [
        ({"cor": "VERMELHO"}, ["953035", "597670"]),
        ({"cor": ["AMARELO", "VERDE"]}, ["934512", "912480"]),
        ({"regra": "R5"}, ["934512"]),
        ({"busca": "educação"}, ["912480"]),
        ({"vence_em_ate_dias": 150}, ["953035", "597670"]),
        ({"revisado": "false"}, ["953035", "597670", "934512", "777777", "912480"]),
        ({"cor": "VERMELHO", "vence_em_ate_dias": 60}, ["953035"]),
    ],
)
def test_filtros_da_listagem(amb, params, esperado):
    corpo = _get(amb, "/api/convenios", **params).json()

    assert [i["nr_convenio"] for i in corpo["itens"]] == esperado
    assert corpo["total"] == len(esperado)


@pytest.mark.parametrize(
    "params",
    [
        {"pagina": 0},
        {"pagina": -1},
        {"pagina": "abc"},
        {"pagina": 10001},
        {"tamanho": 0},
        {"tamanho": 101},
        {"cor": "ROXO"},
        {"cor": "vermelho; DROP TABLE convenio"},
        {"regra": "R9"},
        {"busca": ""},
        {"busca": "x" * 101},
        {"vence_em_ate_dias": -1},
        {"vence_em_ate_dias": 3651},
        {"revisado": "talvez"},
        {"campo_desconhecido": "1"},
        {"ordenar_por": "valor_global"},
    ],
)
def test_parametros_invalidos_dao_422(amb, params):
    resposta = _get(amb, "/api/convenios", **params)

    assert resposta.status_code == 422
    assert resposta.json()["codigo"] == "validacao"


# -------------------------------------------------------------------- detalhe
def test_detalhe_traz_tudo_calculado(amb):
    resposta = _get(amb, "/api/convenios/953035")

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["nr_convenio"] == "953035"
    assert corpo["cor"] == "VERMELHO"
    assert corpo["regra"] == "R2"
    assert corpo["dias_para_vencer"] == 11
    assert corpo["dias_sem_liberacao"] == 210
    assert corpo["pct_liberado"] == "72.00"
    assert corpo["saldo_a_liberar"] == "805000.00"
    assert corpo["valor_contrapartida"] == "0.00"
    assert corpo["inicio_vigencia"] == "2023-12-22"
    assert corpo["data_ultima_liberacao"] == "2026-05-15"
    assert corpo["limite_prestacao_estimado"] == "2027-02-20"
    assert corpo["limite_prestacao_eh_estimado"] is True
    assert corpo["regra_versao"] == "v1-2026-12-11"
    assert corpo["ressalvas"] == []
    assert corpo["acoes_sugeridas"][0] == (
        "Solicitar ao concedente a prorrogação da vigência antes de 22/12/2026"
    )
    assert corpo["revisao"] is None
    assert corpo["fonte"].startswith("Fonte: Portal da Transparência")


def test_detalhe_nao_expoe_campos_internos_nem_pessoais(amb):
    corpo = _get(amb, "/api/convenios/953035").json()

    proibidos = {"cnpj_convenente", "numero_processo", "nome_convenente", "carga_id", "cpf"}
    assert not proibidos & set(corpo)


@pytest.mark.parametrize("nr", ["000000", "100001"])
def test_detalhe_inexistente_ou_fora_do_escopo_da_404(amb, nr):
    resposta = _get(amb, f"/api/convenios/{nr}")

    assert resposta.status_code == 404
    assert resposta.json()["codigo"] == "nao_encontrado"


@pytest.mark.parametrize(
    "nr",
    ["' OR '1'='1", "1;DROP TABLE convenio", "x" * 31, "..%2F..%2Fetc", "953035 OR 1=1"],
)
def test_identificador_malformado_da_422_ou_404(amb, nr):
    resposta = _get(amb, f"/api/convenios/{nr}")

    assert resposta.status_code in (404, 422)
    assert "DROP" not in resposta.text


# --------------------------------------------------------------------- alertas
def test_alertas_traz_so_o_que_pede_atencao(amb):
    corpo = _get(amb, "/api/alertas").json()

    assert [i["nr_convenio"] for i in corpo["itens"]] == ["953035", "597670", "934512", "777777"]
    assert {i["cor"] for i in corpo["itens"]} == {"VERMELHO", "AMARELO", "INDETERMINADO"}


def test_alertas_aceita_filtro_de_cor_mas_nao_verde(amb):
    assert [i["nr_convenio"] for i in _get(amb, "/api/alertas", cor="AMARELO").json()["itens"]] == [
        "934512"
    ]
    assert _get(amb, "/api/alertas", cor="VERDE").status_code == 422


# ---------------------------------------------------------------- atualizações
def test_atualizacoes_lista_as_cargas(amb):
    corpo = _get(amb, "/api/atualizacoes").json()

    assert corpo == {
        "itens": [
            {
                "id": 1,
                "fonte": "Portal da Transparência - Convênios",
                "arquivo": "20261204_Convenios.csv",
                "data_recorte": "2026-12-04",
                "linhas_lidas": 625275,
                "linhas_gravadas": 300,
                "linhas_descartadas_pf": 646,
                "carregado_em": "2026-12-11T09:30:00Z",
            }
        ]
    }


@pytest.mark.parametrize("limite", [0, 51, "x"])
def test_atualizacoes_valida_o_limite(amb, limite):
    assert _get(amb, "/api/atualizacoes", limite=limite).status_code == 422


def test_atualizacoes_respeita_o_limite(amb):
    amb.painel.cargas = [CARGA] * 10

    assert len(_get(amb, "/api/atualizacoes", limite=3).json()["itens"]) == 3


# -------------------------------------------------------------- indisponível
@pytest.mark.parametrize(
    "caminho", ["/api/indicadores", "/api/convenios", "/api/convenios/953035", "/api/alertas"]
)
def test_sem_carga_da_503(amb, caminho):
    amb.painel.dados = dados_painel(carga=None)

    resposta = _get(amb, caminho)

    assert resposta.status_code == 503
    assert resposta.json() == {
        "detail": "Dados do recorte indisponíveis.",
        "codigo": "dados_indisponiveis",
    }


@pytest.mark.parametrize("caminho", ["/api/indicadores", "/api/atualizacoes"])
def test_banco_fora_do_ar_da_503(amb, caminho):
    amb.painel.falha = DadosIndisponiveis()

    assert _get(amb, caminho).status_code == 503


def test_erro_inesperado_do_repositorio_da_500_generico(amb):
    amb.painel.falha = RuntimeError("psycopg: senha incorreta para usuario postgres em db.x")

    resposta = _get(amb, "/api/indicadores")

    assert resposta.status_code == 500
    assert "senha" not in resposta.text
    assert "postgres" not in resposta.text


def test_sem_banco_configurado_da_503():
    from apoio_monitor import AGORA
    from fastapi.testclient import TestClient

    from monitor.compartilhado.config import obter_configuracao
    from monitor.main import criar_app
    from monitor.modulos.acesso.servico import obter_agora

    app = criar_app()
    app.dependency_overrides[obter_configuracao] = lambda: configuracao(database_url=None)
    app.dependency_overrides[obter_agora] = lambda: AGORA
    resposta = TestClient(app).get("/api/indicadores", headers=cabecalho())

    assert resposta.status_code == 503


# ------------------------------------------------------------------- LGPD
def test_respostas_nao_trazem_cpf_mesmo_se_o_banco_tiver(amb):
    from dataclasses import replace

    sujo = replace(C_912480, objeto="Obra indicada por 123.456.789-09_____JOSE DA SILVA")
    amb.painel.dados = dados_painel(convenios=(sujo,))

    textos = [
        _get(amb, "/api/convenios").text,
        _get(amb, "/api/convenios/912480").text,
        _get(amb, "/api/alertas").text,
    ]

    for texto in textos:
        assert not CPF.search(texto)
        assert "JOSE" not in texto
