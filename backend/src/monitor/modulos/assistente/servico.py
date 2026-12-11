"""Chat e nota de ação. Recebem dados, cliente LLM e gravador de log por parâmetro."""

import logging
import re
import time
from collections.abc import Callable
from decimal import Decimal

from monitor.modulos.assistente import contexto, prompts, validacao
from monitor.modulos.assistente.busca import Indice
from monitor.modulos.assistente.llm import ClienteLLM
from monitor.modulos.risco import servico as risco

logger = logging.getLogger(__name__)

GravarLog = Callable[[dict], None]

LIMITE_CARDS = 3
SEM_ACAO = "- Sem ação urgente; acompanhar no próximo recorte."
SEM_CONVENIOS = "Não há convênios no painel para a data de referência."
_CITACAO = re.compile(r"\[N[º°o]\.?\s*(\d+)\]")


def fonte(data_recorte) -> str:
    return (
        "Fonte: Portal da Transparência (Convênios),"
        f" recorte de {contexto.formatar_data(data_recorte)}."
    )


def _ms(inicio: float) -> int:
    return round((time.perf_counter() - inicio) * 1000)


def _gravar(gravar_log: GravarLog, registro: dict) -> None:
    """Falha ao gravar o log não derruba a resposta."""
    try:
        gravar_log(registro)
    except Exception:
        logger.exception("Falha ao gravar o log do assistente")


def _chamar(llm: ClienteLLM | None, sistema: str, mensagem: str) -> tuple[str | None, str | None]:
    """(texto, descartado_motivo). Texto None quando o template deve ser usado."""
    if llm is None:
        return None, "sem_chave"
    try:
        texto = llm(sistema, mensagem).strip()
    except Exception:
        # Fronteira com o LLM: o SDK lança TypeError sem chave, que não é APIError.
        logger.exception("Falha na chamada ao LLM")
        return None, "erro_llm"
    if not texto:
        return None, "erro_llm"
    enviado = f"{sistema}\n{mensagem}"
    if not validacao.numeros_ok(texto, enviado):
        return None, "numero_inventado"
    if not validacao.normas_ok(texto, enviado):
        return None, "norma_inventada"
    return texto, None


def _citados(texto: str, por_numero: dict[str, dict]) -> list[dict]:
    vistos = dict.fromkeys(n for n in _CITACAO.findall(texto) if n in por_numero)
    return [por_numero[n] for n in vistos]


def _linha_template(conv: dict) -> str:
    return (
        f"• [Nº {conv['nr_convenio']}] {contexto.sanitizar_objeto(conv.get('objeto'))}:"
        f" {contexto.ROTULO_COR[conv['cor']]}, liberado {contexto.formatar_pct(conv['pct_liberado'])},"
        f" vigência até {contexto.formatar_data(conv['fim_vigencia'])}."
    )


def _template_chat(achados: list[dict], por_risco: list[dict]) -> tuple[str, list[dict]]:
    if achados:
        cards = achados[:LIMITE_CARDS]
        cabecalho = f"Encontrei {len(cards)} convênio(s):"
    else:
        cards = por_risco[:LIMITE_CARDS]
        cabecalho = f"Não encontrei convênios com esses termos. Os {len(cards)} de maior risco:"
    return "\n".join([cabecalho, *(_linha_template(c) for c in cards)]), cards


def _ordenar_contexto(pergunta: str, convenios: list[dict]) -> tuple[list[dict], list[dict]]:
    """(achados pela busca, todos na ordem do contexto: achados primeiro, depois por risco)."""
    indice = Indice([contexto.texto_busca(c) for c in convenios])
    posicoes = indice.buscar(pergunta)
    achados = [convenios[i] for i in posicoes]
    encontrados = set(posicoes)
    resto = risco.ordenar(c for i, c in enumerate(convenios) if i not in encontrados)
    return achados, achados + resto


