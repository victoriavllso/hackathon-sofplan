"""Nota de ação e chat: o código calcula, o LLM só redige, e o código confere.

Fluxo: monta a mensagem com os números já formatados → chama o LLM com timeout de
10 s → valida a resposta (números, normas, formato, dado pessoal) → se algo falhar,
usa o template fixo → grava em `nota_log`. A classificação de risco nunca muda: ela
vem pronta do painel e não depende do texto do LLM.

Chat: busca BM25 ordena os convênios do painel (achados primeiro, depois por risco),
todos vão para a mensagem, o LLM responde, a validação confere contra os dados (sem a
pergunta) e, se algo falhar, sai o template. Grava em `chat_log`.

Falha do LLM ou do log não derruba o endpoint.
"""

from __future__ import annotations

import logging
import re
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date
from typing import Annotated, Any, Final

from fastapi import Depends
from psycopg.types.json import Jsonb

from monitor.compartilhado.banco import Conectar, fabrica_de_conexao
from monitor.compartilhado.config import Configuracao, obter_configuracao
from monitor.compartilhado.erros import DadosIndisponiveis
from monitor.modulos.convenios.servico import ConvenioAvaliado, Painel, fonte_recorte

from .busca import Indice
from .contexto import (
    LIMITE_CARDS,
    dados_chat,
    entrada_log,
    limpar_pergunta,
    mensagem_chat,
    mensagem_nota,
    sistema_chat,
    template_chat,
    template_nota,
    texto_busca,
)
from .llm import TIMEOUT_S, ClienteLLM, RespostaLLM, cliente_padrao
from .prompts import SISTEMA_NOTA
from .validacao import validar_chat, validar_nota

logger = logging.getLogger("monitor.assistente")

# Poucas threads: só o LLM roda aqui, com timeout. Uma chamada presa não trava a API.
_EXECUTOR: Final = ThreadPoolExecutor(max_workers=4, thread_name_prefix="llm")


@dataclass(frozen=True, slots=True)
class RegistroNota:
    nr_convenio: str
    entrada_json: dict[str, Any]
    saida_texto: str
    gerado_por: str
    descartado_motivo: str | None
    latencia_ms: int


@dataclass(frozen=True, slots=True)
class NotaGerada:
    nr_convenio: str
    texto: str
    fonte: str
    gerado_por: str
    descartado_motivo: str | None


GravadorNota = Callable[[RegistroNota], None]


def _chamar(cliente: ClienteLLM, sistema: str, mensagem: str, timeout: float) -> RespostaLLM:
    futuro = _EXECUTOR.submit(cliente, sistema, mensagem)
    try:
        return futuro.result(timeout=timeout)
    except TimeoutError:
        futuro.cancel()
        raise


def _resposta_llm(
    cliente: ClienteLLM | None,
    mensagem: str,
    timeout: float,
    *,
    sistema: str = SISTEMA_NOTA,
    contexto: str | None = None,
    validar: Callable[[str, str], str | None] = validar_nota,
) -> tuple[RespostaLLM | None, str | None]:
    """Devolve a resposta aproveitável, ou `None` e o motivo do descarte.

    `contexto` é o texto contra o qual a resposta é validada (padrão: a própria mensagem).
    """
    if cliente is None:
        return None, "sem_chave"
    try:
        resposta = _chamar(cliente, sistema, mensagem, timeout)
    except TimeoutError:
        return None, "timeout"
    except Exception as erro:
        logger.warning("falha ao chamar o LLM (%s)", type(erro).__name__)
        return None, "erro_llm"
    if resposta.stop_reason == "refusal":
        return None, "recusa"
    if resposta.stop_reason != "end_turn":
        return None, "resposta_cortada"
    motivo = validar(resposta.texto, mensagem if contexto is None else contexto)
    return (None, motivo) if motivo else (resposta, None)


