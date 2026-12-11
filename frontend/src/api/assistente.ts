// Cliente das rotas do assistente. O front só exibe: números, cor e textos vêm prontos da API.

import { obterToken } from './sessao'

const BASE = import.meta.env.VITE_API_URL ?? '/api'

export type Cor = 'VERMELHO' | 'AMARELO' | 'VERDE' | 'INDETERMINADO'

/**
 * Card de convênio devolvido pelo chat.
 * Dinheiro vem como string decimal ("805000.00"); percentuais como string 0–100 ("72.00").
 * Campos podem vir null em convênios INDETERMINADO.
 */
export interface CardChat {
  nr_convenio: string
  objeto: string
  orgao_superior: string
  situacao: string
  cor: Cor
  cor_rotulo: string
  regra: string
  motivo: string
  valor_global: string | null
  valor_liberado: string | null
  saldo_a_liberar: string | null
  valor_sob_risco: string | null
  pct_liberado: string | null
  pct_tempo: string | null
  dias_para_vencer: number | null
  fim_vigencia: string | null
  revisao_status: string | null
  data_referencia: string
  dias_sem_liberacao: number | null
}

export interface RespostaChat {
  texto: string
  convenios: CardChat[]
  fonte: string
  gerado_por: string
  requer_revisao: boolean
}

export interface NotaAcao {
  nr_convenio: string
  texto: string
  fonte: string
  gerado_por: string
  requer_revisao: boolean
}

/** Corpo de erro da API: { detail, codigo } (+ erros[] no 422). */
interface CorpoErro {
  detail?: unknown
  codigo?: unknown
  erros?: { campo: string; mensagem: string }[]
}

export class ErroApi extends Error {
  status: number
  codigo: string | null

  constructor(status: number, mensagem: string, codigo: string | null = null) {
    super(mensagem)
    this.status = status
    this.codigo = codigo
  }
}

async function postar<T>(caminho: string, corpo?: unknown, msg422?: string): Promise<T> {
  const headers: Record<string, string> = {}
  if (corpo !== undefined) headers['Content-Type'] = 'application/json'
  const token = obterToken()
  if (token) headers.Authorization = `Bearer ${token}`

  let resposta: Response
  try {
    resposta = await fetch(`${BASE}${caminho}`, {
      method: 'POST',
      headers,
      body: corpo === undefined ? undefined : JSON.stringify(corpo),
    })
  } catch {
    throw new ErroApi(0, 'Não foi possível falar com o servidor.')
  }
  if (!resposta.ok) throw await erroDe(resposta, msg422)
  return (await resposta.json()) as T
}

async function erroDe(resposta: Response, msg422?: string): Promise<ErroApi> {
  let corpo: CorpoErro = {}
  try {
    corpo = (await resposta.json()) as CorpoErro
  } catch {
    // corpo sem JSON: cai na mensagem genérica
  }
  const codigo = typeof corpo.codigo === 'string' ? corpo.codigo : null
  if (resposta.status === 401) {
    return new ErroApi(401, 'Sessão expirada. Entre de novo.', codigo)
  }
  if (resposta.status === 422 && msg422) return new ErroApi(422, msg422, codigo)
  const mensagem =
    typeof corpo.detail === 'string' ? corpo.detail : 'O assistente não respondeu. Tente de novo.'
  return new ErroApi(resposta.status, mensagem, codigo)
}

export function perguntar(pergunta: string): Promise<RespostaChat> {
  return postar<RespostaChat>(
    '/assistente/perguntar',
    { pergunta },
    'A pergunta precisa ter de 3 a 500 caracteres.',
  )
}

export function gerarNota(nrConvenio: string): Promise<NotaAcao> {
  return postar<NotaAcao>(`/assistente/nota/${encodeURIComponent(nrConvenio)}`)
}

/** "llm:claude-haiku-5-5" -> redigido por IA; "template" -> texto padrão do sistema. */
export function geradoPorIa(geradoPor: string): boolean {
  return geradoPor.startsWith('llm:')
}
