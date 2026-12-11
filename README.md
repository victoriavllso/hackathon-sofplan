# Monitor de Repasses

Monitor de convênios federais (Transferegov) para o gestor de convênios da prefeitura. Carrega o Brasil inteiro; Florianópolis (IBGE 4205407) é o caso de uso da demo.

Monolito modular: `backend/` (FastAPI) e `frontend/` (React + Vite). Toda a documentação fica em `docs/`.

## Estrutura

```
docs/                  escopo, extração, telas, specs, ADRs e scripts exploratórios (não rodam)
backend/
  data/raw/            zips semanais do Transferegov (fora do git)
  data/processed/      CSV tratado antes de ir ao banco (fora do git)
  scripts/             extração CSV → banco
  src/monitor/
    main.py            app FastAPI
    compartilhado/     config, parse de número e data BR
    modulos/           extracao, entes, convenios, risco, acompanhamento, assistente, acesso
  tests/               uma pasta por módulo
frontend/              React + Vite + TypeScript
```

## Regras

- Um módulo só importa o `servico` de outro módulo, nunca o repositório.
- `risco` é função pura; a data de referência entra como parâmetro.
- O front não calcula: cor, motivo, prazos, percentuais e valor sob risco chegam da API.
- Dados de pessoa física (`IDENTIF_FORNECEDOR`, `NOME_FORNECEDOR`) são descartados na extração.

## Dados

CSVs semanais em `https://api-publica.transferegov.gestao.gov.br/downloads/dadosgov/<arquivo>.zip`:
`siconv_proposta`, `siconv_convenio`, `siconv_desembolso`, `siconv_pagamento`, `data_carga_siconv`.
Verificado em 11/12/2026: separador `;`, datas `dd/mm/aaaa`, decimal com vírgula.

Banco: Postgres no Supabase ou Neon (`DATABASE_URL` em `backend/.env`, veja `.env.example`).

## Rodar

```
cd backend && uv sync && uv run uvicorn monitor.main:app --reload
cd frontend && npm install && npm run dev
```
