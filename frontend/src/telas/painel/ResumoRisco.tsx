import type { Consulta } from '../../api/useConsulta'
import type { ConvenioResumo, Cor, Indicadores, Pagina } from '../../api/tipos'
import { Aviso } from '../../componentes/Aviso'
import { IconeSeta } from '../../componentes/Icones'
import { IconeEstado, SeloCor } from '../../componentes/SeloCor'
import {
  formatarData,
  formatarMoeda,
  formatarPercentual,
  formatarQuantidadeDias,
  textoLegivel,
} from '../../formatacao/formatos'

/* ------------------------------------------------------------ faixa escura */

interface PropsFaixa {
  indicadores: Indicadores | null
  totalAlertas: number | null
  /** A consulta falhou: mostra texto em vez do esqueleto. */
  indisponivel?: boolean
}

/** Valor sob risco do município, o número dominante da tela. Tudo vem pronto da API. */
export function FaixaRisco({ indicadores, totalAlertas, indisponivel = false }: PropsFaixa) {
  const municipio = indicadores?.municipio
  return (
    <section className="faixa" aria-labelledby="titulo-painel">
      <div className="faixa__interno">
        <h1 id="titulo-painel" className="visualmente-oculto">
          Painel de convênios{municipio ? ` de ${municipio.nome}/${municipio.uf}` : ''}
        </h1>
        {indicadores ? (
          <>
            <p className="faixa__rotulo">Valor sob risco nos convênios vigentes do município</p>
            <p className="faixa__valor numero">{formatarMoeda(indicadores.valor_sob_risco)}</p>
            <p className="faixa__contexto">
              {totalAlertas != null &&
                `${totalAlertas} de ${indicadores.total} ${indicadores.total === 1 ? 'convênio pede' : 'convênios pedem'} atenção · `}
              {indicadores.fonte}
            </p>
            <p className="faixa__extra">
              Data de referência {formatarData(indicadores.data_referencia)}
              {indicadores.antecedencia_media_dias != null &&
                ` · Antecedência média do alerta: ${formatarQuantidadeDias(Math.round(Number(indicadores.antecedencia_media_dias)))}`}
              {indicadores.qtd_sem_saldo > 0 &&
                (indicadores.qtd_sem_saldo === 1
                  ? ' · 1 convênio em risco não tem saldo calculável e fica fora da soma.'
                  : ` · ${indicadores.qtd_sem_saldo} convênios em risco não têm saldo calculável e ficam fora da soma.`)}
            </p>
          </>
        ) : indisponivel ? (
          <>
            <p className="faixa__rotulo">Valor sob risco nos convênios vigentes do município</p>
            <p className="faixa__valor faixa__valor--indisponivel">Indisponível agora</p>
          </>
        ) : (
          <div aria-hidden="true">
            <div className="esqueleto esqueleto--escuro" style={{ width: 320 }} />
            <div className="esqueleto esqueleto--escuro esqueleto--titulo" style={{ height: 64, width: 420 }} />
            <div className="esqueleto esqueleto--escuro" style={{ width: 380 }} />
          </div>
        )}
      </div>
    </section>
  )
}

/* -------------------------------------------------------- comece por aqui */

function frasePrazo(c: ConvenioResumo): string {
  const partes: string[] = []
  const dias = c.dias_para_vencer
  if (dias != null) {
    if (dias > 0) partes.push(`Vence em ${formatarQuantidadeDias(dias)}`)
    else if (dias === 0) partes.push('Vence hoje')
    else partes.push(`Vigência encerrada há ${formatarQuantidadeDias(-dias)}`)
  }
  if (c.pct_liberado != null) {
    partes.push(`${partes.length ? 'com' : 'Com'} ${formatarPercentual(c.pct_liberado)} liberado`)
  }
  let frase = partes.join(' ')
  if (frase) frase += '.'
  if (c.saldo_a_liberar != null) frase += `${frase ? ' ' : ''}Faltam ${formatarMoeda(c.saldo_a_liberar)}.`
  return frase
}

interface PropsComece {
  alertas: Consulta<Pagina<ConvenioResumo>>
  aoAbrir: (nr: string) => void
}

