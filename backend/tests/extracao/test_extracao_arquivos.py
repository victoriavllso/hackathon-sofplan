"""Arquivos vazios, corrompidos, cabeçalhos inesperados, encoding e data do recorte."""

import csv
from datetime import date

import pytest
from ajudantes_extracao import (
    CAB_CONV,
    CAB_OB,
    FILTRO,
    criar_ob,
    criar_par,
    escrever_csv,
    linha_conv,
    linha_ob,
)

from monitor.modulos.extracao.servico import (
    ErroDeArquivo,
    ErroDeEsquema,
    ErroDeExtracao,
    extrair,
)


def _extrair(conv, ob, **kw):
    return extrair(arquivo_convenios=conv, arquivo_ordens=ob, filtro=FILTRO, **kw)


# ---------------------------------------------------------------- existência
def test_arquivo_inexistente(tmp_path):
    conv, ob = criar_par(tmp_path, [linha_conv()])
    conv.unlink()

    with pytest.raises(ErroDeArquivo):
        _extrair(conv, ob)


def test_arquivo_de_ordens_inexistente(tmp_path):
    conv, ob = criar_par(tmp_path, [linha_conv()])
    ob.unlink()

    with pytest.raises(ErroDeArquivo):
        _extrair(conv, ob)


def test_arquivo_vazio(tmp_path):
    conv, ob = criar_par(tmp_path, [linha_conv()])
    conv.write_bytes(b"")

    with pytest.raises(ErroDeArquivo, match="vazio"):
        _extrair(conv, ob)


def test_convenios_so_com_cabecalho_nao_tem_o_que_carregar(tmp_path):
    conv, ob = criar_par(tmp_path, [])

    with pytest.raises(ErroDeArquivo, match="sem linhas"):
        _extrair(conv, ob)


def test_ordens_vazio_de_verdade_e_erro_mas_so_com_cabecalho_e_aceito(tmp_path):
    conv, ob = criar_par(tmp_path, [linha_conv()], [])  # só cabeçalho: sem liberações, ok

    assert _extrair(conv, ob).ordens == ()

    ob.write_bytes(b"")
    with pytest.raises(ErroDeArquivo, match="vazio"):
        _extrair(conv, ob)


def test_linha_com_campos_a_mais_indica_arquivo_corrompido(tmp_path):
    conv, ob = criar_par(tmp_path, [linha_conv()])
    with conv.open("a", encoding="latin-1", newline="") as f:
        f.write('"1";"2";"3"' + ';"x"' * 40 + "\n")

    with pytest.raises(ErroDeArquivo, match="corrompido"):
        _extrair(conv, ob)


def test_conteudo_binario_nao_e_aceito(tmp_path):
    conv, ob = criar_par(tmp_path, [linha_conv()])
    conv.write_bytes(bytes(range(256)) * 20)

    with pytest.raises(ErroDeExtracao):
        _extrair(conv, ob)


# ----------------------------------------------------------------- cabeçalho
def test_cabecalho_sem_coluna_obrigatoria(tmp_path):
    cabecalho = [c for c in CAB_CONV if c != "DATA FINAL VIGÊNCIA"]
    conv = escrever_csv(tmp_path / "20261204_Convenios.csv", cabecalho, [linha_conv()])
    ob = criar_ob(tmp_path)

    with pytest.raises(ErroDeEsquema) as erro:
        _extrair(conv, ob)

    assert "DATA FINAL VIGÊNCIA" in erro.value.faltando


def test_cabecalho_de_ordens_sem_coluna_obrigatoria(tmp_path):
    conv, _ = criar_par(tmp_path, [linha_conv()])
    cabecalho = [c for c in CAB_OB if c != "NÚMERO DA ORDEM BANCÁRIA"]
    ob = escrever_csv(tmp_path / "ob.csv", cabecalho, [linha_ob()])

    with pytest.raises(ErroDeEsquema) as erro:
        _extrair(conv, ob)

    assert "NÚMERO DA ORDEM BANCÁRIA" in erro.value.faltando


def test_cabecalho_duplicado(tmp_path):
    cabecalho = [*CAB_CONV, "NÚMERO CONVÊNIO"]
    conv = escrever_csv(tmp_path / "20261204_Convenios.csv", cabecalho, [linha_conv()])
    ob = criar_ob(tmp_path)

    with pytest.raises(ErroDeEsquema, match="repetid"):
        _extrair(conv, ob)


def test_separador_errado(tmp_path):
    conv = escrever_csv(
        tmp_path / "20261204_Convenios.csv", CAB_CONV, [linha_conv()], separador=","
    )
    ob = criar_ob(tmp_path)

    with pytest.raises(ErroDeEsquema):
        _extrair(conv, ob)


