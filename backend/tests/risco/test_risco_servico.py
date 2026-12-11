from monitor.modulos.risco.servico import ordenar


def _conv(nr, cor, dias):
    return {"nr_convenio": nr, "cor": cor, "dias_para_vencer": dias}


def test_ordena_por_cor_e_depois_por_dias_para_vencer():
    entrada = [
        _conv("a", "VERDE", 10),
        _conv("b", "AMARELO", 90),
        _conv("c", "VERMELHO", 40),
        _conv("d", "AMARELO", 30),
        _conv("e", "VERMELHO", -5),
        _conv("f", "VERMELHO", 11),
    ]

    resultado = [c["nr_convenio"] for c in ordenar(entrada)]

    assert resultado == ["e", "f", "c", "d", "b", "a"]


def test_empate_desfeito_pelo_numero_do_convenio():
    entrada = [_conv("2", "VERDE", 5), _conv("1", "VERDE", 5)]

    assert [c["nr_convenio"] for c in ordenar(entrada)] == ["1", "2"]


def test_nao_altera_a_lista_de_entrada():
    entrada = [_conv("b", "VERDE", 1), _conv("a", "VERMELHO", 1)]

    ordenar(entrada)

    assert [c["nr_convenio"] for c in entrada] == ["b", "a"]
