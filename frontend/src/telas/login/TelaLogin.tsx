import { useState, type FormEvent } from 'react'
import { ErroApi, entrar } from '../../api/cliente'
import type { TokenSaida } from '../../api/tipos'
import { Aviso } from '../../componentes/Aviso'
import { IconeLogo, LogoSoftplan, MotivoMarca } from '../../componentes/Logo'
import { DialogoPrivacidade } from '../../componentes/Privacidade'
import './login.css'

const CHAVE_LEMBRAR = 'monitor.usuario-lembrado'

// Posições do motivo gráfico na faixa escura (decorativo).
const BLOCOS = [
  { x: -40, y: 120, l: 420, a: 96 },
  { x: 380, y: 120, l: 300, a: 96 },
  { x: 680, y: 120, l: 520, a: 96 },
  { x: 1200, y: 120, l: 360, a: 96 },
  { x: 160, y: 216, l: 560, a: 96 },
  { x: 720, y: 216, l: 260, a: 96 },
  { x: 980, y: 216, l: 520, a: 96 },
]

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
    if (erro.status === 401) return 'Usuário ou senha incorretos. Confira os dados e tente de novo, ou peça uma senha nova.'
    if (erro.status === 422) return 'Confira o usuário (letras, números, ponto ou hífen) e a senha.'
    return erro.message
  }
  return 'Não foi possível entrar agora. Tente de novo em alguns segundos.'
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
      <div className="login__faixa">
        <MotivoMarca blocos={BLOCOS} />
        <p className="login__marca">
          <IconeLogo claro />
          Monitor de Repasses
        </p>
      </div>

      <main className="login__area">
        <div className="login__cartao">
          <h1 className="login__titulo">Saiba quais convênios precisam de ação antes do prazo vencer.</h1>
          <p className="login__sub">Acesso para servidores municipais que acompanham convênios federais.</p>

          <form className="login__formulario" onSubmit={enviar} noValidate>
            {mensagemInicial && !erro && <Aviso tipo="info">{mensagemInicial}</Aviso>}

            <div className="campo">
              <label className="campo__rotulo" htmlFor="login-usuario">
                Usuário
              </label>
              <input
                id="login-usuario"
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
            </div>

            <div className="campo">
              <div className="login__linha-rotulo">
                <label className="campo__rotulo" htmlFor="login-senha">
                  Senha
                </label>
                <button
                  type="button"
                  className="botao-link"
                  aria-expanded={ajuda}
                  aria-controls="login-ajuda"
                  onClick={() => setAjuda((v) => !v)}
                >
                  Esqueci a senha
                </button>
              </div>
              <input
                id="login-senha"
                className="campo__entrada"
                name="senha"
                type="password"
                autoComplete="current-password"
                value={senha}
                onChange={(e) => setSenha(e.target.value)}
                maxLength={128}
                required
                autoFocus={Boolean(login)}
                aria-invalid={erro ? true : undefined}
                aria-describedby={erro ? 'login-erro' : undefined}
              />
              {erro && (
                <p id="login-erro" className="campo__erro" role="alert">
                  {erro}
                </p>
              )}
              <div id="login-ajuda" hidden={!ajuda}>
                <Aviso tipo="info">Este é um acesso de demonstração. Peça a senha a quem administra o ambiente.</Aviso>
              </div>
            </div>

            <label className="caixa">
              <input type="checkbox" checked={lembrar} onChange={(e) => setLembrar(e.target.checked)} />
              <span>Lembrar meu usuário neste computador</span>
            </label>

            <button
              type="submit"
              className="botao botao--primario botao--largo"
              disabled={enviando || !login.trim() || !senha}
            >
              {enviando ? 'Entrando…' : 'Entrar'}
            </button>
          </form>

          <p className="login__lgpd">
            Seus dados de acesso servem só para entrar no sistema (LGPD).{' '}
            <button type="button" className="botao-link" onClick={() => setPrivacidade(true)}>
              Política de privacidade
            </button>
          </p>
          <LogoSoftplan />
        </div>
      </main>
      <DialogoPrivacidade aberto={privacidade} aoFechar={() => setPrivacidade(false)} />
    </div>
  )
}
