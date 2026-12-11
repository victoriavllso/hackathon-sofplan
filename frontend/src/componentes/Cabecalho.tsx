import type { Municipio, Usuario } from '../api/tipos'
import { iniciais, nomeExibicao, rotuloPerfil } from '../formatacao/formatos'
import { IconeLogo } from './Logo'

interface Props {
  usuario: Usuario
  municipio: Municipio | null
  aoSair: () => void
}

export function Cabecalho({ usuario, municipio, aoSair }: Props) {
  return (
    <header className="cabecalho">
      <div className="cabecalho__marca">
        <IconeLogo tamanho={40} />
        <div>
          <p className="cabecalho__titulo">Monitor de Repasses</p>
          <p className="cabecalho__sub">
            {municipio
              ? `${municipio.nome}/${municipio.uf} · SIAFI ${municipio.cod_siafi}`
              : `SIAFI ${usuario.cod_siafi_ente}`}
          </p>
        </div>
      </div>
      <div className="cabecalho__usuario">
        <span className="cabecalho__nome">
          {nomeExibicao(usuario.login)} · {rotuloPerfil(usuario.perfil)}
        </span>
        <span className="avatar" aria-hidden="true">
          {iniciais(usuario.login)}
        </span>
        <button type="button" className="botao-link botao-link--claro" onClick={aoSair}>
          Sair
        </button>
      </div>
    </header>
  )
}
