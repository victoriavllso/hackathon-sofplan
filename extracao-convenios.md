# Extração de CONVÊNIOS (Transferegov Discricionárias e Legais, ex-SICONV), 12h55

**Nada aqui foi testado ao vivo:** a rede daqui bloqueia gov.br. Os nomes de arquivo e de coluna vêm de projetos open source que leem esses CSVs (`Iran-AP-BR/siconv-etl`, `AndreFelix74/transferegov` e `Licitei/dados-publicos-mcp`, este último de 2026). Abram o cabeçalho de cada arquivo antes de rodar.

## 1. Onde baixar (testem os dois)
- Atual: `https://api-publica.transferegov.gestao.gov.br/downloads/dadosgov/` (usado num ETL de 2026)
- Antigo: `https://repositorio.dados.gov.br/seges/detru/`
O dicionário de dados está em gov.br/transferegov → Dados abertos → "modelo-dados-csvs-discricionarias-e-legais.zip".

## 2. Arquivos (só 4)
| Arquivo | Para quê | Chave | Tamanho |
|---|---|---|---|
| `siconv_proposta.csv(.zip)` | **filtrar o município** (COD_MUNIC_IBGE, IDENTIF_PROPONENTE) | ID_PROPOSTA | grande |
| `siconv_convenio.csv(.zip)` | **vigência, situação, valores** | NR_CONVENIO, ID_PROPOSTA | médio |
| `siconv_desembolso.csv(.zip)` | **quanto a União liberou e quando** (último movimento) | NR_CONVENIO | grande |
| `siconv_pagamento.csv(.zip)` | **quanto foi pago ao fornecedor** (execução) | NR_CONVENIO | muito grande (passa de 1 milhão de linhas, não abre no Excel) |
Opcional: `siconv_termo_aditivo.csv` (prorrogações) e `siconv_meta_crono_fisico.csv`.

**Formato provável:** separador `;`, codificação UTF-8 com BOM (`utf-8-sig`), datas `dd/mm/aaaa` e **decimal com vírgula** (`1234,56`; confiram se não vem também ponto de milhar). Leiam tudo como texto e convertam depois.

## 3. Colunas a manter
- **proposta:** ID_PROPOSTA, COD_MUNIC_IBGE, MUNIC_PROPONENTE, UF_PROPONENTE, IDENTIF_PROPONENTE (o CNPJ), OBJETO_PROPOSTA, DESC_ORGAO_SUP, DESC_ORGAO, MODALIDADE, ANO_PROP
- **convenio:** NR_CONVENIO, ID_PROPOSTA, SIT_CONVENIO, INSTRUMENTO_ATIVO, DIA_INIC_VIGENC_CONV, **DIA_FIM_VIGENC_CONV**, **DIA_LIMITE_PREST_CONTAS**, VL_GLOBAL_CONV, VL_REPASSE_CONV, VL_CONTRAPARTIDA_CONV. Se existirem: VL_DESEMBOLSADO_CONV, VL_EMPENHADO_CONV, SUBSITUACAO_CONV (não confirmei esses três).
- **desembolso:** NR_CONVENIO, DATA_DESEMBOLSO, VL_DESEMBOLSADO
- **pagamento:** NR_CONVENIO, DATA_PAG, VL_PAGO. **Descartar IDENTIF_FORNECEDOR e NOME_FORNECEDOR**, que podem ser CPF ou nome de pessoa física.

## 4. Filtro do município
Florianópolis: `COD_MUNIC_IBGE = 4205407` **e** `IDENTIF_PROPONENTE = 82892282000143` (a prefeitura). Sem o CNPJ, entram também ONGs e consórcios da cidade.
Reserva, caso Florianópolis tenha poucos convênios ativos: Blumenau 4202404 / 83108357000115. Para SC inteira: `UF_PROPONENTE = 'SC'`.
Ordem: proposta → lista de ID_PROPOSTA → convenio (ID_PROPOSTA) → lista de NR_CONVENIO → desembolso e pagamento.
Para a demo, filtrem `INSTRUMENTO_ATIVO = 'SIM'` ou `DIA_FIM_VIGENC_CONV >= 2026-01-01`.

