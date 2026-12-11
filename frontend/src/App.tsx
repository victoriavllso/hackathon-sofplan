import { useEffect, useState } from 'react'
import { definirAoExpirar, lerSessao, limparSessao } from './api/cliente'
import type { TokenSaida } from './api/tipos'
import { TelaLogin } from './telas/login/TelaLogin'
import { TelaPainel } from './telas/painel/TelaPainel'

export default function App() {
  const [sessao, setSessao] = useState<TokenSaida | null>(lerSessao)
  const [aviso, setAviso] = useState<string | null>(null)
  useEffect(() => {
    document.title = sessao ? 'Painel de convênios · Monitor de Repasses' : 'Entrar · Monitor de Repasses'
  }, [sessao])

  useEffect(() => {
    definirAoExpirar(() => {
      setSessao(null)
      setAviso('Sua sessão expirou. Entre de novo para continuar.')
    })
    return () => definirAoExpirar(null)
  }, [])

  // Sai sozinho quando o token vence, mesmo sem nenhuma requisição.
  useEffect(() => {
    if (!sessao) return
    const restante = Date.parse(sessao.expira_em) - Date.now()
    const id = window.setTimeout(() => {
      limparSessao()
      setSessao(null)
      setAviso('Sua sessão expirou. Entre de novo para continuar.')
    }, Math.max(0, Math.min(restante, 2 ** 31 - 1)))
    return () => window.clearTimeout(id)
  }, [sessao])

  function sair() {
    limparSessao()
    setAviso(null)
    setSessao(null)
  }

  if (!sessao) {
    return (
      <TelaLogin
        mensagemInicial={aviso}
        aoEntrar={(nova) => {
          setAviso(null)
          setSessao(nova)
        }}
      />
    )
  }

  return <TelaPainel usuario={sessao.usuario} aoSair={sair} />
}
