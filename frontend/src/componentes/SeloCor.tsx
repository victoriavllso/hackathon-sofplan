import type { Cor } from '../api/tipos'

interface Props {
  cor: Cor
  rotulo: string
}

/** Selo do semáforo. A cor e o rótulo vêm prontos da API. */
export function SeloCor({ cor, rotulo }: Props) {
  return <span className={`selo selo--${cor.toLowerCase()}`}>{rotulo}</span>
}