def _kpis_com_total(kpis: dict, convenios: list[dict]) -> dict:
    if kpis.get("valor_global_total") is not None:
        return kpis
    total = sum((Decimal(str(c["valor_global"])) for c in convenios), Decimal("0"))
    return {**kpis, "valor_global_total": total}


def responder_chat(pergunta: str, dados: dict, llm: ClienteLLM | None,
                   gravar_log: GravarLog) -> dict:
    inicio = time.perf_counter()
    convenios = dados["convenios"]
    ente = dados["ente"]

    if not convenios:
        texto, cards, ordem, gerado_por, motivo = SEM_CONVENIOS, [], [], "template", None
    else:
        achados, ordem = _ordenar_contexto(pergunta, convenios)
        sistema = (
            prompts.SISTEMA_CHAT.replace("{municipio}", ente["nome"]).replace("{uf}", ente["uf"])
        )
        mensagem = contexto.mensagem_chat(
            pergunta, ente, _kpis_com_total(dados["kpis"], convenios), ordem,
            dados["data_referencia"], dados["data_recorte"],
        )
        texto, motivo = _chamar(llm, sistema, mensagem)
        if texto is not None:
            gerado_por = f"llm:{llm.modelo}"
            por_numero = {c["nr_convenio"]: c for c in ordem}
            cards = _citados(texto, por_numero) or achados[:LIMITE_CARDS]
        else:
            gerado_por = "template"
            texto, cards = _template_chat(achados, risco.ordenar(convenios))

    _gravar(gravar_log, {
        "cod_siafi_ente": ente["cod_siafi"],
        "data_referencia": dados["data_referencia"],
        "pergunta": pergunta,
        "convenios_contexto": [c["nr_convenio"] for c in ordem],
        "convenios_citados": [c["nr_convenio"] for c in cards],
        "saida_texto": texto,
        "gerado_por": gerado_por,
        "descartado_motivo": motivo,
        "latencia_ms": _ms(inicio),
    })
    return {
        "texto": texto,
        # falta_liberar vai pronto: o front não calcula.
        "convenios": [{**c, "falta_liberar": contexto.falta_liberar(c)} for c in cards],
        "fonte": fonte(dados["data_recorte"]),
        "gerado_por": gerado_por,
    }


def _template_nota(conv: dict) -> str:
    acoes = conv.get("acoes") or []
    linhas = [
        f"[Nº {conv['nr_convenio']}] está {contexto.ROTULO_COR[conv['cor']]}:"
        f" {conv['motivo'][:1].lower()}{conv['motivo'][1:]}."
        f" Falta liberar {contexto.formatar_reais(contexto.falta_liberar(conv))};"
        f" vigência até {contexto.formatar_data(conv['fim_vigencia'])}"
        f" ({contexto.prazo(conv['dias_para_vencer'])}).",
        "Ações:",
        *([f"- {a}" for a in acoes] or [SEM_ACAO]),
    ]
    return "\n".join(linhas)


def gerar_nota(convenio: dict, dados: dict, llm: ClienteLLM | None,
               gravar_log: GravarLog) -> dict:
    """`dados` precisa de data_referencia e data_recorte."""
    inicio = time.perf_counter()
    mensagem = contexto.mensagem_nota(convenio, dados["data_referencia"], dados["data_recorte"])
    texto, motivo = _chamar(llm, prompts.SISTEMA_NOTA, mensagem)
    if texto is not None:
        gerado_por = f"llm:{llm.modelo}"
    else:
        gerado_por = "template"
        texto = _template_nota(convenio)

    _gravar(gravar_log, {
        "nr_convenio": convenio["nr_convenio"],
        "avaliacao_id": convenio.get("avaliacao_id"),
        "entrada_json": contexto.sanitizado(convenio),
        "saida_texto": texto,
        "gerado_por": gerado_por,
        "descartado_motivo": motivo,
        "latencia_ms": _ms(inicio),
    })
    return {
        "nr_convenio": convenio["nr_convenio"],
        "texto": texto,
        "fonte": fonte(dados["data_recorte"]),
        "gerado_por": gerado_por,
    }
