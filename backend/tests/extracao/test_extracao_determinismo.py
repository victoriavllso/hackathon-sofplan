"""Idempotência do processamento: mesma entrada, mesma saída, em qualquer ordem."""

import random

from ajudantes_extracao import FILTRO, criar_par, linha_conv, linha_ob

from monitor.modulos.extracao.servico import extrair


def _cenario():
    convenios = [linha_conv(nr=str(n), liberado="100,00") for n in (30, 10, 20, 40)]
    convenios.append(linha_conv(nr="99", codigo="123.456.789-09", tipo="Pessoa Física"))
    ordens = [linha_ob(nr=str(n), numero=f"OB{n}", valor="100,00") for n in (30, 10, 20)]
    return convenios, ordens


def _rodar(tmp_path, convenios, ordens):
    conv, ob = criar_par(tmp_path, convenios, ordens)
    return extrair(arquivo_convenios=conv, arquivo_ordens=ob, filtro=FILTRO)


def test_rodar_duas_vezes_da_exatamente_o_mesmo_resultado(tmp_path):
    convenios, ordens = _cenario()

    assert _rodar(tmp_path, convenios, ordens) == _rodar(tmp_path, convenios, ordens)


def test_a_ordem_das_linhas_no_arquivo_nao_muda_o_resultado(tmp_path):
    convenios, ordens = _cenario()
    esperado = _rodar(tmp_path, convenios, ordens)

    for semente in range(5):
        aleatorio = random.Random(semente)
        embaralhados_c = aleatorio.sample(convenios, len(convenios))
        embaralhadas_o = aleatorio.sample(ordens, len(ordens))
        resultado = _rodar(tmp_path, embaralhados_c, embaralhadas_o)

        # a posição de uma linha no arquivo só altera o número da linha das rejeições
        assert resultado.convenios == esperado.convenios
        assert resultado.ordens == esperado.ordens


def test_saida_vem_ordenada_por_numero(tmp_path):
    convenios, ordens = _cenario()

    resultado = _rodar(tmp_path, convenios, ordens)

    assert [c.nr_convenio for c in resultado.convenios] == ["10", "20", "30", "40"]
    assert [o.numero_ob for o in resultado.ordens] == ["OB10", "OB20", "OB30"]
