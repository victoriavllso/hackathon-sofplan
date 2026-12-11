# Issues: Monitor de repasses (SDD + TDD)

Regra do time: **spec → teste vermelho → código → teste verde**. Nenhuma issue fecha sem o teste dela passando. A spec abaixo é o contrato: se precisar mudar, muda aqui primeiro e avisa o Gabriel.
Stack sugerida: Python 3 + pandas + pytest + Streamlit (ou o que a ferramenta da Softplan gerar; o contrato não muda).
Data de referência fixa nos testes: `HOJE = 2026-12-11` (passada como parâmetro, nunca `date.today()` dentro da regra).

---

## SPEC-0 · Esquema canônico (contrato entre os módulos)
O ETL entrega um DataFrame `convenios` com **exatamente** estas colunas:

| coluna | tipo | regra |
|---|---|---|
| nr_convenio | str | chave única |
| municipio | str | |
| uf | str | 2 letras |
| objeto | str | texto do objeto |
| concedente | str | órgão federal |
| valor_global | float | ≥ 0 |
| valor_repassado | float | ≥ 0 (desembolsado pela União) |
| valor_executado | float | ≥ 0 (pago ao fornecedor) |
| inicio_vigencia | date | |
| fim_vigencia | date | ≥ inicio |
| situacao | str | texto original |
| data_ultima_mov | date ou nulo | último desembolso/pagamento |
| dias_para_vencer | int | fim_vigencia − HOJE (negativo = vencido) |
| pct_executado | float 0–1 | valor_executado / valor_global (0 se global = 0) |
| pct_tempo | float 0–1 | (HOJE − início)/(fim − início), limitado a [0,1] |
| dias_sem_mov | int ou nulo | HOJE − data_ultima_mov |

Proibido no DataFrame: qualquer coluna com CPF, nome de pessoa física, e-mail ou telefone.

---

## Issue 1 · Dados: baixar, congelar e mapear colunas
**Dono:** Gabriel + Dev 1 · **Até:** 12h15
**Spec:** o CSV bruto vai para `data/raw/` com a data no nome (`convenios_2026-12-11.csv`). O arquivo `data/MAPEAMENTO.md` liga cada coluna do arquivo original a uma coluna da SPEC-0 e anota a fonte, a URL, a data e a hora do download.
**Aceite:**
- [ ] Arquivo bruto salvo e sem modificação.
- [ ] Mapeamento completo das 11 colunas de origem da SPEC-0 (as 5 calculadas não precisam).
- [ ] Município escolhido, com N convênios vigentes anotado.
- [ ] Se falhar às 12h15: usar o plano B (Portal da Transparência) e registrar isso no MAPEAMENTO.

## Issue 2 · ETL: recorte limpo + LGPD
**Dono:** Dev 1 · **Até:** 13h15 · **Arquivo:** `etl.py`, `tests/test_etl.py`
**Spec:** `carregar(caminho, municipio, uf, hoje) -> DataFrame` na SPEC-0.
**Testes a escrever ANTES (fixture `tests/fixtures/mini.csv` com 6 linhas inventadas):**
- [ ] `test_colunas_exatas`: as colunas de saída são iguais às da SPEC-0.
- [ ] `test_sem_dado_pessoal`: nenhuma coluna casa com `/cpf|nome_resp|email|telefone/i` e nenhum valor casa com o padrão de CPF `\d{3}\.?\d{3}\.?\d{3}-?\d{2}`.
- [ ] `test_filtra_municipio`: só aparecem linhas do município e da UF pedidos.
- [ ] `test_dias_para_vencer`: fim 2027-01-10 com hoje 2026-12-11 dá 30; fim 2026-12-01 dá −10.
- [ ] `test_pct_executado`: global 100, executado 25 dá 0.25; global 0 dá 0 (sem divisão por zero).
- [ ] `test_pct_tempo_limitado`: dá 0 antes do início e 1 depois do fim.
- [ ] `test_valores_br`: "1.234,56" vira 1234.56 (formato brasileiro).
- [ ] `test_chave_unica`: nr_convenio não se repete.

## Issue 3 · Regra de risco (determinística)
**Dono:** Dev 1 · **Até:** 13h30 · **Arquivo:** `risco.py`, `tests/test_risco.py`
**Spec:** `classificar(linha) -> ("VERMELHO"|"AMARELO"|"VERDE", motivo: str)`. Avalia na ordem e para na primeira regra que bater:
1. VERMELHO "inadimplente ou prestação vencida": a situação contém "inadimpl" ou "prestação de contas" + "atras|vencid" (sem diferenciar maiúsculas e acentos).
2. VERMELHO "sem execução há mais de 180 dias": valor_repassado > 0 e dias_sem_mov > 180.
3. VERMELHO "vence em até 60 dias com baixa execução": 0 ≤ dias_para_vencer ≤ 60 e pct_executado < 0.80.
4. AMARELO "vence em até 120 dias": 0 ≤ dias_para_vencer ≤ 120 e pct_executado < 0.50.
5. AMARELO "execução atrasada": pct_tempo − pct_executado > 0.30.
6. VERDE "em dia".
Convênio com dias_para_vencer < 0 e situação de concluído/prestação aprovada fica fora da lista (`ativo=False`).
`valor_sob_risco(df)` = soma de (valor_global − valor_executado) dos vermelhos e amarelos.
**Testes a escrever ANTES (um por regra + bordas):**
- [ ] 60 dias e 79% → VERMELHO; 60 dias e 80% → não vermelho pela regra 3.
- [ ] 61 dias e 10% → AMARELO (regra 4).
- [ ] 121 dias, tempo 0.9 e exec 0.5 → AMARELO (regra 5).
- [ ] situação "Inadimplente" com 300 dias → VERMELHO (regra 1 vence as outras).
- [ ] repassado 0 e 400 dias sem movimentação → não cai na regra 2.
- [ ] dias_sem_mov nulo → não quebra.
- [ ] `valor_sob_risco` com fixture conhecida = valor calculado à mão.
- [ ] **Conferência manual:** 5 convênios reais classificados à mão, comparados com a função (`tests/test_risco_real.py`).

