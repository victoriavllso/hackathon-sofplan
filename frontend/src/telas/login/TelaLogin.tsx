import { useState, type FormEvent } from 'react'
import { ErroApi, entrar } from '../../api/cliente'
import type { TokenSaida } from '../../api/tipos'
import { Aviso } from '../../componentes/Aviso'
import { IconeEscudo } from '../../componentes/Icones'
import { IconeLogo } from '../../componentes/Logo'
import { DialogoPrivacidade } from '../../componentes/Privacidade'
import './login.css'

const CHAVE_LEMBRAR = 'monitor.usuario-lembrado'

interface Props {
  aoEntrar: (sessao: TokenSaida) => void
  mensagemInicial?: string | null
}

function usuarioLembrado(): string {
  try {
    return localStorage.getItem(CHAVE_LEMBRAR) ?? ''
  } catch {
    return ''
  }
}

function mensagemDeErro(erro: unknown): string {
  if (erro instanceof ErroApi) {
    if (erro.status === 401) return 'Usuário ou senha inválidos.'
    if (erro.status === 422) return 'Confira o usuário (letras, números, ponto, hífen) e a senha.'
    return erro.message
  }
  return 'Não foi possível entrar agora. Tente de novo.'
}

export function TelaLogin({ aoEntrar, mensagemInicial }: Props) {
  const [login, setLogin] = useState(usuarioLembrado)
  const [senha, setSenha] = useState('')
  const [lembrar, setLembrar] = useState(() => usuarioLembrado() !== '')
  const [enviando, setEnviando] = useState(false)
  const [erro, setErro] = useState<string | null>(null)
  const [ajuda, setAjuda] = useState(false)
  const [privacidade, setPrivacidade] = useState(false)

  async function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    setErro(null)
    setEnviando(true)
    try {
      const sessao = await entrar(login.trim(), senha)
      try {
        if (lembrar) localStorage.setItem(CHAVE_LEMBRAR, login.trim())
        else localStorage.removeItem(CHAVE_LEMBRAR)
      } catch {
        // armazenamento indisponível: segue sem lembrar
      }
      aoEntrar(sessao)
    } catch (falha) {
      setErro(mensagemDeErro(falha))
      setSenha('')
    } finally {
      setEnviando(false)
    }
  }

  return (
    <div className="login">
      <section className="login__marca" aria-hidden="false">
        <div className="login__logo">
          <IconeLogo tamanho={44} />
          <span>Monitor de Repasses</span>
        </div>
        <div className="login__chamada">
          <h1>Saiba quais convênios precisam de ação antes do prazo vencer.</h1>
          <p>Todos os repasses federais do município em uma tela, ordenados pelo valor em risco.</p>
        </div>
      </section>

      <main className="login__formulario-area">
        <form className="login__formulario" onSubmit={enviar} noValidate>
          <h2>Entrar</h2>
          <p className="texto-suave">Acesso para servidores da prefeitura.</p>

          {mensagemInicial && !erro && <Aviso tipo="info">{mensagemInicial}</Aviso>}
          {erro && <Aviso>{erro}</Aviso>}

          <label className="campo">
            <span className="campo__rotulo">Usuário</span>
            <input
              className="campo__entrada"
              name="usuario"
              autoComplete="username"
              placeholder="nome.sobrenome"
              value={login}
              onChange={(e) => setLogin(e.target.value)}
              maxLength={50}
              required
              autoFocus={!login}
            />
          </label>

          <label className="campo">
            <span className="campo__rotulo">Senha</span>
            <input
              className="campo__entrada"
              name="senha"
              type="password"
              autoComplete="current-password"
              placeholder="••••••••"
              value={senha}
              onChange={(e) => setSenha(e.target.value)}
              maxLength={128}
              required
              autoFocus={Boolean(login)}
            />
          </label>

          <div className="login__opcoes">
            <label className="caixa">
              <input type="checkbox" checked={lembrar} onChange={(e) => setLembrar(e.target.checked)} />
              <span>Lembrar usuário</span>
            </label>
            <button type="button" className="botao-link" onClick={() => setAjuda((v) => !v)}>
              Esqueci minha senha
            </button>
          </div>
          {ajuda && (
            <Aviso tipo="info">
              Este é um acesso de demonstração. Peça a senha a quem administra o ambiente.
            </Aviso>
          )}

          <button
            type="submit"
            className="botao botao--primario botao--largo"
            disabled={enviando || !login.trim() || !senha}
          >
            {enviando ? 'Entrando…' : 'Entrar'}
          </button>

          <p className="login__lgpd">
            <span className="login__lgpd-icone">
              <IconeEscudo />
            </span>
            <span>Em conformidade com a LGPD. Seus dados de acesso são usados só para autenticação.</span>
            <button type="button" className="botao-link" onClick={() => setPrivacidade(true)}>
              Política de privacidade
            </button>
          </p>
        </form>
      </main>
      <DialogoPrivacidade aberto={privacidade} aoFechar={() => setPrivacidade(false)} />
    </div>
  )
}
