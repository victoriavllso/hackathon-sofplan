# Design: Assistente de IA (p3)

## Módulo `backend/src/monitor/modulos/assistente/`
```
busca.py     tokens(), Indice(docs).buscar(consulta, k)            BM25 puro, sem dependência nova
contexto.py  formatar_bloco(conv), bloco_municipio(kpis)             formato exato do prompts.md
prompts.py   SISTEMA_CHAT, SISTEMA_NOTA (texto do prompts.md, versão "p3")
validacao.py numeros_ok(texto, contexto), normas_ok(texto, contexto)
llm.py       ClienteLLM (Protocol: .modelo e __call__(sistema, mensagem) -> str); cliente_padrao() -> ClienteLLM | None
servico.py   responder_chat(...), gerar_nota(...)    recebem o cliente LLM por parâmetro
rota.py      POST /assistente/perguntar, POST /assistente/nota/{nr_convenio}
repositorio.py  gravar_chat_log(...), gravar_nota_log(...)   único acesso ao banco do módulo
```
Regra do repo: dados de convênio e risco vêm de `convenios.servico` / `risco.servico`, nunca do repositório deles.

## Origem dos dados (Supabase)
Tudo vem do Postgres no Supabase, pela `DATABASE_URL` que já está no `.env.example`. O assistente não abre conexão própria para ler convênios: a rota tem uma dependência `obter_dados_painel()` que chama os serviços e devolve:
```python
{"ente": dict,              # cod_siafi, nome, uf (system prompt, bloco <municipio> e chat_log)
 "convenios": list[dict],   # campos da seção abaixo, um dict por convênio do painel
 "kpis": dict,              # linha de v_kpis_ente do ente na data de referência
 "data_recorte": date,      # carga.data_recorte da carga mais recente
 "data_referencia": date}   # DATA_REFERENCIA
```
`servico.responder_chat` e `servico.gerar_nota` recebem esse dict e o cliente LLM por parâmetro, sem saber de banco. Nos testes da rota, `obter_dados_painel` e `obter_cliente_llm` são trocados por `dependency_overrides`.

O único acesso direto do assistente ao banco é gravar o próprio log (`chat_log` e `nota_log`), num `repositorio.py` do módulo `assistente`.

Como ficou na implementação:
- `rota.carregar_dados` abre uma conexão e chama `entes.servico.obter`, `convenios.servico.painel_para_assistente` e `extracao.servico.data_recorte`. O `painel_para_assistente` é o `painel` com os campos extras do bloco: `avaliacao_id`, `data_ultima_liberacao`, `limite_prestacao_estimado` e `acoes` (itens não concluídos de `checklist_item`, via `acompanhamento.servico`).
- O município vem de `MUNICIPIO_PADRAO_SIAFI` (login mock), pela dependência `obter_cod_siafi_ente`.
- `v_kpis_ente` não tem o valor global total: se `kpis` não trouxer `valor_global_total`, o serviço soma o `valor_global` dos convênios.
- Qualquer `psycopg.Error` na leitura, ou ente, avaliação ou carga ausentes, dá 503 com a mensagem fixa. A nota usa os mesmos dados e dá 404 se o convênio não estiver no painel.
- Cada log abre a própria conexão depois da resposta montada; se falhar, o serviço só registra o erro.
- Os cards levam `falta_liberar` pronto, para o front não calcular.

## Cliente LLM (llm.py)
- `Anthropic(timeout=10.0, max_retries=0)`: o padrão do SDK repete 2 vezes, inclusive em timeout, e uma chamada passaria de 30 s.
- `messages.create(model, max_tokens=500, thinking={"type": "disabled"}, output_config={"effort": "low"}, system, messages)`, sem `temperature`.
- Texto = junção dos blocos `type == "text"`, nunca `content[0].text`. `stop_reason` diferente de `end_turn`, ou resposta sem texto, lança exceção e o serviço usa o template.
- `cliente_padrao()` checa `ANTHROPIC_API_KEY` antes e devolve `None` sem chave. Sem a checagem, o SDK só falha na chamada, com `TypeError`, que não é `APIError`; por isso o serviço pega `Exception` na fronteira com o LLM.

## Fluxo do chat
```
pergunta ─► BM25 (ordena) ─► todos os convênios do painel (achados primeiro, depois por risco) + KPIs do ente
        ─► contexto.py formata ─► Anthropic (haiku, sem thinking, effort low, 10 s, sem novas tentativas)
        ─► validacao.py (números e normas) ─► ok: texto LLM | falha: template
        ─► log ─► {texto, convenios citados, fonte, gerado_por}
```

## Campos usados (de `v_convenio_metricas` + `avaliacao_risco` + `checklist_item`)
`nr_convenio, objeto, orgao_superior, situacao, cor, regra, motivo, valor_global, valor_liberado, pct_liberado, valor_sob_risco, inicio_vigencia, fim_vigencia, dias_para_vencer, pct_tempo, data_ultima_liberacao, dias_sem_liberacao, limite_prestacao_estimado, acoes[]`

"Falta liberar" = `valor_global − valor_liberado`, calculado em `contexto.py` para **todas** as cores. Não usar `valor_sob_risco` nessa linha: no banco ele é 0 para os verdes (o 912480 do caso A03 mostra "Falta liberar: R$ 640.000,00" estando No prazo). Isso substitui o "falta executar" da versão anterior e resolve a divergência com o mockup.

## Tamanho do contexto
Com os 23 convênios, a mensagem fica em torno de 23 blocos de 8 linhas, cerca de 3 a 4 mil tokens, mais o system prompt. Cabe com folga no Haiku dentro dos 10 s. Efeito colateral: a pós-validação compara com mais números, então um número inventado que coincida com o de outro convênio passa. Os casos C2 e C8 do Workbench cobrem isso.

## Pós-validação (validacao.py)
Regex sobre a saída, com espaços normalizados (`R$805` vira `R$ 805`): valores em R$, incluindo os abreviados (`R$ 805 mil`); números com separador de milhar (`32.305.000,00`); `N mil`/`N milhões` sem R$; percentuais; datas; `N dia(s)`. Cada ocorrência precisa estar no texto enviado ao LLM (system + mensagem), com fronteira de número: `1 dias` não casa dentro de `11 dias`, nem `2%` dentro de `72%`. Normas: menção com número (`Portaria 424`, `art. 59`, `Lei 14.133`) só passa se a mesma referência estiver no contexto; menção sem número passa se a palavra aparecer no contexto.

## Template (sem LLM)
- **Chat:** "Encontrei N convênio(s):" e uma linha "• [Nº X] objeto: Cor, liberado P%, vigência até DD/MM/AAAA." por convênio, com até 3 achados pela busca. Se não achou nada: "Não encontrei convênios com esses termos. Os 3 de maior risco:" e os 3 primeiros por risco. Os cards são os mesmos convênios listados.
- **Cards com LLM:** os convênios citados como `[Nº X]` que estão no contexto, na ordem em que aparecem. Se o texto não cita nenhum, até 3 achados pela busca.
- **Nota:** "[Nº X] está Cor: motivo. Falta liberar R$ …; vigência até … (N dias).\nAções:\n- item…"
