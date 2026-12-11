"""Conversão de números e datas no formato brasileiro (`1.234,56` e `dd/mm/aaaa`).

As funções são estritas de propósito: na dúvida, levantam `ValueError` em vez de
adivinhar. As mensagens nunca incluem o valor recebido, porque ele pode ser dado
pessoal ou sensível.
"""

import re
from datetime import date
from decimal import Decimal
from typing import Final

# 1.234,56 | 1234,56 | 1234 | 0,5 . Ponto só é aceito como separador de milhar
# (grupos de 3 dígitos), o que rejeita o formato inglês (12.34).
_DECIMAL_BR: Final = re.compile(r"-?(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?")
_DATA_BR: Final = re.compile(r"(\d{2})/(\d{2})/(\d{4})")

# Limite de NUMERIC(16,2) do banco.
MAXIMO_NUMERIC_16_2: Final = Decimal("99999999999999.99")


def parse_decimal_br(
    texto: str | None,
    *,
    casas: int = 2,
    maximo: Decimal = MAXIMO_NUMERIC_16_2,
) -> Decimal | None:
    """Converte "1.234,56" em `Decimal("1234.56")`. Vazio vira `None`.

    Rejeita formato inglês, notação científica, NaN, mais casas decimais do que
    o permitido e valores acima do limite. Aceita negativos: quem usa decide se
    um valor negativo faz sentido no seu contexto.
    """
    if texto is None:
        return None
    limpo = texto.strip()
    if not limpo:
        return None
    if not _DECIMAL_BR.fullmatch(limpo):
        raise ValueError("número em formato brasileiro inválido")
    valor = Decimal(limpo.replace(".", "").replace(",", "."))
    passo = Decimal(1).scaleb(-casas)
    arredondado = valor.quantize(passo)
    if arredondado != valor:
        raise ValueError("número com mais casas decimais do que o permitido")
    if abs(arredondado) > maximo:
        raise ValueError("número acima do limite permitido")
    return arredondado


def parse_data_br(
    texto: str | None,
    *,
    ano_min: int = 1970,
    ano_max: int = 2100,
) -> date | None:
    """Converte "11/12/2026" em `date`. Vazio vira `None`.

    Exige dois dígitos para dia e mês e quatro para o ano, e rejeita datas
    impossíveis (31/02) ou fora da faixa plausível (que costumam ser sentinelas
    como 01/01/1900).
    """
    if texto is None:
        return None
    limpo = texto.strip()
    if not limpo:
        return None
    partes = _DATA_BR.fullmatch(limpo)
    if not partes:
        raise ValueError("data fora do formato dd/mm/aaaa")
    dia, mes, ano = (int(p) for p in partes.groups())
    if not ano_min <= ano <= ano_max:
        raise ValueError("ano fora da faixa plausível")
    return date(ano, mes, dia)  # ValueError nativo para dia/mês impossíveis
