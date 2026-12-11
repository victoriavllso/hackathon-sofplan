# Handoff: banco do Monitor de Repasses (Supabase)

Para: **Gabriel** (banco) e **Kiro** (backend). De: sessão de configuração do Gomes, 11/12/2026.
Base: DDL do `banco-final.md` (main, commit `d8c072e`), testado num Postgres 16 local com o seed do documento e o convênio 953035. Ninguém alterou o repo.

## 1. Criação do projeto no Supabase (Gabriel)

- **Região `sa-east-1` (São Paulo).** As funções da Vercel rodam em `gru1`. Em outra região, cada consulta fica mais lenta.
- **Conexão para a Vercel:** a string do **Transaction pooler (porta 6543)**, terminando em `?sslmode=require`.
- **Onde cadastrar:** no painel da Vercel, projeto `hackathon-sofplan`, Settings → Environment Variables, nome `DATABASE_URL`, tipo **Sensitive**, em **Production e Preview**. Quem tiver a senha digita. Ela não passa por chat nem por arquivo versionado.
- **Para eu validar o banco real:** convidar a conta do Supabase do Gomes para a organização do projeto. Com isso o conector do Claude enxerga o banco e eu rodo os testes da seção 4 só com leitura.

## 2. Problemas no DDL (Gabriel)

Em ordem de gravidade. Cada item tem a evidência do teste.

1. **A view `v_convenio_metricas` quebra pelo pooler 6543 (bloqueante).**
   - Sem a data definida, dá `unrecognized configuration parameter "app.data_referencia"`.
   - Com `SET LOCAL` numa transação e a consulta na seguinte, como o pooler faz, dá `invalid input syntax for type date: ""`.
   - Só funciona com `SET` de sessão em conexão direta, que não é o caso da Vercel.
   - Caminhos: a leitura da data na view passa a tolerar a ausência (o segundo argumento de `current_setting` é `true`, com um valor padrão), ou o backend sempre define a data com `SET LOCAL` na mesma transação da consulta (ver seção 3).
2. **RLS desligado em 8 das 10 tabelas.** Só `chat_log` e `nota_log` estão protegidas. Pela API REST do Supabase, a chave anon lê **e grava** em `usuario`, `revisao`, `checklist_item`, `convenio`, `avaliacao_risco`, `ordem_bancaria`, `carga` e `ente`. Ligar RLS em todas. O backend conecta direto no Postgres e não é afetado.
3. **As views ignoram o RLS.** Nenhuma das duas tem `security_invoker`. O Security Advisor do Supabase vai apontar. Ligar `security_invoker`, ou tirar o acesso das roles `anon` e `authenticated` às views.
4. **`v_kpis_ente` soma em dobro.** Com duas `regra_versao` na mesma `data_referencia`, um único convênio virou 2 vermelhos e R$ 1,61 mi sob risco. Falta filtrar pela versão vigente. O comentário diz "última avaliação", mas a view não filtra isso.
5. **A coluna `limite_prestacao_estimado` não existe.** A seção "Complemento" pede essa coluna e `limite_prestacao_eh_estimado` na view, mas o DDL não as cria. A regra R1b depende delas.
6. **Recarga travada.** Apagar um convênio que já tem avaliação falha pela chave estrangeira de `avaliacao_risco`. Decidir entre recarga por upsert ou `ON DELETE CASCADE` nas tabelas filhas.
7. **`usuario.cod_siafi_ente` não tem chave estrangeira para `ente`.** O teste aceitou o município `0000`.
8. **`ordem_bancaria.numero_ob` como chave primária.** O número da OB pode repetir entre unidades gestoras. Conferir na carga real e, se repetir, mudar a chave.
9. **9 chaves estrangeiras sem índice:**
   - `convenio.carga_id`
   - `revisao`: `nr_convenio`, `usuario_id`, `avaliacao_id`
   - `checklist_item`: `nr_convenio`, `usuario_id`
   - `nota_log`: `nr_convenio`, `avaliacao_id`
   - `chat_log.cod_siafi_ente`

   Com 23 convênios não pesa. Fica registrado.

