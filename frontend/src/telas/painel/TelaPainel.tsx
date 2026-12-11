import { useEffect, useState } from 'react'
import { contarAlertas, listarConvenios, obterIndicadores } from '../../api/cliente'
import type { Cor, Indicadores, Usuario } from '../../api/tipos'
import { useConsulta } from '../../api/useConsulta'
import { Aviso } from '../../componentes/Aviso'
import { Cabecalho } from '../../componentes/Cabecalho'
import { Gaveta } from '../../componentes/Gaveta'
import { IconeBusca } from '../../componentes/Icones'
import { Rodape } from '../../componentes/Rodape'
import { Assistente } from '../assistente/Assistente'
import { PainelDetalhe } from '../detalhe-convenio/PainelDetalhe'
import { ComecePorAqui, DistribuicaoEstados, FaixaRisco } from './ResumoRisco'
import { TabelaConvenios } from './TabelaConvenios'
import './painel.css'

interface Props {
  usuario: Usuario
  aoSair: () => void
}

const TAMANHO_PAGINA = 50

interface Filtro {
  cor: Cor | null
  rotulo: string
  quantidade: (i: Indicadores) => number
}

const FILTROS: Filtro[] = [
  { cor: null, rotulo: 'Todos', quantidade: (i) => i.total },
  { cor: 'VERMELHO', rotulo: 'Crítico', quantidade: (i) => i.qtd_vermelho },
  { cor: 'AMARELO', rotulo: 'Atenção', quantidade: (i) => i.qtd_amarelo },
  { cor: 'VERDE', rotulo: 'No prazo', quantidade: (i) => i.qtd_verde },
  { cor: 'INDETERMINADO', rotulo: 'Dados insuficientes', quantidade: (i) => i.qtd_indeterminado },
]

function useAtrasado<T>(valor: T, ms: number): T {
  const [atrasado, setAtrasado] = useState(valor)
  useEffect(() => {
    const id = window.setTimeout(() => setAtrasado(valor), ms)
    return () => window.clearTimeout(id)
  }, [valor, ms])
  return atrasado
}

function textoVazio(busca: string, filtro: Filtro | undefined, indicadores: Indicadores | null): string {
  if (busca) return `Nenhum convênio encontrado para “${busca}”. Confira o número ou tente parte do nome da obra.`
  if (filtro?.cor && indicadores && indicadores.total > 0) {
    const outros = indicadores.total
    return `Nenhum convênio em ${filtro.rotulo} neste recorte. ${outros === 1 ? 'O outro segue' : `Os outros ${outros} seguem`} na lista Todos.`
  }
  return 'Nenhum convênio vigente neste recorte.'
}

