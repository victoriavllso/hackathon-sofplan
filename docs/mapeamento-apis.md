# Mapeamento das APIs do Transferegov

Levantamento feito contra a API real, com o CNPJ da Prefeitura de Florianópolis (82892282000143, `id_beneficiario=9831`). Os esquemas vêm de `.../openapi.json` de cada módulo. As contagens de preenchimento são sobre os 27 planos de ação. Não é spec e não fixa campos nem tipos.

Base: `https://api-publica.transferegov.gestao.gov.br`. Dois módulos independentes: `/especiais` (emendas Pix) e `/parcerias` (convênios e contratos de repasse).

## Conclusão

- O módulo `/especiais` serve para o contrato `planos_acao` da issue #1. As 15 colunas existem, mas vêm de duas rotas (`planos-acao-especiais` e `beneficiarios-especiais`).
- O módulo `/parcerias` não serve para Florianópolis. Há 4 propostas e 4 parcerias, todas "Em Análise", sem valor total (`nr_vlr_total` vazio), sem `dt_limite_captacao` e sem `prazo_limite_captacao_recursos`.
- Nenhum dos dois módulos traz o avanço físico da obra. O que existe é o objeto (texto) e as datas de execução do plano de trabalho.
- O que falta para o gestor (prazos, empenhado, pago, saldo) está em outras rotas de `/especiais`, ligadas ao plano pelo `id_plano_acao`.

## Cadeia de ligação (`/especiais`)

```
beneficiarios-especiais (cnpj_beneficiario)
  └─ id_beneficiario ─> planos-acao-especiais
        ├─ id_plano_acao ─> planos-trabalho-especiais   (prazos de execução)
        ├─ id_plano_acao ─> executores-especiais        (objeto, CNPJ executor)
        │        └─ id_executor ─> meta-especiais       (metas)
        ├─ id_plano_acao ─> empenhos-especiais          (valor empenhado)
        │        └─ id_empenho ─> documentos-habeis-especiais
        │                 └─ id_dh ─> ordens-pagamentos-ordens-bancarias-especiais (pago)
        ├─ id_plano_acao ─> relatorios-gestao-especiais (executado e pendente)
        ├─ id_plano_acao ─> planos-acao-historico-especiais
        ├─ id_plano_acao ─> devolucao-especiais
        ├─ id_agencia_conta ─> saldo-conta-gestao-financeira-especiais (saldo)
        └─ id_programa ─> programas-especiais
```

## Contrato `planos_acao` da issue #1: de onde vem cada coluna

| Coluna da issue | Rota | Campo na API | Preenchido (de 27) | Observação |
|---|---|---|---|---|
| `id_plano_acao` | planos-acao-especiais | `id_plano_acao` | 27 | Chega como inteiro; a issue pede `str`. |
| `codigo_plano_acao` | planos-acao-especiais | `codigo_plano_acao` | 27 | |
| `ano_plano_acao` | planos-acao-especiais | `ano_plano_acao` | 27 | |
| `modalidade` | planos-acao-especiais | `modalidade_plano_acao` | 27 | |
| `situacao` | planos-acao-especiais | `situacao_plano_acao` | 27 | |
| `beneficiario` | beneficiarios-especiais | `nome_beneficiario` | 1 beneficiário | Não vem no plano. Join por `id_beneficiario`. Valor: "FLORIANÓPOLIS". |
| `uf` | beneficiarios-especiais | `uf_beneficiario` | 1 beneficiário | Mesmo join. Valor: "SC". |
| `valor_custeio` | planos-acao-especiais | `valor_custeio_plano_acao` | 27 | |
| `valor_investimento` | planos-acao-especiais | `valor_investimento_plano_acao` | 27 | |
| `valor_total` | calculado | custeio + investimento | | |
| `area_politica_publica` | planos-acao-especiais | `codigo_descricao_areas_politicas_publicas_plano_acao` | 23 | Texto composto ("20-Agricultura / 608-..."). 4 planos sem valor. |
| `programacao_orcamentaria` | planos-acao-especiais | `descricao_programacao_orcamentaria_plano_acao` | 4 | Só 4 de 27 têm valor. Bloco de texto livre. |
| `motivo_impedimento` | planos-acao-especiais | `motivo_impedimento_plano_acao` | 7 | Bate com os 7 impedidos. |
| `ano_emenda` | planos-acao-especiais | `ano_emenda_parlamentar_plano_acao` | 27 | |
| `codigo_emenda` | planos-acao-especiais | `numero_emenda_parlamentar_plano_acao` ou `codigo_emenda_parlamentar_formatado_plano_acao` | 27 | O formatado inclui o nome do parlamentar. Escolha pendente. |

