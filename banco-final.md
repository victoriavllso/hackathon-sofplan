# Banco final: Monitor de Repasses (Postgres), 13h40 de 11/12

**Fonte:** Portal da Transparência, download de Convênios, arquivo de **04/12/2026** (`20261204_Convenios.csv` + `20261204_Convenios_OrdensBancarias.csv`). Formato: latin1, separador `;`, decimal com vírgula, datas `dd/mm/aaaa`.
**Profiling real (rodado aqui sobre os arquivos):**
- 625.275 linhas de convênio. `NÚMERO CONVÊNIO` não é único: há 12 linhas duplicadas, que são cópias idênticas (`drop_duplicates()` resolve).
- 1.190.698 ordens bancárias.
- Florianópolis (SC) tem 3.924 convênios, dos quais 646 com convenente Pessoa Física.
- **Prefeitura = CNPJ raiz `82892282`.** São 4 CNPJs, a matriz `82892282000143` e 3 filiais (fundos). Com o CNPJ completo vocês perdem convênios. Ao todo são 300 convênios.
- **Escopo da tela: 23 convênios.** São 19 vigentes em 11/12/2026, mais 4 vencidos com pendência (3 "aguardando prestação de contas" e 1 "prestação de contas em complementação").
- O município vem pelo **código SIAFI (8105)**, não pelo IBGE.
- O arquivo **não traz valor executado** nem data limite de prestação de contas. O proxy de execução é **VALOR LIBERADO / VALOR CONVÊNIO** (quanto a União já liberou).
- A soma das OBs bate com `VALOR LIBERADO` em 22 dos 23 convênios. Em 1 há diferença de R$ 2,04 mi. Usem o `VALOR LIBERADO` do arquivo de convênios e as OBs só para a data e o histórico.

## Resultado do semáforo (dados reais, referência 11/12/2026)
**Vermelho 6 · Amarelo 8 · Verde 9.**
**Valor sob risco (global − liberado dos vermelhos e amarelos): R$ 133,5 mi**, de R$ 390,1 mi do total.
**Caso para a demo:** o convênio **953035** (Ministério das Cidades). Ele **vence em 22/12/2026 (11 dias)** com 72% liberado, faltam **R$ 805 mil**, e não há liberação há 210 dias.
Outro caso: o **597670** (Cidades, R$ 52,5 mi) vence em 140 dias e está sem liberação há 928 dias.

## Regra de risco ajustada ao que o arquivo tem
Avaliada na ordem; vale a primeira que bater.
| # | Cor | Condição |
|---|---|---|
| R1 | Vermelho | situação ∈ {INADIMPLENTE, AGUARDANDO PRESTAÇÃO DE CONTAS, PRESTAÇÃO DE CONTAS REJEITADA, PRESTAÇÃO DE CONTAS EM COMPLEMENTAÇÃO} |
| R2 | Vermelho | 0 ≤ dias_para_vencer ≤ 60 e pct_liberado < 80% |
| R3 | Vermelho | liberado > 0, pct_liberado < 100%, mais de 180 dias desde a última liberação e situação sem "PRESTAÇÃO" (adaptação do critério da CGU) |
| R4 | Amarelo | 0 ≤ dias ≤ 120 e pct_liberado < 50% |
| R5 | Amarelo | pct_tempo − pct_liberado > 30 pontos |
| R6 | Verde | o restante |
Ajustes em relação à regra antiga: R2 veio antes de R3 (o prazo é o motivo mais forte). R3 ignora convênios já 100% liberados ou com prestação de contas em análise, porque esses davam falso positivo nos dados reais.
Escopo: `fim_vigencia >= data_referencia` **ou** situação em R1.

## DDL (Postgres)
Este DDL já inclui as correções do `handoff-banco.md`. Para um banco criado com a versão anterior, rode `backend/sql/001_correcoes_handoff.sql`.

