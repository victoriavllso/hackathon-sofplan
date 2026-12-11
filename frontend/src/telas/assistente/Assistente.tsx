import { useEffect, useRef, useState, type FormEvent } from 'react'
import { ErroApi, perguntar } from '../../api/cliente'
import type { ConvenioCitado, RespostaChat } from '../../api/tipos'
import { IconeChat, IconeFechar, IconeSeta } from '../../componentes/Icones'
import { SeloCor } from '../../componentes/SeloCor'
import {
  formatarData,
  formatarHaDias,
  formatarMoeda,
  formatarPercentual,
  rotuloGeradoPor,
  textoLegivel,
} from '../../formatacao/formatos'
import './assistente.css'

type ConteudoMensagem =
  | { autor: 'usuario'; texto: string }
  | { autor: 'assistente'; resposta: RespostaChat }
  | { autor: 'erro'; texto: string }

type Mensagem = ConteudoMensagem & { id: number }

interface Props {
  aoAbrirConvenio: (nr: string) => void
}

const ROTULO_COR_PADRAO: Record<ConvenioCitado['cor'], string> = {
  VERMELHO: 'Crítico',
  AMARELO: 'Atenção',
  VERDE: 'No prazo',
  INDETERMINADO: 'Dados insuficientes',
}

const SUGESTOES = [
  'Quais convênios vencem primeiro?',
  'Quanto dinheiro está sob risco?',
  'Algum convênio está sem execução há muito tempo?',
]

function mensagemDeErro(erro: unknown): string {
  if (erro instanceof ErroApi) {
    if (erro.status === 404 || erro.status === 405) {
      return 'O chat do assistente ainda não está disponível neste servidor. A nota de ação de cada convênio já funciona no painel de detalhe.'
    }
    if (erro.status === 422) return 'Escreva uma pergunta entre 3 e 500 caracteres.'
    return erro.message
  }
  return 'Não foi possível responder agora. Tente de novo.'
}

function CartaoConvenio({ convenio, aoAbrir }: { convenio: ConvenioCitado; aoAbrir: () => void }) {
  const falta = convenio.saldo_a_liberar ?? convenio.valor_sob_risco
  return (
    <button
      type="button"
      className={`cartao-citado cartao-citado--${convenio.cor.toLowerCase()}`}
      onClick={aoAbrir}
    >
      <span className="cartao-citado__topo">
        <span className="cartao-citado__titulo">{textoLegivel(convenio.objeto)}</span>
        <SeloCor cor={convenio.cor} rotulo={convenio.cor_rotulo ?? ROTULO_COR_PADRAO[convenio.cor]} />
      </span>
      <span className="cartao-citado__meta">
        Nº {convenio.nr_convenio}
        {convenio.orgao_superior && ` · ${convenio.orgao_superior}`}
      </span>
      <span className="cartao-citado__grade">
        <span>
          <span className="cartao-citado__rotulo">Executado / tempo</span>
          <strong>
            {formatarPercentual(convenio.pct_liberado)} / {formatarPercentual(convenio.pct_tempo)}
          </strong>
        </span>
        <span>
          <span className="cartao-citado__rotulo">Fim da vigência</span>
          <strong>{formatarData(convenio.fim_vigencia)}</strong>
        </span>
        {falta != null && (
          <span>
            <span className="cartao-citado__rotulo">
              {convenio.saldo_a_liberar != null ? 'Falta liberar' : 'Valor sob risco'}
            </span>
            <strong>{formatarMoeda(falta)}</strong>
          </span>
        )}
        {convenio.dias_sem_liberacao != null && (
          <span>
            <span className="cartao-citado__rotulo">Última liberação</span>
            <strong>{formatarHaDias(convenio.dias_sem_liberacao)}</strong>
          </span>
        )}
      </span>
    </button>
  )
}

