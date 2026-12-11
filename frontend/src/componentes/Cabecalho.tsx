import type { Municipio, Usuario } from '../api/tipos'
import { iniciais, nomeExibicao } from '../formatacao/formatos'
import { IconeLogo } from './Logo'

interface Props {
  usuario: Usuario
  municipio: Municipio | null
  aoSair: () => void
}

export function Cabecalho({ usuario, municipio, aoSair }: Props) {
  const nome = nomeExibicao(usuario.login)
  return (
    <header className="cabecalho">
      <div className="cabecalho__interno">
        <div className="cabecalho__marca">
          <IconeLogo />
          <a className="cabecalho__titulo" href="#/">
            Monitor de Repasses
          </a>
          {municipio && (
            <p className="cabecalho__municipio">
              <span className="texto-apoio">Município</span>
              <b>
                {municipio.nome}/{municipio.uf}
              </b>
            </p>
          )}
        </div>
        <nav className="cabecalho__usuario" aria-label="Conta">
          <span className="cabecalho__perfil">
            <span className="avatar" aria-hidden="true">
              {iniciais(usuario.login)}
            </span>
            {nome}
          </span>
          <button type="button" className="botao-link" onClick={aoSair}>
            Sair
          </button>
        </nav>
      </div>
    </header>
  )
}