```sql
-- extracao (rastreabilidade do recorte)
CREATE TABLE carga (
  id            SERIAL PRIMARY KEY,
  fonte         TEXT NOT NULL,                 -- 'Portal da Transparência - Convênios'
  arquivo       TEXT NOT NULL,                 -- '20261204_Convenios.csv'
  data_recorte  DATE NOT NULL,                 -- 2026-12-04
  linhas_lidas  INTEGER, linhas_gravadas INTEGER, linhas_descartadas_pf INTEGER,
  carregado_em  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- entes
CREATE TABLE ente (
  cod_siafi     TEXT PRIMARY KEY,              -- '8105'
  cod_ibge      TEXT UNIQUE,                   -- '4205407' (cadastro manual na demo)
  cnpj_raiz     TEXT NOT NULL,                 -- '82892282'
  nome          TEXT NOT NULL,
  uf            CHAR(2) NOT NULL,
  populacao     INTEGER
);

-- acesso (login mock)
CREATE TABLE usuario (
  id            SERIAL PRIMARY KEY,
  login         TEXT UNIQUE NOT NULL,          -- 'gestor.demo'
  perfil        TEXT NOT NULL CHECK (perfil IN ('gestor','secretario','admin')),
  cod_siafi_ente TEXT NOT NULL REFERENCES ente(cod_siafi) -- município que o usuário enxerga
);  -- sem nome, CPF ou e-mail: é mock

-- convenios
CREATE TABLE convenio (
  nr_convenio        TEXT PRIMARY KEY,
  numero_original    TEXT,
  numero_processo    TEXT,
  cod_siafi_municipio TEXT NOT NULL REFERENCES ente(cod_siafi),
  cnpj_convenente    CHAR(14) NOT NULL,        -- só PJ; PF é descartada na extração
  tipo_convenente    TEXT NOT NULL,
  tipo_instrumento   TEXT,
  situacao           TEXT NOT NULL,
  objeto             TEXT NOT NULL,
  orgao_superior     TEXT NOT NULL,
  orgao_concedente   TEXT,
  valor_global       NUMERIC(16,2) NOT NULL CHECK (valor_global >= 0),
  valor_liberado     NUMERIC(16,2) NOT NULL DEFAULT 0 CHECK (valor_liberado >= 0),
  valor_contrapartida NUMERIC(16,2) NOT NULL DEFAULT 0,
  data_publicacao    DATE,
  inicio_vigencia    DATE NOT NULL,
  fim_vigencia       DATE NOT NULL,
  data_ultima_liberacao DATE,
  valor_ultima_liberacao NUMERIC(16,2),
  carga_id           INTEGER NOT NULL REFERENCES carga(id)
);
CREATE INDEX ix_conv_ente_fim  ON convenio (cod_siafi_municipio, fim_vigencia);
CREATE INDEX ix_conv_cnpj_raiz ON convenio (left(cnpj_convenente, 8));
CREATE INDEX ix_conv_situacao  ON convenio (situacao);
CREATE INDEX ix_conv_carga     ON convenio (carga_id);

CREATE TABLE ordem_bancaria (
  numero_ob     TEXT PRIMARY KEY,              -- único nas 868 OBs da carga de 04/12; reconferir se o escopo crescer
  nr_convenio   TEXT NOT NULL REFERENCES convenio(nr_convenio) ON DELETE CASCADE,
  data_emissao  DATE NOT NULL,
  valor         NUMERIC(16,2) NOT NULL
);
CREATE INDEX ix_ob_conv_data ON ordem_bancaria (nr_convenio, data_emissao);

-- risco: o cálculo fica em Python (função pura, testável); o banco guarda o resultado para auditoria
CREATE TABLE avaliacao_risco (
  id              BIGSERIAL PRIMARY KEY,
  nr_convenio     TEXT NOT NULL REFERENCES convenio(nr_convenio),
  data_referencia DATE NOT NULL,
  regra_versao    TEXT NOT NULL,               -- 'v1-2026-12-11'
  cor             TEXT NOT NULL CHECK (cor IN ('VERMELHO','AMARELO','VERDE')),
  regra           TEXT NOT NULL,               -- 'R2'
  motivo          TEXT NOT NULL,
  dias_para_vencer INTEGER NOT NULL,
  pct_liberado    NUMERIC(5,4) NOT NULL,
  pct_tempo       NUMERIC(5,4) NOT NULL,
  dias_sem_liberacao INTEGER,
  valor_sob_risco NUMERIC(16,2) NOT NULL,      -- global - liberado (0 se verde)
  calculado_em    TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (nr_convenio, data_referencia, regra_versao)
);

-- acompanhamento
CREATE TABLE revisao (
  id            BIGSERIAL PRIMARY KEY,
  nr_convenio   TEXT NOT NULL REFERENCES convenio(nr_convenio),
  usuario_id    INTEGER NOT NULL REFERENCES usuario(id),
  avaliacao_id  BIGINT REFERENCES avaliacao_risco(id),
  status        TEXT NOT NULL CHECK (status IN ('revisado','em_acao','resolvido')),
  observacao    TEXT,
  revisado_em   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE checklist_item (
  id            BIGSERIAL PRIMARY KEY,
  nr_convenio   TEXT NOT NULL REFERENCES convenio(nr_convenio),
  regra         TEXT NOT NULL,               -- de qual regra veio (R1..R5)
  descricao     TEXT NOT NULL,               -- 'Pedir prorrogação de ofício ao concedente'
  concluido     BOOLEAN NOT NULL DEFAULT false,
  concluido_em  TIMESTAMPTZ,
  usuario_id    INTEGER REFERENCES usuario(id)
);
CREATE INDEX ix_revisao_conv      ON revisao (nr_convenio);
CREATE INDEX ix_revisao_usuario   ON revisao (usuario_id);
CREATE INDEX ix_revisao_avaliacao ON revisao (avaliacao_id);
CREATE INDEX ix_checklist_conv    ON checklist_item (nr_convenio);
CREATE INDEX ix_checklist_usuario ON checklist_item (usuario_id);

-- assistente
CREATE TABLE nota_log (
  id            BIGSERIAL PRIMARY KEY,
  nr_convenio   TEXT NOT NULL REFERENCES convenio(nr_convenio),
  avaliacao_id  BIGINT REFERENCES avaliacao_risco(id),
  entrada_json  JSONB NOT NULL,              -- só campos calculados, sem dado pessoal
  saida_texto   TEXT NOT NULL,
  gerado_por    TEXT NOT NULL,               -- 'llm:<modelo>' | 'template'
  descartado_motivo TEXT,                    -- ex.: 'numero_inventado'
  latencia_ms   INTEGER,
  criado_em     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_nota_log_conv      ON nota_log (nr_convenio);
CREATE INDEX ix_nota_log_avaliacao ON nota_log (avaliacao_id);
-- assistente: chat (pergunta livre, não é de um convênio só)
CREATE TABLE chat_log (
  id                 BIGSERIAL PRIMARY KEY,
  cod_siafi_ente     TEXT NOT NULL REFERENCES ente(cod_siafi),
  data_referencia    DATE NOT NULL,
  pergunta           TEXT NOT NULL,              -- texto do gestor, até 500 caracteres
  convenios_contexto TEXT[] NOT NULL,            -- nr_convenio na ordem enviada ao LLM
  convenios_citados  TEXT[] NOT NULL,            -- os que viraram card
  saida_texto        TEXT NOT NULL,
  gerado_por         TEXT NOT NULL,              -- 'llm:<modelo>' | 'template'
  descartado_motivo  TEXT,                       -- 'numero_inventado' | 'norma_inventada' | 'erro_llm' | 'sem_chave'
  latencia_ms        INTEGER,
  criado_em          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_chat_log_ente ON chat_log (cod_siafi_ente);

-- Supabase expõe o schema public pela API REST: sem RLS, a chave anon lê e grava.
-- RLS em todas as tabelas, sem política: anon e authenticated não acessam nada.
-- O backend conecta direto no Postgres (DATABASE_URL) como dono e não passa por RLS.
ALTER TABLE usuario         ENABLE ROW LEVEL SECURITY;
ALTER TABLE carga           ENABLE ROW LEVEL SECURITY;
ALTER TABLE ente            ENABLE ROW LEVEL SECURITY;
ALTER TABLE convenio        ENABLE ROW LEVEL SECURITY;
ALTER TABLE ordem_bancaria  ENABLE ROW LEVEL SECURITY;
ALTER TABLE avaliacao_risco ENABLE ROW LEVEL SECURITY;
ALTER TABLE revisao         ENABLE ROW LEVEL SECURITY;
ALTER TABLE checklist_item  ENABLE ROW LEVEL SECURITY;
ALTER TABLE nota_log        ENABLE ROW LEVEL SECURITY;
ALTER TABLE chat_log        ENABLE ROW LEVEL SECURITY;

-- convenios: métricas prontas para a API.
-- A data de referência vem de app.data_referencia, definida com SET LOCAL na mesma transação
-- da consulta (SET de sessão não sobrevive ao Transaction pooler, porta 6543).
-- Sem o parâmetro, vale a data do dia. security_invoker: a view respeita o RLS de quem consulta.
CREATE VIEW v_convenio_metricas WITH (security_invoker = true) AS
SELECT c.*,
       (c.fim_vigencia - ref.data_referencia)                                       AS dias_para_vencer,
       CASE WHEN c.valor_global > 0 THEN c.valor_liberado / c.valor_global ELSE 0 END AS pct_liberado,
       LEAST(1, GREATEST(0, (ref.data_referencia - c.inicio_vigencia)::numeric
             / NULLIF(c.fim_vigencia - c.inicio_vigencia, 0)))                     AS pct_tempo,
       (ref.data_referencia - c.data_ultima_liberacao)                              AS dias_sem_liberacao,
       (c.fim_vigencia + 60)                                                        AS limite_prestacao_estimado,
       true                                                                         AS limite_prestacao_eh_estimado
FROM convenio c
CROSS JOIN (
  SELECT COALESCE(NULLIF(current_setting('app.data_referencia', true), ''),
                  current_date::text)::date AS data_referencia
) ref;

-- painel: KPIs do município, só com a avaliação mais recente de cada convênio na data
-- (com duas regra_versao na mesma data, sem esse filtro o convênio contaria duas vezes)
CREATE VIEW v_kpis_ente WITH (security_invoker = true) AS
WITH ultima AS (
  SELECT DISTINCT ON (nr_convenio, data_referencia) *
  FROM avaliacao_risco
  ORDER BY nr_convenio, data_referencia, calculado_em DESC, id DESC
)
SELECT c.cod_siafi_municipio, a.data_referencia,
       SUM(a.valor_sob_risco)                         AS valor_sob_risco,
       COUNT(*) FILTER (WHERE a.cor='VERMELHO')       AS qtd_vermelho,
       COUNT(*) FILTER (WHERE a.cor='AMARELO')        AS qtd_amarelo,
       COUNT(*) FILTER (WHERE a.cor='VERDE')          AS qtd_verde,
       AVG(a.dias_para_vencer) FILTER (WHERE a.cor<>'VERDE' AND a.dias_para_vencer>=0) AS antecedencia_media_dias
FROM ultima a JOIN convenio c USING (nr_convenio)
GROUP BY 1,2;

-- as views não ficam expostas pela API REST
REVOKE ALL ON v_convenio_metricas, v_kpis_ente FROM anon, authenticated;
```

