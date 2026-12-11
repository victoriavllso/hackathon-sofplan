"""Colunas que a extração lê de cada CSV.

É uma lista branca: só as colunas daqui são lidas do arquivo. `NOME CONVENENTE`
e qualquer coluna de favorecido ou pessoa não estão na lista, então nunca chegam
à memória do processo.

ATENÇÃO: os nomes vêm do `banco-final.md` e NÃO foram conferidos contra os
arquivos reais do Portal da Transparência (o download não está acessível daqui).
Os cabeçalhos são validados antes de qualquer leitura. Se o real for diferente,
a extração falha avisando quais colunas faltam, e o ajuste é feito só aqui.
Cada coluna aceita apelidos (`nomes`); o primeiro é o nome oficial usado nas
mensagens. A comparação ignora acento, caixa e espaços repetidos.
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Coluna:
    campo: str
    nomes: tuple[str, ...]
    obrigatoria: bool = True

    @property
    def oficial(self) -> str:
        return self.nomes[0]


COLUNAS_CONVENIOS: tuple[Coluna, ...] = (
    Coluna("nr_convenio", ("NÚMERO CONVÊNIO",)),
    Coluna("cod_siafi_municipio", ("CÓDIGO SIAFI MUNICÍPIO",)),
    Coluna("situacao", ("SITUAÇÃO CONVÊNIO",)),
    Coluna("objeto", ("OBJETO DO CONVÊNIO",)),
    Coluna("orgao_superior", ("NOME ÓRGÃO SUPERIOR",)),
    Coluna("codigo_convenente", ("CÓDIGO CONVENENTE",)),
    Coluna("tipo_convenente", ("TIPO CONVENENTE",)),
    Coluna("valor_global", ("VALOR CONVÊNIO",)),
    Coluna("valor_liberado", ("VALOR LIBERADO",)),
    Coluna("inicio_vigencia", ("DATA INÍCIO VIGÊNCIA", "INÍCIO VIGÊNCIA")),
    Coluna(
        "fim_vigencia",
        ("DATA FINAL VIGÊNCIA", "FINAL VIGÊNCIA", "DATA FIM VIGÊNCIA", "FIM VIGÊNCIA"),
    ),
    Coluna("data_ultima_liberacao", ("DATA ÚLTIMA LIBERAÇÃO", "ÚLTIMA LIBERAÇÃO")),
    # opcionais: se a coluna não existir no arquivo, o campo fica vazio
    Coluna("numero_original", ("NÚMERO ORIGINAL",), obrigatoria=False),
    Coluna("numero_processo", ("NÚMERO PROCESSO DO CONVÊNIO",), obrigatoria=False),
    Coluna("orgao_concedente", ("NOME ÓRGÃO CONCEDENTE",), obrigatoria=False),
    Coluna("tipo_instrumento", ("TIPO INSTRUMENTO",), obrigatoria=False),
    Coluna("valor_contrapartida", ("VALOR CONTRAPARTIDA",), obrigatoria=False),
    Coluna("valor_ultima_liberacao", ("VALOR ÚLTIMA LIBERAÇÃO",), obrigatoria=False),
    Coluna("data_publicacao", ("DATA PUBLICAÇÃO", "PUBLICAÇÃO"), obrigatoria=False),
)

COLUNAS_ORDENS: tuple[Coluna, ...] = (
    Coluna("nr_convenio", ("NÚMERO CONVÊNIO",)),
    Coluna("data_emissao", ("DATA EMISSÃO OB",)),
    Coluna("numero_ob", ("NÚMERO DA ORDEM BANCÁRIA",)),
    Coluna("valor", ("VALOR LIBERADO",)),
)
