"""POST /api/assistente/perguntar."""

import pytest
from apoio_monitor import cabecalho, dados_painel, montar_ambiente

from monitor.modulos.assistente.llm import RespostaLLM


@pytest.fixture
def amb():
    return montar_ambiente()


def _post(amb, pergunta="Como está a pavimentação?", **kw):
    return amb.cliente.post(
        "/api/assistente/perguntar",
        headers=kw.pop("headers", cabecalho()),
        json=kw.pop("json", {"pergunta": pergunta}),
        **kw,
    )


def test_sem_llm_responde_com_template_e_cards_dos_achados(amb):
    resposta = _post(amb)

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["gerado_por"] == "template"
    assert corpo["texto"].startswith("Encontrei 1 convênio(s):\n• [Nº 953035]")
    assert [c["nr_convenio"] for c in corpo["convenios"]] == ["953035"]
    card = corpo["convenios"][0]
    assert card["saldo_a_liberar"] == "805000.00"
    assert card["dias_sem_liberacao"] == 210
    assert corpo["fonte"] == "Fonte: Portal da Transparência (Convênios), recorte de 04/12/2026."
    assert corpo["requer_revisao"] is True


def test_sem_achados_o_template_lista_os_3_de_maior_risco(amb):
    corpo = _post(amb, pergunta="hospital veterinário").json()

    assert corpo["texto"].startswith("Não encontrei convênios com esses termos.")
    assert len(corpo["convenios"]) == 3


def test_com_llm_valido_usa_o_texto_e_os_citados_viram_cards(amb):
    mensagens = []

    def llm(sistema, mensagem):
        mensagens.append((sistema, mensagem))
        return RespostaLLM(
            "Olhe primeiro o [Nº 953035]: vence em 11 dias e falta liberar R$ 805.000,00. "
            "Depois o [Nº 597670].",
            "end_turn",
            "claude-haiku-5-5",
        )

    amb.llm[0] = llm

    corpo = _post(amb).json()

    assert corpo["gerado_por"] == "llm:claude-haiku-5-5"
    assert [c["nr_convenio"] for c in corpo["convenios"]] == ["953035", "597670"]
    sistema, mensagem = mensagens[0]
    assert "Florianópolis/SC" in sistema and "{municipio}" not in sistema
    # Todos os convênios do painel vão; o achado pela busca vem primeiro.
    assert mensagem.index("[Nº 953035]") < mensagem.index("[Nº 597670]")
    assert "[Nº 100001]" not in mensagem  # fora do escopo do painel
    assert mensagem.endswith("Pergunta do gestor: Como está a pavimentação?")


def test_numero_inventado_cai_no_template(amb):
    amb.llm[0] = lambda s, m: RespostaLLM("Falta liberar R$ 805 mil.", "end_turn", "m")

    _post(amb)

    assert amb.gravador_chat.registros[0].gerado_por == "template"
    assert amb.gravador_chat.registros[0].descartado_motivo == "numero_inventado"


def test_numero_escrito_na_pergunta_nao_legitima_a_resposta(amb):
    amb.llm[0] = lambda s, m: RespostaLLM("O [Nº 953035] tem R$ 9.999,99.", "end_turn", "m")

    _post(amb, pergunta="O 953035 tem R$ 9.999,99?")

    assert amb.gravador_chat.registros[0].descartado_motivo == "numero_inventado"


def test_llm_que_falha_nao_derruba_o_endpoint(amb):
    def explode(sistema, mensagem):
        raise RuntimeError("upstream 529")

    amb.llm[0] = explode

    resposta = _post(amb)

    assert resposta.status_code == 200
    assert resposta.json()["gerado_por"] == "template"


def test_grava_chat_log_e_falha_no_log_nao_derruba(amb):
    _post(amb)
    registro = amb.gravador_chat.registros[0]
    assert registro.cod_siafi_ente == "8105"
    assert registro.convenios_citados == ("953035",)
    assert registro.convenios_contexto[0] == "953035"

    amb.gravador_chat.falha = RuntimeError("x")
    assert _post(amb).status_code == 200


def test_cpf_na_pergunta_nao_vai_ao_llm_nem_ao_log(amb):
    mensagens = []
    amb.llm[0] = lambda s, m: mensagens.append(m) or RespostaLLM("ok", "end_turn", "m")

    _post(amb, pergunta="Convênio do 123.456.789-09")

    assert "123.456.789-09" not in mensagens[0]
    assert "123.456.789-09" not in amb.gravador_chat.registros[0].pergunta


def test_sem_convenios_nao_chama_o_llm(amb):
    chamadas = []
    amb.llm[0] = lambda s, m: chamadas.append(1)
    amb.painel.dados = dados_painel(convenios=())

    corpo = _post(amb).json()

    assert chamadas == []
    assert corpo["convenios"] == []
    assert corpo["gerado_por"] == "template"


@pytest.mark.parametrize(
    "corpo",
    [{"pergunta": "oi"}, {"pergunta": "x" * 501}, {}, {"pergunta": "abc", "extra": 1}],
)
def test_corpo_invalido_da_422(amb, corpo):
    assert _post(amb, json=corpo).status_code == 422


def test_sem_token_da_401(amb):
    assert _post(amb, headers={}).status_code == 401


def test_sem_dados_da_503(amb):
    amb.painel.dados = dados_painel(carga=None)

    assert _post(amb).status_code == 503
