import { useState, type FormEvent, type ReactNode } from 'react'
import { ErroApi, gerarNota, obterConvenio, registrarRevisao } from '../../api/cliente'
import type { ConvenioDetalhe, Nota, StatusRevisao } from '../../api/tipos'
import { useConsulta } from '../../api/useConsulta'
import { Aviso } from '../../componentes/Aviso'
import { SeloCor } from '../../componentes/SeloCor'
import {
  formatarData,
  formatarDataHora,
  formatarHaDias,
  formatarMoeda,
  formatarPercentual,
  formatarPrazo,
  larguraPercentual,
  rotuloGeradoPor,
  rotuloStatusRevisao,
  textoLegivel,
} from '../../formatacao/formatos'
import './detalhe.css'

interface Props {
  nrConvenio: string
  /** Avisa a tela do painel que a revisão mudou (a lista mostra o status). */
  aoRevisar: () => void
}

function mensagem(erro: unknown, padrao: string): string {
  return erro instanceof ErroApi ? erro.message : padrao
}

function Valor({ rotulo, children, destaque }: { rotulo: string; children: ReactNode; destaque?: boolean }) {
  return (
    <div className="valor">
      <dt>{rotulo}</dt>
      <dd className={destaque ? 'valor--destaque' : undefined}>{children}</dd>
    </div>
  )
}

function Progresso({ convenio }: { convenio: ConvenioDetalhe }) {
  return (
    <div className="progresso">
      <div
        className="progresso__trilho"
        role="img"
        aria-label={`Liberado ${formatarPercentual(convenio.pct_liberado)}; tempo decorrido ${formatarPercentual(convenio.pct_tempo)}`}
      >
        <div
          className={`progresso__barra progresso__barra--${convenio.cor.toLowerCase()}`}
          style={{ width: larguraPercentual(convenio.pct_liberado) }}
        />
        {convenio.pct_tempo != null && (
          <div className="progresso__marca" style={{ left: larguraPercentual(convenio.pct_tempo) }} />
        )}
      </div>
      <div className="progresso__legenda">
        <span>Liberado {formatarPercentual(convenio.pct_liberado)}</span>
        <span className={`motivo--${convenio.cor.toLowerCase()}`}>
          Tempo decorrido {formatarPercentual(convenio.pct_tempo)}
        </span>
      </div>
    </div>
  )
}

function ProximosPassos({ acoes }: { acoes: string[] }) {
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
    <section className="passos" aria-labelledby="titulo-passos">
      <div className="passos__topo">
        <h3 id="titulo-passos">Próximos passos</h3>
        <span className="texto-suave">
          {feitos.size} de {acoes.length} marcados
        </span>
      </div>
      <ul className="passos__lista">
        {acoes.map((acao, indice) => (
          <li key={acao}>
            <label className={`caixa caixa--passo${feitos.has(indice) ? ' caixa--feita' : ''}`}>
              <input type="checkbox" checked={feitos.has(indice)} onChange={() => alternar(indice)} />
              <span>{acao}</span>
            </label>
          </li>
        ))}
      </ul>
      <p className="nota-rodape">
        Ações sugeridas pelo sistema a partir da regra que acionou o alerta. As marcações valem só nesta
        tela; registre a revisão abaixo para guardar.
      </p>
    </section>
  )
}

