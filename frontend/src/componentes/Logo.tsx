interface Props {
  tamanho?: number
}

export function IconeLogo({ tamanho = 32 }: Props) {
  return (
    <svg
      className="logo-icone"
      width={tamanho}
      height={tamanho}
      viewBox="0 0 32 32"
      aria-hidden="true"
      focusable="false"
    >
      <rect width="32" height="32" rx="7" fill="var(--verde-marca)" />
      <path
        d="M7 21l6-6 4 4 8-8"
        fill="none"
        stroke="var(--tinta)"
        strokeWidth="3"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  )
}
