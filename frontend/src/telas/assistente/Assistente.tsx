import { useEffect, useRef, useState, type FormEvent } from 'react'
import { ErroApi, perguntar } from '../../api/cliente'
import type { ConvenioCitado, RespostaChat } from '../../api/tipos'
import { Gaveta } from '../../componentes/Gaveta'
import { IconeFechar, IconeMaia } from '../../componentes/Icones'
import { SeloCor } from '../../componentes/SeloCor'
import {
  formatarMoeda,
  formatarPercentual,
  formatarQuantidadeDias,
  textoLegivel,
} from '../../formatacao/formatos'
import './assistente.css'

type ConteudoMensagem =
  | { autor: 'usuario'; texto: string }
  | { autor: 'assistente'; resposta: RespostaChat }
  | { autor: 'erro'; texto: string }

type Mensagem = ConteudoMensagem & { id: number }

interface Props {
  /** Abre o detalhe de um convênio citado (o assistente fecha antes). */
  aoAbrirConvenio: (nr: string) => void
}

const ROTULO_COR_PADRAO: Record<ConvenioCitado['cor'], string> = {
  VERMELHO: 'Crítico',
  AMARELO: 'Atenção',
  VERDE: 'No prazo',
  INDETERMINADO: 'Dados insuficientes',
}

const SUGESTOES = [
  'Quais convênios vencem nos próximos 60 dias?',
  'Quanto dinheiro está sob risco?',
  'Algum convênio está há muito tempo sem liberação?',
]

function mensagemDeErro(erro: unknown): string {
  if (erro instanceof ErroApi) {
    if (erro.status === 404 || erro.status === 405) {
      return 'A MaIA ainda não está disponível neste servidor. A nota de ação de cada convênio continua no detalhe.'
    }
    if (erro.status === 422) return 'Escreva uma pergunta entre 3 e 500 caracteres.'
    return `A MaIA não respondeu agora. ${erro.message} Os números do painel continuam valendo.`
  }
  return 'A MaIA não respondeu agora. Tente de novo em alguns segundos.'
}

function venceEm(dias: number | null | undefined): string {
  if (dias == null) return '—'
  if (dias > 0) return formatarQuantidadeDias(dias)
  if (dias === 0) return 'hoje'
  return 'vencida'
}

function CartaoConvenio({ convenio, aoAbrir }: { convenio: ConvenioCitado; aoAbrir: () => void }) {
  const falta = convenio.saldo_a_liberar ?? null
  return (
    <button type="button" className="citado" onClick={aoAbrir} aria-haspopup="dialog">
      <span className="citado__topo">
        <span>
          <span className="citado__titulo">{textoLegivel(convenio.objeto)}</span>
          <span className="citado__meta">
            Nº {convenio.nr_convenio}
            {convenio.orgao_superior && ` · ${convenio.orgao_superior}`}
          </span>
        </span>
        <SeloCor cor={convenio.cor} rotulo={convenio.cor_rotulo ?? ROTULO_COR_PADRAO[convenio.cor]} />
      </span>
      <span className="citado__grade numero">
        <span>
          <span className="citado__rotulo">Liberado / prazo</span>
          <strong>
            {formatarPercentual(convenio.pct_liberado)} / {formatarPercentual(convenio.pct_tempo)}
          </strong>
        </span>
        <span>
          <span className="citado__rotulo">Falta liberar</span>
          <strong>{formatarMoeda(falta)}</strong>
        </span>
        <span>
          <span className="citado__rotulo">Vence em</span>
          <strong>{venceEm(convenio.dias_para_vencer)}</strong>
        </span>
      </span>
      <span className="citado__abrir">Abrir detalhe</span>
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

  useEffect(() => {
    if (aberto) fimDaConversa.current?.scrollIntoView({ block: 'end' })
  }, [mensagens, enviando, aberto])

  useEffect(() => {
    if (aberto) entrada.current?.focus()
  }, [aberto])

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

  return (
    <>
      <button type="button" className="maia-botao" onClick={() => setAberto(true)} aria-haspopup="dialog">
        <span className="maia-botao__icone">
          <IconeMaia />
        </span>
        Pergunte à MaIA
      </button>

      {aberto && (
        <Gaveta rotuloId="titulo-maia" aoFechar={() => setAberto(false)} estreita>
          <header className="gaveta__topo maia__topo">
            <div>
              <h2 id="titulo-maia" className="maia__titulo">
                MaIA
              </h2>
              <p className="maia__sub">Responde com os dados dos convênios do município selecionado.</p>
            </div>
            <button type="button" className="botao-icone" onClick={() => setAberto(false)} aria-label="Fechar a MaIA">
              <IconeFechar />
            </button>
          </header>

          <div className="gaveta__corpo maia__conversa" aria-live="polite" aria-busy={enviando}>
            {mensagens.length === 0 && (
              <p className="maia__vazio">
                Pergunte sobre uma obra, um bairro ou um prazo. A MaIA responde com os números do sistema e cita os
                convênios.
              </p>
            )}
            {mensagens.map((mensagem) => {
              if (mensagem.autor === 'usuario') {
                return (
                  <p key={mensagem.id} className="balao balao--usuario">
                    <span className="visualmente-oculto">Você perguntou: </span>
                    {mensagem.texto}
                  </p>
                )
              }
              if (mensagem.autor === 'erro') {
                return (
                  <p key={mensagem.id} className="aviso aviso--erro" role="alert">
                    {mensagem.texto}
                  </p>
                )
              }
              const { resposta } = mensagem
              const porIa = resposta.gerado_por.startsWith('llm:')
              return (
                <div key={mensagem.id} className="resposta">
                  <p className="resposta__texto">
                    <span className="visualmente-oculto">A MaIA respondeu: </span>
                    {resposta.texto}
                  </p>
                  {resposta.convenios.map((convenio) => (
                    <CartaoConvenio
                      key={convenio.nr_convenio}
                      convenio={convenio}
                      aoAbrir={() => {
                        setAberto(false)
                        aoAbrirConvenio(convenio.nr_convenio)
                      }}
                    />
                  ))}
                  <p className="resposta__fonte">
                    {resposta.fonte} {porIa ? 'Redigida pela MaIA.' : 'Resposta padrão do sistema (MaIA indisponível).'}
                  </p>
                </div>
              )
            })}
            {enviando && <p className="maia__pensando">Consultando os convênios…</p>}

            {!enviando && (
              <div className="maia__sugestoes">
                <p className="sobretitulo">{mensagens.length === 0 ? 'Experimente perguntar' : 'Outras perguntas'}</p>
                {SUGESTOES.map((sugestao) => (
                  <button
                    key={sugestao}
                    type="button"
                    className="maia__sugestao"
                    onClick={() => void enviarPergunta(sugestao)}
                  >
                    {sugestao}
                  </button>
                ))}
              </div>
            )}
            <div ref={fimDaConversa} />
          </div>

          <form className="maia__formulario" onSubmit={enviar}>
            <label className="visualmente-oculto" htmlFor="pergunta-maia">
              Sua pergunta
            </label>
            <input
              ref={entrada}
              id="pergunta-maia"
              className="campo__entrada"
              placeholder="Pergunte sobre uma obra ou convênio"
              value={pergunta}
              onChange={(e) => setPergunta(e.target.value)}
              maxLength={500}
              autoComplete="off"
            />
            <button type="submit" className="botao botao--primario" disabled={enviando || !pergunta.trim()}>
              Perguntar
            </button>
          </form>
        </Gaveta>
      )}
    </>
  )
}
