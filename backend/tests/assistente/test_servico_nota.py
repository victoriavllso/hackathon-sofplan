"""Geração da nota: LLM falso, fallback, timeout, validação e log."""

import logging
import time

import pytest
from apoio_monitor import RECORTE, REF, GravadorFalso, dados_painel

from monitor.modulos.assistente.contexto import template_nota
from monitor.modulos.assistente.llm import RespostaLLM
from monitor.modulos.assistente.servico import gerar_nota
from monitor.modulos.convenios.servico import montar_painel, obter_item

ITEM = obter_item(montar_painel(dados_painel(), data_referencia=REF), "953035")
VALIDA = (
    "[Nº 953035] vence em 11 dias, em 22/12/2026, com 72% liberado. "
    "Falta liberar R$ 805.000,00.\nAções:\n"
    "- Solicitar a prorrogação antes de 22/12/2026\n- Cobrar a liberação\n- Organizar a prestação"
)


def _llm(texto=VALIDA, stop_reason="end_turn"):
    chamadas = []

    def cliente(sistema, mensagem):
        chamadas.append((sistema, mensagem))
        return RespostaLLM(texto=texto, stop_reason=stop_reason, modelo="claude-haiku-5-5")

    cliente.chamadas = chamadas
    return cliente


def _gerar(cliente, gravador=None, **kw):
    return gerar_nota(
        ITEM,
        data_referencia=REF,
        data_recorte=RECORTE,
        cliente=cliente,
        gravar=gravador or GravadorFalso(),
        **kw,
    )


def test_resposta_valida_do_llm_e_usada():
    nota = _gerar(_llm())

    assert nota.texto == VALIDA
    assert nota.gerado_por == "llm:claude-haiku-5-5"
    assert nota.descartado_motivo is None
    assert nota.fonte == "Fonte: Portal da Transparência (Convênios), recorte de 04/12/2026."


def test_llm_recebe_o_system_prompt_e_a_mensagem_do_convenio():
    cliente = _llm()

    _gerar(cliente)

    sistema, mensagem = cliente.chamadas[0]
    assert sistema.startswith("Você escreve a nota de ação")
    assert "[Nº 953035]" in mensagem
    assert "<convenio>" in mensagem


@pytest.mark.parametrize(
    ("cliente", "motivo"),
    [
        (None, "sem_chave"),
        (_llm(texto=VALIDA + " Faltam R$ 805 mil."), "numero_inventado"),
        (_llm(texto=VALIDA.replace("Ações:", "Ver art. 59.\nAções:")), "norma_inventada"),
        (_llm(stop_reason="refusal"), "recusa"),
        (_llm(stop_reason="max_tokens"), "resposta_cortada"),
        (_llm(texto=""), "resposta_vazia"),
    ],
)
def test_casos_que_caem_no_template(cliente, motivo):
    nota = _gerar(cliente)

    assert nota.texto == template_nota(ITEM)
    assert nota.gerado_por == "template"
    assert nota.descartado_motivo == motivo


def test_erro_do_llm_cai_no_template_sem_vazar_detalhe(caplog):
    def cliente(sistema, mensagem):
        raise ConnectionError("falha com sk-ant-chave-vazada")

    caplog.set_level(logging.DEBUG)
    nota = _gerar(cliente)

    assert nota.gerado_por == "template"
    assert nota.descartado_motivo == "erro_llm"
    assert "sk-ant-chave-vazada" not in caplog.text


def test_llm_que_lanca_timeout_cai_no_template():
    def cliente(sistema, mensagem):
        raise TimeoutError

    assert _gerar(cliente).descartado_motivo == "timeout"


def test_llm_lento_e_interrompido_pelo_timeout():
    def lento(sistema, mensagem):
        time.sleep(2)
        return RespostaLLM(texto=VALIDA, stop_reason="end_turn", modelo="m")

    inicio = time.monotonic()
    nota = _gerar(lento, timeout=0.2)

    assert time.monotonic() - inicio < 1.5
    assert nota.descartado_motivo == "timeout"
    assert nota.gerado_por == "template"


def test_cada_chamada_grava_no_log():
    gravador = GravadorFalso()

    _gerar(_llm(), gravador)
    _gerar(None, gravador)

    assert [r.gerado_por for r in gravador.registros] == ["llm:claude-haiku-5-5", "template"]
    primeiro = gravador.registros[0]
    assert primeiro.nr_convenio == "953035"
    assert primeiro.saida_texto == VALIDA
    assert primeiro.descartado_motivo is None
    assert primeiro.latencia_ms is not None and primeiro.latencia_ms >= 0
    assert "objeto" not in primeiro.entrada_json
    assert gravador.registros[1].descartado_motivo == "sem_chave"


def test_falha_ao_gravar_o_log_nao_derruba_a_nota(caplog):
    gravador = GravadorFalso(falha=RuntimeError("banco caiu senha=xyz"))
    caplog.set_level(logging.DEBUG)

    nota = _gerar(_llm(), gravador)

    assert nota.gerado_por.startswith("llm")
    assert "senha=xyz" not in caplog.text


def test_llm_nao_muda_a_classificacao():
    texto = VALIDA.replace("vence em 11 dias", "está No prazo e vence em 11 dias")

    nota = _gerar(_llm(texto=texto))

    assert ITEM.avaliacao.cor.value == "VERMELHO"
    assert nota.nr_convenio == "953035"