**Recarga:** por upsert (`INSERT ... ON CONFLICT DO UPDATE`) em `convenio` e `ordem_bancaria`, sem apagar convênios. `ON DELETE CASCADE` nas tabelas filhas apagaria avaliações, revisões, checklist e notas a cada carga.
Seed: `INSERT INTO ente VALUES ('8105','4205407','82892282','Florianópolis','SC',587486);` (a população vem do Siconfi entes, 2026) e `INSERT INTO usuario (login,perfil,cod_siafi_ente) VALUES ('gestor.demo','gestor','8105');`

## Mapeamento CSV → banco
| CSV (Convenios) | Coluna | Tratamento |
|---|---|---|
| NÚMERO CONVÊNIO | nr_convenio | texto; drop_duplicates |
| NÚMERO ORIGINAL / NÚMERO PROCESSO DO CONVÊNIO | numero_original / numero_processo | texto |
| CÓDIGO SIAFI MUNICÍPIO | cod_siafi_municipio | texto |
| UF / NOME MUNICÍPIO | (vão para `ente`) | |
| SITUAÇÃO CONVÊNIO | situacao | texto original |
| OBJETO DO CONVÊNIO | objeto | strip; tirar sublinhados longos (`_{5,}`). Ver o aviso de LGPD abaixo |
| NOME ÓRGÃO SUPERIOR / NOME ÓRGÃO CONCEDENTE | orgao_superior / orgao_concedente | |
| CÓDIGO CONVENENTE | cnpj_convenente | só se TIPO CONVENENTE ≠ 'Pessoa Física' e tiver 14 dígitos |
| TIPO CONVENENTE / TIPO INSTRUMENTO | tipo_convenente / tipo_instrumento | |
| NOME CONVENENTE | **não grava** (vem do `ente` pelo CNPJ raiz) | |
| VALOR CONVÊNIO / VALOR LIBERADO / VALOR CONTRAPARTIDA / VALOR ÚLTIMA LIBERAÇÃO | valor_* | `.`→'' e `,`→`.` |
| DATA PUBLICAÇÃO / INÍCIO / FINAL VIGÊNCIA / ÚLTIMA LIBERAÇÃO | data_* | `%d/%m/%Y` |
| CÓDIGO/NOME UG CONCEDENTE, CÓDIGOS DE ÓRGÃO | descartar (não usados) | |
| **OrdensBancarias:** NÚMERO CONVÊNIO, DATA EMISSÃO OB, NÚMERO DA ORDEM BANCÁRIA, VALOR LIBERADO | nr_convenio, data_emissao, numero_ob, valor | filtrar pelos nr_convenio carregados |