function NotaDeAcao({ nrConvenio }: { nrConvenio: string }) {
  const [nota, setNota] = useState<Nota | null>(null)
  const [gerando, setGerando] = useState(false)
  const [erro, setErro] = useState<string | null>(null)

  async function gerar() {
    setGerando(true)
    setErro(null)
    try {
      setNota(await gerarNota(nrConvenio))
    } catch (falha) {
      setErro(mensagem(falha, 'Não foi possível gerar a nota agora.'))
    } finally {
      setGerando(false)
    }
  }

  return (
    <section className="nota" aria-labelledby="titulo-nota" aria-busy={gerando}>
      <div className="passos__topo">
        <h3 id="titulo-nota">Nota de ação</h3>
        {nota && <span className="texto-suave">{rotuloGeradoPor(nota.gerado_por)}</span>}
      </div>
      {nota ? (
        <>
          <p className="nota__texto">{nota.texto}</p>
          <p className="nota-rodape">
            {nota.fonte}
            {nota.requer_revisao && ' Sugestão: confira os números antes de agir.'}
          </p>
          <button type="button" className="botao botao--secundario" onClick={gerar} disabled={gerando}>
            {gerando ? 'Gerando…' : 'Gerar de novo'}
          </button>
        </>
      ) : (
        <>
          <p className="texto-suave">
            Um texto curto com o que vence, quanto falta liberar e o que fazer, redigido a partir dos
            números do sistema.
          </p>
          <button type="button" className="botao botao--secundario" onClick={gerar} disabled={gerando}>
            {gerando ? 'Gerando… (até 10 s)' : 'Gerar nota de ação'}
          </button>
        </>
      )}
      {erro && <Aviso>{erro}</Aviso>}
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
      setErro(mensagem(falha, 'Não foi possível registrar a revisão.'))
    } finally {
      setEnviando(false)
    }
  }

  const revisao = convenio.revisao
  return (
    <form className="revisao" onSubmit={enviar} aria-labelledby="titulo-revisao">
      <h3 id="titulo-revisao">Revisão do gestor</h3>
      <p className="texto-suave">
        {revisao
          ? `${rotuloStatusRevisao(revisao.status)} por ${revisao.revisado_por} em ${formatarDataHora(revisao.revisado_em)}.`
          : 'Ainda não revisado.'}
        {revisao?.observacao && <span className="revisao__obs">“{revisao.observacao}”</span>}
      </p>
      <fieldset className="chips">
        <legend className="visualmente-oculto">Status da revisão</legend>
        {STATUS.map((opcao) => (
          <label key={opcao.valor} className={`chip${status === opcao.valor ? ' chip--ativo' : ''}`}>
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
      <label className="campo">
        <span className="campo__rotulo">Observação (opcional)</span>
        <textarea
          className="campo__entrada campo__entrada--area"
          value={observacao}
          onChange={(e) => setObservacao(e.target.value)}
          maxLength={500}
          rows={2}
          placeholder="Ex.: ofício de prorrogação enviado"
        />
      </label>
      {erro && <Aviso>{erro}</Aviso>}
      {ok && <Aviso tipo="info">Revisão registrada.</Aviso>}
      <button type="submit" className="botao botao--primario botao--largo" disabled={enviando}>
        {enviando ? 'Registrando…' : 'Registrar revisão'}
      </button>
    </form>
  )
}

export function PainelDetalhe({ nrConvenio, aoRevisar }: Props) {
  const { dados: convenio, carregando, erro, recarregar } = useConsulta(nrConvenio, (sinal) =>
    obterConvenio(nrConvenio, sinal),
  )

  if (erro) {
    return (
      <aside className="detalhe" aria-label="Detalhe do convênio">
        <Aviso acao={{ rotulo: 'Tentar de novo', aoClicar: recarregar }}>{erro.message}</Aviso>
      </aside>
    )
  }
  if (!convenio || convenio.nr_convenio !== nrConvenio) {
    return (
      <aside className="detalhe detalhe--carregando" aria-label="Detalhe do convênio" aria-busy={carregando}>
        <div className="esqueleto esqueleto--titulo" />
        <div className="esqueleto" />
        <div className="esqueleto" />
      </aside>
    )
  }

  const subtitulo = [convenio.tipo_instrumento, convenio.orgao_concedente ?? convenio.orgao_superior]
    .filter(Boolean)
    .map(textoLegivel)
    .join(' · ')

  return (
    <aside className="detalhe" aria-labelledby="titulo-detalhe" aria-busy={carregando}>
      <div className="detalhe__topo">
        <SeloCor cor={convenio.cor} rotulo={convenio.cor_rotulo} />
        <span className="texto-suave">Nº {convenio.nr_convenio}</span>
      </div>
      <h2 id="titulo-detalhe" className="detalhe__titulo">
        {textoLegivel(convenio.objeto)}
      </h2>
      <p className="texto-suave">{subtitulo}</p>
      <p className={`detalhe__motivo motivo--${convenio.cor.toLowerCase()}`}>
        {convenio.motivo} <span className="texto-suave">({convenio.regra})</span>
      </p>

      <dl className="valores">
        <Valor rotulo="Valor global">{formatarMoeda(convenio.valor_global)}</Valor>
        <Valor rotulo="Contrapartida">{formatarMoeda(convenio.valor_contrapartida)}</Valor>
        <Valor rotulo="Liberado pela União">
          {formatarMoeda(convenio.valor_liberado)} · {formatarPercentual(convenio.pct_liberado)}
        </Valor>
        <Valor rotulo="Falta liberar" destaque={convenio.cor === 'VERMELHO'}>
          {formatarMoeda(convenio.saldo_a_liberar)}
        </Valor>
        <Valor rotulo="Fim da vigência">
          {formatarData(convenio.fim_vigencia)} · {formatarPrazo(convenio.dias_para_vencer)}
        </Valor>
        <Valor rotulo="Última liberação">
          {formatarHaDias(convenio.dias_sem_liberacao)}
          {convenio.data_ultima_liberacao && (
            <span className="valor__sub">{formatarData(convenio.data_ultima_liberacao)}</span>
          )}
        </Valor>
        <Valor rotulo={convenio.limite_prestacao_eh_estimado ? 'Prestação de contas (estimada)' : 'Prestação de contas'}>
          {formatarData(convenio.limite_prestacao_estimado)}
        </Valor>
        <Valor rotulo="Situação no portal">{textoLegivel(convenio.situacao)}</Valor>
      </dl>

      <Progresso convenio={convenio} />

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

      <ProximosPassos key={`passos-${convenio.nr_convenio}`} acoes={convenio.acoes_sugeridas} />
      <NotaDeAcao key={`nota-${convenio.nr_convenio}`} nrConvenio={convenio.nr_convenio} />
      <RevisaoGestor
        key={`revisao-${convenio.nr_convenio}`}
        convenio={convenio}
        aoRevisar={() => {
          recarregar()
          aoRevisar()
        }}
      />

      <p className="nota-rodape">
        {convenio.limitacao} Regra {convenio.regra_versao}. {convenio.fonte}
      </p>
    </aside>
  )
}