/** O convênio de maior prioridade: o primeiro da lista de alertas, já ordenada pela API. */
export function ComecePorAqui({ alertas, aoAbrir }: PropsComece) {
  const primeiro = alertas.dados?.itens[0] ?? null
  return (
    <section className="comece cartao" aria-labelledby="titulo-comece" aria-busy={alertas.carregando}>
      <div className="comece__texto">
        <h2 id="titulo-comece" className="sobretitulo">
          Comece por aqui
        </h2>
        {alertas.erro ? (
          <Aviso acao={{ rotulo: 'Tentar de novo', aoClicar: alertas.recarregar }}>{alertas.erro.message}</Aviso>
        ) : primeiro ? (
          <>
            <SeloCor cor={primeiro.cor} rotulo={primeiro.cor_rotulo} />
            <p className="comece__titulo">{textoLegivel(primeiro.objeto)}</p>
            <p className="comece__meta">
              Nº {primeiro.nr_convenio} · {primeiro.orgao_superior}
            </p>
            <p className="comece__frase numero">{frasePrazo(primeiro)}</p>
            <p className={`comece__motivo motivo--${primeiro.cor.toLowerCase()}`}>{primeiro.motivo}</p>
          </>
        ) : alertas.dados ? (
          <p className="comece__vazio">
            <strong>Nenhum convênio pede ação agora.</strong> Todos os convênios do recorte estão no prazo.
          </p>
        ) : (
          <div aria-hidden="true">
            <div className="esqueleto" style={{ width: 96 }} />
            <div className="esqueleto esqueleto--titulo" />
            <div className="esqueleto" style={{ width: '45%' }} />
          </div>
        )}
      </div>
      {primeiro && !alertas.erro && (
        <button type="button" className="botao botao--primario comece__acao" onClick={() => aoAbrir(primeiro.nr_convenio)}>
          Ver o que fazer
          <IconeSeta />
          <span className="visualmente-oculto">: {textoLegivel(primeiro.objeto)}</span>
        </button>
      )}
    </section>
  )
}

/* ------------------------------------------------- distribuição por estado */

interface Fatia {
  cor: Cor
  rotulo: string
  quantidade: number
  descricao: string
}

function fatias(i: Indicadores): Fatia[] {
  return [
    { cor: 'VERMELHO', rotulo: 'Crítico', quantidade: i.qtd_vermelho, descricao: 'pedem ação imediata' },
    { cor: 'AMARELO', rotulo: 'Atenção', quantidade: i.qtd_amarelo, descricao: 'pedem acompanhamento' },
    { cor: 'VERDE', rotulo: 'No prazo', quantidade: i.qtd_verde, descricao: 'liberação acompanha o prazo' },
    {
      cor: 'INDETERMINADO',
      rotulo: 'Dados insuficientes',
      quantidade: i.qtd_indeterminado,
      descricao: 'falta dado para avaliar',
    },
  ]
}

export function DistribuicaoEstados({ indicadores }: { indicadores: Indicadores | null }) {
  if (!indicadores) {
    return (
      <section className="distribuicao cartao" aria-busy="true" aria-label="Convênios por estado">
        <div className="esqueleto" />
        <div className="esqueleto" style={{ width: '70%' }} />
      </section>
    )
  }
  const lista = fatias(indicadores)
  const descricao = lista
    .map((f) => `${f.quantidade} ${f.cor === 'INDETERMINADO' ? 'com' : 'em'} ${f.rotulo}`)
    .join(', ')
  return (
    <section className="distribuicao cartao" aria-labelledby="titulo-distribuicao">
      <div className="distribuicao__topo">
        <h2 id="titulo-distribuicao" className="sobretitulo">
          Convênios por estado
        </h2>
        <span className="distribuicao__total">{indicadores.total} vigentes</span>
      </div>
      {/* As larguras vêm direto das contagens da API (flex-grow); nada é somado aqui. */}
      <div className="distribuicao__barra" role="img" aria-label={descricao}>
        {lista
          .filter((f) => f.quantidade > 0)
          .map((f) => (
            <div
              key={f.cor}
              className={`distribuicao__fatia distribuicao__fatia--${f.cor.toLowerCase()}`}
              style={{ flexGrow: f.quantidade }}
            />
          ))}
      </div>
      <ul className="distribuicao__legenda">
        {lista.map((f) => (
          <li key={f.cor}>
            <p className={`distribuicao__numero motivo--${f.cor.toLowerCase()}`}>
              <IconeEstado cor={f.cor} tamanho={14} />
              <span className="numero">{f.quantidade}</span> {f.rotulo}
            </p>
            <p className="distribuicao__descricao">{f.descricao}</p>
          </li>
        ))}
      </ul>
    </section>
  )
}