## Issue 4 · Nota de ação (LLM, com fallback)
**Dono:** Gabriel · **Até:** 14h30 · **Arquivo:** `nota.py`, `tests/test_nota.py`
**Spec:** `gerar_nota(linha, cor, motivo, cliente_llm=None) -> dict{texto, fonte, gerado_por, ts}`.
- O prompt recebe **só** os campos da SPEC-0 já calculados, sem nenhum dado pessoal. Instrução: "não calcule, use apenas os números fornecidos; até 80 palavras; termine com um checklist de 3 itens".
- Pós-validação: todo número que aparecer no texto precisa existir na entrada. Se não existir, descarta o texto e usa o template.
- Fallback: sem cliente, com erro ou com timeout de 10s, usa um template fixo (`gerado_por="template"`).
- Cada chamada grava uma linha em `logs/nota.jsonl` (entrada, saída, modelo, ts).
- O texto termina com a fonte "Transferegov, recorte de AAAA-MM-DD".
**Testes a escrever ANTES (LLM falso, sem rede):**
- [ ] `test_fallback_sem_llm`: cliente None → template com valor e dias corretos.
- [ ] `test_fallback_erro`: cliente que lança exceção → template.
- [ ] `test_numero_inventado`: LLM falso que devolve "R$ 999.999" inexistente → descartado, usa template.
- [ ] `test_sem_dado_pessoal_no_prompt`: o prompt montado não tem CPF ou e-mail.
- [ ] `test_log_gravado`: cada chamada acrescenta 1 linha no log.
- [ ] `test_cita_fonte`: o texto contém "Transferegov".

## Issue 5 · Tela do gestor
**Dono:** Dev 2 · **Até:** 13h30 com dados fictícios, 14h30 com dados reais · **Arquivo:** `app.py`
**Spec (uma página):**
- Cabeçalho: município, **R$ sob risco**, contagem por cor e data do recorte.
- Tabela: ordenada por cor (vermelho → amarelo → verde) e depois por dias_para_vencer. Colunas: convênio, objeto (60 caracteres), concedente, valor global, % executado, dias para vencer, cor e motivo.
- Detalhe ao clicar: os campos, a nota de ação e o botão "Revisado pelo gestor" (grava no log).
- Rodapé fixo: "Fonte: Transferegov (dados abertos), recorte de 11/12/2026. Limitação: dado financeiro e formal, não mede o avanço físico da obra."
**Teste (o app só lê; a lógica fica em etl, risco e nota):**
- [ ] `test_ordenacao`: a função `ordenar(df)` coloca os vermelhos primeiro e, dentro de cada cor, os com menos dias.
- [ ] Teste manual de fumaça (checklist às 15h15): abre em menos de 3 s, clica em 1 vermelho, aparece a nota, aparece o rodapé.

## Issue 6 · KPIs
**Dono:** Dev 1 (código) + Pitch (linha de base) · **Até:** 14h30
**Spec:** `kpis(df) -> {valor_sob_risco, qtd_vermelho, qtd_amarelo, antecedencia_media_dias}`. A antecedência é a média de dias_para_vencer dos amarelos e vermelhos com dias ≥ 0.
Linha de base do KPI de tempo: o Pitch cronometra 3 convênios abertos manualmente no Transferegov e anota em `data/MAPEAMENTO.md`.
**Testes ANTES:**
- [ ] Fixture com 2 vermelhos, 1 amarelo e 3 verdes → contagens e soma exatas.
- [ ] Sem nenhum em risco → valor 0 e antecedência None (sem quebrar).

## Issue 7 · (Opcional, só se às 15h tudo estiver verde) Card do cidadão
**Dono:** Dev 2 · **Spec:** `card_cidadao(linha) -> dict` em JSON {obra, status_simples, repassado, prazo, fonte}, em linguagem simples, com no máximo 3 frases.
**Teste:** sem jargão (não contém "CBUQ", "desembolso", "vigência") e o JSON é válido.

## Issue 8 · Congelamento e plano B
**Dono:** todos · **Até:** 16h00
- [ ] `pytest` todo verde (print da saída vai para o slide de arquitetura como prova de qualidade).
- [ ] Vídeo de 60 s do caminho feliz gravado às 15h15.
- [ ] Tag/commit "v-pitch". Nada entra depois.

---

## Ordem e dependências
Issue 1 → 2 → 3 → 6 · Issue 5 começa em paralelo com dados fictícios na SPEC-0 · Issue 4 começa em paralelo usando uma linha fictícia · integração às 13h30–14h30 · Issue 8 às 15h15.

## Prompt para a ferramenta de IA da Softplan (colar por issue)
"Implemente a Issue N abaixo. Primeiro escreva os testes listados em pytest e mostre-os falhando; depois implemente o mínimo para passarem. Não altere a SPEC-0. Liste as suposições antes de codar." + o texto da issue.
