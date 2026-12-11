from datetime import date

import pytest

from monitor.modulos.assistente import contexto, rota

pytestmark = pytest.mark.integracao


@pytest.fixture(scope="module")
def dados_reais():
    return rota.carregar_dados("8105")


def test_contexto_com_os_23_convenios(dados_reais):
    assert dados_reais["ente"]["nome"] == "Florianópolis"
    assert dados_reais["data_recorte"] == date(2026, 12, 4)
    assert len(dados_reais["convenios"]) == 23


def test_953035_traz_os_campos_do_bloco(dados_reais):
    conv = next(c for c in dados_reais["convenios"] if c["nr_convenio"] == "953035")
    assert conv["avaliacao_id"] is not None
    assert conv["data_ultima_liberacao"] == date(2026, 5, 15)
    assert conv["limite_prestacao_estimado"] == date(2027, 2, 20)
    assert conv["acoes"]
    bloco = contexto.formatar_bloco(conv)
    # Valor real do banco; o caso ilustrativo do casos-avaliacao.json usa R$ 805.000,00.
    assert "Falta liberar: R$ 805.093,90" in bloco
    assert "(vence em 11 dias)" in bloco
    assert "Última liberação: 15/05/2026 (há 210 dias)" in bloco
    assert "Prestação de contas: até 20/02/2027 (estimado)" in bloco


def test_ente_sem_convenios_devolve_none():
    assert rota.carregar_dados("0000") is None
