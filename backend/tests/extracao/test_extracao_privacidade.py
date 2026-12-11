"""LGPD e filtro do município: nenhum dado pessoal pode chegar ao resultado, ao banco ou ao log."""

import logging
import re

import pytest
from ajudantes_extracao import FILTRO, criar_par, linha_conv, linha_ob

from monitor.modulos.extracao.servico import extrair

CPF = re.compile(r"\d{3}\.?\d{3}\.?\d{3}-?\d{2}")


def _extrair(tmp_path, convenios, ordens=None, **kw):
    conv, ob = criar_par(tmp_path, convenios, ordens)
    return extrair(arquivo_convenios=conv, arquivo_ordens=ob, filtro=FILTRO, **kw)


# ------------------------------------------------------------ pessoa física
def test_pessoa_fisica_e_descartada_e_contada(tmp_path):
    pf = linha_conv(
        nr="111",
        codigo="123.456.789-09",
        tipo="Pessoa Física",
        nome="MARIA APARECIDA DA SILVA",
    )

    resultado = _extrair(tmp_path, [pf, linha_conv(nr="222")])

    assert [c.nr_convenio for c in resultado.convenios] == ["222"]
    assert resultado.relatorio.linhas_descartadas_pf == 1
    assert resultado.relatorio.rejeitadas == ()


def test_nada_da_pessoa_fisica_aparece_em_lugar_nenhum_do_resultado(tmp_path):
    pf = linha_conv(
        nr="111",
        codigo="123.456.789-09",
        tipo="Pessoa Física",
        nome="MARIA APARECIDA DA SILVA",
        objeto="Reforma da casa de MARIA APARECIDA",
    )

    resultado = _extrair(tmp_path, [pf, linha_conv(nr="222")])
    tudo = repr(resultado)

    assert "123.456.789-09" not in tudo
    assert "12345678909" not in tudo
    assert "MARIA" not in tudo


@pytest.mark.parametrize(
    ("codigo", "tipo"),
    [
        ("***.456.789-**", "Entidade Privada"),  # CPF mascarado em qualquer tipo
        ("12345678909", "Outros"),  # 11 dígitos sem pontuação é CPF
        ("123.456.789-09", "PESSOA FISICA"),  # sem acento e em maiúsculas
        ("82892282000143", "pessoa física"),  # o tipo manda, mesmo com 14 dígitos
    ],
)
def test_pessoa_fisica_e_detectada_por_tipo_ou_formato_do_codigo(tmp_path, codigo, tipo):
    pf = linha_conv(nr="111", codigo=codigo, tipo=tipo)

    resultado = _extrair(tmp_path, [pf, linha_conv(nr="222")])

    assert [c.nr_convenio for c in resultado.convenios] == ["222"]
    assert resultado.relatorio.linhas_descartadas_pf == 1


def test_pessoa_fisica_de_outro_municipio_nao_entra_na_contagem(tmp_path):
    pf_fora = linha_conv(nr="111", siafi="9999", codigo="123.456.789-09", tipo="Pessoa Física")

    resultado = _extrair(tmp_path, [pf_fora, linha_conv(nr="222")])

    assert resultado.relatorio.linhas_descartadas_pf == 0


# ------------------------------------------------------------ campos proibidos
def test_nome_do_convenente_nunca_e_gravado(tmp_path):
    resultado = _extrair(tmp_path, [linha_conv()])

    assert "PREFEITURA MUNICIPAL DE FLORIANOPOLIS" not in repr(resultado)


def test_coluna_extra_das_ordens_bancarias_nunca_e_gravada(tmp_path):
    resultado = _extrair(tmp_path, [linha_conv()], [linha_ob()])

    assert len(resultado.ordens) == 1
    assert "FULANO" not in repr(resultado)


def test_resultado_so_tem_campos_da_lista_branca(tmp_path):
    resultado = _extrair(tmp_path, [linha_conv()], [linha_ob()])

    campos_conv = set(resultado.convenios[0].__slots__)
    campos_ob = set(resultado.ordens[0].__slots__)
    assert not any("nome" in c or "cpf" in c or "favorecido" in c for c in campos_conv | campos_ob)
    assert campos_ob == {"nr_convenio", "numero_ob", "data_emissao", "valor"}


