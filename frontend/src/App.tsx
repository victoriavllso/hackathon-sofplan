import { useEffect, useState } from 'react'
import { definirAoExpirar, lerSessao, limparSessao } from './api/cliente'
import type { TokenSaida } from './api/tipos'
import { TelaLogin } from './telas/login/TelaLogin'
import { TelaPainel } from './telas/painel/TelaPainel'
import { TelaPerfil } from './telas/perfil/TelaPerfil'

type Tela = 'painel' | 'perfil'

// Rotas por hash (#/ e #/perfil): funcionam em qualquer hospedagem estática, sem reescrita.
function telaDoHash(): Tela {
  return window.location.hash.replace(/^#\/?/, '') === 'perfil' ? 'perfil' : 'painel'
}

const TITULOS: Record<Tela, string> = {
  painel: 'Painel de convênios · Monitor de Repasses',
  perfil: 'Perfil · Monitor de Repasses',
}

export default function App() {
  const [sessao, setSessao] = useState<TokenSaida | null>(lerSessao)
  const [aviso, setAviso] = useState<string | null>(null)
  const [tela, setTela] = useState<Tela>(telaDoHash)

  useEffect(() => {
    const aoMudar = () => setTela(telaDoHash())
    window.addEventListener('hashchange', aoMudar)
    return () => window.removeEventListener('hashchange', aoMudar)
  }, [])

  useEffect(() => {
    document.title = sessao ? TITULOS[tela] : 'Entrar · Monitor de Repasses'
    window.scrollTo(0, 0)
  }, [sessao, tela])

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
    if (window.location.hash) window.location.hash = '#/'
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

  if (tela === 'perfil') {
    return <TelaPerfil sessao={sessao} aoSair={sair} />
  }

  return <TelaPainel usuario={sessao.usuario} aoSair={sair} />
}
