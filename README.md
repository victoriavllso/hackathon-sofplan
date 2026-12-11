# Monitor de Repasses

**Um semáforo de risco para os convênios federais da sua prefeitura, com o valor em R$ e a ação a tomar.**

Hackathon Softplan · Dados abertos do Transferegov · Caso de uso: Florianópolis (IBGE 4205407)

---

## O problema

Prefeituras perdem ou devolvem dinheiro federal porque ninguém enxerga o prazo a tempo.

- **TCU:** 11.469 de 22.621 obras federais estão paradas, R$ 15,9 bi (até abr/2025).
- **CGU:** R$ 735,7 mi em 2.270 convênios irregulares e R$ 1,4 bi sem execução há mais de 180 dias (dez/2025).
- **Causa raiz apontada pela CGU:** falta de capacidade de monitorar.

Os dados são públicos. O gestor de convênios, porém, precisa abrir o Transferegov convênio por convênio, sem nenhum critério de risco.

## A solução

Uma tela para o gestor de convênios:

1. **R$ sob risco** do município, no topo, com a contagem de convênios por cor.
2. **Semáforo** (vermelho, amarelo, verde) por convênio, calculado por regra e com o motivo escrito.
3. **Tabela priorizada**: o que vence primeiro e mais perde dinheiro aparece primeiro.
4. **Nota de ação** no detalhe: o que vence, quanto falta executar e um checklist (pedir prorrogação de ofício, aditivo, prestação de contas).

**Por que isso muda alguma coisa?** O gestor já vê a vigência no Transferegov, mas um convênio por vez e sem critério. Aqui ele vê o município inteiro priorizado em R$, com a ação pronta.

### Telas

| Login | Painel | Assistente de IA |
|---|---|---|
| ![Login](docs/telas/login.png) | ![Painel](docs/telas/painel.png) | ![Assistente de IA](docs/telas/assistente-ia.png) |

