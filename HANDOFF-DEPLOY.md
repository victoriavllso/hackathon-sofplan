# Handoff: deploy na Vercel e validação (11/12/2026)

Para quem continuar numa máquina local com acesso à Vercel (`g0mes/hackathon-sofplan`) e ao Supabase.

## Estado do repositório

| Item | Onde | Situação |
|---|---|---|
| Backend da `main` + chat `/api/assistente/perguntar` | PR #12 | **Mergeado** na `main` |
| Front: login, painel, detalhe, chat ligados à API | PR #11 (`claude/fervent-goodall-q1ixwr`) | Aberto, sem conflito, em rascunho |
| Correção do banco (`set_config` no lugar de `SET LOCAL ... = %s`) | PR #13 (`fix/banco-set-config`) | Aberto, sem conflito. **Sem ele, toda rota com banco dá 503** |
| Tudo junto + config da Vercel + seed | branch `demo/rodar-local` | Pronta para deploy |

`demo/rodar-local` = PR #11 + PR #13 + `vercel.json` + `api/index.py` + `requirements.txt` + `backend/sql/002_seed_demo.sql`.

## 1. Banco (Supabase, SQL Editor), só se estiver vazio
Rodar nesta ordem:
1. O bloco SQL do `banco-final.md` (DDL). Se reclamar de `role "anon"`, o projeto não é Supabase: crie `anon` e `authenticated` antes.
2. `backend/sql/001_correcoes_handoff.sql` (idempotente).
3. `backend/sql/002_seed_demo.sql` (idempotente): ente 8105 Florianópolis/SC, usuário `gestor.demo`, 1 carga e 10 convênios fictícios.

Sem o `usuario` `gestor.demo` na tabela, "Marcar como revisado" falha.

## 2. Variáveis na Vercel (Production e Preview)
| Variável | Valor |
|---|---|
| `DATABASE_URL` | Supabase **Transaction pooler** (porta 6543) com `?sslmode=require`. Sensitive |
| `AUTH_SEGREDO` | 32+ caracteres aleatórios: `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Sensitive |
| `AUTH_SENHA_DEMO` | senha da demo (login `gestor.demo`). Sensitive |
| `DATA_REFERENCIA` | `2026-12-11` |
| `MUNICIPIO_PADRAO_SIAFI` | `8105` |
| `AMBIENTE` | `prod` |
| `ANTHROPIC_API_KEY` | opcional; sem ela chat e nota saem por template. Sensitive |
| `LLM_MODELO` | `claude-haiku-5-5` |

## 3. Deploy
```bash
git fetch origin && git checkout demo/rodar-local
npx vercel link --yes --scope g0mes --project hackathon-sofplan
npx vercel --prod
```
Config do projeto na Vercel: Framework **Other**, Root Directory **vazio** (o `vercel.json` define o resto):
- build: `cd frontend && npm ci && npm run build`, saída `frontend/dist`;
- `/api/*` reescrito para a função Python `api/index.py`, que importa `monitor.main:app` de `backend/src`.

Ainda não testado na Vercel. Se a função Python não subir, olhar o log de build e conferir se o runtime pegou o `requirements.txt` da raiz.

## 4. Validação (checklist)
- [ ] `GET /api/health` → `{"status":"ok"}`
- [ ] Login `gestor.demo` + `AUTH_SENHA_DEMO` → painel
- [ ] Painel com o seed: 9 convênios em escopo (3 Crítico, 3 Atenção, 2 No prazo, 1 Dados insuficientes), R$ 42.890.000 sob risco
- [ ] Clique na linha 953035 → detalhe na lateral, nota de ação e próximos passos
- [ ] "Marcar como revisado" → selo "Revisado" na lista
- [ ] Assistente: "Como está a pavimentação?" → texto + cards 953035 e 880044
- [ ] Supabase: linhas novas em `chat_log`, `nota_log` e `revisao`

Já validado em Postgres 16 local (mesmo DDL, 001 e seed): todos os itens acima passaram, com chat e nota por template (sem chave).

## 5. Rodar local (alternativa)
`backend/.env` com as variáveis da seção 2 (para Postgres local: `DATABASE_URL=postgresql://postgres@127.0.0.1:5432/monitor`), depois:
```bash
make app
```
API em `127.0.0.1:8000` (docs em `/api/docs`), front no Vite com proxy de `/api`.

## 6. Pendências
- **Front x prancha:** o visual do PR #11 não segue a prancha "Monitor de Repasses: pranchas de tela" (artefato do Claude, 6 telas). A prancha usa Sora, roxo `#5C5CFF` só no CTA, raio `8px 0 8px 0`, faixa escura com o valor sob risco, card "Comece por aqui", barra por estado, botão "Pergunte à MaIA" e tela de Perfil. Tokens completos na prancha 00 ("Brief, tokens e regras"). A estrutura bate (o detalhe abre na lateral); falta o restyle de `index.css`, `componentes/*` e das telas `login`, `painel`, `detalhe-convenio` e `assistente`, mais a nova tela de perfil. Não calcular valores no front, usar "liberado" (nunca "executado") e manter WCAG AA.
- Mergear #13 e #11 na `main` e apontar a produção da Vercel para a `main`.
- `frontend/src/telas/assistente/PainelAssistente.tsx` e `detalhe-convenio/NotaAcao.tsx` (vindos do #10) não são usados pelas telas do #11: apagar quando der.
- Rodar a avaliação do Workbench (`docs/validacao/workbench.md`) com a chave da Anthropic.