Filtro da extração: `CÓDIGO SIAFI MUNICÍPIO = '8105'` **e** `CÓDIGO CONVENENTE[:8] = '82892282'`. Para o benchmark, só a SC sem PF.

## LGPD
- **Descartar** as linhas com `TIPO CONVENENTE = 'Pessoa Física'` (646 em Floripa) já na leitura. Nem CPF nem nome entram no banco.
- `NOME CONVENENTE` não é gravado.
- **Atenção ao `OBJETO`:** o texto é livre e pode trazer nomes (vimos "ANA LUCIA" num objeto de 1996). Para a demo, revisem à mão os 23 objetos de Floripa. No código, uma regra simples basta: cortar o texto depois de uma sequência de `_____`.
- Teste: nenhuma coluna do banco casa com `cpf|nome_convenente` e nenhum valor tem padrão de CPF.

## O que muda no README
1. **Fonte:** trocar "CSVs semanais SICONV (proposta, convenio, desembolso, pagamento)" por "Portal da Transparência, download de Convênios + Ordens Bancárias, recorte de 04/12/2026". O plano B vira o próprio SICONV.
2. **Filtro:** "código SIAFI do município **e** CNPJ raiz da prefeitura (inclui os fundos municipais)".
3. **LGPD:** trocar `IDENTIF_FORNECEDOR/NOME_FORNECEDOR` por "convenentes Pessoa Física descartados na extração; `NOME CONVENENTE` não é gravado; objeto revisado".
4. **Regra:** usar a tabela R1–R6 acima e escrever **"execução medida pelo valor liberado pela União (proxy)"**.
5. **Limitação (rodapé e slide):** "O valor liberado mede o repasse da União, não o pagamento da obra; o arquivo não traz a data limite de prestação de contas."
6. **Variáveis:** `MUNICIPIO_PADRAO_SIAFI=8105` (manter o IBGE como informativo) e `DATA_REFERENCIA=2026-12-11`.
7. **KPIs com número real:** R$ 133,5 mi sob risco em 14 de 23 convênios; o alerta mais urgente vence em 11 dias.

