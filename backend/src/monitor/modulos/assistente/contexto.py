"""Monta a mensagem enviada ao LLM, o template sem LLM e a entrada do log.

O formato segue `prompts.md` (p3). O código formata todos os números antes: o LLM
só copia. Entram apenas os campos da lista branca do bloco; CNPJ, número do
processo e afins nunca entram. Linha sem dado é omitida.
"""

from __future__ import annotations

from datetime import date
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from typing import Any, Final

from monitor.compartilhado.texto import sanitizar_texto_livre
from monitor.modulos.convenios.servico import ROTULO_COR, ConvenioAvaliado, Ente, Painel
from monitor.modulos.risco.servico import Avaliacao

from .prompts import SISTEMA_CHAT, VERSAO_PROMPT

MAX_OBJETO_PROMPT: Final = 200
MAX_PERGUNTA: Final = 500
LIMITE_CARDS: Final = 3
SEM_ACAO: Final = "- Sem ação urgente; acompanhar no próximo recorte."

_MOTIVO_CURTO: Final = {
    "R1": "situação do convênio exige ação imediata",
    "R2": "vence em até 60 dias com menos de 80% liberado",
    "R3": "sem liberação há mais de 180 dias",
    "R4": "vence em até 120 dias com menos de 50% liberado",
    "R6": "liberação acompanha o prazo",
    "ND": "dados insuficientes para classificar",
}


def formatar_real(valor: Decimal) -> str:
    texto = f"{valor.quantize(Decimal('0.01')):,.2f}"
    return "R$ " + texto.replace(",", "_").replace(".", ",").replace("_", ".")


def formatar_data(valor: date) -> str:
    return valor.strftime("%d/%m/%Y")


def _pct(fracao: Decimal, arredondamento: str) -> str:
    return f"{(fracao * 100).to_integral_value(rounding=arredondamento)}%"


def _dias(n: int) -> str:
    return f"{n} dia" if n == 1 else f"{n} dias"


def motivo_curto(avaliacao: Avaliacao) -> str:
    if avaliacao.regra == "R1b":
        return (
            "prazo estimado de prestação de contas vencido"
            if avaliacao.cor.value == "VERMELHO"
            else "vigência encerrada, prestação de contas pendente (prazo estimado)"
        )
    if avaliacao.regra == "R5":
        if avaliacao.pct_tempo is not None and avaliacao.pct_liberado is not None:
            pontos = ((avaliacao.pct_tempo - avaliacao.pct_liberado) * 100).to_integral_value(
                rounding=ROUND_HALF_UP
            )
            return f"tempo decorrido {pontos} pontos acima do liberado"
        return "tempo decorrido acima do liberado"
    return _MOTIVO_CURTO.get(avaliacao.regra, _MOTIVO_CURTO["ND"])


def _situacao_prazo(dias: int) -> str:
    if dias > 0:
        return f"vence em {_dias(dias)}"
    if dias == 0:
        return "vence hoje"
    return f"vencida há {_dias(-dias)}"


def bloco_convenio(item: ConvenioAvaliado) -> str:
    registro, a = item.registro, item.avaliacao
    objeto = sanitizar_texto_livre(registro.objeto, MAX_OBJETO_PROMPT)
    linhas = [
        f"[Nº {registro.nr_convenio}] {objeto}",
        f"Órgão: {registro.orgao_superior} | Situação no Portal: {registro.situacao}",
        f"Risco: {ROTULO_COR[a.cor]} ({motivo_curto(a)})",
    ]
    if None not in (a.valor_global, a.valor_liberado, a.saldo_a_liberar, a.pct_liberado):
        linhas.append(
            f"Valor global: {formatar_real(a.valor_global)} | "  # type: ignore[arg-type]
            f"Liberado pela União: {formatar_real(a.valor_liberado)} "  # type: ignore[arg-type]
            f"({_pct(a.pct_liberado, ROUND_DOWN)}) | "  # type: ignore[arg-type]
            f"Falta liberar: {formatar_real(a.saldo_a_liberar)}"  # type: ignore[arg-type]
        )
    if registro.inicio_vigencia and registro.fim_vigencia and a.dias_para_vencer is not None:
        vigencia = (
            f"Vigência: {formatar_data(registro.inicio_vigencia)} a "
            f"{formatar_data(registro.fim_vigencia)} ({_situacao_prazo(a.dias_para_vencer)})"
        )
        if a.pct_tempo is not None:
            vigencia += f" | Tempo decorrido: {_pct(a.pct_tempo, ROUND_HALF_UP)}"
        linhas.append(vigencia)
    if registro.data_ultima_liberacao:
        ultima = f"Última liberação: {formatar_data(registro.data_ultima_liberacao)}"
        if a.dias_sem_liberacao is not None:
            ultima += f" (há {_dias(a.dias_sem_liberacao)})"
        linhas.append(ultima)
    if a.limite_prestacao_estimado:
        linhas.append(
            f"Prestação de contas: até {formatar_data(a.limite_prestacao_estimado)} (estimado)"
        )
    linhas.append("Ações sugeridas: " + ("; ".join(item.acoes) if item.acoes else "nenhuma"))
    return "\n".join(linhas)


def mensagem_nota(item: ConvenioAvaliado, *, data_referencia: date, data_recorte: date) -> str:
    return (
        f"Data de referência: {formatar_data(data_referencia)}. "
        f"Recorte do Portal da Transparência: {formatar_data(data_recorte)}.\n"
        f"<convenio>\n{bloco_convenio(item)}\n</convenio>"
    )


