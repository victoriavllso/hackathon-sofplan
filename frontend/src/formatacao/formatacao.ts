// Só formatação de exibição. Nenhum cálculo de negócio aqui.

import type { Cor } from '../api/assistente'

/** Exibido quando o dado não existe (ex.: convênio INDETERMINADO). */
export const SEM_DADO = '—'

const reais = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' })

/**
 * "805000.00" -> "R$ 805.000,00". A string decimal vai direto ao Intl (sem virar float).
 * null -> "—".
 */
export function formatarReais(valor: string | null): string {
  if (valor === null) return SEM_DADO
  return reais.format(valor as Intl.StringNumericLiteral)
}

/** "72.00" (0–100) -> "72%", truncando como o backend. null -> "—". */
export function formatarPct(valor: string | null): string {
  if (valor === null) return SEM_DADO
  return `${Math.trunc(Number(valor))}%`
}

/** "2026-12-22" -> "22/12/2026", sem passar por Date (evita erro de fuso). null -> "—". */
export function formatarData(iso: string | null): string {
  if (iso === null) return SEM_DADO
  const [ano, mes, dia] = iso.slice(0, 10).split('-')
  return `${dia}/${mes}/${ano}`
}

export function formatarDias(n: number): string {
  return Math.abs(n) === 1 ? `${n} dia` : `${n} dias`
}

/** Rótulo de reserva; prefira `cor_rotulo` vindo da API quando existir. */
export const ROTULO_COR: Record<Cor, string> = {
  VERMELHO: 'Crítico',
  AMARELO: 'Atenção',
  VERDE: 'No prazo',
  INDETERMINADO: 'Dados insuficientes',
}