def test_cabecalho_aceita_variacoes_de_caixa_acento_espaco_e_apelidos(tmp_path):
    renomear = {
        "NÚMERO CONVÊNIO": "numero convenio",
        "SITUAÇÃO CONVÊNIO": "  Situacao   Convenio ",
        "DATA INÍCIO VIGÊNCIA": "INÍCIO VIGÊNCIA",
        "DATA FINAL VIGÊNCIA": "FINAL VIGÊNCIA",
    }
    cabecalho = [renomear.get(c, c) for c in CAB_CONV]
    linha = {renomear.get(c, c): v for c, v in linha_conv().items()}
    conv = escrever_csv(tmp_path / "20261204_Convenios.csv", cabecalho, [linha])
    ob = criar_ob(tmp_path)

    resultado = _extrair(conv, ob)

    assert [c.nr_convenio for c in resultado.convenios] == ["953035"]


def test_colunas_extras_sao_ignoradas(tmp_path):
    conv, ob = criar_par(tmp_path, [linha_conv()])

    resultado = _extrair(conv, ob)

    assert len(resultado.convenios) == 1


# ------------------------------------------------------------------ encoding
@pytest.mark.parametrize("encoding", ["latin-1", "utf-8", "utf-8-sig"])
def test_le_latin1_e_utf8_sem_corromper_acentos(tmp_path, encoding):
    conv = escrever_csv(
        tmp_path / "20261204_Convenios.csv", CAB_CONV, [linha_conv()], encoding=encoding
    )
    ob = criar_ob(tmp_path)

    resultado = _extrair(conv, ob)

    assert resultado.convenios[0].objeto == "Pavimentação de vias urbanas"
    assert resultado.convenios[0].situacao == "EM EXECUÇÃO"


# ------------------------------------------------------ mensagens e município
def test_mensagem_de_erro_nao_vaza_conteudo_das_celulas(tmp_path):
    conv, ob = criar_par(tmp_path, [linha_conv()])
    with conv.open("a", encoding="latin-1", newline="") as f:
        f.write('"123.456.789-09";"MARIA DA SILVA"' + ';"x"' * 40 + "\n")

    with pytest.raises(ErroDeArquivo) as erro:
        _extrair(conv, ob)

    texto = str(erro.value)
    assert "123.456.789-09" not in texto
    assert "MARIA" not in texto


def test_nenhum_convenio_do_municipio(tmp_path):
    conv, ob = criar_par(tmp_path, [linha_conv(siafi="9999"), linha_conv(nr="2", siafi="1111")])

    with pytest.raises(ErroDeExtracao) as erro:
        _extrair(conv, ob)

    assert erro.value.codigo == "sem_convenios"


def test_todos_os_convenios_rejeitados_tambem_nao_gera_carga_vazia(tmp_path):
    conv, ob = criar_par(tmp_path, [linha_conv(global_="abc")])

    with pytest.raises(ErroDeExtracao) as erro:
        _extrair(conv, ob)

    assert erro.value.codigo == "sem_convenios"


# ---------------------------------------------------------- data do recorte
def test_data_do_recorte_vem_do_nome_do_arquivo(tmp_path):
    conv, ob = criar_par(tmp_path, [linha_conv()], data="20261204")

    assert _extrair(conv, ob).data_recorte == date(2026, 12, 4)


def test_data_do_recorte_informada_tem_prioridade(tmp_path):
    conv, ob = criar_par(tmp_path, [linha_conv()], data="20261204")

    assert _extrair(conv, ob, data_recorte=date(2026, 12, 11)).data_recorte == date(2026, 12, 11)


@pytest.mark.parametrize("nome", ["Convenios.csv", "20261340_Convenios.csv", "2026_Convenios.csv"])
def test_sem_data_valida_no_nome_nem_no_parametro(tmp_path, nome):
    ob = escrever_csv(tmp_path / "ob.csv", CAB_OB, [])
    conv = escrever_csv(tmp_path / nome, CAB_CONV, [linha_conv()])

    with pytest.raises(ErroDeExtracao) as erro:
        _extrair(conv, ob)

    assert erro.value.codigo == "data_recorte"


def test_csv_com_aspas_e_quebra_de_linha_no_objeto_nao_desalinha_as_linhas(tmp_path):
    conv = tmp_path / "20261204_Convenios.csv"
    with conv.open("w", encoding="latin-1", newline="") as f:
        w = csv.writer(f, delimiter=";", quoting=csv.QUOTE_ALL)
        w.writerow(CAB_CONV)
        w.writerow(
            [linha_conv(objeto="Linha 1\nLinha 2 com ; ponto e vírgula")[c] for c in CAB_CONV]
        )
        w.writerow([linha_conv(nr="222")[c] for c in CAB_CONV])
    ob = criar_ob(tmp_path)

    resultado = _extrair(conv, ob)

    assert [c.nr_convenio for c in resultado.convenios] == ["222", "953035"]
    assert "\n" not in resultado.convenios[1].objeto
