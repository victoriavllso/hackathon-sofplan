// Só formatação de exibição. Nenhum cálculo de negócio aqui.

import type { Cor } from '../api/assistente'

const reais = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' })

export function formatarReais(valor: number): string {
  return reais.format(valor)
}

/** 0.72 -> "72%" */
export function formatarPct(fracao: number): string {
  return `${Math.round(fracao * 100)}%`
}

/** "2026-12-22" -> "22/12/2026", sem passar por Date (evita erro de fuso). */
export function formatarData(iso: string): string {
  const [ano, mes, dia] = iso.slice(0, 10).split('-')
  return `${dia}/${mes}/${ano}`
}

export function formatarDias(n: number): string {
  return Math.abs(n) === 1 ? `${n} dia` : `${n} dias`
}

export const ROTULO_COR: Record<Cor, string> = {
  VERMELHO: 'Crítico',
  AMARELO: 'Atenção',
  VERDE: 'No prazo',
}
