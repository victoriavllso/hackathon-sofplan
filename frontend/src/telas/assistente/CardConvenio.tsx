import type { CardChat } from '../../api/assistente'
import { SeloRisco } from '../../componentes/SeloRisco'
import {
  formatarData,
  formatarDias,
  formatarPct,
  formatarReais,
} from '../../formatacao/formatacao'

interface Props {
  convenio: CardChat
  onAbrir?: (nrConvenio: string) => void
}

export function CardConvenio({ convenio: c, onAbrir }: Props) {
  const conteudo = (
    <>
      <div className="card-convenio__topo">
        <strong className="card-convenio__objeto">{c.objeto}</strong>
        <SeloRisco cor={c.cor} rotulo={c.cor_rotulo} />
      </div>
      <div className="card-convenio__sub">
        Nº {c.nr_convenio} · {c.orgao_superior}
      </div>
      <dl className="card-convenio__dados">
        <div>
          <dt>Liberado / tempo</dt>
          <dd>
            {formatarPct(c.pct_liberado)} / {formatarPct(c.pct_tempo)}
          </dd>
        </div>
        <div>
          <dt>Fim da vigência</dt>
          <dd>{formatarData(c.fim_vigencia)}</dd>
        </div>
        <div>
          <dt>Falta liberar</dt>
          <dd>{formatarReais(c.saldo_a_liberar)}</dd>
        </div>
        {c.dias_sem_liberacao !== null && (
          <div>
            <dt>Última liberação</dt>
            <dd>há {formatarDias(c.dias_sem_liberacao)}</dd>
          </div>
        )}
      </dl>
    </>
  )

  const classe = `card-convenio card-convenio--${c.cor.toLowerCase()}`
  if (!onAbrir) return <article className={classe}>{conteudo}</article>
  return (
    <button type="button" className={classe} onClick={() => onAbrir(c.nr_convenio)}>
      {conteudo}
    </button>
  )
}
