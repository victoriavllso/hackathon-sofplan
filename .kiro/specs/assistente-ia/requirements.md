# Requisitos: Assistente de IA (chat RAG + nota de ação)

Versão p2 (11/12, 13h45), alinhada ao `banco-final.md`: fonte Portal da Transparência (recorte de 04/12/2026), referência 11/12/2026, execução medida pelo **valor liberado pela União**, prestação de contas **estimada**. Prompts: `prompts.md`. Casos de avaliação: `casos-avaliacao.json`.

O código escolhe os convênios e calcula todos os números. O LLM (Anthropic API) só lê o contexto e redige.

## Requisito 0: Origem dos dados
1. Todos os dados vêm do banco (Postgres no Supabase, DDL em `banco-final.md`). Não há CSV nem arquivo intermediário.
2. O assistente lê convênios, risco, ações e KPIs só pelos serviços dos módulos `convenios` e `risco` (regra do repo: nunca o repositório deles). A data do recorte vem de `carga.data_recorte` da carga mais recente; a data de referência, de `DATA_REFERENCIA`.
3. Nos testes, os dados entram por injeção (`dependency_overrides` na rota, parâmetro no serviço). Nenhum teste acessa banco nem rede.

## Requisito 1: Chat (`POST /assistente/perguntar`)
1. QUANDO receber `{"pergunta": str}` ENTÃO responde 200 com `{texto, convenios, fonte, gerado_por}`.
2. SE a pergunta tiver menos de 3 ou mais de 500 caracteres ENTÃO responde 422. SE não houver avaliação de risco para a data de referência, OU o banco não estiver acessível, ENTÃO responde 503 com `{"detail": "Dados do recorte indisponíveis"}`.
3. `convenios` traz os campos de `v_convenio_metricas` + `cor`, `regra`, `motivo`, `valor_sob_risco` dos convênios citados no texto (ou os achados pela busca, se nenhum foi citado). O front não calcula.
4. `fonte` = "Fonte: Portal da Transparência (Convênios), recorte de {carga.data_recorte em dd/mm/aaaa}." escrita pelo código. Na demo: "recorte de 04/12/2026".

## Requisito 2: Recuperação
1. Busca por palavras (BM25) sobre `nr_convenio`, `objeto`, `orgao_superior`, `orgao_concedente`, `situacao`, rótulo da cor e `motivo`, ignorando acento e maiúsculas.
2. O contexto leva **todos** os convênios do painel (23 na demo), sem corte. Ordem: primeiro os achados pela busca, depois os demais por risco (vermelho → amarelo → verde e, na mesma cor, menos dias para vencer primeiro). A busca serve para essa ordem, para os cards quando o texto não cita nenhum convênio (1.3) e para o template (5.1).
3. O bloco `<municipio>` vem de `v_kpis_ente` (contagens por cor, valor sob risco, total), para o LLM responder totais sem somar.
4. SE não houver convênios ENTÃO não chama o LLM.

## Requisito 3: Nota de ação (detalhe do convênio)
1. Recebe um convênio e devolve texto no formato do `prompts.md` (2 a 3 frases + "Ações:" + itens).
2. As ações vêm de `checklist_item` (por regra R1–R5). O LLM só reescreve; não cria.

## Requisito 4: Prompt e contexto
1. System prompts exatamente como em `prompts.md` (versão p3). Mudança de prompt = mudar o arquivo e rodar a avaliação de novo.
2. O código formata R$ (`R$ 1.234.567,89`), percentuais inteiros e datas `dd/mm/aaaa` antes de montar o bloco.
3. `objeto` sanitizado: corta depois de `_{5,}` e limita a 200 caracteres.
4. Só entram no prompt os campos listados no bloco do `prompts.md` (lista branca). `cnpj_convenente`, `numero_processo` e afins ficam fora.
5. Anthropic API: SDK `anthropic`, `ANTHROPIC_API_KEY` e `LLM_MODELO` (padrão `claude-haiku-5-5`) no `.env`, `thinking={"type": "disabled"}`, `output_config={"effort": "low"}`, `max_tokens=500`, timeout de 10 s. Sem `temperature` (o SDK atual não aceita).

## Requisito 5: Salvaguardas
1. Sem chave, erro, timeout, recusa do modelo (`stop_reason == "refusal"`) ou resposta cortada (`stop_reason` diferente de `end_turn`) → template, `gerado_por="template"`. O Haiku não tem fallback de modelo no servidor.
2. **Pós-validação:** todo valor em R$, percentual, data e "N dias" do texto precisa existir no contexto enviado. SE não existir ENTÃO descarta o texto, usa o template e grava `descartado_motivo='numero_inventado'`.
3. Também descarta (`descartado_motivo='norma_inventada'`) se o texto citar Lei, Portaria, Decreto ou artigo que não esteja no contexto.
4. Cada chamada da nota grava em `nota_log` (`entrada_json` sem dado pessoal, `saida_texto`, `gerado_por='llm:<modelo>'|'template'`, `descartado_motivo`, `latencia_ms`). Cada pergunta do chat grava uma linha na tabela própria `chat_log` (DDL em `banco-final.md`): `pergunta`, `data_referencia`, `convenios_contexto`, `convenios_citados`, `saida_texto`, `gerado_por`, `descartado_motivo`, `latencia_ms`. A `nota_log` não muda. Falha ao gravar o log não derruba a resposta: o erro vai para o log da aplicação e o endpoint responde normalmente.
5. A chave nunca vai para o git, o log ou o front.
