// Ícones em SVG inline, decorativos (aria-hidden). O texto ao lado dá o sentido.

export function IconeMaia({ tamanho = 20, cor = '#FFFFFF' }: { tamanho?: number; cor?: string }) {
  return (
    <svg width={tamanho} height={tamanho} viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <path d="M3 4h18v13H9l-5 4V4Z" fill={cor} />
    </svg>
  )
}

export function IconeFechar() {
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <path d="M5 5l14 14M19 5 5 19" stroke="currentColor" strokeWidth="2" />
    </svg>
  )
}

export function IconeSeta() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <path d="M5 12h14M13 6l6 6-6 6" fill="none" stroke="currentColor" strokeWidth="2" />
    </svg>
  )
}

export function IconeVoltar() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <path d="M19 12H5M11 6l-6 6 6 6" fill="none" stroke="currentColor" strokeWidth="2" />
    </svg>
  )
}

export function IconeBusca() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <circle cx="11" cy="11" r="6.5" fill="none" stroke="currentColor" strokeWidth="2" />
      <path d="m16 16 5 5" stroke="currentColor" strokeWidth="2" />
    </svg>
  )
}
