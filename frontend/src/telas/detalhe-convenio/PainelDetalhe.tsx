import { useState, type FormEvent, type ReactNode } from 'react'
import { ErroApi, gerarNota, obterConvenio, registrarRevisao } from '../../api/cliente'
import type { ConvenioDetalhe, Nota, StatusRevisao } from '../../api/tipos'
import { useConsulta } from '../../api/useConsulta'
import { Aviso } from '../../componentes/Aviso'
import { IconeFechar, IconeMaia } from '../../componentes/Icones'
import { SeloCor } from '../../componentes/SeloCor'
import {
  formatarData,
  formatarDataHora,
  formatarHaDias,
  formatarMoeda,
  formatarPercentual,
  formatarQuantidadeDias,
  larguraPercentual,
  rotuloStatusRevisao,
  textoLegivel,
} from '../../formatacao/formatos'
import './detalhe.css'

interface Props {
  nrConvenio: string
  aoFechar: () => void
  /** Avisa o painel que a revisão mudou (a lista mostra o status). */
  aoRevisar: () => void
}

function mensagem(erro: unknown, padrao: string): string {
  return erro instanceof ErroApi ? erro.message : padrao
}

function venceEm(dias: number | null): string {
  if (dias == null) return '—'
  if (dias > 0) return formatarQuantidadeDias(dias)
  if (dias === 0) return 'hoje'
  return `venceu há ${formatarQuantidadeDias(-dias)}`
}

function Valor({ rotulo, children, destaque }: { rotulo: string; children: ReactNode; destaque?: boolean }) {
  return (
    <div className="valor">
      <dt>{rotulo}</dt>
      <dd className={`numero${destaque ? ' valor--destaque' : ''}`}>{children}</dd>
    </div>
  )
}

function Progresso({ convenio }: { convenio: ConvenioDetalhe }) {
  const classe = convenio.cor.toLowerCase()
  return (
    <div className="progresso">
      <div className="progresso__legenda numero">
        <span>
          <b>{formatarPercentual(convenio.pct_liberado)}</b> liberado
        </span>
        <span className={`motivo--${classe}`}>
          <b>{formatarPercentual(convenio.pct_tempo)}</b> do prazo já passou
        </span>
      </div>
      <div
        className="progresso__trilho"
        role="img"
        aria-label={`Liberado ${formatarPercentual(convenio.pct_liberado)}; tempo decorrido ${formatarPercentual(convenio.pct_tempo)}`}
      >
        <div className="progresso__barra" style={{ width: larguraPercentual(convenio.pct_liberado) }} />
        {convenio.pct_tempo != null && (
          <div className={`progresso__marca progresso__marca--${classe}`} style={{ left: larguraPercentual(convenio.pct_tempo) }} />
        )}
      </div>
    </div>
  )
}

function PlanoDeAcao({ acoes }: { acoes: string[] }) {
  const [feitos, setFeitos] = useState<ReadonlySet<number>>(new Set())
  if (acoes.length === 0) return null
  function alternar(indice: number) {
    setFeitos((atual) => {
      const novo = new Set(atual)
      if (novo.has(indice)) novo.delete(indice)
      else novo.add(indice)
      return novo
    })
  }
  return (
    <section aria-labelledby="titulo-plano">
      <div className="detalhe__secao-topo">
        <h3 id="titulo-plano" className="sobretitulo">
          Plano de ação
        </h3>
        <span className="detalhe__contagem" aria-live="polite">
          {feitos.size} de {acoes.length} feito{acoes.length === 1 ? '' : 's'}
        </span>
      </div>
      <ul className="plano">
        {acoes.map((acao, indice) => (
          <li key={acao}>
            <label className={`caixa${feitos.has(indice) ? ' caixa--feita' : ''}`}>
              <input type="checkbox" checked={feitos.has(indice)} onChange={() => alternar(indice)} />
              <span>{acao}</span>
            </label>
          </li>
        ))}
      </ul>
      <p className="nota-rodape">
        Ações sugeridas pelo sistema a partir da regra que acionou o alerta. As marcações valem só nesta tela;
        registre a revisão abaixo para guardar.
      </p>
    </section>
  )
}

