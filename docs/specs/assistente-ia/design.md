# Design: Assistente de IA (p3)

## Módulo `backend/src/monitor/modulos/assistente/`
```
busca.py     tokens(), Indice(docs).buscar(consulta, k)            BM25 puro, sem dependência nova
contexto.py  formatar_bloco(conv), bloco_municipio(kpis)             formato exato do prompts.md
prompts.py   SISTEMA_CHAT, SISTEMA_NOTA (texto do prompts.md, versão "p3")
validacao.py numeros_ok(texto, contexto), normas_ok(texto, contexto)
llm.py       ClienteLLM = Callable[[sistema, mensagem], str]; cliente_padrao() -> ClienteLLM | None
servico.py   responder_chat(...), gerar_nota(...)    recebem o cliente LLM por parâmetro
rota.py      POST /assistente/perguntar, POST /assistente/nota/{nr_convenio}
repositorio.py  gravar_chat_log(...), gravar_nota_log(...)   único acesso ao banco do módulo
```
Regra do repo: dados de convênio e risco vêm de `convenios.servico` / `risco.servico`, nunca do repositório deles.

## Origem dos dados (Supabase)
Tudo vem do Postgres no Supabase, pela `DATABASE_URL` que já está no `.env.example`. O assistente não abre conexão própria para ler convênios: a rota tem uma dependência `obter_dados_painel()` que chama os serviços e devolve:
```python
{"convenios": list[dict],   # campos da seção abaixo, um dict por convênio do painel
 "kpis": dict,              # linha de v_kpis_ente do ente na data de referência
 "data_recorte": date,      # carga.data_recorte da carga mais recente
 "data_referencia": date}   # DATA_REFERENCIA
```
`servico.responder_chat` e `servico.gerar_nota` recebem esse dict e o cliente LLM por parâmetro, sem saber de banco. Nos testes da rota, `obter_dados_painel` e `obter_cliente_llm` são trocados por `dependency_overrides`.

O único acesso direto do assistente ao banco é gravar o próprio log (`chat_log` e `nota_log`), num `repositorio.py` do módulo `assistente`.

## Fluxo do chat
```
pergunta ─► BM25 (ordena) ─► todos os convênios do painel (achados primeiro, depois por risco) + KPIs do ente
        ─► contexto.py formata ─► Anthropic (haiku, temp 0, 10 s)
        ─► validacao.py (números e normas) ─► ok: texto LLM | falha: template
        ─► log ─► {texto, convenios citados, fonte, gerado_por}
```

## Campos usados (de `v_convenio_metricas` + `avaliacao_risco` + `checklist_item`)
`nr_convenio, objeto, orgao_superior, situacao, cor, regra, motivo, valor_global, valor_liberado, pct_liberado, valor_sob_risco, inicio_vigencia, fim_vigencia, dias_para_vencer, pct_tempo, data_ultima_liberacao, dias_sem_liberacao, limite_prestacao_estimado, acoes[]`

"Falta liberar" = `valor_global − valor_liberado`, calculado em `contexto.py` para **todas** as cores. Não usar `valor_sob_risco` nessa linha: no banco ele é 0 para os verdes (o 912480 do caso A03 mostra "Falta liberar: R$ 640.000,00" estando No prazo). Isso substitui o "falta executar" da versão anterior e resolve a divergência com o mockup.

## Tamanho do contexto
Com os 23 convênios, a mensagem fica em torno de 23 blocos de 8 linhas, cerca de 3 a 4 mil tokens, mais o system prompt. Cabe com folga no Haiku dentro dos 10 s. Efeito colateral: a pós-validação compara com mais números, então um número inventado que coincida com o de outro convênio passa. Os casos C2 e C8 do Workbench cobrem isso.

## Pós-validação (validacao.py)
Regex sobre a saída: `R\$\s?[\d.]+,\d{2}`, `\d{1,3}%`, `\d{2}/\d{2}/\d{4}`, `\d+ dias`. Cada ocorrência precisa estar, literalmente, no texto enviado ao LLM (system + mensagem). Normas: `Portaria|Lei|Decreto|artigo|art.` só se aparecerem no contexto.

## Template (sem LLM)
- **Chat:** "Encontrei N convênio(s): • [Nº X] objeto: Cor, liberado P%, vigência até DD/MM/AAAA." Se não achou nada, lista os 3 de maior risco.
- **Nota:** "[Nº X] está Cor: motivo. Falta liberar R$ …; vigência até … (N dias).\nAções:\n- item…"
