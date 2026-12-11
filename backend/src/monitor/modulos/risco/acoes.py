"""Ações sugeridas por regra. Função pura, determinística.

Os textos de R2, R3 e R5 são os dos casos de avaliação da spec do assistente. O
LLM só pode reescrevê-los; não cria ações. A tabela `checklist_item` do banco
guardará o acompanhamento dessas ações quando for usada.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Final

from .modelos import Avaliacao

_PRESTACAO: Final = "Organizar a documentação da prestação de contas"
_PROXIMA_LIBERACAO: Final = "Cobrar do concedente a próxima liberação"
_VALOR_RESTANTE: Final = "Cobrar do concedente a liberação do valor restante"
_PRORROGAR: Final = "Solicitar ao concedente a prorrogação da vigência"

_FIXAS: Final[dict[str, tuple[str, ...]]] = {
    "R1": ("Regularizar a situação do convênio junto ao concedente", _PRESTACAO),
    "R1b": (_PRESTACAO, "Enviar a prestação de contas ao concedente dentro do prazo estimado"),
    "R3": (
        "Pedir ao concedente a prorrogação de ofício pelo período do atraso na liberação",
        _PROXIMA_LIBERACAO,
    ),
    "R5": (_PROXIMA_LIBERACAO, "Atualizar o cronograma de desembolso com o concedente"),
    "R6": (),
    "ND": ("Conferir os dados do convênio no Portal da Transparência",),
}


def _prorrogar(avaliacao: Avaliacao) -> str:
    if avaliacao.dias_para_vencer is None:
        return _PRORROGAR
    fim = avaliacao.data_referencia + timedelta(days=avaliacao.dias_para_vencer)
    return f"{_PRORROGAR} antes de {fim.strftime('%d/%m/%Y')}"


def acoes_sugeridas(avaliacao: Avaliacao) -> tuple[str, ...]:
    if avaliacao.regra == "R2":
        return (_prorrogar(avaliacao), _VALOR_RESTANTE, _PRESTACAO)
    if avaliacao.regra == "R4":
        return (_prorrogar(avaliacao), _VALOR_RESTANTE)
    return _FIXAS.get(avaliacao.regra, _FIXAS["ND"])
