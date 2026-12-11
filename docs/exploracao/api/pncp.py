"""Consulta contratações publicadas no PNCP (API pública de consulta)."""
import requests
import pandas as pd

URL = "https://pncp.gov.br/api/consulta/v1/contratacoes/publicacao"

params = {
    "dataInicial": "20250101",
    "dataFinal": "20250131",
    "codigoModalidadeContratacao": 6,  # 6 = Pregão Eletrônico
    "pagina": 1,
    "tamanhoPagina": 10,
}

resp = requests.get(URL, params=params, timeout=60)
print("Status:", resp.status_code)
resp.raise_for_status()

dados = resp.json()
print("Total de registros:", dados.get("totalRegistros"))
print("Total de páginas:", dados.get("totalPaginas"))

df = pd.json_normalize(dados.get("data", []))
print("Colunas:", list(df.columns))

cols = [c for c in ["numeroControlePNCP", "orgaoEntidade.razaoSocial", "unidadeOrgao.ufSigla",
                    "objetoCompra", "valorTotalEstimado", "dataPublicacaoPncp"] if c in df.columns]
with pd.option_context("display.max_columns", None, "display.width", 250,
                       "display.max_colwidth", 60):
    print(df[cols].head(10))

df.to_csv("pncp_contratacoes.csv", index=False, encoding="utf-8-sig")
print("Salvo em pncp_contratacoes.csv")
