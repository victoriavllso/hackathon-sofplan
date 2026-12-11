# Handoff: backend para o primeiro deploy na Vercel

Para: **Victoria** (backend, com o Kiro). De: sessão de configuração do Gomes, 11/12/2026.
Base: `main` em `d62dd7a`. Complementa o `handoff-banco.md` (seção 3).

## Já pronto (não refazer)

- **Projeto Vercel:** `hackathon-sofplan` (`prj_3FsvFvDgwKh8uBFH4OfSEnBNDOMy`) na equipe `g0mes`. Preset **Services**, funções em **`gru1`** e **sem Git ligado**: o deploy é pela CLI.
- **Variáveis na Vercel (production e preview):** `LLM_MODELO`, `DATA_REFERENCIA`, `MUNICIPIO_PADRAO_SIAFI` e `ANTHROPIC_API_KEY` (Sensitive).
- **Pendentes:** `DATABASE_URL` (o banco do Gabriel) e `PORTAL_TRANSPARENCIA_DOWNLOAD_BASE` (URL a confirmar).
- **`.vercel/`** fica na raiz de quem roda o `vercel link`, e não vai para o git.

## Decisões fechadas (não reabrir)

- Um projeto só: **`/api/*` → FastAPI** e todo o resto → front (Vite).
- Banco: Supabase pelo **Transaction pooler, porta 6543**, com `sslmode=require`.
- Modelo: `claude-haiku-5-5`, `temperature=0`, `max_tokens=500`, timeout de 10 s (spec do assistente).

## O que falta no backend para o deploy

Em ordem. Os itens 1 a 4 bloqueiam o primeiro deploy de preview.

1. **`vercel.json` na raiz com Services.**
   - Dois serviços: o FastAPI (`backend/`) atendendo `/api`, e o front (`frontend/`) com o restante.
   - O front usa **npm**, com `package-lock.json`, `npm run build` e saída em `frontend/dist`. Não é pnpm.
2. **Prefixo `/api` em todas as rotas.**
   - Hoje só existe `/health`. O teste de aceite do deploy é `GET /api/health` → `{"status": "ok"}`.
   - O `tests/test_health.py` chama `/health` e precisa acompanhar a mudança.
   - As rotas do assistente ficam em `/api/assistente/perguntar` e `/api/assistente/nota/{nr_convenio}`.
   - Na Vercel, conferir se o prefixo vem da configuração do serviço ou do app. Ele não pode ficar duplicado (`/api/api/health`).
3. **Ponto de entrada do Python.** Com o layout `src/`, a Vercel pode não achar o app sozinha. Pode ser preciso declarar `monitor.main:app` em `[tool.vercel] entrypoint` no `backend/pyproject.toml`. Validar no primeiro deploy.
4. **Dependências.** Falta o SDK `anthropic` (tarefa 6 da spec). O `uv.lock` precisa ser regenerado junto. A Vercel instala a partir do `pyproject.toml` e do `uv.lock`, com Python ≥ 3.12.
5. **Configuração pelo `pydantic-settings`.** O pacote está instalado, mas nada lê as variáveis ainda. Variáveis esperadas:

   | Variável | Obrigatória | Observação |
   |---|---|---|
   | `DATABASE_URL` | sim | pooler 6543 + `?sslmode=require` |
   | `DATA_REFERENCIA` | não | `2026-12-11`; vazio = data do recorte |
   | `MUNICIPIO_PADRAO_SIAFI` | sim | `8105`, é o que filtra |
   | `MUNICIPIO_PADRAO_IBGE` | não | `4205407`, informativo |
   | `ANTHROPIC_API_KEY` | não | sem ela o assistente responde por template (`descartado_motivo='sem_chave'`) |
   | `LLM_MODELO` | não | padrão `claude-haiku-5-5` |
   | `PORTAL_TRANSPARENCIA_DOWNLOAD_BASE` | não | só para a extração; pendente |

   A ausência de `ANTHROPIC_API_KEY` **não pode** derrubar o app: os testes rodam sem a chave (`docs/validacao/README.md`).
6. **Conexão com o banco (detalhes no `handoff-banco.md`):**
   - Psycopg 3 com **`prepare_threshold=None`**. Sem isso, o pooler em modo transação dá erro de prepared statement.
   - **`SET LOCAL app.data_referencia`** na mesma transação de toda consulta a `v_convenio_metricas`. Um `SET` comum não sobrevive ao pooler. Testado: sem a data, a view falha com `unrecognized configuration parameter`, e com a data definida numa transação anterior, falha com `invalid input syntax for type date: ""`. Se o Gabriel mudar a view para tolerar a falta da data, este item fica mais simples, mas o `SET LOCAL` continua sendo o certo.
   - Abrir a conexão por requisição, ou com um pool pequeno. Função serverless não mantém pool entre invocações.
7. **Arquivos de configuração do repo:**
   - `backend/.env.example` e a tabela do README: trocar `MUNICIPIO_PADRAO_IBGE` como filtro por `MUNICIPIO_PADRAO_SIAFI`, e acrescentar `ANTHROPIC_API_KEY` e `LLM_MODELO`. Os valores ficam em branco no exemplo.
   - `.gitignore`: o `vercel link` acrescentou `.vercel` e `.env*` na máquina do Gomes. **Manter o `.vercel` e tirar o `.env*`**, porque ele anula o `!.env.example` e faria um `.env.example` novo ser ignorado.

## Critério de pronto (o deploy de preview)

1. PR com os itens 1 a 5 e o 7 mergeado na `main`.
2. O Gomes, ou esta sessão, roda `vercel deploy` (preview) na raiz.
3. `GET https://<preview>/api/health` → 200 e `{"status": "ok"}`.
4. A tela inicial do front abre na raiz do preview.
5. Com a `DATABASE_URL` cadastrada, uma rota que lê a `v_convenio_metricas` responde pelo pooler. O 953035 deve vir com `dias_para_vencer = 11`.
6. `cd backend && uv run pytest` passa **sem** `ANTHROPIC_API_KEY` no ambiente.
7. Só depois: `vercel deploy --prod`.

## Regras

- Segredos (`ANTHROPIC_API_KEY`, `DATABASE_URL`) nunca no repo, no chat ou em log. Ficam no `.env` local, que é ignorado, e como Sensitive na Vercel.
- Nada de `vercel env pull`: ele gravaria os segredos em disco.
- Não ligar Git ao projeto na Vercel (`vercel git connect`).
