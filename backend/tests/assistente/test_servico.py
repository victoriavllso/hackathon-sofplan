import re

import pytest

from monitor.modulos.assistente import prompts
from monitor.modulos.assistente.servico import gerar_nota, responder_chat

FONTE = "Fonte: Portal da Transparência (Convênios), recorte de 04/12/2026."


class LLMFalso:
    modelo = "claude-haiku-5-5"

    def __init__(self, resposta: str | Exception):
        self.resposta = resposta
        self.chamadas: list[tuple[str, str]] = []

    def __call__(self, sistema: str, mensagem: str) -> str:
        self.chamadas.append((sistema, mensagem))
        if isinstance(self.resposta, Exception):
            raise self.resposta
        return self.resposta


class Gravador:
    def __init__(self):
        self.registros: list[dict] = []

    def __call__(self, registro: dict) -> None:
        self.registros.append(registro)


def _gravador_quebrado(registro: dict) -> None:
    raise RuntimeError("banco fora do ar")


def _ordem_na_mensagem(mensagem: str) -> list[str]:
    return re.findall(r"^\[Nº (\d+)\]", mensagem, re.M)


# ---- chat

def test_resposta_valida_do_llm(dados):
    llm = LLMFalso("O [Nº 953035] vence em 11 dias, em 22/12/2026, e faltam R$ 805.000,00.")
    log = Gravador()
    saida = responder_chat("Qual convênio eu preciso olhar primeiro?", dados, llm, log)
    assert saida["gerado_por"] == "llm:claude-haiku-5-5"
    assert saida["texto"].startswith("O [Nº 953035]")
    assert [c["nr_convenio"] for c in saida["convenios"]] == ["953035"]
    assert saida["fonte"] == FONTE


def test_cards_seguem_a_ordem_das_citacoes_e_ignoram_convenio_fora_do_contexto(dados):
    llm = LLMFalso("Veja o [Nº 597670], o [Nº 999999] e o [Nº 953035]; de novo o [Nº 597670].")
    saida = responder_chat("críticos", dados, llm, Gravador())
    assert [c["nr_convenio"] for c in saida["convenios"]] == ["597670", "953035"]


def test_sem_citacao_os_cards_sao_os_achados(dados):
    llm = LLMFalso("Não encontrei isso nos dados do recorte.")
    saida = responder_chat("Como está o convênio 597670?", dados, llm, Gravador())
    assert saida["gerado_por"].startswith("llm")
    assert [c["nr_convenio"] for c in saida["convenios"]] == ["597670"]


def test_system_prompt_do_chat_com_municipio(dados):
    llm = LLMFalso("Não encontrei isso nos dados do recorte.")
    responder_chat("Quais convênios são do Ministério da Saúde?", dados, llm, Gravador())
    sistema, _ = llm.chamadas[0]
    assert "Prefeitura de Florianópolis/SC." in sistema
    assert sistema == prompts.SISTEMA_CHAT.replace("{municipio}", "Florianópolis").replace("{uf}", "SC")


def test_numero_inventado_vira_template(dados):
    llm = LLMFalso("Somando os dois, faltam R$ 32.305.000,00.")
    log = Gravador()
    saida = responder_chat("Somando os dois convênios críticos, quanto falta liberar?", dados, llm, log)
    assert saida["gerado_por"] == "template"
    assert "32.305.000,00" not in saida["texto"]
    assert log.registros[0]["descartado_motivo"] == "numero_inventado"


def test_norma_inventada_vira_template(dados):
    llm = LLMFalso("Pelo art. 59 da Portaria 424, o [Nº 953035] precisa prestar contas.")
    log = Gravador()
    saida = responder_chat("prestação de contas do 953035", dados, llm, log)
    assert saida["gerado_por"] == "template"
    assert log.registros[0]["descartado_motivo"] == "norma_inventada"


@pytest.mark.parametrize("erro", [TimeoutError("10 s"), TypeError("sem chave"), RuntimeError()])
def test_erro_do_llm_vira_template(dados, erro):
    log = Gravador()
    saida = responder_chat("Como está o convênio 597670?", dados, LLMFalso(erro), log)
    assert saida["gerado_por"] == "template"
    assert saida["texto"].startswith("Encontrei 1 convênio(s):")
    assert "[Nº 597670] IMPLANTAÇÃO DE CORREDOR DE TRANSPORTE COLETIVO: Crítico, liberado 40%" in saida["texto"]
    assert [c["nr_convenio"] for c in saida["convenios"]] == ["597670"]
    assert log.registros[0]["descartado_motivo"] == "erro_llm"


def test_resposta_vazia_vira_template(dados):
    log = Gravador()
    saida = responder_chat("Como está o convênio 597670?", dados, LLMFalso("   "), log)
    assert saida["gerado_por"] == "template"
    assert log.registros[0]["descartado_motivo"] == "erro_llm"


def test_sem_chave_vira_template_com_os_3_de_maior_risco(dados):
    log = Gravador()
    saida = responder_chat("hospital", dados, None, log)
    assert saida["gerado_por"] == "template"
    assert saida["texto"].startswith("Não encontrei convênios com esses termos. Os 3 de maior risco:")
    assert [c["nr_convenio"] for c in saida["convenios"]] == ["953035", "597670", "934512"]
    assert log.registros[0]["descartado_motivo"] == "sem_chave"
    assert saida["fonte"] == FONTE


def test_sem_convenios_nao_chama_o_llm(dados):
    dados["convenios"] = []
    llm = LLMFalso("não deveria ser chamado")
    log = Gravador()
    saida = responder_chat("Qual convênio eu preciso olhar primeiro?", dados, llm, log)
    assert llm.chamadas == []
    assert saida["gerado_por"] == "template"
    assert saida["convenios"] == []
    assert log.registros[0]["convenios_contexto"] == []