## 5. Mapeamento para a SPEC-0 (issues-sdd-tdd.md)
| SPEC-0 | Origem |
|---|---|
| nr_convenio | convenio.NR_CONVENIO |
| municipio / uf | proposta.MUNIC_PROPONENTE / UF_PROPONENTE |
| objeto | proposta.OBJETO_PROPOSTA |
| concedente | proposta.DESC_ORGAO_SUP |
| valor_global | convenio.VL_GLOBAL_CONV |
| valor_repassado | soma de desembolso.VL_DESEMBOLSADO (ou VL_DESEMBOLSADO_CONV) |
| valor_executado | soma de pagamento.VL_PAGO |
| inicio_vigencia / fim_vigencia | DIA_INIC_VIGENC_CONV / DIA_FIM_VIGENC_CONV |
| situacao | SIT_CONVENIO |
| data_ultima_mov | maior data entre DATA_DESEMBOLSO e DATA_PAG |
| **novo:** limite_prest_contas | DIA_LIMITE_PREST_CONTAS (regra 1 do semáforo: passou da data e não há prestação aprovada → VERMELHO) |
A SPEC-0 original e o semáforo da Issue 3 continuam valendo; só entra a coluna `limite_prest_contas`.

## 6. Script pandas (chunks, sem estourar memória)
```python
# python -I extrai_convenios.py  (com os .zip em data/raw/)
import pandas as pd
IBGE, CNPJ = "4205407", "82892282000143"
R = "data/raw/"
def ler(nome, cols, filtro_col=None, valores=None):
    partes = []
    for ch in pd.read_csv(R+nome, sep=";", dtype=str, encoding="utf-8-sig",
                          usecols=lambda c: c in cols, chunksize=500_000):
        if filtro_col: ch = ch[ch[filtro_col].isin(valores)]
        partes.append(ch)
    return pd.concat(partes, ignore_index=True)
num  = lambda s: pd.to_numeric(s.str.replace(".", "", regex=False).str.replace(",", ".", regex=False), errors="coerce")
data = lambda s: pd.to_datetime(s, dayfirst=True, errors="coerce")

prop = ler("siconv_proposta.csv.zip", {"ID_PROPOSTA","COD_MUNIC_IBGE","MUNIC_PROPONENTE","UF_PROPONENTE",
           "IDENTIF_PROPONENTE","OBJETO_PROPOSTA","DESC_ORGAO_SUP"}, "COD_MUNIC_IBGE", {IBGE})
prop = prop[prop.IDENTIF_PROPONENTE.str.replace(r"\D","",regex=True) == CNPJ]
conv = ler("siconv_convenio.csv.zip", {"NR_CONVENIO","ID_PROPOSTA","SIT_CONVENIO","INSTRUMENTO_ATIVO",
           "DIA_INIC_VIGENC_CONV","DIA_FIM_VIGENC_CONV","DIA_LIMITE_PREST_CONTAS","VL_GLOBAL_CONV","VL_REPASSE_CONV"},
           "ID_PROPOSTA", set(prop.ID_PROPOSTA))
nrs  = set(conv.NR_CONVENIO)
des  = ler("siconv_desembolso.csv.zip", {"NR_CONVENIO","DATA_DESEMBOLSO","VL_DESEMBOLSADO"}, "NR_CONVENIO", nrs)
pag  = ler("siconv_pagamento.csv.zip",  {"NR_CONVENIO","DATA_PAG","VL_PAGO"}, "NR_CONVENIO", nrs)  # sem fornecedor

des["v"], des["d"] = num(des.VL_DESEMBOLSADO), data(des.DATA_DESEMBOLSO)
pag["v"], pag["d"] = num(pag.VL_PAGO), data(pag.DATA_PAG)
agg = (conv.merge(prop, on="ID_PROPOSTA")
       .merge(des.groupby("NR_CONVENIO").agg(valor_repassado=("v","sum"), ult_des=("d","max")).reset_index(), how="left")
       .merge(pag.groupby("NR_CONVENIO").agg(valor_executado=("v","sum"), ult_pag=("d","max")).reset_index(), how="left"))
agg.to_csv("data/convenios_floripa_2026-12-11.csv", index=False)
print(len(agg), "convênios")
```
Se o `read_csv` não abrir o .zip com vários arquivos dentro, descompactem antes e troquem `.csv.zip` por `.csv`.

