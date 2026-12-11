import type { Cor } from '../api/assistente'
import { ROTULO_COR } from '../formatacao/formatacao'
import './SeloRisco.css'

/** Usa o rótulo da API (`cor_rotulo`) quando vier; senão, o rótulo padrão da cor. */
export function SeloRisco({ cor, rotulo }: { cor: Cor; rotulo?: string }) {
  return (
    <span className={`selo-risco selo-risco--${cor.toLowerCase()}`}>
      {rotulo || ROTULO_COR[cor]}
    </span>
  )
}