## O que o gestor precisa e onde está

| Pergunta do gestor (notas do MVP) | Rota | Campos | Preenchimento |
|---|---|---|---|
| Qual é a obra / o objeto | planos-acao-especiais | `id_objeto`, `nome_objeto`, `detalhamento_objeto` | 16 de 27 |
| | executores-especiais | `objeto_executor`, `nome_executor`, `cnpj_executor` | 23 de 27 |
| Prazo de execução | planos-trabalho-especiais | `data_inicio_execucao_plano_trabalho`, `data_fim_execucao_plano_trabalho`, `prazo_execucao_meses_plano_trabalho` | datas em 20 de 23 planos de trabalho; 23 de 27 planos têm plano de trabalho |
| Situação do plano de trabalho | planos-trabalho-especiais | `situacao_plano_trabalho` | Legado ADPF 854=11, Aprovado=9, Em Complementação=2, Enviado para Análise=1 |
| Impedido e por quê | planos-acao-especiais | `situacao_plano_acao`, `motivo_impedimento_plano_acao` | 7 |
| Empenhado | empenhos-especiais | `valor_empenho`, `data_emissao_empenho`, `situacao_empenho` | 30 empenhos para os 27 planos; soma R$ 39.204.481,77 |
| Pago | documentos-habeis-especiais e ordens-pagamentos-ordens-bancarias-especiais | `valor_dh`, `situacao_op` | **não testado** |
| Saldo | saldo-conta-gestao-financeira-especiais | `saldo_final_gestao_financeira`, `data_saldo_conta` | 20 de 27 planos têm `id_agencia_conta`; testada 1 conta |
| Executado e pendente | relatorios-gestao-especiais | `valor_executado_relatorio_gestao`, `valor_pendente_relatorio_gestao` | **não testado** em todos os planos. Para o plano 34430 há 0 registros |
| Devolução | devolucao-especiais | `vl_devolucao`, `situacao_devolucao` | 0 para Florianópolis. Descartar `tx_cpf_responsavel_mascarado_devolucao` e `tx_nome_responsavel_mascarado_devolucao` (LGPD) |
| Histórico de situação | planos-acao-historico-especiais | `situacao_historico_plano_acao`, `data_hora_historico_plano_acao` | não testado |

## `/parcerias` para Florianópolis

- `proposta?cnpj_ente_recebedor=82892282000143`: 4 registros, todos "Em Análise".
- Campos vazios nos 4: `nr_vlr_total`, `dt_limite_captacao`, `vl_total_planejamento_gastos`, `ds_resultado_esperado_proposta`.
- `parceria?id_proposta=...`: 4 registros, todos "Em Análise". `prazo_limite_captacao_recursos` e `dh_assinatura` vazios.
- Os objetos são de pequeno porte e ligados ao meio ambiente (equipamentos para associação de catadores, resíduos em praias, coleta seletiva de vidro). Nada de obra de infraestrutura.
- Falta levantar `empenho-parceria`, `cronograma-desembolso` e `ordem-pagamento` para essas 4 parcerias, mas sem valor total e sem prazos o ganho é baixo.

## Comportamento da API (confirmado)

- Em `planos-trabalho-especiais`, `empenhos-especiais`, `executores-especiais`, `relatorios-gestao-especiais`, `planos-acao-especiais` e `proposta`, o filtro por campo funciona. Em `planos-trabalho-especiais` e em `proposta`, a chamada sem filtro e sem paginação devolve 404; com `pagina` e `tamanho_da_pagina` responde.
- Todas as respostas trazem `data`, `total_items`, `total_pages`, `page_number`, `page_size`.
- Os tipos no `openapi.json` são quase todos vazios (sem `type`). Os tipos reais vêm do JSON de resposta, por exemplo `id_plano_acao` inteiro e `valor_custeio_plano_acao` decimal.

## Outras fontes (das notas, sem novo teste)

| API | Situação | Papel |
|---|---|---|
| Siconfi | 200 em 0,6 s | Contexto fiscal do município, sem vínculo por obra |
| PNCP | 429 nas tentativas | Opcional, a demo não depende |
| Querido Diário | Falha de TLS nesta máquina | Fora |

## Lacunas para decidir

1. O dado de obra (objeto) está em três lugares com preenchimentos diferentes (`nome_objeto` 16, `objeto_executor` 23). Falta escolher o principal e o fallback.
2. Não há campo de avanço físico em nenhum módulo. A tela precisa dizer isso.
3. Pago e executado ainda não foram testados com dados reais.
4. A issue #1 só cobre `planos_acao`. Prazo, empenho, pagamento e saldo precisam de entidades próprias, a definir.
