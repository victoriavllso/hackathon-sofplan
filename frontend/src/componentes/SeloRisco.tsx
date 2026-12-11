import type { Cor } from '../api/assistente'
import { ROTULO_COR } from '../formatacao/formatacao'
import './SeloRisco.css'

export function SeloRisco({ cor }: { cor: Cor }) {
  return <span className={`selo-risco selo-risco--${cor.toLowerCase()}`}>{ROTULO_COR[cor]}</span>
}
