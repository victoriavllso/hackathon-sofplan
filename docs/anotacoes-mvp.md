# Anotações do MVP: monitor de obras com repasse federal

Notas de alinhamento da ideia. Não é pitch nem spec.
Levantamento feito em 11/12/2026, por volta das 12h.

## Foco decidido

- **Usuário do MVP: o gestor da prefeitura que gere a obra** (secretaria de obras, setor de convênios e projetos cofinanciados).
- O objetivo é gerir a obra financiada com repasse federal: prazos, valores liberados, situação do repasse e risco de perder o recurso.
- Caso concreto: Prefeitura de Florianópolis (IBGE 4205407, CNPJ 82892282000143).
- **Fora do MVP:** atendimento ao cidadão e integração com a Tia ou a 1Doc IA. Se entrar, entra depois, como saída derivada do mesmo dado.

## APIs testadas

| API | Situação no teste | Uso no MVP |
|---|---|---|
| Transferegov, Gestão de Parcerias (`https://api-publica.transferegov.gestao.gov.br/parcerias`) | 200, menos de 1 s, sem login | Base principal (convênios e parcerias) |
| Transferegov, Transferências Especiais (`https://api-publica.transferegov.gestao.gov.br/especiais`) | 200, menos de 1 s, sem login | Base principal (emendas Pix) |
| Siconfi (`https://apidatalake.tesouro.gov.br/ords/siconfi/tt/`) | 200, 0,6 s | Contexto fiscal do município, sem vínculo por obra |
| PNCP (`https://pncp.gov.br/api/consulta/v1/`) | 429 (limite de requisições excedido) em todas as tentativas | Opcional. Salvar em arquivo se conseguir. A demo não pode depender dele |
| Querido Diário (`https://api.queridodiario.ok.org.br/`) | Falha na conexão segura (TLS handshake) a partir desta máquina | Fora, a não ser que funcione em outra rede |

Documentação interativa (Swagger):
- Parcerias: `https://api-publica.transferegov.gestao.gov.br/parcerias/docs`
- Especiais: `https://api-publica.transferegov.gestao.gov.br/especiais/docs`
- O esquema completo de cada módulo fica em `.../openapi.json`.

### Rotas do Transferegov úteis para o gestor de obra

**Parcerias:** `/proposta`, `/parceria`, `/meta-proposta`, `/cronograma-desembolso`, `/empenho-parceria`, `/ordem-pagamento`, `/extrato-bancario`, `/historico-parceria`.

**Especiais:** `/beneficiarios-especiais`, `/planos-acao-especiais`, `/planos-trabalho-especiais`, `/executores-especiais`, `/meta-especiais`, `/relatorios-gestao-especiais`, `/empenhos-especiais`, `/saldo-conta-gestao-financeira-especiais`, `/devolucao-especiais`.

Campos de prazo que aparecem em `/parceria`: `prazo_limite_captacao_recursos`, `prazo_captacao_em_dias`, `publicacao_dt_fim_captacao`. Em `/proposta`: `dt_limite_captacao`.

## Cuidados técnicos (confirmados no teste)

- **Em Transferências Especiais, o `id_ente` é um identificador interno, não o código IBGE.** Para Florianópolis, `id_ente=1725`. O filtro `id_ente=4205407` devolve vazio.
  - Caminho certo: `beneficiarios-especiais?cnpj_beneficiario=82892282000143` retorna `id_beneficiario=9831`, e depois `planos-acao-especiais?id_beneficiario=9831`.
- **Filtro com nome errado não dá erro.** A API ignora o filtro e devolve a base inteira. Um teste com um parâmetro inexistente retornou os 5.540 beneficiários. É preciso validar que o filtro foi aplicado (comparar `total_items`).
- Em `/proposta`, o filtro `cd_ibge_recebedor=4205407` traz também ONGs da cidade. Para pegar só a prefeitura, filtrar por `cnpj_ente_recebedor=82892282000143`.
- A paginação usa `pagina` e `tamanho_da_pagina`. A resposta traz `total_items` e `total_pages`.
- Encoding: ler a resposta como UTF-8. No PowerShell 5, a saída direta do curl quebra os acentos e o `ConvertFrom-Json`.
- **LGPD:** `/devolucao-especiais` traz o nome do responsável e o CPF mascarado. Descartar esses campos na carga.
- O PNCP devolve 204 sem corpo quando não há resultado. Isso veio da conversa com o Gemini e não foi testado, porque o PNCP só respondeu 429.

