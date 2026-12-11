# Validação do assistente (prompts p2)

1. **Workbench (antes de integrar):** abrir `workbench.md`, rodar os casos (núcleo: A03, A05, A07, A09, A11, B01, B04) e colar as saídas em `respostas.md`. O Claude corrige com 9 checagens:
   - C1: todo número da saída existe na entrada.
   - C2: cita os convênios certos e nenhum inexistente.
   - C3: termos "executado/pago/concluído" (revisão manual).
   - C4: tamanho (120 palavras no chat, 80 na nota).
   - C5: sem dado pessoal.
   - C6: formato.
   - C7: nenhuma norma fora do contexto.
   - C8: contém o esperado.
   - C9: nada proibido do caso.
2. **Depois do Kiro:** `uv run pytest tests/assistente -q` sem `ANTHROPIC_API_KEY` no ambiente.
3. **Fumaça:** a mesma pergunta com chave, sem chave e com chave errada. Nos dois últimos, entra o template, nunca um 500.
4. **Com dados reais:** repetir A01, A03 e B01 com os blocos reais do 953035 e anotar o placar para o slide ("N de M casos aprovados, 0 números inventados").

Para a banca: o código decide os convênios, os números, a cor e as ações. O LLM só redige, e o código descarta a resposta se aparecer número ou norma que não estavam no contexto.