def gerar_nota(
    item: ConvenioAvaliado,
    *,
    data_referencia: date,
    data_recorte: date,
    cliente: ClienteLLM | None,
    gravar: GravadorNota,
    timeout: float = TIMEOUT_S,
    relogio: Callable[[], float] = time.monotonic,
) -> NotaGerada:
    mensagem = mensagem_nota(item, data_referencia=data_referencia, data_recorte=data_recorte)
    inicio = relogio()
    resposta, motivo = _resposta_llm(cliente, mensagem, timeout)
    latencia_ms = max(0, int((relogio() - inicio) * 1000))

    if resposta is not None:
        texto, gerado_por = resposta.texto.strip(), f"llm:{resposta.modelo}"
    else:
        texto, gerado_por = template_nota(item), "template"

    nr = item.registro.nr_convenio
    try:
        gravar(
            RegistroNota(
                nr_convenio=nr,
                entrada_json=entrada_log(
                    item, data_referencia=data_referencia, data_recorte=data_recorte
                ),
                saida_texto=texto,
                gerado_por=gerado_por,
                descartado_motivo=motivo,
                latencia_ms=latencia_ms,
            )
        )
    except Exception as erro:
        logger.error("falha ao gravar nota_log (%s)", type(erro).__name__)

    return NotaGerada(
        nr_convenio=nr,
        texto=texto,
        fonte=fonte_recorte(data_recorte),
        gerado_por=gerado_por,
        descartado_motivo=motivo,
    )


# ---------------------------------------------------------------------- chat
SEM_CONVENIOS: Final = "Não há convênios no painel para a data de referência."
_CITACAO: Final = re.compile(r"\[N[º°o]\.?\s*([0-9A-Za-z.\-]{1,30})\]")


@dataclass(frozen=True, slots=True)
class RegistroChat:
    cod_siafi_ente: str
    data_referencia: date
    pergunta: str
    convenios_contexto: tuple[str, ...]
    convenios_citados: tuple[str, ...]
    saida_texto: str
    gerado_por: str
    descartado_motivo: str | None
    latencia_ms: int


@dataclass(frozen=True, slots=True)
class RespostaChat:
    texto: str
    convenios: tuple[ConvenioAvaliado, ...]
    fonte: str
    gerado_por: str
    descartado_motivo: str | None


GravadorChat = Callable[[RegistroChat], None]


def ordenar_por_busca(
    pergunta: str, itens: tuple[ConvenioAvaliado, ...]
) -> tuple[list[ConvenioAvaliado], list[ConvenioAvaliado]]:
    """(achados pela busca, todos: achados primeiro e depois o resto na ordem de risco)."""
    posicoes = Indice([texto_busca(item) for item in itens]).buscar(pergunta)
    achados = [itens[i] for i in posicoes]
    vistos = set(posicoes)
    return achados, achados + [item for i, item in enumerate(itens) if i not in vistos]


def _citados(texto: str, ordem: list[ConvenioAvaliado]) -> list[ConvenioAvaliado]:
    por_numero = {item.registro.nr_convenio: item for item in ordem}
    numeros = dict.fromkeys(n for n in _CITACAO.findall(texto) if n in por_numero)
    return [por_numero[n] for n in numeros]


