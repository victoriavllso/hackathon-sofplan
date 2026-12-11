import { useState } from 'react'
import { IconeEscudo } from './Icones'
import { DialogoPrivacidade } from './Privacidade'

interface Props {
  fonte: string | null
}

export function Rodape({ fonte }: Props) {
  const [privacidade, setPrivacidade] = useState(false)
  return (
    <footer className="rodape">
      <span>{fonte ?? 'Fonte: dados abertos de transferências federais.'}</span>
      <span className="rodape__lgpd">
        <IconeEscudo />
        <strong>Em conformidade com a LGPD:</strong> sem dados pessoais exibidos
      </span>
      <button type="button" className="botao-link botao-link--claro" onClick={() => setPrivacidade(true)}>
        Política de privacidade
      </button>
      <DialogoPrivacidade aberto={privacidade} aoFechar={() => setPrivacidade(false)} />
    </footer>
  )
}
