import softplan from '../assets/softplan.svg'
import softplanBranco from '../assets/softplan-branco.svg'

interface Props {
  tamanho?: number
  /** Versão clara, para a faixa escura. */
  claro?: boolean
}

/** Marca do Monitor de Repasses: a forma de cantos opostos com a linha de tendência. */
export function IconeLogo({ tamanho = 32, claro = false }: Props) {
  const fundo = claro ? '#FFFFFF' : 'var(--cor-escura)'
  const traco = claro ? 'var(--cor-escura)' : '#FFFFFF'
  return (
    <svg
      className="logo-icone"
      width={tamanho}
      height={tamanho}
      viewBox="0 0 32 32"
      aria-hidden="true"
      focusable="false"
    >
      <path d="M0 8a8 8 0 0 1 8-8h24v24a8 8 0 0 1-8 8H0V8Z" fill={fundo} />
      <path d="M7 22 13 16l4 3.5L25 11" fill="none" stroke={traco} strokeWidth="3" strokeLinecap="square" />
    </svg>
  )
}

/** Assinatura Softplan. */
export function LogoSoftplan({ claro = false, largura = 112 }: { claro?: boolean; largura?: number }) {
  return (
    <img
      className="logo-softplan"
      src={claro ? softplanBranco : softplan}
      alt="Softplan"
      width={largura}
      height={Math.round((largura * 30) / 149)}
    />
  )
}

/** Retângulos de cantos opostos, o motivo gráfico da marca. Decorativo. */
export function MotivoMarca({ blocos }: { blocos: { x: number; y: number; l: number; a: number }[] }) {
  return (
    <div className="motivo-marca" aria-hidden="true">
      {blocos.map((b) => (
        <span key={`${b.x}-${b.y}`} style={{ left: b.x, top: b.y, width: b.l, height: b.a }} />
      ))}
    </div>
  )
}
