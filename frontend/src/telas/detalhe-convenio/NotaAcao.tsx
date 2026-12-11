import { useEffect, useState } from 'react'
import { ErroApi, gerarNota, geradoPorIa } from '../../api/assistente'
import type { NotaAcao as Nota } from '../../api/assistente'
import './NotaAcao.css'

type Estado =
  | { fase: 'carregando' }
  | { fase: 'pronta'; nota: Nota }
  | { fase: 'erro'; mensagem: string }

/** Bloco da nota de ação no detalhe do convênio. Gera ao abrir e permite gerar de novo. */
export function NotaAcao({ nrConvenio }: { nrConvenio: string }) {
  const [estado, setEstado] = useState<Estado>({ fase: 'carregando' })
  const [versao, setVersao] = useState(0)

  useEffect(() => {
    let ativo = true
    setEstado({ fase: 'carregando' })
    gerarNota(nrConvenio)
      .then((nota) => ativo && setEstado({ fase: 'pronta', nota }))
      .catch((erro: unknown) => {
        const mensagem = erro instanceof ErroApi ? erro.message : 'Não foi possível gerar a nota.'
        if (ativo) setEstado({ fase: 'erro', mensagem })
      })
    return () => {
      ativo = false
    }
  }, [nrConvenio, versao])

  return (
    <section className="nota-acao" aria-label="Nota de ação">
      <header className="nota-acao__cabecalho">
        <h3 className="nota-acao__titulo">Nota de ação</h3>
        {estado.fase === 'pronta' && (
          <span className="nota-acao__origem">
            {geradoPorIa(estado.nota.gerado_por) ? 'Redigida por IA' : 'Texto padrão do sistema'}
          </span>
        )}
      </header>

      {estado.fase === 'carregando' && <p className="nota-acao__info">Gerando a nota…</p>}
      {estado.fase === 'erro' && (
        <p className="nota-acao__erro" role="alert">
          {estado.mensagem}
        </p>
      )}
      {estado.fase === 'pronta' && (
        <>
          <p className="nota-acao__texto">{estado.nota.texto}</p>
          <p className="nota-acao__info">
            {estado.nota.fonte} Revise antes de agir.
          </p>
        </>
      )}

      <button
        type="button"
        className="nota-acao__gerar"
        onClick={() => setVersao((v) => v + 1)}
        disabled={estado.fase === 'carregando'}
      >
        Gerar de novo
      </button>
    </section>
  )
}
