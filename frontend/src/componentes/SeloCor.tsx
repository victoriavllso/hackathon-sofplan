import type { Cor } from '../api/tipos'

/**
 * Forma de cada estado: o estado nunca é dado só pela cor.
 * Crítico ▲, Atenção ◆, No prazo ●, Dados insuficientes ◌ (contorno tracejado).
 */
export function IconeEstado({ cor, tamanho = 12 }: { cor: Cor; tamanho?: number }) {
  const comum = { width: tamanho, height: tamanho, viewBox: '0 0 12 12', 'aria-hidden': true, focusable: false } as const
  switch (cor) {
    case 'VERMELHO':
      return (
        <svg className="selo__icone" {...comum}>
          <path d="M6 1 11.5 11H.5L6 1Z" fill="currentColor" />
        </svg>
      )
    case 'AMARELO':
      return (
        <svg className="selo__icone" {...comum}>
          <path d="M6 .5 11.5 6 6 11.5.5 6 6 .5Z" fill="currentColor" />
        </svg>
      )
    case 'VERDE':
      return (
        <svg className="selo__icone" {...comum}>
          <circle cx="6" cy="6" r="5" fill="currentColor" />
        </svg>
      )
    default:
      return (
        <svg className="selo__icone" {...comum}>
          <circle cx="6" cy="6" r="4.5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeDasharray="2.2 1.6" />
        </svg>
      )
  }
}

interface Props {
  cor: Cor
  rotulo: string
}

/** Selo do semáforo. A cor e o rótulo vêm prontos da API. */
export function SeloCor({ cor, rotulo }: Props) {
  return (
    <span className={`selo selo--${cor.toLowerCase()}`}>
      <IconeEstado cor={cor} />
      {rotulo}
    </span>
  )
}
