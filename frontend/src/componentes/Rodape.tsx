import { useState } from 'react'
import { DialogoPrivacidade } from './Privacidade'

interface Props {
  fonte: string | null
}

export function Rodape({ fonte }: Props) {
  const [privacidade, setPrivacidade] = useState(false)
  return (
    <footer className="rodape">
      <span>{fonte ?? 'Fonte: dados abertos de transferências federais.'}</span>
      <span>Nenhum dado pessoal é exibido (LGPD).</span>
      <button type="button" className="botao-link" onClick={() => setPrivacidade(true)}>
        Política de privacidade
      </button>
      <DialogoPrivacidade aberto={privacidade} aoFechar={() => setPrivacidade(false)} />
    </footer>
  )
}
