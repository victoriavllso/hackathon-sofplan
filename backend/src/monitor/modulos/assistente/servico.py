"""Nota de ação: o código calcula, o LLM só redige, e o código confere.

Fluxo: monta a mensagem com os números já formatados → chama o LLM com timeout de
10 s → valida a resposta (números, normas, formato, dado pessoal) → se algo falhar,
usa o template fixo → grava em `nota_log`. A classificação de risco nunca muda: ela
vem pronta do painel e não depende do texto do LLM.

Falha do LLM ou do log não derruba o endpoint.
"""

from __future__ import annotations

import logging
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
from monitor.modulos.convenios.servico import ConvenioAvaliado, fonte_recorte

from .contexto import entrada_log, mensagem_nota, template_nota
from .llm import TIMEOUT_S, ClienteLLM, RespostaLLM, cliente_padrao
from .prompts import SISTEMA_NOTA
from .validacao import validar_nota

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


def _chamar(cliente: ClienteLLM, mensagem: str, timeout: float) -> RespostaLLM:
    futuro = _EXECUTOR.submit(cliente, SISTEMA_NOTA, mensagem)
    try:
        return futuro.result(timeout=timeout)
    except TimeoutError:
        futuro.cancel()
        raise


def _resposta_llm(
    cliente: ClienteLLM | None, mensagem: str, timeout: float
) -> tuple[RespostaLLM | None, str | None]:
    """Devolve a resposta aproveitável, ou `None` e o motivo do descarte."""
    if cliente is None:
        return None, "sem_chave"
    try:
        resposta = _chamar(cliente, mensagem, timeout)
    except TimeoutError:
        return None, "timeout"
    except Exception as erro:
        logger.warning("falha ao chamar o LLM (%s)", type(erro).__name__)
        return None, "erro_llm"
    if resposta.stop_reason == "refusal":
        return None, "recusa"
    if resposta.stop_reason != "end_turn":
        return None, "resposta_cortada"
    motivo = validar_nota(resposta.texto, mensagem)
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
