"""Estruturas de dados da extração. Só os campos que podem ir ao banco."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class FiltroMunicipio:
    """Recorte do município: código SIAFI **e** CNPJ raiz da prefeitura.

    Só o código traria ONGs e consórcios da cidade. O CNPJ raiz (8 dígitos)
    inclui a matriz e os fundos municipais, que são filiais.
    """

    cod_siafi: str
    cnpj_raiz: str

    def __post_init__(self) -> None:
        if not re.fullmatch(r"\d{1,10}", self.cod_siafi):
            raise ValueError("cod_siafi deve ter de 1 a 10 dígitos")
        if not re.fullmatch(r"\d{8}", self.cnpj_raiz):
            raise ValueError("cnpj_raiz deve ter 8 dígitos")


@dataclass(frozen=True, slots=True)
class ConvenioExtraido:
    nr_convenio: str
    numero_original: str | None
    numero_processo: str | None
    cod_siafi_municipio: str
    cnpj_convenente: str
    tipo_convenente: str
    tipo_instrumento: str | None
    situacao: str
    objeto: str
    orgao_superior: str
    orgao_concedente: str | None
    valor_global: Decimal
    valor_liberado: Decimal
    valor_contrapartida: Decimal
    data_publicacao: date | None
    inicio_vigencia: date
    fim_vigencia: date
    data_ultima_liberacao: date | None
    valor_ultima_liberacao: Decimal | None


@dataclass(frozen=True, slots=True)
class OrdemExtraida:
    nr_convenio: str
    numero_ob: str
    data_emissao: date
    valor: Decimal


@dataclass(frozen=True, slots=True)
class Rejeicao:
    """Linha descartada. Identifica a linha e o motivo, nunca o conteúdo ruim."""

    arquivo: str
    linha: int  # aproximada se o arquivo tiver campos com quebra de linha
    nr_convenio: str | None
    motivo: str


@dataclass(frozen=True, slots=True)
class Divergencia:
    """Soma das ordens bancárias diferente do valor liberado do convênio."""

    nr_convenio: str
    valor_liberado: Decimal
    soma_ordens: Decimal
    diferenca: Decimal  # liberado menos soma das ordens


@dataclass(frozen=True, slots=True)
class RelatorioQualidade:
    linhas_lidas_convenios: int = 0
    linhas_municipio: int = 0
    linhas_descartadas_pf: int = 0
    linhas_fora_do_cnpj: int = 0
    duplicadas_identicas: int = 0
    rejeitadas: tuple[Rejeicao, ...] = ()
    avisos: dict[str, int] = field(default_factory=dict)
    linhas_lidas_ordens: int = 0
    ordens_de_outros_convenios: int = 0
    ordens_duplicadas_identicas: int = 0
    ordens_rejeitadas: tuple[Rejeicao, ...] = ()
    # Quantos números de OB aparecem em mais de um convênio. Se for > 0, a chave
    # primária da tabela `ordem_bancaria` precisa ser (nr_convenio, numero_ob).
    ordens_numero_repetido_entre_convenios: int = 0
    divergencias_ob: tuple[Divergencia, ...] = ()


@dataclass(frozen=True, slots=True)
class ResultadoExtracao:
    data_recorte: date
    arquivo_convenios: str
    arquivo_ordens: str
    convenios: tuple[ConvenioExtraido, ...]
    ordens: tuple[OrdemExtraida, ...]
    relatorio: RelatorioQualidade


@dataclass(frozen=True, slots=True)
class ResumoCarga:
    carga_id: int
    data_recorte: date
    linhas_lidas: int
    linhas_gravadas: int
    linhas_descartadas_pf: int
    linhas_rejeitadas: int
    ordens_gravadas: int
    ordens_rejeitadas: int
