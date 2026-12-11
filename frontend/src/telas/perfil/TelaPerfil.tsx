import { useState } from 'react'
import { obterIndicadores } from '../../api/cliente'
import type { TokenSaida } from '../../api/tipos'
import { useConsulta } from '../../api/useConsulta'
import { Cabecalho } from '../../componentes/Cabecalho'
import { LogoSoftplan, MotivoMarca } from '../../componentes/Logo'
import { DialogoPrivacidade } from '../../componentes/Privacidade'
import { formatarDataHora, iniciais, nomeExibicao, rotuloPerfil } from '../../formatacao/formatos'
import './perfil.css'

interface Props {
  sessao: TokenSaida
  aoSair: () => void
}

const BLOCOS = [
  { x: -30, y: 0, l: 260, a: 100 },
  { x: 230, y: 0, l: 220, a: 100 },
  { x: 60, y: 100, l: 340, a: 100 },
]

/**
 * Dados do usuário logado. Só mostra o que a API já devolve: o usuário do login
 * (login, perfil, código SIAFI do ente), a validade da sessão e o município do painel.
 */
export function TelaPerfil({ sessao, aoSair }: Props) {
  const [privacidade, setPrivacidade] = useState(false)
  const indicadores = useConsulta('indicadores', obterIndicadores)
  const { usuario } = sessao
  const municipio = indicadores.dados?.municipio ?? null

  return (
    <div className="perfil-pagina">
      <Cabecalho usuario={usuario} municipio={municipio} tela="perfil" aoSair={aoSair} />

      <main className="perfil">
        <section className="perfil__principal cartao" aria-labelledby="titulo-perfil">
          <div className="perfil__identidade">
            <span className="perfil__avatar" aria-hidden="true">
              {iniciais(usuario.login)}
            </span>
            <div>
              <h1 id="titulo-perfil" className="perfil__nome">
                {nomeExibicao(usuario.login)}
              </h1>
              <p className="perfil__papel">
                {rotuloPerfil(usuario.perfil)} · perfil {usuario.perfil}
              </p>
            </div>
          </div>

          <h2 className="sobretitulo perfil__secao">Dados de acesso</h2>
          <dl className="perfil__dados">
            <div>
              <dt>Usuário</dt>
              <dd>{usuario.login}</dd>
            </div>
            <div>
              <dt>Perfil</dt>
              <dd>{rotuloPerfil(usuario.perfil)}</dd>
            </div>
            <div>
              <dt>Sessão válida até</dt>
              <dd className="numero">{formatarDataHora(sessao.expira_em)}</dd>
            </div>
          </dl>

          <h2 className="sobretitulo perfil__secao">Município do painel</h2>
          <dl className="perfil__dados">
            <div>
              <dt>Município</dt>
              <dd aria-busy={indicadores.carregando}>
                {municipio
                  ? `${municipio.nome}/${municipio.uf}`
                  : indicadores.erro
                    ? 'Não foi possível carregar agora'
                    : indicadores.carregando
                      ? 'Carregando…'
                      : 'Sem dado'}
              </dd>
            </div>
            <div>
              <dt>Código SIAFI do ente</dt>
              <dd className="numero">{usuario.cod_siafi_ente}</dd>
            </div>
          </dl>
          <p className="nota-rodape perfil__nota">
            O município vem do seu cadastro de acesso. Para acompanhar outro município, peça a quem administra o
            sistema.
          </p>

          <div className="perfil__acoes">
            <a href="#/" className="botao botao--primario">
              Ver o painel
            </a>
            <button type="button" className="botao botao--terciario" onClick={aoSair}>
              Sair
            </button>
          </div>
        </section>

        <aside className="perfil__marca" aria-label="Sobre o Monitor de Repasses">
          <div className="perfil__motivo">
            <MotivoMarca blocos={BLOCOS} />
          </div>
          <LogoSoftplan claro largura={149} />
          <p className="perfil__chamada">Tecnologia que conecta o Setor Público à sociedade.</p>
          <p className="perfil__texto">
            O Monitor de Repasses é um produto Softplan. Seus dados de acesso servem só para entrar no sistema e nenhum
            dado pessoal é exibido no painel (LGPD).
          </p>
          <button type="button" className="botao-link perfil__link" onClick={() => setPrivacidade(true)}>
            Política de privacidade
          </button>
        </aside>
      </main>
      <DialogoPrivacidade aberto={privacidade} aoFechar={() => setPrivacidade(false)} />
    </div>
  )
}
