import { useEffect, useRef } from 'react'
import { IconeFechar } from './Icones'

interface Props {
  aberto: boolean
  aoFechar: () => void
}

/** Política de privacidade da demonstração, em diálogo nativo (foco e Esc do navegador). */
export function DialogoPrivacidade({ aberto, aoFechar }: Props) {
  const ref = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const dialogo = ref.current
    if (!dialogo) return
    if (aberto && !dialogo.open) dialogo.showModal()
    if (!aberto && dialogo.open) dialogo.close()
  }, [aberto])

  return (
    <dialog ref={ref} className="dialogo" onClose={aoFechar} aria-labelledby="titulo-privacidade">
      <div className="dialogo__topo">
        <h2 id="titulo-privacidade">Política de privacidade</h2>
        <button type="button" className="botao-icone" onClick={aoFechar} aria-label="Fechar">
          <IconeFechar />
        </button>
      </div>
      <ul className="dialogo__lista">
        <li>Os dados vêm de bases públicas e oficiais de transferências federais.</li>
        <li>
          Nome e CPF de fornecedores pessoa física são descartados na extração e nunca chegam ao
          banco. A tela mostra só dados do município e dos convênios.
        </li>
        <li>Seus dados de acesso são usados só para autenticar a sessão, que expira sozinha.</li>
        <li>
          O assistente de IA recebe apenas números já calculados pelo sistema, sem dado pessoal.
          Cada resposta é registrada para auditoria.
        </li>
      </ul>
      <button type="button" className="botao botao--secundario" onClick={aoFechar}>
        Entendi
      </button>
    </dialog>
  )
}