def responder_chat(
    painel: Painel,
    pergunta: str,
    *,
    cliente: ClienteLLM | None,
    gravar: GravadorChat,
    timeout: float = TIMEOUT_S,
    relogio: Callable[[], float] = time.monotonic,
) -> RespostaChat:
    ente = painel.ente
    if ente is None:
        raise DadosIndisponiveis()
    pergunta = limpar_pergunta(pergunta)
    inicio = relogio()
    motivo: str | None = None

    if not painel.itens:
        texto, cards, ordem, gerado_por = SEM_CONVENIOS, [], [], "template"
    else:
        achados, ordem = ordenar_por_busca(pergunta, painel.itens)
        dados = dados_chat(painel, ente, ordem)
        resposta, motivo = _resposta_llm(
            cliente,
            mensagem_chat(dados, pergunta),
            timeout,
            sistema=sistema_chat(ente),
            contexto=dados,
            validar=validar_chat,
        )
        if resposta is not None:
            texto, gerado_por = resposta.texto.strip(), f"llm:{resposta.modelo}"
            cards = _citados(texto, ordem) or achados[:LIMITE_CARDS]
        else:
            gerado_por = "template"
            texto, cards = template_chat(achados, list(painel.itens))
    latencia_ms = max(0, int((relogio() - inicio) * 1000))

    try:
        gravar(
            RegistroChat(
                cod_siafi_ente=ente.cod_siafi,
                data_referencia=painel.data_referencia,
                pergunta=pergunta,
                convenios_contexto=tuple(i.registro.nr_convenio for i in ordem),
                convenios_citados=tuple(i.registro.nr_convenio for i in cards),
                saida_texto=texto,
                gerado_por=gerado_por,
                descartado_motivo=motivo,
                latencia_ms=latencia_ms,
            )
        )
    except Exception as erro:
        logger.error("falha ao gravar chat_log (%s)", type(erro).__name__)

    return RespostaChat(
        texto=texto,
        convenios=tuple(cards),
        fonte=fonte_recorte(painel.data_recorte),
        gerado_por=gerado_por,
        descartado_motivo=motivo,
    )


# ---------------------------------------------------------------- infraestrutura
SQL_NOTA_LOG: Final = """
INSERT INTO nota_log (nr_convenio, entrada_json, saida_texto, gerado_por,
                      descartado_motivo, latencia_ms)
VALUES (%s, %s, %s, %s, %s, %s)
"""


def gravador_postgres(conectar: Conectar) -> GravadorNota:
    def gravar(registro: RegistroNota) -> None:
        with conectar() as conn:
            conn.execute(
                SQL_NOTA_LOG,
                (
                    registro.nr_convenio,
                    Jsonb(registro.entrada_json),
                    registro.saida_texto,
                    registro.gerado_por,
                    registro.descartado_motivo,
                    registro.latencia_ms,
                ),
            )

    return gravar


SQL_CHAT_LOG: Final = """
INSERT INTO chat_log (cod_siafi_ente, data_referencia, pergunta, convenios_contexto,
                      convenios_citados, saida_texto, gerado_por, descartado_motivo,
                      latencia_ms)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
"""


def gravador_chat_postgres(conectar: Conectar) -> GravadorChat:
    def gravar(registro: RegistroChat) -> None:
        with conectar() as conn:
            conn.execute(
                SQL_CHAT_LOG,
                (
                    registro.cod_siafi_ente,
                    registro.data_referencia,
                    registro.pergunta,
                    list(registro.convenios_contexto),
                    list(registro.convenios_citados),
                    registro.saida_texto,
                    registro.gerado_por,
                    registro.descartado_motivo,
                    registro.latencia_ms,
                ),
            )

    return gravar


def _chat_sem_banco(registro: RegistroChat) -> None:
    logger.warning("chat_log não gravado: banco não configurado")


def obter_gravador_chat(
    config: Annotated[Configuracao, Depends(obter_configuracao)],
) -> GravadorChat:
    if config.database_url is None:
        return _chat_sem_banco
    return gravador_chat_postgres(fabrica_de_conexao(config.database_url))


def _sem_banco(registro: RegistroNota) -> None:
    logger.warning("nota_log não gravado: banco não configurado")


def obter_gravador_nota(
    config: Annotated[Configuracao, Depends(obter_configuracao)],
) -> GravadorNota:
    if config.database_url is None:
        return _sem_banco
    return gravador_postgres(fabrica_de_conexao(config.database_url))


def obter_cliente_llm(
    config: Annotated[Configuracao, Depends(obter_configuracao)],
) -> ClienteLLM | None:
    return cliente_padrao(config)
