"""Baixa todos os planos de ação das transferências especiais (Transferegov)."""
import time

import requests
import pandas as pd

URL = "https://api.transferegov.gestao.gov.br/transferenciasespeciais/plano_acao_especial"
TAMANHO_PAGINA = 1000  # máximo que a API devolve por requisição

session = requests.Session()
registros = []
offset = 0

while True:
    params = {"limit": TAMANHO_PAGINA, "offset": offset, "order": "id_plano_acao"}
    for tentativa in range(1, 4):
        try:
            resp = session.get(URL, params=params, timeout=60)
            resp.raise_for_status()
            break
        except requests.RequestException as erro:
            if tentativa == 3:
                raise
            print(f"Erro no offset {offset} ({erro}); tentando de novo...")
            time.sleep(2 * tentativa)

    pagina = resp.json()
    if not pagina:
        break
    registros.extend(pagina)
    offset += len(pagina)
    print(f"Baixados: {len(registros)}")

df = pd.DataFrame(registros)
print("Linhas:", len(df))
print("Colunas:", list(df.columns))

df.to_csv("transferegov_plano_acao_especial.csv", index=False, encoding="utf-8-sig")
print("Salvo em transferegov_plano_acao_especial.csv")