## 7. Sem Python
**a) Google Colab (o mais rápido):** colab.research.google.com no navegador. Subam os .zip e colem o script acima. Roda fora do notebook bloqueado.
**b) DuckDB CLI** (um executável só; descompactem os .zip antes):
```sql
-- duckdb
CREATE TABLE prop AS SELECT * FROM read_csv('siconv_proposta.csv', delim=';', all_varchar=true)
  WHERE COD_MUNIC_IBGE='4205407' AND regexp_replace(IDENTIF_PROPONENTE,'\D','','g')='82892282000143';
CREATE TABLE conv AS SELECT c.* FROM read_csv('siconv_convenio.csv', delim=';', all_varchar=true) c
  JOIN prop USING (ID_PROPOSTA);
CREATE TABLE des AS SELECT NR_CONVENIO, DATA_DESEMBOLSO, VL_DESEMBOLSADO FROM read_csv('siconv_desembolso.csv', delim=';', all_varchar=true)
  WHERE NR_CONVENIO IN (SELECT NR_CONVENIO FROM conv);
CREATE TABLE pag AS SELECT NR_CONVENIO, DATA_PAG, VL_PAGO FROM read_csv('siconv_pagamento.csv', delim=';', all_varchar=true)
  WHERE NR_CONVENIO IN (SELECT NR_CONVENIO FROM conv);
COPY prop TO 'prop_floripa.csv'; COPY conv TO 'conv_floripa.csv';
COPY des TO 'des_floripa.csv';  COPY pag TO 'pag_floripa.csv';
```
**c) Excel/LibreOffice:** só serve para `siconv_convenio` e talvez `siconv_proposta`. O pagamento passa do limite de 1.048.576 linhas. Usem Dados → De Texto/CSV (Power Query), delimitador `;`, filtrem antes de carregar e, nas colunas de valor, definam a localidade como Português (Brasil).
**d) Plano B sem download grande:** Portal da Transparência → Convênios → filtrar pelo município convenente → baixar o CSV da consulta. Traz valor conveniado, valor liberado, data final da vigência e situação, mas não a execução por pagamento (não verifiquei as colunas exatas). É fonte oficial e resolve a demo se o SICONV travar.

## 8. Modelo do banco (substitui o modelo de emendas Pix)
```sql
CREATE TABLE ente (cod_ibge TEXT PRIMARY KEY, cnpj TEXT UNIQUE NOT NULL, nome TEXT, uf TEXT, populacao INTEGER);  -- siconfi_entes
CREATE TABLE convenio (
  nr_convenio TEXT PRIMARY KEY, id_proposta TEXT NOT NULL,
  cnpj_convenente TEXT NOT NULL REFERENCES ente(cnpj),
  objeto TEXT, concedente TEXT, situacao TEXT, instrumento_ativo TEXT,
  inicio_vigencia TEXT, fim_vigencia TEXT NOT NULL, limite_prest_contas TEXT,
  valor_global REAL NOT NULL CHECK (valor_global >= 0), valor_repasse REAL,
  data_recorte TEXT NOT NULL);
CREATE TABLE desembolso (nr_convenio TEXT REFERENCES convenio, data TEXT, valor REAL);
CREATE TABLE pagamento  (nr_convenio TEXT REFERENCES convenio, data TEXT, valor REAL);  -- sem fornecedor
CREATE TABLE alerta_revisao (id INTEGER PRIMARY KEY AUTOINCREMENT, nr_convenio TEXT REFERENCES convenio, revisado_em TEXT, perfil TEXT DEFAULT 'gestor');
CREATE TABLE nota_log (id INTEGER PRIMARY KEY AUTOINCREMENT, nr_convenio TEXT, entrada_json TEXT, saida_texto TEXT, gerado_por TEXT, ts TEXT);
CREATE VIEW v_convenio AS
SELECT c.*, COALESCE(d.v,0) AS valor_repassado, COALESCE(p.v,0) AS valor_executado,
       MAX(COALESCE(d.ult,''), COALESCE(p.ult,'')) AS data_ultima_mov
FROM convenio c
LEFT JOIN (SELECT nr_convenio, SUM(valor) v, MAX(data) ult FROM desembolso GROUP BY 1) d USING (nr_convenio)
LEFT JOIN (SELECT nr_convenio, SUM(valor) v, MAX(data) ult FROM pagamento  GROUP BY 1) p USING (nr_convenio);
```
(Gravem as datas em ISO `AAAA-MM-DD` para o MAX e a comparação funcionarem como texto.)

## 9. As emendas Pix no pitch
Cabem só como **um número de contexto**, sem entrar na demo: "e no modelo novo de repasse, as emendas Pix, R$ 3,12 bi foram impedidos de 2020 a 2026 (Transferegov, recorte 11/12/2026)". Isso mostra que o problema de prazo também atinge o modelo novo e vira "próximo passo: mesmo monitor para emendas Pix".
