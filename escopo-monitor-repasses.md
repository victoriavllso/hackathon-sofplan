# Escopo fechado: Monitor de repasses (11/12, congelar 16h)

**Declaração:** Para gestores de convênios de prefeituras, que hoje têm dificuldade em acompanhar prazos e execução dos repasses federais, vamos usar os dados abertos do Transferegov para avisar antes do vencimento e evitar que o município perca ou devolva o recurso.

**Hipótese (apostila, seção 4):** Acreditamos que um semáforo de risco por convênio para o gestor de convênios vai antecipar vencimentos e dinheiro parado. Saberemos que deu certo quando o gestor identificar 100% dos convênios em risco do município em menos de 5 minutos, com ao menos 90 dias de antecedência.

## Fases da apostila → o que entregar
| Fase | Saída | Status |
|---|---|---|
| 1. Problema com número | TCU: 11.469 de 22.621 obras federais paradas, R$ 15,9 bi (até abr/2025). CGU: R$ 735,7 mi em 2.270 convênios irregulares + R$ 1,4 bi sem execução há mais de 180 dias (dez/2025) | Feito |
| 2. Quem usa / decide / paga | Usa: gestor de convênios (captação/planejamento). Decide: secretário de planejamento/finanças. Paga: prefeitura. Fiscaliza: concedente, CGU, TCU | Feito |
| 3. Causa raiz | A CGU aponta a falta de capacidade de monitorar. Os dados estão no Transferegov, mas o gestor precisa abrir convênio por convênio | Feito |
| 4. Solução mínima | Uma tela: lista de convênios do município + semáforo + valor sob risco + nota de ação | Construir |
| 5. Arquitetura, IA no lugar certo | 5 camadas (abaixo). Regra determinística calcula o risco; o LLM só redige | Construir |
| 6. KPI com base e meta | 3 KPIs (abaixo) | Medir na demo |
| 7. Pitch com demo | 6–8 slides + demo no caminho feliz + plano B | 16h–18h |

## Escopo
**Dentro (MVP):**
1. Recorte real de 1 município (CSV congelado com a data do download).
2. ETL: filtrar o município, descartar colunas de pessoa física, calcular dias para o fim da vigência, % executado e dias sem movimentação.
3. Regra de risco (código, sem IA):
   - Vermelho: vigência ≤ 60 dias e execução < 80%; ou convênio inadimplente ou com prestação de contas vencida; ou sem execução há mais de 180 dias após a 1ª parcela (critério da CGU).
   - Amarelo: vigência ≤ 120 dias e execução < 50%; ou % de tempo decorrido menos % executado > 30 pontos.
   - Verde: o restante.
4. Tela: cabeçalho com o total em R$ sob risco e a contagem por cor, tabela ordenada por risco, detalhe do convênio.
5. "Nota de ação" gerada por LLM no detalhe: o que vence, quanto falta executar e um checklist (pedir prorrogação de ofício, aditivo, prestação de contas). Os números entram prontos do código. A nota cita a fonte e a data e tem um botão "revisado pelo gestor".
6. Rodapé fixo: fonte, data do recorte e limitação.

**Opcional (só se tudo acima estiver pronto até 15h):** card "linguagem simples" para o cidadão sobre a mesma obra (é o gancho com a Tia/1Doc, apresentado como saída JSON).

**Fora (vai para o slide "próximos passos"):** integração real com Tia/1Doc, PNCP, Siconfi, Querido Diário, avanço físico da obra, envio de alerta por e-mail/WhatsApp, login gov.br, vários municípios ao mesmo tempo, transferências especiais (as "emendas Pix", que estão em outro módulo).

## Arquitetura (5 camadas da apostila)
1. Canal: tela web do gestor (1 página).
2. Aplicação: ETL + regras de risco + cálculo dos KPIs (Python/pandas ou o que a ferramenta da Softplan gerar).
3. IA: 1 prompt que recebe os campos já calculados e devolve a nota de ação. Não faz conta.
4. Dados: CSV do Transferegov congelado (convênio + proposta + desembolso/pagamento), filtrado pelo município.
5. Governança: as colunas de pessoa física são descartadas no ETL; log de entrada e saída do LLM; o humano revisa; se o LLM cair, a tela continua funcionando sem a nota.

Escada de IA: risco = degrau 1 (regra); nota = degrau 3 (LLM com prompt). Resposta pronta para "por que IA?": a IA não decide nada, só transforma o dado em ação e em texto claro.

