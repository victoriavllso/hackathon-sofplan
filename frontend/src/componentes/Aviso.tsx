import type { ReactNode } from 'react'

interface Props {
  tipo?: 'erro' | 'info'
  children: ReactNode
  acao?: { rotulo: string; aoClicar: () => void }
}

export function Aviso({ tipo = 'erro', children, acao }: Props) {
  return (
    <div className={`aviso aviso--${tipo}`} role={tipo === 'erro' ? 'alert' : 'status'}>
      <span>{children}</span>
      {acao && (
        <button type="button" className="botao-link" onClick={acao.aoClicar}>
          {acao.rotulo}
        </button>
      )}
    </div>
  )
}