function NotaDeAcao({ convenio, aoRevisar }: { convenio: ConvenioDetalhe; aoRevisar: () => void }) {
  const [nota, setNota] = useState<Nota | null>(null)
  const [gerando, setGerando] = useState(false)
  const [erro, setErro] = useState(false)
  const [marcando, setMarcando] = useState(false)
  const [marcado, setMarcado] = useState<string | null>(null)

  async function gerar() {
    setGerando(true)
    setErro(false)
    try {
      setNota(await gerarNota(convenio.nr_convenio))
    } catch {
      setErro(true)
    } finally {
      setGerando(false)
    }
  }

  async function marcarRevisado() {
    setMarcando(true)
    setMarcado(null)
    try {
      await registrarRevisao(convenio.nr_convenio, 'revisado', null)
      setMarcado('Marcado como revisado.')
      aoRevisar()
    } catch (falha) {
      setMarcado(mensagem(falha, 'Não foi possível marcar como revisado. Tente de novo.'))
    } finally {
      setMarcando(false)
    }
  }

  const porIa = nota?.gerado_por.startsWith('llm:') ?? false

  return (
    <section className="nota" aria-labelledby="titulo-nota" aria-busy={gerando}>
      <h3 id="titulo-nota" className="sobretitulo nota__titulo">
        <span className="nota__icone">
          <IconeMaia tamanho={13} />
        </span>
        Nota de ação · MaIA
      </h3>
      <div aria-live="polite">
        {gerando ? (
          <p className="nota__texto texto-apoio">Redigindo a nota a partir dos números do convênio (até 10 s)…</p>
        ) : nota ? (
          <>
            <p className="nota__texto">{nota.texto}</p>
            <p className="nota__fonte">
              {porIa ? 'Redigida pela MaIA a partir dos números do sistema' : 'Texto padrão do sistema (MaIA indisponível)'}
              {' · '}
              {nota.fonte}
              {nota.requer_revisao && ' Confira os números antes de agir.'}
            </p>
          </>
        ) : erro ? (
          <Aviso>A nota não pôde ser gerada agora. Os números e o plano de ação continuam valendo.</Aviso>
        ) : (
          <p className="nota__texto texto-apoio">
            Um texto curto com o que vence, quanto falta liberar e o que fazer primeiro, redigido a partir dos números
            do sistema.
          </p>
        )}
      </div>
      <div className="nota__acoes">
        {nota ? (
          <>
            <button type="button" className="botao botao--primario" onClick={marcarRevisado} disabled={marcando}>
              {marcando ? 'Marcando…' : 'Marcar como revisado'}
            </button>
            <button type="button" className="botao botao--terciario" onClick={gerar} disabled={gerando}>
              Gerar outra nota
            </button>
          </>
        ) : (
          <button type="button" className="botao botao--primario" onClick={gerar} disabled={gerando}>
            {gerando ? 'Gerando…' : erro ? 'Tentar de novo' : 'Gerar nota de ação'}
          </button>
        )}
      </div>
      {marcado && (
        <p className="nota__fonte" role="status">
          {marcado}
        </p>
      )}
      <p className="nota__fonte">A MaIA só redige; a decisão é do gestor.</p>
    </section>
  )
}

const STATUS: { valor: StatusRevisao; rotulo: string }[] = [
  { valor: 'revisado', rotulo: 'Revisado' },
  { valor: 'em_acao', rotulo: 'Em ação' },
  { valor: 'resolvido', rotulo: 'Resolvido' },
]

function RevisaoGestor({ convenio, aoRevisar }: { convenio: ConvenioDetalhe; aoRevisar: () => void }) {
  const [status, setStatus] = useState<StatusRevisao>(convenio.revisao?.status ?? 'revisado')
  const [observacao, setObservacao] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [erro, setErro] = useState<string | null>(null)
  const [ok, setOk] = useState(false)

  async function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    setEnviando(true)
    setErro(null)
    setOk(false)
    try {
      await registrarRevisao(convenio.nr_convenio, status, observacao.trim() || null)
      setObservacao('')
      setOk(true)
      aoRevisar()
    } catch (falha) {
      setErro(mensagem(falha, 'Não foi possível registrar a revisão. Tente de novo.'))
    } finally {
      setEnviando(false)
    }
  }

  const revisao = convenio.revisao
  return (
    <form className="revisao" onSubmit={enviar} aria-labelledby="titulo-revisao">
      <h3 id="titulo-revisao" className="sobretitulo">
        Revisão do gestor
      </h3>
      <p className="texto-apoio revisao__estado">
        {revisao
          ? `${rotuloStatusRevisao(revisao.status)} por ${revisao.revisado_por} em ${formatarDataHora(revisao.revisado_em)}.`
          : 'Ainda não revisado.'}
        {revisao?.observacao && <span className="revisao__obs">“{revisao.observacao}”</span>}
      </p>
      <fieldset className="segmentos">
        <legend className="visualmente-oculto">Status da revisão</legend>
        {STATUS.map((opcao) => (
          <label key={opcao.valor} className={`segmento${status === opcao.valor ? ' segmento--ativo' : ''}`}>
            <input
              type="radio"
              name="status-revisao"
              value={opcao.valor}
              checked={status === opcao.valor}
              onChange={() => setStatus(opcao.valor)}
              className="visualmente-oculto"
            />
            {opcao.rotulo}
          </label>
        ))}
      </fieldset>
      <div className="campo">
        <label className="campo__rotulo" htmlFor="revisao-observacao">
          Observação (opcional)
        </label>
        <textarea
          id="revisao-observacao"
          className="campo__entrada campo__entrada--area"
          value={observacao}
          onChange={(e) => setObservacao(e.target.value)}
          maxLength={500}
          rows={2}
          placeholder="Ex.: ofício de prorrogação enviado"
        />
      </div>
      {erro && <Aviso>{erro}</Aviso>}
      {ok && <Aviso tipo="info">Revisão registrada.</Aviso>}
      <button type="submit" className="botao botao--secundario" disabled={enviando}>
        {enviando ? 'Registrando…' : 'Registrar revisão'}
      </button>
    </form>
  )
}