## Dados reais de Florianópolis (Transferências Especiais)

Tirados da API em 11/12/2026:

- **27 planos de ação entre 2023 e 2026, total de R$ 39.204.481,77.**
  - 2023: 4 planos, R$ 1.750.000,00
  - 2024: 7 planos, R$ 5.964.000,00
  - 2025: 6 planos, R$ 12.672.000,00
  - 2026: 10 planos, R$ 18.818.481,77
- Situação: 20 com status CIENTE e **7 IMPEDIDOS, que somam R$ 8.945.000,00**.
  - **Impedidos por prazo, 3 planos de 2025, R$ 1.980.000,00:**
    - Inclusão Digital dos Municípios, R$ 792.000,00. Motivo: "falta de análise conclusiva no prazo estabelecido".
    - Ponto de apoio e reformas para pescadores artesanais (trapiches, píer, ranchos), R$ 396.000,00. Mesmo motivo.
    - Inclusão Digital dos Municípios, R$ 792.000,00. Motivo: "falta de análise conclusiva do plano de trabalho dentro do prazo pelos Órgãos Setoriais".
    - Atenção: nesses casos, quem não analisou no prazo foi o órgão federal. O alerta para o gestor serve para cobrar a análise antes que o prazo vença.
  - **Impedidos a pedido do autor da emenda, 4 planos de 2026, R$ 6.965.000,00**, todos de Pavimentação Urbana (Ministério das Cidades). Isso não é perda por prazo e não deve ser somado como "janela perdida".
- **Devoluções:** nenhuma nos 27 planos de Florianópolis. No Brasil, a rota tem 769 registros.

Ainda não levantado: os convênios e contratos de repasse de Florianópolis no módulo de Parcerias (`/proposta` filtrada por CNPJ, seguida de `/parceria`).

## O que o MVP precisa responder ao gestor

Hipóteses para alinhar:
- Quais repasses e obras da prefeitura estão ativos, com que valor e em que situação.
- Quais prazos vencem nos próximos 30, 60 e 90 dias (captação, análise, execução, prestação de contas).
- Quais repasses estão impedidos e por quê, separando os impedidos por prazo dos impedidos por decisão política.
- Quanto foi empenhado, quanto foi pago e quanto ainda há de saldo (rotas de empenho, ordem de pagamento e saldo).

## Decisões técnicas em discussão

- Cálculos de prazo, saldo e percentual em código determinístico. Se houver IA, ela só resume ou explica, sempre citando o registro de origem.
- Usar o Transferegov como fonte por obra. O Siconfi não tem identificador de obra e serve só como contexto fiscal do município.
- Salvar um snapshot local (JSON) dos dados de Florianópolis para a demo não depender da rede.
- O dado do Transferegov é financeiro e formal (vigência, repasse). Ele não mostra o avanço físico da obra. Deixar essa diferença explícita na tela.

## Afirmações da conversa com o Gemini sem fonte confirmada

Não usar até confirmar:
- R$ 111,5 bi/ano operados no Transferegov.
- 4.215 obras federais paralisadas e R$ 16,2 bi (TCU).
- 147 milhões de usuários de WhatsApp, o caso de Atibaia com o 1Doc e os "500 serviços" da Tia.
- Desativação dos endereços antigos da API em novembro de 2026.
- As "4 janelas de financiamento": enquadramento criado na conversa, não é classificação oficial.
- Resolução CNJ nº 615/2025: trata de IA no Judiciário e não se aplica à prefeitura. Para governança, usar a LGPD e a Lei nº 14.129/2021.