## Complemento: prazo estimado de prestação de contas
- Coluna calculada na view `v_convenio_metricas` (já no DDL acima): `(c.fim_vigencia + 60) AS limite_prestacao_estimado` e `true AS limite_prestacao_eh_estimado`. Na tela aparece com o rótulo "estimado".
- Base: 60 dias após o fim da vigência, regra da Portaria Interministerial 424/2016 (art. 59, citado de memória e **não confirmado**). Para instrumentos assinados a partir de set/2023 vale a Portaria Conjunta MGI/MF/CGU 33/2023: nos trechos que li, ela manda o termo fixar o prazo (art. 35, XXX), mas não achei o número de dias. Digam isso na banca.
- Se a prestação já foi entregue, a SITUAÇÃO mostra: "PRESTAÇÃO DE CONTAS ENVIADA PARA ANÁLISE / EM ANÁLISE / APROVADA..." significa entregue; "AGUARDANDO PRESTAÇÃO DE CONTAS" significa não entregue.
- Regra nova, R1b (entra logo depois da R1): data_ref > fim_vigencia, situação sem "PRESTAÇÃO" e data_ref ≤ limite estimado → **AMARELO** "prestação de contas vence em N dias (estimado)". Se data_ref > limite → **VERMELHO**.
- Escopo da tela: incluir também os convênios com fim_vigencia nos últimos 60 dias. Em Floripa hoje são 0, mas o 953035 entra nessa janela em 22/12/2026, com prestação estimada para 20/02/2027.
- Também é dado da Portaria 33/2023 (art. 35, XXIV): o concedente **deve prorrogar de ofício** a vigência quando ele mesmo atrasou a liberação, pelo período exato do atraso. Esse item vai para o checklist da R3 e da R5 ("liberação atrasada").