## Dados
- Fonte: Transferegov, dados abertos (os arquivos da antiga Plataforma +Brasil/Siconv: convênio, proposta, desembolso, pagamento). Não consegui baixar daqui, porque a rede bloqueou. **Confirmem o link, os nomes das colunas e o dicionário no notebook até 12h15.**
- Recorte: UF = SC, município com pelo menos 20 convênios vigentes (testem Florianópolis; se tiver poucos, usem outro de SC ou mostrem 3 municípios).
- Chaves: número do convênio / ID da proposta. Campos necessários: objeto, concedente, valor global, valor repassado/desembolsado, valor pago, início e fim da vigência, situação, data do último desembolso/pagamento.
- Plano B, se o download falhar: Portal da Transparência, download de dados de convênios (portaldatransparencia.gov.br/download-de-dados), que também é oficial.
- Limitação para citar: o dado é financeiro e formal, não mostra o avanço físico da obra; a frequência de atualização do arquivo ainda precisa ser conferida.

## KPIs (apostila, seção 6: linha de base → meta)
1. **R$ sob risco identificado no município** (soma dos vermelhos e amarelos). Linha de base: desconhecido hoje. Meta: 100% visível em 1 tela. É o número que mostra o tamanho do problema.
2. **Dias de antecedência do alerta** até o fim da vigência. Meta: ≥ 90 dias para os amarelos e ≥ 60 para os vermelhos.
3. **Tempo para o diagnóstico do município.** Linha de base: cronometrar alguém do time abrindo 3 convênios no portal do Transferegov e extrapolar para N convênios (é uma estimativa, digam isso). Meta: < 5 min.

## Hipótese comercial
- Quem paga: a prefeitura, com assinatura por município em faixas de população. Também pode entrar como módulo dentro do produto Softplan de projetos cofinanciados ou da 1Doc.
- Por quê: um convênio salvo de devolução paga a assinatura. Preço: ancorar no valor protegido, sem inventar número.
- Como testar: piloto de 90 dias com 3 prefeituras de SC, medindo R$ em convênios que saíram do vermelho.

## Backlog (horário de Brasília)
| Horário | Tarefa | Dono sugerido |
|---|---|---|
| 11h45–12h15 | Baixar o CSV, validar as colunas, escolher o município. **Decisão às 12h15** (senão, plano B) | Gabriel + Dev 1 |
| 12h15–13h30 | ETL + regras de risco + teste com 5 convênios conferidos à mão | Dev 1 |
| 12h15–13h30 | Tela com dados fictícios, trocados pelos reais depois | Dev 2 |
| 12h30–13h00 | Cronometrar a linha de base do KPI 3 | Pitch |
| 13h30–14h30 | Integrar dados reais na tela + KPIs no cabeçalho | Dev 1 + Dev 2 |
| 13h30–14h30 | Prompt da nota de ação + log | Gabriel |
| 14h30–15h15 | Rodapé fonte/data/limitação, polimento, opcional do card cidadão | Dev 2 |
| 13h00–15h30 | Roteiro dos slides (problema, pessoa, solução, demo, KPIs, modelo, limitação, próximos passos) | Pitch |
| 15h15–15h45 | Teste do caminho feliz + prints/vídeo como plano B | Todos |
| **16h00** | **Congelar** | Gabriel |
| 16h–17h | Slides finais · 17h–17h40 dois ensaios · 18h pitch | Todos |

## Checklist do caderno
- [ ] Um público: gestor de convênios de prefeitura
- [ ] Uma tarefa difícil: antecipar o vencimento e o dinheiro parado
- [ ] Uma fonte oficial: Transferegov
- [ ] Demo ao vivo com dados reais (CSV congelado)
- [ ] Nenhum dado pessoal (colunas de pessoa física removidas no ETL; mostrar só o CNPJ do município)
- [ ] Fonte + data do recorte + 1 limitação na tela e no slide
- [ ] Banca: problema (número TCU/CGU), valor para quem usa (KPIs), demo, hipótese comercial

## Pergunta mais provável da banca
"O gestor já vê a vigência no Transferegov. O que muda?" Resposta: ele vê um convênio por vez e sem um critério de risco. Nós mostramos o município inteiro priorizado em R$ e já com a ação a tomar. A CGU diz que a causa do dinheiro parado é justamente a falta de capacidade de monitorar.
