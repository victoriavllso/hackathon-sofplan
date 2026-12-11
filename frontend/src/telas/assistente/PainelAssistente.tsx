import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ErroApi, geradoPorIa, perguntar } from '../../api/assistente'
import type { RespostaChat } from '../../api/assistente'
import { CardConvenio } from './CardConvenio'
import './PainelAssistente.css'

type Mensagem =
  | { id: number; tipo: 'pergunta'; texto: string }
  | { id: number; tipo: 'resposta'; resposta: RespostaChat }
  | { id: number; tipo: 'erro'; texto: string }

interface Props {
  onFechar?: () => void
  /** Abre o detalhe do convênio ao clicar num card. */
  onAbrirConvenio?: (nrConvenio: string) => void
}

const MIN = 3
const MAX = 500

export function PainelAssistente({ onFechar, onAbrirConvenio }: Props) {
  const [mensagens, setMensagens] = useState<Mensagem[]>([])
  const [pergunta, setPergunta] = useState('')
  const [enviando, setEnviando] = useState(false)
  const proximoId = useRef(0)
  const fim = useRef<HTMLDivElement>(null)

  useEffect(() => {
    fim.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [mensagens, enviando])

  const texto = pergunta.trim()
  const podeEnviar = !enviando && texto.length >= MIN && texto.length <= MAX

  async function enviar(evento: FormEvent) {
    evento.preventDefault()
    if (!podeEnviar) return
    const id = proximoId.current
    proximoId.current += 2
    setMensagens((atual) => [...atual, { id, tipo: 'pergunta', texto }])
    setPergunta('')
    setEnviando(true)
    try {
      const resposta = await perguntar(texto)
      setMensagens((atual) => [...atual, { id: id + 1, tipo: 'resposta', resposta }])
    } catch (erro) {
      const msg = erro instanceof ErroApi ? erro.message : 'O assistente não respondeu. Tente de novo.'
      setMensagens((atual) => [...atual, { id: id + 1, tipo: 'erro', texto: msg }])
    } finally {
      setEnviando(false)
    }
  }

  return (
    <section className="assistente" aria-label="Assistente de IA">
      <header className="assistente__cabecalho">
        <div>
          <h2 className="assistente__titulo">Assistente de IA</h2>
          <p className="assistente__subtitulo">Responde com os dados dos convênios do município</p>
        </div>
        {onFechar && (
          <button type="button" className="assistente__fechar" onClick={onFechar} aria-label="Fechar">
            ×
          </button>
        )}
      </header>

      <div className="assistente__conversa" aria-live="polite">
        {mensagens.length === 0 && (
          <p className="assistente__vazio">
            Pergunte, por exemplo: "Qual convênio eu preciso olhar primeiro?" ou "Quanto falta
            liberar no 953035?"
          </p>
        )}
        {mensagens.map((m) => {
          if (m.tipo === 'pergunta') {
            return (
              <p key={m.id} className="assistente__pergunta">
                {m.texto}
              </p>
            )
          }
          if (m.tipo === 'erro') {
            return (
              <p key={m.id} className="assistente__erro" role="alert">
                {m.texto}
              </p>
            )
          }
          const r = m.resposta
          return (
            <article key={m.id} className="assistente__resposta">
              <p className="assistente__texto">{r.texto}</p>
              {r.convenios.map((c) => (
                <CardConvenio key={c.nr_convenio} convenio={c} onAbrir={onAbrirConvenio} />
              ))}
              <p className="assistente__rodape">
                {r.fonte}
                {!geradoPorIa(r.gerado_por) && ' Resposta padrão do sistema, sem IA.'}
              </p>
            </article>
          )
        })}
        {enviando && <p className="assistente__carregando">Consultando os convênios…</p>}
        <div ref={fim} />
      </div>

      <form className="assistente__form" onSubmit={enviar}>
        <input
          className="assistente__input"
          value={pergunta}
          onChange={(e) => setPergunta(e.target.value)}
          placeholder="Pergunte sobre uma obra ou convênio"
          maxLength={MAX}
          aria-label="Pergunta"
        />
        <button type="submit" className="assistente__enviar" disabled={!podeEnviar} aria-label="Enviar">
          →
        </button>
      </form>
    </section>
  )
}
