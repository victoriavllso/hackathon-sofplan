import requests
import pandas as pd

URL = "https://api.transferegov.gestao.gov.br/transferenciasespeciais/plano_acao_especial"

resp = requests.get(URL, params={"limit": 5}, timeout=30)
print("Status:", resp.status_code)
resp.raise_for_status()

df = pd.DataFrame(resp.json())
print("Linhas:", len(df))
print("Colunas:", list(df.columns))
print(df.head())
