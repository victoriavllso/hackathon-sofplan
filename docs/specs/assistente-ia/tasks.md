# Tarefas: Assistente de IA (p3)

Teste vermelho → código → teste verde. LLM sempre falso nos testes. Fixtures: os 4 convênios de `casos-avaliacao.json` (953035, 597670, 912480, 934512).

- [x] 1. `busca.py` + `tests/assistente/test_busca.py` (sem acento, vazio quando não há termo comum)
- [x] 2. `contexto.py` + testes
  - [x] 2.1 O bloco do 953035 é idêntico, linha a linha, ao da mensagem do caso B01 em `casos-avaliacao.json`
  - [x] 2.2 Objeto com `_____` é cortado; objeto com mais de 200 caracteres é limitado
  - [x] 2.3 Coluna fora da lista branca (ex.: `cnpj_convenente`) não entra no bloco
- [x] 3. `validacao.py` + testes
  - [x] 3.1 "R$ 805.000,00" passa; "R$ 805 mil" e "R$ 32.305.000,00" falham
  - [x] 3.2 "art. 59 da Portaria 424" falha quando não está no contexto
- [x] 4. `prompts.py`: copiar os dois system prompts do `prompts.md` sem editar
- [x] 5. `servico.py` + testes: `responder_chat` e `gerar_nota`
  - [x] 5.1 LLM falso com resposta válida → `gerado_por` começa com "llm"; cards = convênios citados
  - [x] 5.2 LLM falso com número inventado → template e `descartado_motivo='numero_inventado'`
  - [x] 5.3 LLM que lança TimeoutError → template
  - [x] 5.4 Sem convênios → não chama o LLM
  - [x] 5.5 Log gravado a cada chamada (gravador falso injetado; sem banco)
  - [x] 5.6 Os 4 convênios da fixture vão todos para a mensagem; o achado pela busca vem primeiro e os demais seguem vermelho → amarelo → verde
  - [x] 5.7 Gravador de log que lança erro → a resposta sai normalmente
- [x] 6. `llm.py`: Anthropic, haiku, thinking desligado, effort low, max_tokens 500, timeout 10 s, sem `temperature`; `None` sem chave; `stop_reason` diferente de `end_turn` vira template
- [x] 7. `repositorio.py`: `gravar_chat_log` e `gravar_nota_log` no Supabase (DDL do `chat_log` em `banco-final.md`). Sem teste automático com banco; conferir na fumaça
- [x] 8. `rota.py` + testes (200, 422, 503) e registro no `main.py`
  - [x] 8.1 `obter_dados_painel` chama `convenios.servico` e `risco.servico`; nos testes, trocada por `dependency_overrides`
  - [x] 8.2 503 quando `obter_dados_painel` não acha avaliação de risco ou o banco falha
- [ ] 9. Front: painel do assistente (input → texto + cards + fonte) e bloco da nota no detalhe
  - [x] 9.1 Componentes `PainelAssistente` e `NotaAcao`, cliente `api/assistente.ts` (base `/api`, token Bearer, contrato da `main`); `npm run lint` e `npm run build` passam
  - [ ] 9.2 Encaixar no painel e no detalhe (as telas e o login ainda não existem)
- [ ] 10. Rodar a avaliação no Workbench (`docs/validacao/workbench.md`) e registrar o placar
