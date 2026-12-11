import json
import re
from decimal import Decimal

from monitor.modulos.assistente import contexto


def _blocos_do_caso(mensagem: str, tag: str) -> list[str]:
    miolo = re.search(rf"<{tag}>\n(.*)\n</{tag}>", mensagem, re.S).group(1)
    return miolo.split("\n\n")


def test_mensagem_da_nota_identica_ao_caso_b01(convenios, dados, casos):
    mensagem = contexto.mensagem_nota(
        convenios[0], dados["data_referencia"], dados["data_recorte"]
    )
    assert mensagem.splitlines() == casos["B01"]["mensagem"].splitlines()


def test_os_4_blocos_identicos_aos_da_mensagem_do_caso_a01(convenios, casos):
    esperados = _blocos_do_caso(casos["A01"]["mensagem"], "convenios")
    assert [contexto.formatar_bloco(c) for c in convenios] == esperados


def test_bloco_municipio_identico_ao_caso_a01(dados, casos):
    esperado = _blocos_do_caso(casos["A01"]["mensagem"], "municipio")[0]
    assert contexto.bloco_municipio(dados["ente"], dados["kpis"]) == esperado


def test_falta_liberar_do_verde_vem_de_global_menos_liberado(convenios):
    verde = convenios[2]
    assert verde["valor_sob_risco"] == 0
    assert "Falta liberar: R$ 640.000,00" in contexto.formatar_bloco(verde)


def test_objeto_cortado_nos_sublinhados():
    assert contexto.sanitizar_objeto("REFORMA DA ESCOLA _______ ANA LUCIA") == "REFORMA DA ESCOLA"


def test_objeto_limitado_a_200_caracteres():
    saida = contexto.sanitizar_objeto("A" * 500)
    assert len(saida) == 200
    assert saida.endswith("…")


def test_coluna_fora_da_lista_branca_nao_entra(convenios):
    conv = convenios[0]
    bloco = contexto.formatar_bloco(conv)
    assert conv["cnpj_convenente"] not in bloco
    assert conv["numero_processo"] not in bloco
    entrada = contexto.sanitizado(conv)
    assert "cnpj_convenente" not in entrada
    assert "numero_processo" not in entrada
    json.dumps(entrada)  # serializável para o entrada_json


def test_sanitizado_tambem_corta_o_objeto():
    entrada = contexto.sanitizado({"nr_convenio": "1", "objeto": "OBRA _____ JOSÉ"})
    assert entrada == {"nr_convenio": "1", "objeto": "OBRA"}


def test_linhas_opcionais_somem_sem_dado(convenios):
    conv = dict(convenios[0], data_ultima_liberacao=None, limite_prestacao_estimado=None, acoes=[])
    bloco = contexto.formatar_bloco(conv)
    assert "Última liberação" not in bloco
    assert "Prestação de contas" not in bloco
    assert bloco.endswith("Ações sugeridas: nenhuma")


def test_vigencia_vencida(convenios):
    conv = dict(convenios[0], dias_para_vencer=-30)
    assert "(vencida há 30 dias)" in contexto.formatar_bloco(conv)


def test_formatos():
    assert contexto.formatar_reais(Decimal("1234567.891")) == "R$ 1.234.567,89"
    assert contexto.formatar_reais(0) == "R$ 0,00"
    assert contexto.formatar_pct(0.725) == "73%"
    assert contexto.formatar_data("2026-12-22") == "22/12/2026"
