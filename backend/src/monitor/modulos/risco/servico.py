"""Interface pública do módulo de risco. Outros módulos importam só daqui."""

from .acoes import acoes_sugeridas
from .modelos import Avaliacao, ConvenioRisco, Cor, ResumoRisco
from .regras import (
    ORDEM_REGRAS,
    REGRA_VERSAO,
    avaliacao_indisponivel,
    classificar,
    em_escopo,
)
from .resumo import ordenar, resumir

__all__ = [
    "ORDEM_REGRAS",
    "REGRA_VERSAO",
    "Avaliacao",
    "ConvenioRisco",
    "Cor",
    "ResumoRisco",
    "acoes_sugeridas",
    "avaliacao_indisponivel",
    "classificar",
    "em_escopo",
    "ordenar",
    "resumir",
]
