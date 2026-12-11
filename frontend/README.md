# Frontend: Monitor de Repasses

React 19 + Vite + TypeScript. Tela do gestor de convênios, seguindo as pranchas em `docs/telas/`.

## Regra de ouro

**O front não calcula.** Cor, rótulo, motivo, regra, prazos, percentuais, valor sob risco,
KPIs e ações sugeridas chegam prontos da API. O front só formata para exibição (pt-BR) e
envia o que o usuário pediu. Valores em R$ são formatados a partir do texto decimal da API,
sem passar por `float`.

## Telas e endpoints

| Tela | Arquivo | Endpoints |
|---|---|---|
| Login | `src/telas/login/` | `POST /api/auth/login` |
| Painel (resumo, filtros, busca, tabela) | `src/telas/painel/` | `GET /api/indicadores`, `GET /api/alertas?tamanho=1` (só o total), `GET /api/convenios?cor=&busca=&pagina=&tamanho=` |
| Detalhe do convênio | `src/telas/detalhe-convenio/` | `GET /api/convenios/{nr}`, `POST /api/assistente/nota/{nr}`, `PATCH /api/convenios/{nr}/revisao` |
| Assistente de IA (chat) | `src/telas/assistente/` | `POST /api/assistente/perguntar` |

O chat segue o contrato da spec (`docs/specs/assistente-ia/requirements.md`, Requisito 1).
Enquanto a rota não existir no backend, a tela avisa que o chat ainda não está disponível.

## Sessão

- O token do login fica no `sessionStorage` (some quando a aba fecha) e vai em `Authorization: Bearer`.
- Qualquer 401, ou o vencimento de `expira_em`, volta para o login com aviso.
- "Lembrar usuário" guarda só o nome de usuário no `localStorage`, nunca a senha.

## Rodar

```bash
npm install
npm run dev      # http://localhost:5173, com proxy de /api para http://127.0.0.1:8000
```

O backend precisa estar no ar (`make backend` na raiz). Para apontar o proxy para outro
endereço: `API_ALVO=http://127.0.0.1:9000 npm run dev`.

Verificações: `npm run lint && npm run build`.

## Estrutura

```
src/
  api/          cliente HTTP (cliente.ts), tipos das respostas (tipos.ts), hook de consulta
  formatacao/   moeda, percentual, data e prazo em pt-BR (só exibição)
  componentes/  cabeçalho, rodapé, selo do semáforo, avisos, diálogo de privacidade
  telas/        login, painel, detalhe-convenio, assistente
```