def template_nota(item: ConvenioAvaliado) -> str:
    """Nota sem LLM. Usa só números que também estão na mensagem do convênio."""
    registro, a = item.registro, item.avaliacao
    frase = f"[Nº {registro.nr_convenio}] está {ROTULO_COR[a.cor]}: {motivo_curto(a)}."
    detalhes = []
    if a.saldo_a_liberar is not None and a.pct_liberado is not None:
        detalhes.append(f"Falta liberar {formatar_real(a.saldo_a_liberar)}")
    if registro.fim_vigencia and a.dias_para_vencer is not None:
        detalhes.append(
            f"vigência até {formatar_data(registro.fim_vigencia)} "
            f"({_situacao_prazo(a.dias_para_vencer)})"
        )
    if detalhes:
        frase += " " + "; ".join(detalhes) + "."
    acoes = "\n".join(f"- {acao}" for acao in item.acoes) if item.acoes else SEM_ACAO
    return f"{frase}\nAções:\n{acoes}"


def entrada_log(
    item: ConvenioAvaliado, *, data_referencia: date, data_recorte: date
) -> dict[str, Any]:
    """O que foi enviado ao LLM, para auditoria. Sem o objeto (texto livre com nomes)."""
    a = item.avaliacao

    def texto(valor: object) -> str | None:
        return None if valor is None else str(valor)

    return {
        "versao_prompt": VERSAO_PROMPT,
        "nr_convenio": item.registro.nr_convenio,
        "data_referencia": data_referencia.isoformat(),
        "data_recorte": data_recorte.isoformat(),
        "cor": a.cor.value,
        "regra": a.regra,
        "regra_versao": a.regra_versao,
        "motivo": motivo_curto(a),
        "valor_global": texto(a.valor_global),
        "valor_liberado": texto(a.valor_liberado),
        "saldo_a_liberar": texto(a.saldo_a_liberar),
        "pct_liberado": texto(a.pct_liberado),
        "pct_tempo": texto(a.pct_tempo),
        "dias_para_vencer": a.dias_para_vencer,
        "dias_sem_liberacao": a.dias_sem_liberacao,
        "limite_prestacao_estimado": texto(a.limite_prestacao_estimado),
        "acoes": list(item.acoes),
    }


# ---------------------------------------------------------------------- chat
def _cabecalho(data_referencia: date, data_recorte: date) -> str:
    return (
        f"Data de referência: {formatar_data(data_referencia)}. "
        f"Recorte do Portal da Transparência: {formatar_data(data_recorte)}."
    )


def sistema_chat(ente: Ente) -> str:
    return SISTEMA_CHAT.replace("{municipio}", ente.nome).replace("{uf}", ente.uf)


def bloco_municipio(painel: Painel, ente: Ente) -> str:
    r = painel.resumo
    contagem = f"{r.qtd_vermelho} Crítico, {r.qtd_amarelo} Atenção, {r.qtd_verde} No prazo"
    if r.qtd_indeterminado:
        contagem += f", {r.qtd_indeterminado} Dados insuficientes"
    return (
        f"{ente.nome}/{ente.uf}: {r.total} convênios no painel ({contagem}).\n"
        "Valor sob risco (valor global menos liberado, nos Crítico e Atenção): "
        f"{formatar_real(r.valor_sob_risco)} de {formatar_real(painel.valor_global_total)} "
        "em convênios no painel."
    )


def dados_chat(painel: Painel, ente: Ente, itens: list[ConvenioAvaliado]) -> str:
    """Parte da mensagem com os dados, sem a pergunta. É contra ela que a resposta é validada:
    número ou norma escritos na pergunta não legitimam a resposta."""
    blocos = "\n\n".join(bloco_convenio(item) for item in itens)
    return (
        f"{_cabecalho(painel.data_referencia, painel.data_recorte)}\n"
        f"<municipio>\n{bloco_municipio(painel, ente)}\n</municipio>\n"
        f"<convenios>\n{blocos}\n</convenios>"
    )


def limpar_pergunta(pergunta: str) -> str:
    return sanitizar_texto_livre(pergunta, MAX_PERGUNTA)


def mensagem_chat(dados: str, pergunta: str) -> str:
    return f"{dados}\n\nPergunta do gestor: {pergunta}"


def texto_busca(item: ConvenioAvaliado) -> str:
    """Campos em que a busca BM25 procura."""
    r, a = item.registro, item.avaliacao
    partes = (
        r.nr_convenio,
        r.objeto,
        r.orgao_superior,
        r.orgao_concedente,
        r.situacao,
        ROTULO_COR[a.cor],
        motivo_curto(a),
    )
    return " ".join(p for p in partes if p)


def _linha_template(item: ConvenioAvaliado) -> str:
    r, a = item.registro, item.avaliacao
    objeto = sanitizar_texto_livre(r.objeto, MAX_OBJETO_PROMPT)
    partes = [ROTULO_COR[a.cor]]
    if a.pct_liberado is not None:
        partes.append(f"liberado {_pct(a.pct_liberado, ROUND_DOWN)}")
    if r.fim_vigencia:
        partes.append(f"vigência até {formatar_data(r.fim_vigencia)}")
    return f"• [Nº {r.nr_convenio}] {objeto}: {', '.join(partes)}."


def template_chat(
    achados: list[ConvenioAvaliado], por_risco: list[ConvenioAvaliado]
) -> tuple[str, list[ConvenioAvaliado]]:
    """Resposta sem LLM: até 3 achados pela busca, ou os 3 de maior risco."""
    if achados:
        cards = achados[:LIMITE_CARDS]
        cabecalho = f"Encontrei {len(cards)} convênio(s):"
    else:
        cards = por_risco[:LIMITE_CARDS]
        cabecalho = f"Não encontrei convênios com esses termos. Os {len(cards)} de maior risco:"
    return "\n".join([cabecalho, *(_linha_template(c) for c in cards)]), cards
