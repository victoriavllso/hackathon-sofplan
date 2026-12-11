# Monitor de Repasses

Monitor de convênios federais (Transferegov) para o gestor de convênios da prefeitura. Carrega o Brasil inteiro; Florianópolis (IBGE 4205407, CNPJ 82892282000143) é o caso de uso da demo.

O gestor vê o município inteiro priorizado por risco e em R$, com a ação a tomar em cada convênio. Hoje ele abre um convênio por vez no Transferegov, sem critério de risco.

> **Status:** o esqueleto do monolito está pronto (FastAPI com `/health`, React + Vite, módulos vazios, um teste). As regras, a extração e as telas descritas abaixo são o desenho alvo e ainda não estão implementadas. Cada seção diz o que é contrato e o que é decisão em aberto.

## Sumário

1. [Problema e hipótese](#1-problema-e-hipótese)
2. [Escopo do MVP](#2-escopo-do-mvp)
3. [Visão geral da arquitetura](#3-visão-geral-da-arquitetura)
4. [Estrutura do repositório](#4-estrutura-do-repositório)
5. [Backend: módulos e regras de dependência](#5-backend-módulos-e-regras-de-dependência)
6. [Fluxo de dados](#6-fluxo-de-dados)
7. [Fontes de dados](#7-fontes-de-dados)
8. [Modelo de dados](#8-modelo-de-dados)
9. [Regra de risco](#9-regra-de-risco)
10. [IA: onde entra e onde não entra](#10-ia-onde-entra-e-onde-não-entra)
11. [Frontend](#11-frontend)
12. [Segurança, LGPD e governança](#12-segurança-lgpd-e-governança)
13. [Configuração](#13-configuração)
14. [Como rodar e testar](#14-como-rodar-e-testar)
15. [Método de trabalho (SDD + TDD)](#15-método-de-trabalho-sdd--tdd)
16. [Limitações conhecidas](#16-limitações-conhecidas)
17. [Fora do MVP e próximos passos](#17-fora-do-mvp-e-próximos-passos)
18. [Mapa da documentação](#18-mapa-da-documentação)

---

## 1. Problema e hipótese

- **Problema:** o TCU registra 11.469 de 22.621 obras federais paradas, R$ 15,9 bi (até abr/2025). A CGU aponta R$ 735,7 mi em 2.270 convênios irregulares e R$ 1,4 bi sem execução há mais de 180 dias (dez/2025). A causa raiz indicada pela CGU é a falta de capacidade de monitorar.
- **Usuário:** gestor de convênios da prefeitura (captação e planejamento). **Decide:** secretário de planejamento ou finanças. **Paga:** a prefeitura. **Fiscaliza:** concedente, CGU e TCU.
- **Hipótese:** um semáforo de risco por convênio antecipa vencimentos e dinheiro parado. Dá certo se o gestor identificar 100% dos convênios em risco do município em menos de 5 minutos, com ao menos 90 dias de antecedência.

### KPIs

| KPI | Linha de base | Meta |
|---|---|---|
| R$ sob risco identificado no município (soma de vermelhos e amarelos) | desconhecido hoje | 100% visível em 1 tela |
| Dias de antecedência do alerta até o fim da vigência | n/a | ≥ 90 para amarelos, ≥ 60 para vermelhos |
| Tempo para o diagnóstico do município | cronometrar 3 convênios abertos no portal e extrapolar (é estimativa) | < 5 min |

## 2. Escopo do MVP

**Dentro**

1. Recorte real de um município (CSV congelado com a data do download).
2. Extração: filtrar o município, descartar colunas de pessoa física, calcular dias para o fim da vigência, % executado e dias sem movimentação.
3. Regra de risco em código, sem IA.
4. Tela do gestor: total em R$ sob risco, contagem por cor, tabela ordenada por risco e detalhe do convênio.
5. Nota de ação gerada por LLM no detalhe, com botão "revisado pelo gestor".
6. Rodapé fixo com fonte, data do recorte e limitação.

**Opcional** (só se o resto estiver pronto): card em linguagem simples para o cidadão, como saída JSON.

**Fora:** ver [seção 17](#17-fora-do-mvp-e-próximos-passos).

## 3. Visão geral da arquitetura

Monolito modular, em duas aplicações no mesmo repositório: `backend/` (Python, FastAPI) e `frontend/` (React, Vite, TypeScript). O banco é Postgres (Supabase ou Neon). Não há fila, cache nem microsserviço.

```mermaid
flowchart LR
    subgraph Fonte["Fonte externa"]
        TG["Transferegov<br/>CSVs semanais (.zip)"]
    end

    subgraph Backend["backend/ (FastAPI)"]
        EXT["extracao"]
        ENT["entes"]
        CONV["convenios"]
        RISCO["risco<br/>(funções puras)"]
        ACOMP["acompanhamento"]
        ASS["assistente"]
        ACESSO["acesso"]
    end

    DB[("Postgres<br/>Supabase / Neon")]
    LLM["LLM<br/>(só redige texto)"]
    FRONT["frontend/<br/>React + Vite"]

    TG -->|download| EXT
    EXT -->|grava| DB
    ENT --> DB
    CONV --> DB
    ACOMP --> DB
    ASS -->|log nota_log| DB
    CONV --> RISCO
    ASS --> RISCO
    ASS -->|campos já calculados| LLM
    FRONT -->|HTTP/JSON| ACESSO
    FRONT -->|HTTP/JSON| CONV
    FRONT -->|HTTP/JSON| ASS
    FRONT -->|HTTP/JSON| ACOMP
```

### As 5 camadas (apostila)

| # | Camada | Onde fica |
|---|---|---|
| 1 | Canal: tela web do gestor | `frontend/` |
| 2 | Aplicação: extração, regras de risco, KPIs | `backend/src/monitor/modulos/{extracao,convenios,risco,entes}` |
| 3 | IA: um prompt que recebe campos calculados e devolve a nota de ação | `backend/src/monitor/modulos/assistente` |
| 4 | Dados: CSV do Transferegov, tratado e gravado no Postgres | `backend/data/`, banco |
| 5 | Governança: descarte de dados pessoais, log do LLM, revisão humana, fallback | transversal, ver [seção 12](#12-segurança-lgpd-e-governança) |

### Escada de IA

- Risco: degrau 1, regra determinística.
- Nota de ação: degrau 3, LLM com prompt.
- A IA não decide nada. Ela transforma o dado já calculado em ação e em texto claro.

## 4. Estrutura do repositório

```
docs/                  escopo, extração, mapeamento de APIs, telas, specs, ADRs e scripts exploratórios (não rodam)
  adr/                 decisões de arquitetura
  specs/               specs por funcionalidade
  telas/               mockups (login, painel, assistente de IA)
  exploracao/api/      scripts e CSVs de teste das APIs (não fazem parte do produto)
backend/
  data/raw/            zips semanais do Transferegov (fora do git)
  data/processed/      CSV tratado antes de ir ao banco (fora do git)
  scripts/             extração CSV → banco
  src/monitor/
    main.py            app FastAPI
    compartilhado/     config, parse de número e data BR
    modulos/           extracao, entes, convenios, risco, acompanhamento, assistente, acesso
  tests/               uma pasta por módulo, mais test_health.py
  pyproject.toml       dependências (uv)
  .env.example         variáveis de ambiente
frontend/
  src/
    api/               cliente HTTP
    componentes/       componentes compartilhados
    formatacao/        formatação de moeda, data e percentual
    telas/             login, painel, detalhe-convenio, assistente
  vite.config.ts
permissions.yaml       travas do agente de IA (merge e rótulo de revisão humana)
```

## 5. Backend: módulos e regras de dependência

| Módulo | Responsabilidade |
|---|---|
| `extracao` | Lê os CSVs semanais (proposta, convenio, desembolso, pagamento), descarta dados de pessoa física e grava no banco. |
| `entes` | Municípios (base Siconfi): busca por código IBGE ou CNPJ. |
| `convenios` | Convênio, desembolso e pagamento: valor repassado, executado e última movimentação. |
| `risco` | Semáforo, valor sob risco e KPIs. Funções puras, sem I/O. |
| `acompanhamento` | Revisão pelo gestor e checklist de próximos passos. |
| `assistente` | Nota de ação e chat com LLM, com fallback de template e log (`nota_log`). |
| `acesso` | Login mock com usuário fixo para a demo. |
| `compartilhado` | Configuração, parse de número e data no formato brasileiro. Sem regra de negócio. |

### Regras

- Um módulo só importa o `servico` de outro módulo, nunca o repositório.
- `risco` é função pura. A data de referência entra como parâmetro, nunca `date.today()` dentro da regra.
- `compartilhado` não importa nenhum módulo.
- O front não calcula. Cor, motivo, prazos, percentuais e valor sob risco chegam prontos da API.

### Camadas internas de um módulo

Convenção alvo, a confirmar no primeiro módulo implementado:

```
modulos/<nome>/
  __init__.py       docstring do módulo
  rotas.py          endpoints FastAPI e schemas de entrada e saída
  servico.py        regra de aplicação; é a única porta de entrada para outros módulos
  repositorio.py    acesso ao banco (SQL parametrizado)
```

### Endpoints existentes

| Método | Rota | Resposta |
|---|---|---|
| GET | `/health` | `{"status": "ok"}` |

## 6. Fluxo de dados

1. **Download.** `extracao` baixa os `.zip` semanais para `backend/data/raw/`, com a data no nome do arquivo.
2. **Leitura.** Tudo é lido como texto (`dtype=str`, `utf-8-sig`, separador `;`) e convertido depois. Arquivos grandes são lidos em chunks.
3. **Filtro.** Por município: `COD_MUNIC_IBGE` **e** `IDENTIF_PROPONENTE` (CNPJ da prefeitura). Só o código IBGE traria também ONGs e consórcios da cidade.
4. **Encadeamento.** `proposta` → lista de `ID_PROPOSTA` → `convenio` → lista de `NR_CONVENIO` → `desembolso` e `pagamento`.
5. **Descarte de dados pessoais.** `IDENTIF_FORNECEDOR` e `NOME_FORNECEDOR` nunca chegam ao banco.
6. **Conversão.** Decimal com vírgula vira número, `dd/mm/aaaa` vira ISO `AAAA-MM-DD`.
7. **Agregação.** `valor_repassado` é a soma dos desembolsos, `valor_executado` é a soma dos pagamentos, `data_ultima_mov` é a maior data entre os dois.
8. **Gravação.** CSV tratado em `backend/data/processed/`, depois carga no Postgres.
9. **Consulta.** `convenios` lê o banco, `risco` classifica, a API devolve o resultado pronto.
10. **Nota.** `assistente` envia ao LLM só os campos já calculados, valida o texto, grava o log e devolve a nota. Se o LLM falhar, devolve o template fixo.

### Esquema canônico (SPEC-0)

Contrato entre os módulos. O que `convenios` entrega a `risco`, `assistente` e à API:

| Campo | Tipo | Regra |
|---|---|---|
| `nr_convenio` | str | chave única |
| `municipio`, `uf` | str | UF com 2 letras |
| `objeto` | str | texto do objeto |
| `concedente` | str | órgão federal |
| `valor_global` | float | ≥ 0 |
| `valor_repassado` | float | ≥ 0, desembolsado pela União |
| `valor_executado` | float | ≥ 0, pago ao fornecedor |
| `inicio_vigencia`, `fim_vigencia` | date | fim ≥ início |
| `situacao` | str | texto original |
| `limite_prest_contas` | date | prazo da prestação de contas |
| `data_ultima_mov` | date ou nulo | último desembolso ou pagamento |
| `dias_para_vencer` | int | fim da vigência − data de referência (negativo = vencido) |
| `pct_executado` | float 0–1 | executado / global (0 se global = 0) |
| `pct_tempo` | float 0–1 | tempo decorrido da vigência, limitado a [0,1] |
| `dias_sem_mov` | int ou nulo | data de referência − última movimentação |

Proibido: CPF, nome de pessoa física, e-mail e telefone em qualquer campo.

## 7. Fontes de dados

### Principal: Transferegov, dados abertos (ex-SICONV)

Base: `https://api-publica.transferegov.gestao.gov.br/downloads/dadosgov/<arquivo>.zip` (verificado em 11/12/2026). Formato: separador `;`, UTF-8 com BOM, datas `dd/mm/aaaa`, decimal com vírgula. Endereço antigo, como reserva: `https://repositorio.dados.gov.br/seges/detru/`.

| Arquivo | Uso | Chave |
|---|---|---|
| `siconv_proposta` | filtrar o município, objeto, concedente | `ID_PROPOSTA` |
| `siconv_convenio` | vigência, situação, valores, prestação de contas | `NR_CONVENIO`, `ID_PROPOSTA` |
| `siconv_desembolso` | quanto a União liberou e quando | `NR_CONVENIO` |
| `siconv_pagamento` | quanto foi pago (execução). Passa de 1 milhão de linhas | `NR_CONVENIO` |
| `data_carga_siconv` | data da carga dos arquivos (uso como data do recorte a confirmar) | |

Opcionais: `siconv_termo_aditivo` (prorrogações) e `siconv_meta_crono_fisico`.

Mapeamento resumido das colunas para o esquema canônico: [docs/extracao-convenios.md](docs/extracao-convenios.md).

### API REST do Transferegov (exploração)

Dois módulos independentes: `/parcerias` (convênios e contratos de repasse) e `/especiais` (transferências especiais, as "emendas Pix"). Para Florianópolis, `/parcerias` tem só 4 propostas, todas "Em Análise", sem valor total nem prazos. Por isso a base do MVP são os CSVs. Detalhes e armadilhas (o `id_ente` não é o IBGE, filtro com nome errado devolve a base inteira): [docs/mapeamento-apis.md](docs/mapeamento-apis.md) e [docs/anotacoes-mvp.md](docs/anotacoes-mvp.md).

### Outras APIs

| API | Situação no teste | Papel |
|---|---|---|
| Siconfi | 200 em 0,6 s | Cadastro de municípios (`entes`) e contexto fiscal. Sem vínculo por obra |
| PNCP | 429 em todas as tentativas | Fora do MVP. A demo não pode depender dele |
| Querido Diário | Falha de TLS na máquina de teste | Fora |

### Plano B

Portal da Transparência, download de dados de convênios (`portaldatransparencia.gov.br/download-de-dados`). Também é fonte oficial. Não traz a execução por pagamento.

### Snapshot

A demo roda sobre um recorte congelado, com a data no nome do arquivo e na tela. A demo não depende de rede nem de a API estar no ar.

## 8. Modelo de dados

Rascunho de [docs/extracao-convenios.md](docs/extracao-convenios.md), seção 8. O rascunho usa tipos de SQLite; no Postgres, trocar `TEXT` de data por `DATE`, `REAL` por `NUMERIC(15,2)` e `AUTOINCREMENT` por identity. A decisão fica para o primeiro ADR de banco.

```mermaid
erDiagram
    ENTE ||--o{ CONVENIO : "cnpj_convenente"
    CONVENIO ||--o{ DESEMBOLSO : nr_convenio
    CONVENIO ||--o{ PAGAMENTO : nr_convenio
    CONVENIO ||--o{ ALERTA_REVISAO : nr_convenio
    CONVENIO ||--o{ NOTA_LOG : nr_convenio

    ENTE {
        text cod_ibge PK
        text cnpj UK
        text nome
        text uf
        int populacao
    }
    CONVENIO {
        text nr_convenio PK
        text id_proposta
        text cnpj_convenente FK
        text objeto
        text concedente
        text situacao
        text instrumento_ativo
        date inicio_vigencia
        date fim_vigencia
        date limite_prest_contas
        numeric valor_global
        numeric valor_repasse
        date data_recorte
    }
    DESEMBOLSO {
        text nr_convenio FK
        date data
        numeric valor
    }
    PAGAMENTO {
        text nr_convenio FK
        date data
        numeric valor
    }
    ALERTA_REVISAO {
        int id PK
        text nr_convenio FK
        timestamp revisado_em
        text perfil
    }
    NOTA_LOG {
        int id PK
        text nr_convenio
        json entrada_json
        text saida_texto
        text gerado_por
        timestamp ts
    }
```

- `pagamento` não guarda fornecedor.
- A view `v_convenio` soma desembolso e pagamento por convênio e calcula a última movimentação.
- `ente` vem do Siconfi (`siconfi_entes`).

## 9. Regra de risco

Módulo `risco`. Função pura: recebe a linha do esquema canônico e devolve cor e motivo. Avalia na ordem e para na primeira regra que bater:

| # | Cor | Motivo | Condição |
|---|---|---|---|
| 1 | Vermelho | inadimplente ou prestação vencida | situação indica inadimplência ou prestação de contas atrasada, ou `limite_prest_contas` vencido sem prestação aprovada |
| 2 | Vermelho | sem execução há mais de 180 dias | `valor_repassado > 0` e `dias_sem_mov > 180` (critério da CGU) |
| 3 | Vermelho | vence em até 60 dias com baixa execução | `0 ≤ dias_para_vencer ≤ 60` e `pct_executado < 0,80` |
| 4 | Amarelo | vence em até 120 dias | `0 ≤ dias_para_vencer ≤ 120` e `pct_executado < 0,50` |
| 5 | Amarelo | execução atrasada | `pct_tempo − pct_executado > 0,30` |
| 6 | Verde | em dia | o restante |

- **Valor sob risco:** soma de `valor_global − valor_executado` dos vermelhos e amarelos.
- **Fora da lista:** convênio já concluído ou com prestação aprovada.
- **Nulos:** `dias_sem_mov` nulo não pode quebrar a regra.
- **Bordas testadas:** 60 dias com 79% é vermelho; 60 dias com 80% não cai na regra 3. 61 dias com 10% é amarelo.
- **Data de referência:** parâmetro. Nos testes fica fixa em 2026-12-11.

As regras 1 e 2 refinam o texto do [escopo](docs/escopo-monitor-repasses.md). Se os dois divergirem, vale a spec em [docs/issues-sdd-tdd.md](docs/issues-sdd-tdd.md).

### KPIs

`kpis(df)` devolve `valor_sob_risco`, `qtd_vermelho`, `qtd_amarelo` e `antecedencia_media_dias` (média de `dias_para_vencer` dos amarelos e vermelhos com dias ≥ 0). Sem nenhum convênio em risco, o valor é 0 e a antecedência é nula.

## 10. IA: onde entra e onde não entra

A IA **não** classifica risco nem faz conta. Ela redige a nota de ação do detalhe do convênio: o que vence, quanto falta executar e um checklist (pedir prorrogação de ofício, aditivo, prestação de contas).

Contrato de `gerar_nota(linha, cor, motivo, cliente_llm=None)`:

- Retorna `texto`, `fonte`, `gerado_por` e `ts`.
- O prompt recebe só os campos do esquema canônico já calculados, sem dado pessoal. Instrução: não calcular, usar só os números fornecidos, até 80 palavras, terminar com checklist de 3 itens.
- **Pós-validação:** todo número do texto precisa existir na entrada. Se aparecer número inventado, o texto é descartado e entra o template.
- **Fallback:** sem cliente, com erro ou com timeout de 10 s, usa um template fixo (`gerado_por = "template"`). A tela continua funcionando sem a nota.
- **Log:** cada chamada grava entrada, saída, modelo e horário em `nota_log`.
- **Citação:** o texto termina com "Transferegov, recorte de AAAA-MM-DD".
- **Revisão humana:** o botão "revisado pelo gestor" grava em `alerta_revisao`.

A escolha do provedor de LLM e a configuração da chave ainda estão em aberto.

## 11. Frontend

React 19, Vite e TypeScript. Lint com oxlint. Uma tela principal, sem roteamento complexo no MVP.

| Tela | Pasta | Conteúdo |
|---|---|---|
| Login | `telas/login` | Login mock |
| Painel | `telas/painel` | Cabeçalho com R$ sob risco e contagem por cor; tabela ordenada de vermelho a verde e, dentro de cada cor, por menos dias para vencer |
| Detalhe do convênio | `telas/detalhe-convenio` | Campos do convênio, nota de ação, botão "revisado pelo gestor" |
| Assistente | `telas/assistente` | Chat com o assistente de IA |

- Colunas da tabela: convênio, objeto (60 caracteres), concedente, valor global, % executado, dias para vencer, cor e motivo.
- Rodapé fixo: "Fonte: Transferegov (dados abertos), recorte de 11/12/2026. Limitação: dado financeiro e formal, não mede o avanço físico da obra."
- O front só formata (`formatacao/`). Não calcula cor, prazo nem percentual.
- Mockups em `docs/telas/`.

## 12. Segurança, LGPD e governança

- **Dado pessoal:** `IDENTIF_FORNECEDOR` e `NOME_FORNECEDOR` são descartados na extração. Na API de transferências especiais, `tx_cpf_responsavel_mascarado_devolucao` e `tx_nome_responsavel_mascarado_devolucao` também. A tela mostra só o CNPJ do município.
- **Teste de LGPD:** a extração deve ter teste que falhe se houver coluna com `cpf`, `nome_resp`, `email` ou `telefone`, ou valor no padrão de CPF.
- **Segredos:** `.env` fora do git; só o `.env.example` é versionado. `DATABASE_URL` com `sslmode=require`.
- **Dados brutos:** `backend/data/raw/` e `backend/data/processed/` ficam fora do git.
- **SQL:** parametrizado, nunca interpolado.
- **LLM:** recebe só campos calculados e sem dado pessoal. Entrada e saída ficam em log. O humano revisa a nota. Se o LLM cair, a tela segue sem a nota.
- **Acesso:** login mock com usuário fixo, só para a demo. Autenticação real (gov.br) está fora do MVP.
- **Base legal para governança de IA:** LGPD e Lei nº 14.129/2021. A Resolução CNJ nº 615/2025 trata de IA no Judiciário e não se aplica.
- **Travas do agente:** `permissions.yaml` nega `gh pr merge`, `glab mr merge` e o rótulo `revisado-por-humano`.

## 13. Configuração

Copie `backend/.env.example` para `backend/.env` e preencha.

| Variável | Para quê |
|---|---|
| `DATABASE_URL` | Postgres do Supabase ou Neon, com `sslmode=require` |
| `DATA_REFERENCIA` | Data de referência dos cálculos (AAAA-MM-DD). Vazio = data do recorte carregado |
| `TRANSFEREGOV_DOWNLOAD_BASE` | Origem dos CSVs semanais |
| `MUNICIPIO_PADRAO_IBGE` | Município do caso de uso no front (4205407) |

## 14. Como rodar e testar

Requisitos: Python 3.12 ou superior com [uv](https://docs.astral.sh/uv/), Node.js com npm.

```bash
# Backend (http://127.0.0.1:8000, docs em /docs)
cd backend
uv sync
uv run uvicorn monitor.main:app --reload

# Frontend
cd frontend
npm install
npm run dev
```

```bash
# Testes do backend
cd backend && uv run pytest

# Lint e build do frontend
cd frontend && npm run lint && npm run build
```

Stack do backend: FastAPI, Uvicorn, pydantic-settings, psycopg 3, pandas. Testes com pytest e httpx.

## 15. Método de trabalho (SDD + TDD)

Spec, depois teste vermelho, depois código, depois teste verde. Nenhuma issue fecha sem o teste dela passando. A spec é o contrato: se precisar mudar, muda a spec primeiro.

- Os testes ficam em `backend/tests/<módulo>/`.
- Os testes não usam rede nem LLM real (cliente falso).
- Cada regra de risco tem teste próprio, com bordas.
- Cinco convênios reais são classificados à mão e comparados com a função.
- Backlog das issues, com critérios de aceite: [docs/issues-sdd-tdd.md](docs/issues-sdd-tdd.md). O arquivo cita Streamlit como stack sugerida; a decisão atual é FastAPI + React, e o contrato (SPEC-0) não muda.
- Specs novas em `docs/specs/`, decisões em `docs/adr/`.

## 16. Limitações conhecidas

- O dado é financeiro e formal. Ele **não mede o avanço físico da obra**, e a tela precisa dizer isso.
- A frequência de atualização dos CSVs ainda precisa ser conferida. A tela mostra a data do recorte.
- Os nomes de coluna dos CSVs vêm de projetos open source e do dicionário de dados. Abra o cabeçalho de cada arquivo antes de rodar a carga.
- `/parcerias` não serve para Florianópolis: poucos registros e sem valores nem prazos.
- Pago e executado na API de transferências especiais não foram testados com dados reais.
- Um município com poucos convênios vigentes enfraquece a demo. Reserva: Blumenau (4202404, CNPJ 83108357000115).
- Os números sem fonte confirmada, listados em [docs/anotacoes-mvp.md](docs/anotacoes-mvp.md), não devem ser citados.

## 17. Fora do MVP e próximos passos

- Integração real com Tia e 1Doc.
- PNCP, Siconfi como contexto por obra e Querido Diário.
- Avanço físico da obra.
- Alerta por e-mail ou WhatsApp.
- Login gov.br.
- Vários municípios ao mesmo tempo.
- Transferências especiais (emendas Pix), em outro módulo. A API tem 7 planos impedidos em Florianópolis, R$ 8,9 mi, e vale o mesmo monitor.
- Card em linguagem simples para o cidadão.

Hipótese comercial a testar: assinatura por município, em faixas de população, ou módulo dentro de produto Softplan existente. Piloto de 90 dias com 3 prefeituras de SC, medindo R$ em convênios que saíram do vermelho.

## 18. Mapa da documentação

| Arquivo | Conteúdo |
|---|---|
| [docs/escopo-monitor-repasses.md](docs/escopo-monitor-repasses.md) | Escopo fechado, fases, KPIs, arquitetura em 5 camadas, backlog |
| [docs/anotacoes-mvp.md](docs/anotacoes-mvp.md) | Foco decidido, APIs testadas, cuidados técnicos, dados reais de Florianópolis |
| [docs/mapeamento-apis.md](docs/mapeamento-apis.md) | Rotas do Transferegov, cadeia de ligação, preenchimento dos campos |
| [docs/extracao-convenios.md](docs/extracao-convenios.md) | Arquivos, colunas, filtro, script pandas, modelo do banco |
| [docs/issues-sdd-tdd.md](docs/issues-sdd-tdd.md) | SPEC-0 e issues com testes antes do código |
| `docs/telas/` | Mockups de login, painel e assistente de IA |
| `docs/exploracao/api/` | Scripts e CSVs exploratórios, não fazem parte do produto |
| [frontend/README.md](frontend/README.md) | Notas do template Vite |
