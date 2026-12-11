"""Monta os blocos de texto do prompts.md. Só os campos da lista branca entram."""

import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

ROTULO_COR = {"VERMELHO": "Crítico", "AMARELO": "Atenção", "VERDE": "No prazo"}

# Lista branca: o que pode ir para o LLM e para o entrada_json do nota_log.
CAMPOS = (
    "nr_convenio",
    "objeto",
    "orgao_superior",
    "situacao",
    "cor",
    "regra",
    "motivo",
    "valor_global",
    "valor_liberado",
    "pct_liberado",
    "inicio_vigencia",
    "fim_vigencia",
    "dias_para_vencer",
    "pct_tempo",
    "data_ultima_liberacao",
    "dias_sem_liberacao",
    "limite_prestacao_estimado",
    "acoes",
)

LIMITE_OBJETO = 200
_SUBLINHADOS = re.compile(r"_{5,}")


def _decimal(valor) -> Decimal:
    return valor if isinstance(valor, Decimal) else Decimal(str(valor))


def _data(valor) -> date:
    return valor if isinstance(valor, date) else date.fromisoformat(str(valor)[:10])


def formatar_reais(valor) -> str:
    """R$ 1.234.567,89"""
    q = _decimal(valor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    texto = f"{q:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


def formatar_pct(fracao) -> str:
    """0.72 -> 72%"""
    inteiro = (_decimal(fracao) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return f"{inteiro}%"


def formatar_data(valor) -> str:
    return _data(valor).strftime("%d/%m/%Y")


def _dias(n: int) -> str:
    return f"{n} dia" if abs(n) == 1 else f"{n} dias"


def sanitizar_objeto(objeto: str | None) -> str:
    """Corta depois de uma sequência de sublinhados e limita a 200 caracteres."""
    texto = _SUBLINHADOS.split(objeto or "", maxsplit=1)[0]
    texto = " ".join(texto.split())
    if len(texto) > LIMITE_OBJETO:
        texto = texto[: LIMITE_OBJETO - 1].rstrip() + "…"
    return texto


def falta_liberar(conv: dict):
    """Valor global menos liberado, para todas as cores (valor_sob_risco é 0 nos verdes)."""
    return max(_decimal(conv["valor_global"]) - _decimal(conv["valor_liberado"]), Decimal("0"))


def prazo(dias_para_vencer: int) -> str:
    if dias_para_vencer < 0:
        return f"vencida há {_dias(-dias_para_vencer)}"
    return f"vence em {_dias(dias_para_vencer)}"


def sanitizado(conv: dict) -> dict:
    """Só os campos da lista branca, com objeto sanitizado e valores serializáveis em JSON."""
    saida = {}
    for campo in CAMPOS:
        if campo not in conv:
            continue
        valor = conv[campo]
        if campo == "objeto":
            valor = sanitizar_objeto(valor)
        elif isinstance(valor, Decimal):
            valor = str(valor)
        elif isinstance(valor, date):
            valor = valor.isoformat()
        elif campo == "acoes":
            valor = list(valor or [])
        saida[campo] = valor
    return saida


def texto_busca(conv: dict) -> str:
    """Campos em que a busca BM25 procura."""
    partes = [
        conv.get("nr_convenio"),
        conv.get("objeto"),
        conv.get("orgao_superior"),
        conv.get("orgao_concedente"),
        conv.get("situacao"),
        ROTULO_COR.get(conv.get("cor", ""), ""),
        conv.get("motivo"),
    ]
    return " ".join(str(p) for p in partes if p)


def formatar_bloco(conv: dict) -> str:
    """Bloco de um convênio, no formato do prompts.md."""
    linhas = [
        f"[Nº {conv['nr_convenio']}] {sanitizar_objeto(conv.get('objeto'))}",
        f"Órgão: {conv['orgao_superior']} | Situação no Portal: {conv['situacao']}",
        f"Risco: {ROTULO_COR[conv['cor']]} ({conv['motivo']})",
        f"Valor global: {formatar_reais(conv['valor_global'])}"
        f" | Liberado pela União: {formatar_reais(conv['valor_liberado'])}"
        f" ({formatar_pct(conv['pct_liberado'])})"
        f" | Falta liberar: {formatar_reais(falta_liberar(conv))}",
        f"Vigência: {formatar_data(conv['inicio_vigencia'])} a {formatar_data(conv['fim_vigencia'])}"
        f" ({prazo(conv['dias_para_vencer'])}) | Tempo decorrido: {formatar_pct(conv['pct_tempo'])}",
    ]
    if conv.get("data_ultima_liberacao") and conv.get("dias_sem_liberacao") is not None:
        linhas.append(
            f"Última liberação: {formatar_data(conv['data_ultima_liberacao'])}"
            f" (há {_dias(conv['dias_sem_liberacao'])})"
        )
    if conv.get("limite_prestacao_estimado"):
        linhas.append(
            f"Prestação de contas: até {formatar_data(conv['limite_prestacao_estimado'])} (estimado)"
        )
    acoes = conv.get("acoes") or []
    linhas.append(f"Ações sugeridas: {'; '.join(acoes) if acoes else 'nenhuma'}")
    return "\n".join(linhas)


def bloco_municipio(ente: dict, kpis: dict) -> str:
    qtd_total = kpis["qtd_vermelho"] + kpis["qtd_amarelo"] + kpis["qtd_verde"]
    return (
        f"{ente['nome']}/{ente['uf']}: {qtd_total} convênios no painel"
        f" ({kpis['qtd_vermelho']} Crítico, {kpis['qtd_amarelo']} Atenção,"
        f" {kpis['qtd_verde']} No prazo).\n"
        "Valor sob risco (valor global menos liberado, nos Crítico e Atenção):"
        f" {formatar_reais(kpis['valor_sob_risco'])} de"
        f" {formatar_reais(kpis['valor_global_total'])} em convênios no painel."
    )


def _cabecalho(data_referencia, data_recorte) -> str:
    return (
        f"Data de referência: {formatar_data(data_referencia)}."
        f" Recorte do Portal da Transparência: {formatar_data(data_recorte)}."
    )


def mensagem_chat(pergunta: str, ente: dict, kpis: dict, convenios: list[dict],
                  data_referencia, data_recorte) -> str:
    blocos = "\n\n".join(formatar_bloco(c) for c in convenios)
    return (
        f"{_cabecalho(data_referencia, data_recorte)}\n"
        f"<municipio>\n{bloco_municipio(ente, kpis)}\n</municipio>\n"
        f"<convenios>\n{blocos}\n</convenios>\n\n"
        f"Pergunta do gestor: {pergunta}"
    )


def mensagem_nota(conv: dict, data_referencia, data_recorte) -> str:
    return (
        f"{_cabecalho(data_referencia, data_recorte)}\n"
        f"<convenio>\n{formatar_bloco(conv)}\n</convenio>"
    )