function Topo({ texto, aoFechar }: { texto: string; aoFechar: () => void }) {
  return (
    <header className="gaveta__topo">
      <span className="detalhe__identificacao">{texto}</span>
      <button type="button" className="botao-icone" onClick={aoFechar} aria-label="Fechar detalhe">
        <IconeFechar />
      </button>
    </header>
  )
}

export function PainelDetalhe({ nrConvenio, aoFechar, aoRevisar }: Props) {
  const { dados: convenio, carregando, erro, recarregar } = useConsulta(nrConvenio, (sinal) =>
    obterConvenio(nrConvenio, sinal),
  )

  if (erro || !convenio || convenio.nr_convenio !== nrConvenio) {
    return (
      <>
        <Topo texto={`Nº ${nrConvenio}`} aoFechar={aoFechar} />
        <div className="gaveta__corpo detalhe" aria-busy={carregando}>
          <h2 id="titulo-detalhe" className="visualmente-oculto">
            Convênio nº {nrConvenio}
          </h2>
          {erro ? (
            <Aviso acao={{ rotulo: 'Tentar de novo', aoClicar: recarregar }}>
              Não foi possível abrir o convênio. {erro.message}
            </Aviso>
          ) : (
            <div>
              <span className="visualmente-oculto">Carregando o convênio…</span>
              <div className="esqueleto" style={{ width: 96 }} />
              <div className="esqueleto esqueleto--titulo" />
              <div className="esqueleto" />
              <div className="esqueleto" />
            </div>
          )}
        </div>
      </>
    )
  }

  const orgao = textoLegivel(convenio.orgao_concedente ?? convenio.orgao_superior)
  const classe = convenio.cor.toLowerCase()
  const aoMudarRevisao = () => {
    recarregar()
    aoRevisar()
  }

  return (
    <>
      <Topo texto={`Nº ${convenio.nr_convenio} · ${orgao}`} aoFechar={aoFechar} />
      <div className="gaveta__corpo detalhe" aria-busy={carregando}>
        <div>
          <SeloCor cor={convenio.cor} rotulo={convenio.cor_rotulo} />
          <h2 id="titulo-detalhe" className="detalhe__titulo">
            {textoLegivel(convenio.objeto)}
          </h2>
          {convenio.tipo_instrumento && (
            <p className="detalhe__sub">
              {textoLegivel(convenio.tipo_instrumento)} · {textoLegivel(convenio.situacao)}
            </p>
          )}
          <p className={`detalhe__motivo motivo--${classe}`}>
            Por que está em {convenio.cor_rotulo}: {convenio.motivo}
          </p>
        </div>

        <section aria-labelledby="titulo-numeros">
          <h3 id="titulo-numeros" className="sobretitulo detalhe__secao-titulo">
            Números da obra
          </h3>
          <dl className="valores">
            <Valor rotulo="Valor global">{formatarMoeda(convenio.valor_global)}</Valor>
            <Valor rotulo="Liberado pela União">{formatarMoeda(convenio.valor_liberado)}</Valor>
            <Valor rotulo="Falta liberar" destaque={convenio.cor === 'VERMELHO'}>
              {formatarMoeda(convenio.saldo_a_liberar)}
            </Valor>
            <Valor rotulo="Vence em">
              {venceEm(convenio.dias_para_vencer)}
              <span className="valor__sub">{formatarData(convenio.fim_vigencia)}</span>
            </Valor>
            <Valor rotulo="Última liberação">
              {formatarHaDias(convenio.dias_sem_liberacao)}
              {convenio.data_ultima_liberacao && (
                <span className="valor__sub">{formatarData(convenio.data_ultima_liberacao)}</span>
              )}
            </Valor>
            <Valor rotulo={convenio.limite_prestacao_eh_estimado ? 'Prestação de contas (estimada)' : 'Prestação de contas'}>
              {convenio.limite_prestacao_estimado ? `até ${formatarData(convenio.limite_prestacao_estimado)}` : '—'}
            </Valor>
            <Valor rotulo="Contrapartida">{formatarMoeda(convenio.valor_contrapartida)}</Valor>
          </dl>
          <Progresso convenio={convenio} />
        </section>

        {convenio.ressalvas.length > 0 && (
          <div className="ressalvas">
            <p className="ressalvas__titulo">Não deu para verificar:</p>
            <ul>
              {convenio.ressalvas.map((ressalva) => (
                <li key={ressalva}>{ressalva}</li>
              ))}
            </ul>
          </div>
        )}

        <PlanoDeAcao key={`plano-${convenio.nr_convenio}`} acoes={convenio.acoes_sugeridas} />
        <NotaDeAcao key={`nota-${convenio.nr_convenio}`} convenio={convenio} aoRevisar={aoMudarRevisao} />
        <RevisaoGestor key={`revisao-${convenio.nr_convenio}`} convenio={convenio} aoRevisar={aoMudarRevisao} />

        <p className="nota-rodape">
          {convenio.limitacao} Regra {convenio.regra_versao} ({convenio.regra}). {convenio.fonte}
        </p>
      </div>
    </>
  )
}