# --------------------------------------------------------------------- objeto
def test_cpf_dentro_do_objeto_e_mascarado(tmp_path):
    objeto = "Obra pedida por 123.456.789-09 e por 98765432100 em 2020, ***.111.222-**"

    resultado = _extrair(tmp_path, [linha_conv(objeto=objeto)])

    texto = resultado.convenios[0].objeto
    assert not CPF.search(texto)
    assert "***" not in texto
    assert "[removido]" in texto
    assert texto.startswith("Obra pedida por")


def test_objeto_e_cortado_depois_de_sequencia_de_sublinhados(tmp_path):
    resultado = _extrair(tmp_path, [linha_conv(objeto="Reforma da escola_____ANA LUCIA DA SILVA")])

    assert resultado.convenios[0].objeto == "Reforma da escola"


def test_objeto_so_com_sublinhados_e_rejeitado(tmp_path):
    resultado = _extrair(
        tmp_path, [linha_conv(nr="1", objeto="______ANA LUCIA"), linha_conv(nr="2")]
    )

    assert [c.nr_convenio for c in resultado.convenios] == ["2"]
    assert resultado.relatorio.rejeitadas[0].motivo == "campo_obrigatorio_ausente:objeto"


def test_objeto_gigante_e_truncado_e_sem_caracteres_de_controle(tmp_path):
    resultado = _extrair(tmp_path, [linha_conv(objeto="a\x00b\x07 " + "x" * 5000)])

    objeto = resultado.convenios[0].objeto
    assert len(objeto) <= 1000
    assert "\x00" not in objeto
    assert "\x07" not in objeto


# -------------------------------------------------------------------- filtros
def test_filtra_pelo_codigo_siafi_do_municipio(tmp_path):
    resultado = _extrair(tmp_path, [linha_conv(nr="1"), linha_conv(nr="2", siafi="9999")])

    assert [c.nr_convenio for c in resultado.convenios] == ["1"]


def test_filtra_pelo_cnpj_raiz_da_prefeitura_e_inclui_os_fundos(tmp_path):
    convenios = [
        linha_conv(nr="1", codigo="82892282000143"),  # matriz
        linha_conv(nr="2", codigo="82892282000224"),  # fundo (filial)
        linha_conv(nr="3", codigo="11222333000181", tipo="Entidade Privada sem fins lucrativos"),
    ]

    resultado = _extrair(tmp_path, convenios)

    assert [c.nr_convenio for c in resultado.convenios] == ["1", "2"]
    assert resultado.relatorio.linhas_fora_do_cnpj == 1


def test_cnpj_do_convenente_sai_so_com_digitos(tmp_path):
    resultado = _extrair(tmp_path, [linha_conv(codigo="82.892.282/0001-43")])

    assert resultado.convenios[0].cnpj_convenente == "82892282000143"


def test_blocos_pequenos_dao_o_mesmo_resultado(tmp_path):
    convenios = [linha_conv(nr=str(i), siafi="8105" if i % 2 else "9999") for i in range(1, 12)]
    ordens = [linha_ob(nr=str(i), numero=f"OB{i}") for i in range(1, 12)]

    grande = _extrair(tmp_path, convenios, ordens)
    pequeno = _extrair(tmp_path, convenios, ordens, tamanho_bloco=2)

    assert grande == pequeno
    assert len(grande.convenios) == 6


# ----------------------------------------------------------------------- logs
def test_logs_nao_contem_dado_pessoal(tmp_path, caplog):
    pf = linha_conv(nr="111", codigo="123.456.789-09", tipo="Pessoa Física", nome="MARIA DA SILVA")
    caplog.set_level(logging.DEBUG)

    _extrair(tmp_path, [pf, linha_conv(nr="222")], [linha_ob(nr="222")])

    assert caplog.records, "a extração deveria registrar um resumo"
    assert "123.456.789-09" not in caplog.text
    assert "MARIA" not in caplog.text
    assert "FULANO" not in caplog.text
