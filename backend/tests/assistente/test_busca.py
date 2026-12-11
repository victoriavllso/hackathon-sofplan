from monitor.modulos.assistente.busca import Indice, tokens

DOCS = [
    "953035 PAVIMENTAÇÃO E DRENAGEM DE VIAS URBANAS Ministério das Cidades",
    "597670 IMPLANTAÇÃO DE CORREDOR DE TRANSPORTE COLETIVO Ministério das Cidades",
    "912480 CONSTRUÇÃO DE CENTRO DE EDUCAÇÃO INFANTIL Ministério da Educação",
]


def test_tokens_sem_acento_sem_maiuscula_e_sem_stopword():
    assert tokens("Qual é a PAVIMENTAÇÃO da Educação?") == ["pavimentacao", "educacao"]


def test_busca_ignora_acento_e_maiuscula():
    indice = Indice(DOCS)
    assert indice.buscar("pavimentacao") == [0]
    assert indice.buscar("EDUCAÇÃO infantil") == [2]


def test_busca_pelo_numero_do_convenio():
    assert Indice(DOCS).buscar("Como está o convênio 597670?") == [1]


def test_mais_relevante_primeiro():
    # "cidades" está em dois; "transporte" só no segundo.
    assert Indice(DOCS).buscar("transporte nas cidades") == [1, 0]


def test_vazio_quando_nao_ha_termo_comum():
    assert Indice(DOCS).buscar("Ministério da Saúde hospital") != []  # "ministerio" é comum
    assert Indice(DOCS).buscar("hospital saúde") == []


def test_vazio_quando_a_consulta_so_tem_stopwords():
    assert Indice(DOCS).buscar("qual o de que") == []


def test_limite_k():
    assert Indice(DOCS).buscar("ministério", k=2) == [0, 1]


def test_indice_vazio():
    assert Indice([]).buscar("qualquer coisa") == []