export function TelaPainel({ usuario, aoSair }: Props) {
  const [cor, setCor] = useState<Cor | null>(null)
  const [busca, setBusca] = useState('')
  const [pagina, setPagina] = useState(1)
  const [aberto, setAberto] = useState<string | null>(null)
  const [ultimoAberto, setUltimoAberto] = useState<string | null>(null)
  const [versaoLista, setVersaoLista] = useState(0)
  const buscaAtrasada = useAtrasado(busca.trim(), 300)

  const indicadores = useConsulta('indicadores', obterIndicadores)
  const alertas = useConsulta(`alertas#${versaoLista}`, contarAlertas)
  const chaveLista = JSON.stringify({ cor, busca: buscaAtrasada, pagina, versaoLista })
  const lista = useConsulta(chaveLista, (sinal) =>
    listarConvenios(
      { cor: cor ?? undefined, busca: buscaAtrasada || undefined, pagina, tamanho: TAMANHO_PAGINA },
      sinal,
    ),
  )

  function abrir(nr: string) {
    setAberto(nr)
    setUltimoAberto(nr)
  }

  function trocarCor(nova: Cor | null) {
    setCor(nova)
    setPagina(1)
  }

  function trocarBusca(texto: string) {
    setBusca(texto)
    setPagina(1)
  }

  const dadosIndicadores = indicadores.dados
  const filtrosVisiveis = FILTROS.filter(
    (f) => f.cor !== 'INDETERMINADO' || (dadosIndicadores?.qtd_indeterminado ?? 0) > 0 || cor === 'INDETERMINADO',
  )
  const filtroAtual = FILTROS.find((f) => f.cor === cor)
  const paginaLista = lista.dados

  return (
    <div className="pagina">
      <Cabecalho usuario={usuario} municipio={dadosIndicadores?.municipio ?? null} tela="painel" aoSair={aoSair} />

      <FaixaRisco
        indicadores={dadosIndicadores}
        totalAlertas={alertas.dados?.total ?? null}
        indisponivel={Boolean(indicadores.erro)}
      />

      <main className="conteudo">
        {indicadores.erro && (
          <div className="conteudo__aviso">
            <Aviso acao={{ rotulo: 'Tentar de novo', aoClicar: indicadores.recarregar }}>
              Não foi possível carregar o resumo do município. {indicadores.erro.message}
            </Aviso>
          </div>
        )}

        <ComecePorAqui alertas={alertas} aoAbrir={abrir} />

        {!indicadores.erro && <DistribuicaoEstados indicadores={dadosIndicadores} />}

        <section className="lista" aria-labelledby="titulo-lista">
          <div className="lista__topo">
            <h2 id="titulo-lista" className="lista__titulo">
              Todos os convênios
            </h2>
            <div className="lista__controles">
              <div className="segmentos" role="group" aria-label="Filtrar por estado">
                {filtrosVisiveis.map((filtro) => (
                  <button
                    key={filtro.rotulo}
                    type="button"
                    className={`segmento${cor === filtro.cor ? ' segmento--ativo' : ''}`}
                    aria-pressed={cor === filtro.cor}
                    onClick={() => trocarCor(filtro.cor)}
                  >
                    {filtro.rotulo}
                    {dadosIndicadores && <span className="numero">{filtro.quantidade(dadosIndicadores)}</span>}
                  </button>
                ))}
              </div>
              <div className="busca">
                <label htmlFor="busca-convenio" className="visualmente-oculto">
                  Buscar convênio
                </label>
                <IconeBusca />
                <input
                  id="busca-convenio"
                  type="search"
                  className="campo__entrada busca__entrada"
                  placeholder="Buscar por nº, obra ou órgão"
                  value={busca}
                  onChange={(e) => trocarBusca(e.target.value)}
                  maxLength={100}
                />
              </div>
            </div>
          </div>

          {lista.erro ? (
            <Aviso acao={{ rotulo: 'Tentar de novo', aoClicar: lista.recarregar }}>
              Não foi possível carregar os convênios. {lista.erro.message}
            </Aviso>
          ) : paginaLista ? (
            paginaLista.itens.length === 0 ? (
              <p className="vazio" role="status">
                {textoVazio(buscaAtrasada, filtroAtual, dadosIndicadores)}
              </p>
            ) : (
              <div
                className={`lista__tabela cartao${lista.carregando ? ' lista__tabela--atualizando' : ''}`}
                aria-busy={lista.carregando}
              >
                <TabelaConvenios itens={paginaLista.itens} selecionado={ultimoAberto} aoSelecionar={abrir} />
              </div>
            )
          ) : (
            <div className="lista__tabela cartao lista__carregando" aria-busy="true">
              <span className="visualmente-oculto">Carregando convênios…</span>
              <div className="esqueleto" />
              <div className="esqueleto" />
              <div className="esqueleto" />
            </div>
          )}

          {paginaLista && paginaLista.total_paginas > 1 && (
            <nav className="paginacao" aria-label="Páginas da lista">
              <button
                type="button"
                className="botao botao--terciario"
                disabled={pagina <= 1}
                onClick={() => setPagina((p) => p - 1)}
              >
                Anterior
              </button>
              <span className="numero">
                Página {paginaLista.pagina} de {paginaLista.total_paginas}
              </span>
              <button
                type="button"
                className="botao botao--terciario"
                disabled={pagina >= paginaLista.total_paginas}
                onClick={() => setPagina((p) => p + 1)}
              >
                Próxima
              </button>
            </nav>
          )}

          <p className="nota-rodape lista__nota">
            Clique em uma obra para abrir o detalhe e a nota de ação na lateral. Valor sob risco é o repasse
            ainda não liberado dos convênios em Crítico e Atenção. {dadosIndicadores?.limitacao}
          </p>
        </section>
      </main>

      <Rodape fonte={dadosIndicadores?.fonte ?? null} />

      <Assistente aoAbrirConvenio={abrir} />

      {aberto && (
        <Gaveta rotuloId="titulo-detalhe" aoFechar={() => setAberto(null)}>
          <PainelDetalhe
            key={aberto}
            nrConvenio={aberto}
            aoFechar={() => setAberto(null)}
            aoRevisar={() => setVersaoLista((v) => v + 1)}
          />
        </Gaveta>
      )}
    </div>
  )
}