> Os mockups estão em `docs/telas/`. A tela real está em construção (ver [Status](#status)).

## Como funciona

```mermaid
flowchart LR
    TG["Transferegov<br/>CSVs semanais"] -->|download| EXT["extracao<br/>filtra município, remove<br/>dado pessoal"]
    EXT --> DB[("Postgres")]
    DB --> CONV["convenios"]
    CONV --> RISCO["risco<br/>regra pura, sem IA"]
    RISCO --> API["API FastAPI"]
    API --> FRONT["React + Vite<br/>tela do gestor"]
    RISCO -->|campos já calculados| ASS["assistente"]
    ASS -->|só redige| LLM["LLM"]
    ASS -->|log| DB
```

Monolito modular em um repositório: `backend/` (FastAPI) e `frontend/` (React + Vite + TypeScript). Sem fila, cache ou microsserviço.

### IA no lugar certo

| Etapa | Quem faz | Por quê |
|---|---|---|
| Classificar o risco | **Regra em código** | Auditável, testável, mesmo resultado sempre |
| Calcular prazos, % e R$ | **Código** | Conta não é tarefa para LLM |
| Redigir a nota de ação | **LLM** | Transforma dado pronto em texto claro e acionável |

Salvaguardas da nota:
- O prompt recebe só campos já calculados e sem dado pessoal.
- Todo número do texto precisa existir na entrada. Se aparecer número inventado, a nota é descartada.
- Sem LLM, com erro ou com timeout de 10 s, entra um template fixo. A tela continua funcionando.
- Cada chamada fica registrada em `nota_log`.
- A nota cita a fonte e a data, e o gestor confirma em "revisado pelo gestor".

### Regra de risco

Avaliada na ordem; vale a primeira que bater.

| # | Cor | Condição |
|---|---|---|
| 1 | Vermelho | inadimplente ou prestação de contas vencida |
| 2 | Vermelho | sem execução há mais de 180 dias após o primeiro repasse (critério da CGU) |
| 3 | Vermelho | vence em até 60 dias e execução abaixo de 80% |
| 4 | Amarelo | vence em até 120 dias e execução abaixo de 50% |
| 5 | Amarelo | tempo decorrido menos % executado maior que 30 pontos |
| 6 | Verde | o restante |

**Valor sob risco** = soma de (valor global − valor executado) dos vermelhos e amarelos. A data de referência entra como parâmetro, nunca `today()` dentro da regra. Spec completa e casos de teste: [docs/issues-sdd-tdd.md](docs/issues-sdd-tdd.md).

## Dados e privacidade

- **Fonte oficial:** Transferegov, dados abertos (ex-SICONV): `proposta`, `convenio`, `desembolso` e `pagamento`, em CSV semanal.
- **Recorte congelado:** a demo roda sobre um recorte com a data na tela. Não depende de a API estar no ar.
- **Filtro do município:** código IBGE **e** CNPJ da prefeitura. Só o IBGE traria ONGs e consórcios da cidade.
- **LGPD:** `IDENTIF_FORNECEDOR` e `NOME_FORNECEDOR` (podem ser CPF ou nome de pessoa física) são descartados na extração e nunca chegam ao banco. A tela mostra só o CNPJ do município.
- **Plano B:** Portal da Transparência (download de dados de convênios), também oficial.

Detalhes das colunas, do script de extração e do mapeamento das APIs: [docs/extracao-convenios.md](docs/extracao-convenios.md) e [docs/mapeamento-apis.md](docs/mapeamento-apis.md).

## Como medimos sucesso

| KPI | Meta |
|---|---|
| R$ sob risco identificado no município | 100% visível em 1 tela |
| Antecedência do alerta até o fim da vigência | ≥ 90 dias (amarelos), ≥ 60 dias (vermelhos) |
| Tempo para o diagnóstico do município | menos de 5 minutos |

A linha de base do terceiro KPI é uma estimativa: cronometrar a abertura de 3 convênios no portal e extrapolar.

## Rodar em 2 minutos

Requisitos: Python 3.12+ com [uv](https://docs.astral.sh/uv/) e Node.js com npm.

```bash
# Backend, em http://127.0.0.1:8000 (docs interativas em /api/docs)
cd backend
cp .env.example .env        # preencha DATABASE_URL
uv sync
uv run uvicorn monitor.main:app --reload

# Frontend, em outro terminal
cd frontend
npm install
npm run dev
```

Com [GNU Make](https://www.gnu.org/software/make/) os mesmos passos viram atalhos: `make teste`, `make backend`, `make frontend` e `make app` (backend e frontend juntos). Rode `make` sem argumentos para ver a lista. O Makefile usa `uv` se ele estiver no PATH e, se não, `python -m uv`.

Testes e verificações:

```bash
cd backend && uv run pytest
cd frontend && npm run lint && npm run build
```

### Variáveis de ambiente (`backend/.env`)

Nenhuma variável derruba a API se faltar: sem banco, as rotas de dados respondem 503; sem chave do LLM, a nota sai por template.

| Variável | Para quê |
|---|---|
| `DATABASE_URL` | Postgres do Supabase, com `sslmode=require`. Vercel: pooler em modo transação (porta 6543). Segredo |
| `DATA_REFERENCIA` | Data de referência dos cálculos (AAAA-MM-DD). Vazio = data do recorte |
| `MUNICIPIO_PADRAO_SIAFI` | Município do usuário da demo (8105). É o que filtra |
| `MUNICIPIO_PADRAO_IBGE` | Informativo (4205407) |
| `ANTHROPIC_API_KEY` / `LLM_MODELO` | Assistente (chat e nota de ação) com LLM. Sem a chave, template. Segredo |
| `AUTH_SEGREDO` / `AUTH_SENHA_DEMO` | Login mockado da demo (segredo com 32+ caracteres). Sem eles, login e rotas protegidas dão 503. Segredos |
| `AUTH_EXPIRA_MINUTOS` | Validade do token (padrão 60, máximo 480) |
| `PORTAL_TRANSPARENCIA_DOWNLOAD_BASE` | Origem do download da extração (a confirmar) |
| `TRANSFEREGOV_DOWNLOAD_BASE` | CSVs do SICONV, só para o plano B |

Para atualizar um banco criado antes do `handoff-banco.md` (RLS em todas as tabelas, `chat_log`), rode `backend/sql/001_correcoes_handoff.sql`.

### API

Todas as rotas ficam sob `/api`. Documentação interativa em `/api/docs`. Exceto `/api/health` e `/api/auth/login`, todas exigem `Authorization: Bearer <token>`.

| Método | Rota | O que faz |
|---|---|---|
| GET | `/api/health` | Disponibilidade |
| POST | `/api/auth/login` | Login mockado da demo (não é para produção) |
| GET | `/api/indicadores` | KPIs: contagem por cor, R$ sob risco, antecedência média |
| GET | `/api/convenios` | Lista paginada e ordenada por risco, com filtros `cor`, `regra`, `busca`, `vence_em_ate_dias`, `revisado` |
| GET | `/api/convenios/{nr_convenio}` | Detalhe com cor, regra, motivo, prazos, valores e ações sugeridas |
| GET | `/api/alertas` | Vermelhos, amarelos e indeterminados |
| PATCH | `/api/convenios/{nr_convenio}/revisao` | "Revisado pelo gestor" (perfis gestor e admin) |
| GET | `/api/atualizacoes` | Histórico das cargas de dados |
| POST | `/api/assistente/perguntar` | Chat (RAG): busca BM25 nos convênios do painel, LLM com pós-validação, ou template. Devolve texto, cards citados e fonte |
| POST | `/api/assistente/nota/{nr_convenio}` | Nota de ação (LLM com pós-validação, ou template) |

Valores em R$ saem como texto decimal exato (`"805000.00"`). Convênio com dado ausente ou incoerente sai como `INDETERMINADO`, nunca como verde.

## Stack

| Camada | Tecnologia |
|---|---|
| Backend | Python 3.12, FastAPI, Uvicorn, pydantic-settings, psycopg 3, pandas |
| Frontend | React 19, Vite, TypeScript, oxlint |
| Banco | Postgres (Supabase ou Neon) |
| Testes | pytest, httpx |
| Dados | CSVs do Transferegov |

## Estrutura

```
backend/
  src/monitor/
    main.py            app FastAPI (todas as rotas sob /api)
    compartilhado/     config, erros, segurança HTTP, banco, paginação, número e data BR
    modulos/
      extracao/        lê os CSVs, remove dado pessoal, grava no banco
      entes/           municípios por IBGE ou CNPJ
      convenios/       valor repassado, executado e última movimentação
      risco/           semáforo, valor sob risco e KPIs (funções puras)
      acompanhamento/  revisão do gestor e checklist
      assistente/      chat (RAG com BM25) e nota de ação com LLM, fallback e log
      acesso/          login mock para a demo
  tests/               uma pasta por módulo
frontend/src/
  telas/               login, painel, detalhe-convenio, assistente
  api/  componentes/  formatacao/
docs/                  escopo, especificações, mockups e exploração das APIs
```

Regras de dependência:
- Um módulo importa só o `servico` de outro módulo, nunca o repositório.
- `risco` é função pura.
- O front não calcula: cor, motivo, prazos, percentuais e valor sob risco chegam da API.

## Status

Honesto, na ordem do que existe hoje:

| Item | Estado |
|---|---|
| Esqueleto do monolito (FastAPI, React + Vite, módulos, `/health` com teste) | Pronto |
| Escopo, specs, mapeamento das APIs e mockups | Pronto |
| Extração dos CSVs (leitura, validação, remoção de dado pessoal) | Pronto, com testes. Gravar no Postgres fica para quando o banco for criado |
| Regra de risco e KPIs | Pronto (funções puras, com testes) |
| API (`/api`: login mock, indicadores, convênios, alertas, revisão, atualizações) | Pronto, com testes. Leitura do Postgres testada só com conexão falsa: o banco ainda não foi criado |
| Nota de ação com LLM | Pronto, com testes (LLM falso). Sem `ANTHROPIC_API_KEY`, a nota sai por template |
| Chat do assistente (`/api/assistente/perguntar`) | Pronto, com testes (LLM falso). Sem `ANTHROPIC_API_KEY`, a resposta sai por template |
| Componentes do assistente no front (`PainelAssistente`, `NotaAcao`) | Prontos; falta encaixar nas telas |
| Tela do gestor com dados reais | A fazer |

Método: spec, depois teste vermelho, depois código, depois teste verde. Nenhuma issue fecha sem o teste passando.

## Limitações

- O dado é financeiro e formal. **Ele não mostra o avanço físico da obra**, e a tela diz isso no rodapé.
- A frequência de atualização dos CSVs ainda precisa ser conferida. A tela mostra a data do recorte.
- Os nomes de coluna dos CSVs vêm do dicionário de dados e de projetos open source. Confira o cabeçalho de cada arquivo antes da carga.
- A API `/parcerias` do Transferegov não serve para Florianópolis hoje: 4 propostas, todas "Em Análise", sem valor nem prazo. Por isso a base são os CSVs.
- Se Florianópolis tiver poucos convênios vigentes, a reserva é Blumenau (4202404).

## Próximos passos

- Transferências especiais (as "emendas Pix"): em Florianópolis, 7 planos impedidos somam R$ 8,9 mi.
- Alertas por e-mail e WhatsApp.
- Vários municípios ao mesmo tempo e login gov.br.
- Integração com Tia e 1Doc, e card em linguagem simples para o cidadão.
- PNCP, Siconfi por obra e Querido Diário.

**Modelo de negócio a testar:** assinatura por município em faixas de população, ou módulo dentro de produto Softplan existente. Piloto de 90 dias com 3 prefeituras de SC, medindo R$ em convênios que saíram do vermelho.

## Documentação

| Arquivo | Conteúdo |
|---|---|
| [docs/escopo-monitor-repasses.md](docs/escopo-monitor-repasses.md) | Escopo fechado, fases, KPIs e backlog |
| [docs/issues-sdd-tdd.md](docs/issues-sdd-tdd.md) | Esquema canônico (SPEC-0) e issues com testes antes do código |
| [docs/extracao-convenios.md](docs/extracao-convenios.md) | Arquivos, colunas, filtro, script pandas e modelo do banco |
| [docs/mapeamento-apis.md](docs/mapeamento-apis.md) | Rotas do Transferegov e preenchimento dos campos |
| [docs/anotacoes-mvp.md](docs/anotacoes-mvp.md) | Decisões, APIs testadas e dados reais de Florianópolis |
