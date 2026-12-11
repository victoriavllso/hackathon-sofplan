import type { Municipio, Usuario } from '../api/tipos'
import { iniciais, nomeExibicao } from '../formatacao/formatos'
import { IconeVoltar } from './Icones'
import { IconeLogo } from './Logo'

interface Props {
  usuario: Usuario
  municipio: Municipio | null
  /** Tela atual: no perfil, o cabeçalho mostra o caminho de volta ao painel. */
  tela: 'painel' | 'perfil'
  aoSair: () => void
}

export function Cabecalho({ usuario, municipio, tela, aoSair }: Props) {
  const nome = nomeExibicao(usuario.login)
  return (
    <header className="cabecalho">
      <div className="cabecalho__interno">
        <div className="cabecalho__marca">
          <IconeLogo />
          <a className="cabecalho__titulo" href="#/">
            Monitor de Repasses
          </a>
          {municipio && tela === 'painel' && (
            <p className="cabecalho__municipio">
              <span className="texto-apoio">Município</span>
              <b>
                {municipio.nome}/{municipio.uf}
              </b>
            </p>
          )}
        </div>
        <nav className="cabecalho__usuario" aria-label="Conta">
          {tela === 'perfil' ? (
            <a href="#/" className="cabecalho__perfil">
              <IconeVoltar />
              Voltar ao painel
            </a>
          ) : (
            <>
              <a href="#/perfil" className="cabecalho__perfil">
                <span className="avatar" aria-hidden="true">
                  {iniciais(usuario.login)}
                </span>
                <span>
                  <span className="visualmente-oculto">Perfil de </span>
                  {nome}
                </span>
              </a>
              <button type="button" className="botao-link" onClick={aoSair}>
                Sair
              </button>
            </>
          )}
        </nav>
      </div>
    </header>
  )
}
