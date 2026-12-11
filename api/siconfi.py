"""Consulta a API pública do SICONFI (Tesouro Nacional)."""
import requests
import pandas as pd

BASE = "https://apidatalake.tesouro.gov.br/ords/siconfi/tt"


def consultar(endpoint, **params):
    resp = requests.get(f"{BASE}/{endpoint}", params=params, timeout=60)
    print(f"GET {endpoint} -> {resp.status_code}")
    resp.raise_for_status()
    return pd.DataFrame(resp.json().get("items", []))


pd.set_option("display.max_columns", None)
pd.set_option("display.width", 250)

# 1) Lista de entes (estados e municípios) com código IBGE
entes = consultar("entes")
print("Entes:", len(entes), "| Colunas:", list(entes.columns))
print(entes.head())

# 2) Declaração de Contas Anuais (DCA) de um ente. 35 = São Paulo (estado)
dca = consultar("dca", an_exercicio=2022, id_ente=35, no_anexo="DCA-Anexo I-C")
print("DCA linhas:", len(dca), "| Colunas:", list(dca.columns))
print(dca.head(10))

entes.to_csv("siconfi_entes.csv", index=False, encoding="utf-8-sig")
dca.to_csv("siconfi_dca.csv", index=False, encoding="utf-8-sig")
print("Salvos: siconfi_entes.csv e siconfi_dca.csv")