export function Assistente({ aoAbrirConvenio }: Props) {
  const [aberto, setAberto] = useState(false)
  const [mensagens, setMensagens] = useState<Mensagem[]>([])
  const [pergunta, setPergunta] = useState('')
  const [enviando, setEnviando] = useState(false)
  const proximoId = useRef(1)
  const fimDaConversa = useRef<HTMLDivElement>(null)
  const entrada = useRef<HTMLInputElement>(null)
  const botaoAbrir = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    fimDaConversa.current?.scrollIntoView({ block: 'end', behavior: 'smooth' })
  }, [mensagens, enviando])

  useEffect(() => {
    if (!aberto) return
    entrada.current?.focus()
    function teclaEsc(evento: KeyboardEvent) {
      if (evento.key === 'Escape') {
        setAberto(false)
        botaoAbrir.current?.focus()
      }
    }
    document.addEventListener('keydown', teclaEsc)
    return () => document.removeEventListener('keydown', teclaEsc)
  }, [aberto])

  function fechar() {
    setAberto(false)
    botaoAbrir.current?.focus()
  }

  function adicionar(mensagem: ConteudoMensagem) {
    const id = proximoId.current++
    setMensagens((atuais) => [...atuais, { ...mensagem, id }])
  }

  async function enviarPergunta(texto: string) {
    const limpa = texto.trim()
    if (!limpa || enviando) return
    adicionar({ autor: 'usuario', texto: limpa })
    setPergunta('')
    setEnviando(true)
    try {
      const resposta = await perguntar(limpa)
      adicionar({ autor: 'assistente', resposta })
    } catch (falha) {
      adicionar({ autor: 'erro', texto: mensagemDeErro(falha) })
    } finally {
      setEnviando(false)
    }
  }

  function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    void enviarPergunta(pergunta)
  }

  if (!aberto) {
    return (
      <button
        ref={botaoAbrir}
        type="button"
        className="assistente-botao"
        onClick={() => setAberto(true)}
        aria-haspopup="dialog"
      >
        <IconeChat />
        Assistente de IA
      </button>
    )
  }

  return (
    <section
      className="assistente"
      role="dialog"
      aria-modal="false"
      aria-labelledby="titulo-assistente"
    >
      <header className="assistente__topo">
        <IconeChat />
        <div>
          <h2 id="titulo-assistente">Assistente de IA</h2>
          <p>Responde com os dados dos convênios do município</p>
        </div>
        <button type="button" className="botao-icone botao-icone--claro" onClick={fechar} aria-label="Fechar assistente">
          <IconeFechar />
        </button>
      </header>

      <div className="assistente__conversa" aria-live="polite" aria-busy={enviando}>
        {mensagens.length === 0 && (
          <div className="assistente__vazio">
            <p>Pergunte sobre uma obra, um bairro ou um prazo. Exemplos:</p>
            <ul>
              {SUGESTOES.map((sugestao) => (
                <li key={sugestao}>
                  <button type="button" className="chip" onClick={() => void enviarPergunta(sugestao)}>
                    {sugestao}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}
        {mensagens.map((mensagem) => {
          if (mensagem.autor === 'usuario') {
            return (
              <p key={mensagem.id} className="balao balao--usuario">
                {mensagem.texto}
              </p>
            )
          }
          if (mensagem.autor === 'erro') {
            return (
              <p key={mensagem.id} className="balao balao--erro" role="alert">
                {mensagem.texto}
              </p>
            )
          }
          const { resposta } = mensagem
          return (
            <div key={mensagem.id} className="balao balao--assistente">
              <p className="balao__texto">{resposta.texto}</p>
              {resposta.convenios.map((convenio) => (
                <CartaoConvenio
                  key={convenio.nr_convenio}
                  convenio={convenio}
                  aoAbrir={() => aoAbrirConvenio(convenio.nr_convenio)}
                />
              ))}
              <p className="balao__fonte">
                {resposta.fonte} {rotuloGeradoPor(resposta.gerado_por)}.
              </p>
            </div>
          )
        })}
        {enviando && (
          <p className="balao balao--assistente balao--digitando">
            <span className="visualmente-oculto">Consultando os convênios…</span>
            <span aria-hidden="true" className="pontinhos">
              <span />
              <span />
              <span />
            </span>
          </p>
        )}
        <div ref={fimDaConversa} />
      </div>

      <form className="assistente__formulario" onSubmit={enviar}>
        <label className="visualmente-oculto" htmlFor="pergunta-assistente">
          Pergunta
        </label>
        <input
          ref={entrada}
          id="pergunta-assistente"
          className="campo__entrada"
          placeholder="Pergunte sobre uma obra ou convênio"
          value={pergunta}
          onChange={(e) => setPergunta(e.target.value)}
          maxLength={500}
          autoComplete="off"
        />
        <button
          type="submit"
          className="botao botao--primario botao--quadrado"
          disabled={enviando || !pergunta.trim()}
          aria-label="Enviar pergunta"
        >
          <IconeSeta />
        </button>
      </form>
    </section>
  )
}