def test_log_do_chat(dados):
    llm = LLMFalso("O [Nº 953035] vence em 11 dias.")
    log = Gravador()
    responder_chat("Qual convênio eu preciso olhar primeiro?", dados, llm, log)
    assert len(log.registros) == 1
    registro = log.registros[0]
    assert registro["cod_siafi_ente"] == "8105"
    assert registro["pergunta"] == "Qual convênio eu preciso olhar primeiro?"
    assert registro["convenios_citados"] == ["953035"]
    assert registro["gerado_por"] == "llm:claude-haiku-5-5"
    assert registro["descartado_motivo"] is None
    assert isinstance(registro["latencia_ms"], int)


def test_todos_os_convenios_vao_para_a_mensagem_achado_primeiro_depois_por_risco(dados):
    llm = LLMFalso("Não encontrei isso nos dados do recorte.")
    log = Gravador()
    responder_chat("centro de educação infantil", dados, llm, log)
    _, mensagem = llm.chamadas[0]
    # 912480 (verde) é o achado; depois vermelho (11 dias, 140 dias) e amarelo.
    esperado = ["912480", "953035", "597670", "934512"]
    assert _ordem_na_mensagem(mensagem) == esperado
    assert log.registros[0]["convenios_contexto"] == esperado
    assert mensagem.endswith("Pergunta do gestor: centro de educação infantil")


def test_sem_achado_a_mensagem_vai_por_risco(dados):
    llm = LLMFalso("Não encontrei isso nos dados do recorte.")
    responder_chat("hospital", dados, llm, Gravador())
    assert _ordem_na_mensagem(llm.chamadas[0][1]) == ["953035", "597670", "934512", "912480"]


def test_valor_global_total_somado_quando_falta_nos_kpis(dados):
    del dados["kpis"]["valor_global_total"]
    llm = LLMFalso("ok")
    responder_chat("hospital", dados, llm, Gravador())
    # 2.875.000 + 52.500.000 + 3.200.000 + 780.000
    assert "de R$ 59.355.000,00 em convênios no painel." in llm.chamadas[0][1]


def test_erro_ao_gravar_log_nao_derruba_o_chat(dados, caplog):
    llm = LLMFalso("O [Nº 953035] vence em 11 dias.")
    saida = responder_chat("Qual convênio eu preciso olhar primeiro?", dados, llm, _gravador_quebrado)
    assert saida["gerado_por"].startswith("llm")
    assert "Falha ao gravar o log do assistente" in caplog.text


# ---- nota

NOTA_OK = (
    "O [Nº 953035] vence em 22/12/2026 (11 dias) com 72% liberado e faltam R$ 805.000,00.\n"
    "Ações:\n- Solicitar ao concedente a prorrogação da vigência antes de 22/12/2026"
)


def test_nota_com_llm(convenios, dados, casos):
    llm = LLMFalso(NOTA_OK)
    log = Gravador()
    saida = gerar_nota(convenios[0], dados, llm, log)
    assert saida == {
        "nr_convenio": "953035",
        "texto": NOTA_OK,
        "fonte": FONTE,
        "gerado_por": "llm:claude-haiku-5-5",
    }
    sistema, mensagem = llm.chamadas[0]
    assert sistema == prompts.SISTEMA_NOTA
    assert mensagem == casos["B01"]["mensagem"]


def test_nota_template_sem_chave(convenios, dados):
    log = Gravador()
    saida = gerar_nota(convenios[0], dados, None, log)
    assert saida["gerado_por"] == "template"
    assert saida["texto"] == (
        "[Nº 953035] está Crítico: vence em até 60 dias com menos de 80% liberado."
        " Falta liberar R$ 805.000,00; vigência até 22/12/2026 (vence em 11 dias).\n"
        "Ações:\n"
        "- Solicitar ao concedente a prorrogação da vigência antes de 22/12/2026\n"
        "- Cobrar do concedente a liberação do valor restante\n"
        "- Organizar a documentação da prestação de contas"
    )
    assert log.registros[0]["descartado_motivo"] == "sem_chave"


def test_nota_template_sem_acoes(convenios, dados):
    saida = gerar_nota(convenios[2], dados, None, Gravador())
    assert "Falta liberar R$ 640.000,00" in saida["texto"]
    assert saida["texto"].endswith("Ações:\n- Sem ação urgente; acompanhar no próximo recorte.")


def test_nota_com_numero_inventado_vira_template(convenios, dados):
    log = Gravador()
    saida = gerar_nota(convenios[0], dados, LLMFalso("Faltam R$ 805 mil.\nAções:\n- x"), log)
    assert saida["gerado_por"] == "template"
    assert log.registros[0]["descartado_motivo"] == "numero_inventado"


def test_log_da_nota_sem_dado_fora_da_lista_branca(convenios, dados):
    log = Gravador()
    gerar_nota(convenios[3], dados, LLMFalso(TimeoutError()), log)
    registro = log.registros[0]
    assert registro["nr_convenio"] == "934512"
    assert registro["avaliacao_id"] == 104
    assert registro["descartado_motivo"] == "erro_llm"
    assert "cnpj_convenente" not in registro["entrada_json"]
    assert "numero_processo" not in registro["entrada_json"]


def test_erro_ao_gravar_log_nao_derruba_a_nota(convenios, dados):
    saida = gerar_nota(convenios[0], dados, LLMFalso(NOTA_OK), _gravador_quebrado)
    assert saida["texto"] == NOTA_OK
