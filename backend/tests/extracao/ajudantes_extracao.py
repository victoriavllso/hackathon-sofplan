"""Ajudantes dos testes de extração: CSVs fictícios no formato do Portal da Transparência.

Os nomes de coluna abaixo vêm do `banco-final.md` e NÃO foram conferidos contra o
arquivo real (a rede bloqueia o download). Se o cabeçalho real for diferente, os
testes continuam valendo: o ajuste é feito só em `extracao/esquema.py`.
"""

import csv
from pathlib import Path

from monitor.modulos.extracao.servico import FiltroMunicipio

FILTRO = FiltroMunicipio(cod_siafi="8105", cnpj_raiz="82892282")

CAB_CONV = [
    "NÚMERO CONVÊNIO",
    "NÚMERO ORIGINAL",
    "NÚMERO PROCESSO DO CONVÊNIO",
    "CÓDIGO SIAFI MUNICÍPIO",
    "UF",
    "NOME MUNICÍPIO",
    "SITUAÇÃO CONVÊNIO",
    "OBJETO DO CONVÊNIO",
    "CÓDIGO ÓRGÃO SUPERIOR",  # coluna extra: tem de ser ignorada
    "NOME ÓRGÃO SUPERIOR",
    "NOME ÓRGÃO CONCEDENTE",
    "NOME UG CONCEDENTE",  # coluna extra
    "CÓDIGO CONVENENTE",
    "TIPO CONVENENTE",
    "NOME CONVENENTE",
    "TIPO INSTRUMENTO",
    "VALOR CONVÊNIO",
    "VALOR LIBERADO",
    "VALOR CONTRAPARTIDA",
    "VALOR ÚLTIMA LIBERAÇÃO",
    "DATA PUBLICAÇÃO",
    "DATA INÍCIO VIGÊNCIA",
    "DATA FINAL VIGÊNCIA",
    "DATA ÚLTIMA LIBERAÇÃO",
]

CAB_OB = [
    "NÚMERO CONVÊNIO",
    "DATA EMISSÃO OB",
    "NÚMERO DA ORDEM BANCÁRIA",
    "NOME FAVORECIDO",  # coluna extra: nunca pode aparecer no resultado
    "VALOR LIBERADO",
]

_APELIDOS_CONV = {
    "nr": "NÚMERO CONVÊNIO",
    "original": "NÚMERO ORIGINAL",
    "processo": "NÚMERO PROCESSO DO CONVÊNIO",
    "siafi": "CÓDIGO SIAFI MUNICÍPIO",
    "uf": "UF",
    "municipio": "NOME MUNICÍPIO",
    "situacao": "SITUAÇÃO CONVÊNIO",
    "objeto": "OBJETO DO CONVÊNIO",
    "orgao_sup": "NOME ÓRGÃO SUPERIOR",
    "concedente": "NOME ÓRGÃO CONCEDENTE",
    "codigo": "CÓDIGO CONVENENTE",
    "tipo": "TIPO CONVENENTE",
    "nome": "NOME CONVENENTE",
    "instrumento": "TIPO INSTRUMENTO",
    "global_": "VALOR CONVÊNIO",
    "liberado": "VALOR LIBERADO",
    "contrapartida": "VALOR CONTRAPARTIDA",
    "valor_ultima": "VALOR ÚLTIMA LIBERAÇÃO",
    "publicacao": "DATA PUBLICAÇÃO",
    "inicio": "DATA INÍCIO VIGÊNCIA",
    "fim": "DATA FINAL VIGÊNCIA",
    "ultima": "DATA ÚLTIMA LIBERAÇÃO",
}

_PADRAO_CONV = {
    "nr": "953035",
    "original": "900001",
    "processo": "23000.012345/2020-01",
    "siafi": "8105",
    "uf": "SC",
    "municipio": "FLORIANOPOLIS",
    "situacao": "EM EXECUÇÃO",
    "objeto": "Pavimentação de vias urbanas",
    "orgao_sup": "MINISTERIO DAS CIDADES",
    "concedente": "MINISTERIO DAS CIDADES",
    "codigo": "82892282000143",
    "tipo": "Administração Pública Municipal",
    "nome": "PREFEITURA MUNICIPAL DE FLORIANOPOLIS",
    "instrumento": "CONVENIO",
    "global_": "2.875.000,00",
    "liberado": "2.070.000,00",
    "contrapartida": "0,00",
    "valor_ultima": "100.000,00",
    "publicacao": "01/03/2024",
    "inicio": "01/03/2024",
    "fim": "31/12/2026",
    "ultima": "15/05/2026",
}


def linha_conv(**alteracoes: str) -> dict[str, str]:
    """Linha válida de convênio da prefeitura. Os apelidos trocam só o que o teste quer."""
    valores = {**_PADRAO_CONV, **alteracoes}
    linha = {_APELIDOS_CONV[k]: v for k, v in valores.items()}
    linha["CÓDIGO ÓRGÃO SUPERIOR"] = "51000"
    linha["NOME UG CONCEDENTE"] = "UG QUALQUER"
    return linha


def linha_ob(**alteracoes: str) -> dict[str, str]:
    base = {
        "NÚMERO CONVÊNIO": "953035",
        "DATA EMISSÃO OB": "15/05/2026",
        "NÚMERO DA ORDEM BANCÁRIA": "2026OB800001",
        "NOME FAVORECIDO": "EMPRESA FULANO LTDA",
        "VALOR LIBERADO": "100.000,00",
    }
    apelidos = {
        "nr": "NÚMERO CONVÊNIO",
        "data": "DATA EMISSÃO OB",
        "numero": "NÚMERO DA ORDEM BANCÁRIA",
        "valor": "VALOR LIBERADO",
    }
    for apelido, valor in alteracoes.items():
        base[apelidos[apelido]] = valor
    return base


def escrever_csv(
    caminho: Path,
    cabecalho: list[str],
    linhas: list[dict[str, str]],
    *,
    encoding: str = "latin-1",
    separador: str = ";",
) -> Path:
    """Escreve um CSV no estilo do Portal: separador `;`, campos entre aspas."""
    with caminho.open("w", encoding=encoding, newline="") as f:
        escritor = csv.writer(f, delimiter=separador, quoting=csv.QUOTE_ALL)
        escritor.writerow(cabecalho)
        for linha in linhas:
            escritor.writerow([linha.get(coluna, "") for coluna in cabecalho])
    return caminho


def criar_ob(
    pasta: Path, ordens: list[dict[str, str]] | None = None, *, data: str = "20261204"
) -> Path:
    """Só o arquivo de ordens bancárias (para testes que montam o de convênios à mão)."""
    return escrever_csv(pasta / f"{data}_Convenios_OrdensBancarias.csv", CAB_OB, ordens or [])


def criar_par(
    pasta: Path,
    convenios: list[dict[str, str]],
    ordens: list[dict[str, str]] | None = None,
    *,
    data: str = "20261204",
) -> tuple[Path, Path]:
    arquivo_conv = escrever_csv(pasta / f"{data}_Convenios.csv", CAB_CONV, convenios)
    arquivo_ob = escrever_csv(pasta / f"{data}_Convenios_OrdensBancarias.csv", CAB_OB, ordens or [])
    return arquivo_conv, arquivo_ob
