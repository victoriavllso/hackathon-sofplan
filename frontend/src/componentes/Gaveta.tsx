import { useEffect, useRef, type ReactNode } from 'react'

interface Props {
  /** id do título visível que nomeia a gaveta. */
  rotuloId: string
  aoFechar: () => void
  estreita?: boolean
  children: ReactNode
}

/**
 * Painel lateral à direita, em <dialog> modal: o navegador prende o foco dentro dele e
 * deixa o resto da página inerte. Esc e clique fora fecham; ao fechar, o foco volta ao
 * elemento que abriu. Monte só quando estiver aberto.
 */
export function Gaveta({ rotuloId, aoFechar, estreita = false, children }: Props) {
  const ref = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const dialogo = ref.current
    if (!dialogo) return
    const anterior = document.activeElement instanceof HTMLElement ? document.activeElement : null
    if (!dialogo.open) dialogo.showModal()
    return () => {
      if (dialogo.open) dialogo.close()
      if (anterior?.isConnected) anterior.focus()
    }
  }, [])

  return (
    <dialog
      ref={ref}
      className={`gaveta${estreita ? ' gaveta--estreita' : ''}`}
      aria-labelledby={rotuloId}
      onCancel={(evento) => {
        evento.preventDefault()
        aoFechar()
      }}
      onClick={(evento) => {
        // Clique no fundo (fora do conteúdo) cai no próprio <dialog>.
        if (evento.target === evento.currentTarget) aoFechar()
      }}
    >
      {children}
    </dialog>
  )
}