**Passou:** as 10 tabelas e as 2 views são criadas sem erro. Os números do 953035 batem com o documento: vence em 11 dias, 72% liberado, 99% do tempo decorrido, 210 dias sem liberação. As restrições recusam perfil inválido, valor negativo, cor inválida e município inexistente no `convenio`. O `chat_log` grava normalmente.

## 3. Backend (Kiro)

- **Conexão pelo pooler 6543:** o psycopg 3 precisa de `prepare_threshold=None`. Sem isso, as prepared statements automáticas dão erro no modo transação.
- **Data de referência:** se a view continuar dependendo de `app.data_referencia`, toda consulta a ela roda numa transação que começa com `SET LOCAL`. `SET` de sessão não sobrevive ao pooler.
- **Variáveis (`backend/.env.example` e README estão desatualizados):** o certo, pelo `banco-final.md` e pela spec do assistente, é:

  | Variável | Valor / origem |
  |---|---|
  | `DATABASE_URL` | pooler 6543 + `?sslmode=require` (segredo) |
  | `DATA_REFERENCIA` | `2026-12-11` |
  | `MUNICIPIO_PADRAO_SIAFI` | `8105` (é o que filtra) |
  | `MUNICIPIO_PADRAO_IBGE` | `4205407` (informativo) |
  | `PORTAL_TRANSPARENCIA_DOWNLOAD_BASE` | pendente, URL não confirmada |
  | `TRANSFEREGOV_DOWNLOAD_BASE` | manter só se o plano B (SICONV) continuar |
  | `ANTHROPIC_API_KEY` | segredo |
  | `LLM_MODELO` | `claude-haiku-5-5` |

- **`.gitignore`:** o `vercel link` acrescentou `.vercel` e `.env*`. O `.env*` anula o `!.env.example`, então um `.env.example` novo seria ignorado. No PR, manter `.vercel` e tirar o `.env*`, porque as regras que já existiam bastam.

## 4. O que vou validar quando o banco subir

Os critérios vêm do próprio `banco-final.md`:

- As 10 tabelas, as 2 views, o seed de `ente` (8105) e o `usuario` `gestor.demo` existem.
- A view responde pelo pooler 6543 com a data definida na transação.
- O escopo tem **23 convênios**: 19 vigentes e 4 vencidos com pendência.
- O semáforo de 11/12/2026 dá **Vermelho 6, Amarelo 8, Verde 9**, com **R$ 133,5 mi** sob risco de R$ 390,1 mi.
- O **953035** vence em 22/12/2026, com 72% liberado, faltando R$ 805 mil.
- A soma das OBs bate com o `VALOR LIBERADO` em 22 dos 23 convênios.
- **LGPD:** nenhuma linha de Pessoa Física, nenhuma coluna `cpf` ou `nome_convenente` e nenhum valor com padrão de CPF.
- O RLS está ligado em todas as tabelas e o Security Advisor não mostra alertas críticos.

## 5. Estado da configuração

- **Vercel:** projeto `hackathon-sofplan` (`prj_3FsvFvDgwKh8uBFH4OfSEnBNDOMy`) na equipe `g0mes`, com o preset Services, as funções em `gru1` e sem Git ligado.
- **Variáveis já na Vercel:** `LLM_MODELO`, `DATA_REFERENCIA` e `MUNICIPIO_PADRAO_SIAFI`, em production e preview.
- **Pendências:**
  - `DATABASE_URL`: banco do Gabriel.
  - `ANTHROPIC_API_KEY`: o Gomes envia o arquivo.
  - `PORTAL_TRANSPARENCIA_DOWNLOAD_BASE`: URL a confirmar.
  - Primeiro deploy: depois do PR do Kiro com `vercel.json` e `/api`.
