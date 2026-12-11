import { useEffect, useState } from 'react'
import { contarAlertas, listarConvenios, obterIndicadores } from '../../api/cliente'
import type { Cor, Indicadores, Usuario } from '../../api/tipos'
import { useConsulta } from '../../api/useConsulta'
import { Aviso } from '../../componentes/Aviso'
import { Cabecalho } from '../../componentes/Cabecalho'
import { Rodape } from '../../componentes/Rodape'
import { Assistente } from '../assistente/Assistente'
import { PainelDetalhe } from '../detalhe-convenio/PainelDetalhe'
import { ResumoRisco } from './ResumoRisco'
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

export function TelaPainel({ usuario, aoSair }: Props) {
  const [cor, setCor] = useState<Cor | null>(null)
  const [busca, setBusca] = useState('')
  const [pagina, setPagina] = useState(1)
  const [selecionado, setSelecionado] = useState<string | null>(null)
  const [versaoLista, setVersaoLista] = useState(0)
  const buscaAtrasada = useAtrasado(busca.trim(), 300)

  const indicadores = useConsulta('indicadores', obterIndicadores)
  const alertas = useConsulta('alertas', contarAlertas)
  const chaveLista = JSON.stringify({ cor, busca: buscaAtrasada, pagina, versaoLista })
  const lista = useConsulta(chaveLista, (sinal) =>
    listarConvenios(
      { cor: cor ?? undefined, busca: buscaAtrasada || undefined, pagina, tamanho: TAMANHO_PAGINA },
      sinal,
    ),
  )

  // Sem escolha do usuário, o detalhe mostra o primeiro da lista (o de maior prioridade).
  const nrAtivo = selecionado ?? lista.dados?.itens[0]?.nr_convenio ?? null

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
  const paginaLista = lista.dados

  return (
    <div className="pagina">
      <Cabecalho usuario={usuario} municipio={dadosIndicadores?.municipio ?? null} aoSair={aoSair} />

      <main className="conteudo">
        {indicadores.erro ? (
          <Aviso acao={{ rotulo: 'Tentar de novo', aoClicar: indicadores.recarregar }}>
            {indicadores.erro.message}
          </Aviso>
        ) : dadosIndicadores ? (
          <ResumoRisco indicadores={dadosIndicadores} totalAlertas={alertas.dados?.total ?? null} />
        ) : (
          <div className="resumo resumo--carregando" aria-busy="true">
            <div className="esqueleto esqueleto--titulo" />
            <div className="esqueleto" />
          </div>
        )}

        <div className="area-principal">
          <section className="lista" aria-labelledby="titulo-lista">
            <div className="lista__topo">
              <h2 id="titulo-lista">Convênios por prioridade</h2>
              <label className="busca">
                <span className="visualmente-oculto">Buscar convênio</span>
                <input
                  type="search"
                  className="campo__entrada"
                  placeholder="Buscar nº, objeto ou órgão"
                  value={busca}
                  onChange={(e) => trocarBusca(e.target.value)}
                  maxLength={100}
                />
              </label>
            </div>

            <div className="chips" role="group" aria-label="Filtrar por estado">
              {filtrosVisiveis.map((filtro) => (
                <button
                  key={filtro.rotulo}
                  type="button"
                  className={`chip${cor === filtro.cor ? ' chip--ativo' : ''}`}
                  aria-pressed={cor === filtro.cor}
                  onClick={() => trocarCor(filtro.cor)}
                >
                  {filtro.rotulo}
                  {dadosIndicadores && ` · ${filtro.quantidade(dadosIndicadores)}`}
                </button>
              ))}
            </div>

            {lista.erro ? (
              <Aviso acao={{ rotulo: 'Tentar de novo', aoClicar: lista.recarregar }}>{lista.erro.message}</Aviso>
            ) : paginaLista ? (
              paginaLista.itens.length === 0 ? (
                <p className="lista__vazia">
                  {buscaAtrasada
                    ? `Nenhum convênio encontrado para “${buscaAtrasada}”.`
                    : 'Nenhum convênio neste filtro.'}
                </p>
              ) : (
                <div className={`lista__tabela${lista.carregando ? ' lista__tabela--atualizando' : ''}`} aria-busy={lista.carregando}>
                  <TabelaConvenios
                    itens={paginaLista.itens}
                    selecionado={nrAtivo}
                    aoSelecionar={setSelecionado}
                  />
                </div>
              )
            ) : (
              <div aria-busy="true">
                <div className="esqueleto" />
                <div className="esqueleto" />
                <div className="esqueleto" />
              </div>
            )}

            {paginaLista && paginaLista.total_paginas > 1 && (
              <nav className="paginacao" aria-label="Páginas">
                <button
                  type="button"
                  className="botao botao--secundario"
                  disabled={pagina <= 1}
                  onClick={() => setPagina((p) => p - 1)}
                >
                  Anterior
                </button>
                <span>
                  Página {paginaLista.pagina} de {paginaLista.total_paginas}
                </span>
                <button
                  type="button"
                  className="botao botao--secundario"
                  disabled={pagina >= paginaLista.total_paginas}
                  onClick={() => setPagina((p) => p + 1)}
                >
                  Próxima
                </button>
              </nav>
            )}

            <p className="nota-rodape">
              Valor sob risco = repasse ainda não liberado dos convênios em Crítico e Atenção.{' '}
              {dadosIndicadores?.limitacao}
            </p>
          </section>

          {nrAtivo && (
            <PainelDetalhe
              key={nrAtivo}
              nrConvenio={nrAtivo}
              aoRevisar={() => setVersaoLista((v) => v + 1)}
            />
          )}
        </div>
      </main>

      <Assistente aoAbrirConvenio={setSelecionado} />
      <Rodape fonte={dadosIndicadores?.fonte ?? null} />
    </div>
  )
}
