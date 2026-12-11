"""Interface pública do módulo de risco. Outros módulos importam só daqui."""

from .modelos import Avaliacao, ConvenioRisco, Cor, ResumoRisco
from .regras import ORDEM_REGRAS, REGRA_VERSAO, classificar, em_escopo
from .resumo import ordenar, resumir

__all__ = [
    "ORDEM_REGRAS",
    "REGRA_VERSAO",
    "Avaliacao",
    "ConvenioRisco",
    "Cor",
    "ResumoRisco",
    "classificar",
    "em_escopo",
    "ordenar",
    "resumir",
]
