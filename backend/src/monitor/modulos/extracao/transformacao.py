"""Conversão e validação linha a linha. Funções puras, sem I/O.

Cada função recebe um dicionário com os campos do esquema (texto bruto) e devolve
o objeto tipado, ou levanta `LinhaInvalida` com um código de motivo. O motivo nunca
inclui o valor recebido.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import date
from decimal import Decimal
from typing import Final

from monitor.compartilhado.formatos_br import parse_data_br, parse_decimal_br
from monitor.compartilhado.texto import normalizar_texto

from .modelos import ConvenioExtraido, OrdemExtraida

MAX_OBJETO: Final = 1000
_MAX_NOME: Final = 200
_MAX_CURTO: Final = 100
_MAX_CODIGO: Final = 60

_IDENTIFICADOR: Final = re.compile(r"[0-9A-Za-z./\-]{1,30}")
_CONTROLE: Final = re.compile(r"[\x00-\x1f\x7f]")
_SUBLINHADOS: Final = re.compile(r"_{5,}")
_CPF: Final = re.compile(r"(?<!\d)\d{3}\.?\d{3}\.?\d{3}-?\d{2}(?!\d)")
_CPF_MASCARADO: Final = re.compile(r"\*{3}\.?\d{3}\.?\d{3}-?\*{2}")
_NAO_DIGITO: Final = re.compile(r"\D")

SUBSTITUTO_CPF: Final = "[removido]"


class LinhaInvalida(Exception):
    def __init__(self, motivo: str) -> None:
        super().__init__(motivo)
        self.motivo = motivo


# ----------------------------------------------------------------- texto
def so_digitos(texto: str) -> str:
    return _NAO_DIGITO.sub("", texto)


def sanitizar_texto(texto: str, limite: int) -> str:
    """Sem caracteres de controle, espaços colapsados e tamanho limitado."""
    sem_controle = _CONTROLE.sub(" ", texto)
    return " ".join(sem_controle.split())[:limite]


def sanitizar_objeto(texto: str) -> str:
    """Limpa o objeto do convênio, que é texto livre e pode trazer dado pessoal.

    1. Corta tudo depois de uma sequência de 5 ou mais sublinhados (padrão do
       arquivo para o que vem depois do objeto, onde já apareceram nomes).
    2. Troca CPF, inclusive mascarado, por `[removido]`.
    3. Remove caracteres de controle, colapsa espaços e limita o tamanho.

    Nomes de pessoas no meio do texto não são detectáveis por regra: o objeto dos
    convênios exibidos precisa de revisão humana (ver `banco-final.md`).
    """
    sem_controle = _CONTROLE.sub(" ", texto)
    cortado = _SUBLINHADOS.split(sem_controle, maxsplit=1)[0]
    sem_cpf = _CPF_MASCARADO.sub(SUBSTITUTO_CPF, cortado)
    sem_cpf = _CPF.sub(SUBSTITUTO_CPF, sem_cpf)
    return " ".join(sem_cpf.split())[:MAX_OBJETO]


def eh_pessoa_fisica(tipo_convenente: str, codigo_convenente: str) -> bool:
    """Pessoa física pelo tipo declarado, por CPF mascarado ou por código de 11 dígitos."""
    if "PESSOA FISICA" in normalizar_texto(tipo_convenente):
        return True
    if "*" in codigo_convenente:
        return True
    return len(so_digitos(codigo_convenente)) == 11


def identificador_ou_none(texto: str) -> str | None:
    """Devolve o identificador se for seguro de citar em relatório, senão `None`."""
    limpo = texto.strip()
    return limpo if _IDENTIFICADOR.fullmatch(limpo) else None


# -------------------------------------------------------------- campos
def _ausente(campo: str) -> LinhaInvalida:
    return LinhaInvalida(f"campo_obrigatorio_ausente:{campo}")


def _identificador(bruto: str, campo: str, motivo_invalido: str) -> str:
    limpo = bruto.strip()
    if not limpo:
        raise _ausente(campo)
    if not _IDENTIFICADOR.fullmatch(limpo):
        raise LinhaInvalida(motivo_invalido)
    return limpo


def _texto_obrigatorio(bruto: str, campo: str, limite: int) -> str:
    texto = sanitizar_texto(bruto, limite)
    if not texto:
        raise _ausente(campo)
    return texto


def _texto_opcional(bruto: str, limite: int) -> str | None:
    return sanitizar_texto(bruto, limite) or None


def _dinheiro(bruto: str, campo: str) -> Decimal:
    """Valor monetário obrigatório e não negativo."""
    try:
        valor = parse_decimal_br(bruto)
    except ValueError:
        raise LinhaInvalida(f"{campo}_invalido") from None
    if valor is None:
        raise _ausente(campo)
    if valor < 0:
        raise LinhaInvalida(f"{campo}_negativo")
    return valor


def _data(bruto: str, campo: str, motivo_invalido: str) -> date:
    try:
        valor = parse_data_br(bruto)
    except ValueError:
        raise LinhaInvalida(motivo_invalido) from None
    if valor is None:
        raise _ausente(campo)
    return valor


def _data_opcional(bruto: str, aviso: str, avisos: list[str]) -> date | None:
    try:
        return parse_data_br(bruto)
    except ValueError:
        avisos.append(aviso)
        return None


# ------------------------------------------------------------ convênio
def construir_convenio(linha: Mapping[str, str]) -> tuple[ConvenioExtraido, list[str]]:
    """Valida e converte uma linha de convênio já filtrada (município, CNPJ, não PF).

    Devolve o convênio e a lista de avisos (dados opcionais que não puderam ser
    lidos e viraram `None`). Levanta `LinhaInvalida` se algum dado obrigatório
    estiver ausente ou inválido.
    """
    avisos: list[str] = []

    def obter(campo: str) -> str:
        return linha.get(campo, "")

    nr = _identificador(obter("nr_convenio"), "nr_convenio", "numero_convenio_invalido")
    situacao = _texto_obrigatorio(obter("situacao"), "situacao", _MAX_NOME)
    objeto = sanitizar_objeto(obter("objeto"))
    if not objeto:
        raise _ausente("objeto")
    orgao_superior = _texto_obrigatorio(obter("orgao_superior"), "orgao_superior", _MAX_NOME)
    tipo_convenente = _texto_obrigatorio(obter("tipo_convenente"), "tipo_convenente", _MAX_CURTO)

    cnpj = so_digitos(obter("codigo_convenente"))
    if len(cnpj) != 14:
        raise LinhaInvalida("cnpj_invalido")

    valor_global = _dinheiro(obter("valor_global"), "valor_global")
    valor_liberado = _dinheiro(obter("valor_liberado"), "valor_liberado")

    contrapartida_bruta = obter("valor_contrapartida")
    valor_contrapartida = (
        _dinheiro(contrapartida_bruta, "valor_contrapartida")
        if contrapartida_bruta.strip()
        else Decimal("0.00")
    )

    inicio = _data(obter("inicio_vigencia"), "inicio_vigencia", "data_inicio_vigencia_invalida")
    fim = _data(obter("fim_vigencia"), "fim_vigencia", "data_fim_vigencia_invalida")
    if fim < inicio:
        raise LinhaInvalida("vigencia_incoerente")

    publicacao = _data_opcional(obter("data_publicacao"), "data_publicacao_invalida", avisos)
    ultima = _data_opcional(
        obter("data_ultima_liberacao"), "data_ultima_liberacao_invalida", avisos
    )

    valor_ultima: Decimal | None = None
    try:
        valor_ultima = parse_decimal_br(obter("valor_ultima_liberacao"))
        if valor_ultima is not None and valor_ultima < 0:
            raise ValueError
    except ValueError:
        valor_ultima = None
        avisos.append("valor_ultima_liberacao_invalido")

    convenio = ConvenioExtraido(
        nr_convenio=nr,
        numero_original=_texto_opcional(obter("numero_original"), _MAX_CODIGO),
        numero_processo=_texto_opcional(obter("numero_processo"), _MAX_CODIGO),
        cod_siafi_municipio=obter("cod_siafi_municipio").strip(),
        cnpj_convenente=cnpj,
        tipo_convenente=tipo_convenente,
        tipo_instrumento=_texto_opcional(obter("tipo_instrumento"), _MAX_CURTO),
        situacao=situacao,
        objeto=objeto,
        orgao_superior=orgao_superior,
        orgao_concedente=_texto_opcional(obter("orgao_concedente"), _MAX_NOME),
        valor_global=valor_global,
        valor_liberado=valor_liberado,
        valor_contrapartida=valor_contrapartida,
        data_publicacao=publicacao,
        inicio_vigencia=inicio,
        fim_vigencia=fim,
        data_ultima_liberacao=ultima,
        valor_ultima_liberacao=valor_ultima,
    )
    return convenio, avisos


def avisos_derivados(convenio: ConvenioExtraido) -> list[str]:
    """Avisos que dependem do conjunto de valores já convertidos."""
    avisos: list[str] = []
    if convenio.valor_liberado > convenio.valor_global:
        avisos.append("liberado_maior_que_global")
    if convenio.valor_liberado > 0 and convenio.data_ultima_liberacao is None:
        avisos.append("liberado_sem_data_ultima_liberacao")
    return avisos


# --------------------------------------------------------------- ordem
def construir_ordem(linha: Mapping[str, str]) -> OrdemExtraida:
    """Valida e converte uma linha de ordem bancária. Levanta `LinhaInvalida`."""
    nr = _identificador(linha.get("nr_convenio", ""), "nr_convenio", "numero_convenio_invalido")
    numero = _identificador(linha.get("numero_ob", ""), "numero_ob", "numero_ob_invalido")
    emissao = _data(linha.get("data_emissao", ""), "data_emissao", "data_emissao_invalida")
    try:
        valor = parse_decimal_br(linha.get("valor", ""))
    except ValueError:
        raise LinhaInvalida("valor_invalido") from None
    if valor is None:
        raise _ausente("valor")
    if valor < 0:
        raise LinhaInvalida("valor_negativo")
    return OrdemExtraida(nr_convenio=nr, numero_ob=numero, data_emissao=emissao, valor=valor)
