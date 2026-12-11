import pytest

from monitor.modulos.assistente.validacao import (
    normas_ok,
    numeros_fora_do_contexto,
    numeros_ok,
)


@pytest.fixture
def ctx(casos) -> str:
    return casos["A09"]["mensagem"]


def test_valor_copiado_passa(ctx):
    assert numeros_ok("Faltam R$ 805.000,00 no [Nº 953035].", ctx)


def test_valor_sem_espaco_depois_do_cifrao_passa(ctx):
    assert numeros_ok("Faltam R$805.000,00.", ctx)


def test_valor_abreviado_falha(ctx):
    assert numeros_fora_do_contexto("Faltam R$ 805 mil.", ctx) == ["R$ 805 mil", "805 mil"]
    assert not numeros_ok("Faltam 805 mil reais.", ctx)


def test_soma_inventada_falha(ctx):
    assert not numeros_ok("Somados, faltam R$ 32.305.000,00.", ctx)
    assert not numeros_ok("Somados, faltam 32.305.000,00.", ctx)


def test_percentual_data_e_dias(ctx):
    assert numeros_ok("Liberado 72%, vence em 22/12/2026, em 11 dias, há 210 dias.", ctx)
    assert numeros_ok("Liberado 72 %.", ctx)
    assert not numeros_ok("Liberado 73%.", ctx)
    assert not numeros_ok("Vence em 23/12/2026.", ctx)
    assert not numeros_ok("Vence em 12 dias.", ctx)


def test_numero_nao_casa_dentro_de_outro(ctx):
    assert not numeros_ok("Vence em 1 dias.", ctx)  # só existe "11 dias"
    assert not numeros_ok("Liberado 2%.", ctx)  # só existe "72%"
    assert not numeros_ok("Faltam R$ 5.000,00.", ctx)  # só existe "R$ 805.000,00"


def test_texto_sem_numero_passa(ctx):
    assert numeros_ok("Não encontrei isso nos dados do recorte.", ctx)


def test_norma_fora_do_contexto_falha(ctx):
    assert not normas_ok("Pelo art. 59 da Portaria 424, o prazo é de 60 dias.", ctx)
    assert not normas_ok("Veja a Lei 14.133/2021.", ctx)


def test_norma_presente_no_contexto_passa():
    contexto = "Ações sugeridas: prestar contas conforme o art. 59 da Portaria 424"
    assert normas_ok("Siga o art. 59 da Portaria 424.", contexto)
    assert not normas_ok("Siga o art. 60 da Portaria 424.", contexto)


def test_mencao_sem_numero_depende_da_palavra_no_contexto():
    assert normas_ok("Não cito lei nenhuma.", "sem acrescentar prazo, lei, portaria ou órgão")
    assert not normas_ok("Há um decreto sobre isso.", "sem acrescentar prazo, lei, portaria")


def test_palavras_parecidas_nao_contam_como_norma(ctx):
    assert normas_ok("O leilão e a arte da obra não estão no recorte.", ctx)
