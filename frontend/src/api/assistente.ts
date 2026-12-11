// Cliente das rotas do assistente. O front só exibe: números, cor e textos vêm prontos da API.

const BASE = import.meta.env.VITE_API_URL ?? '/api'

export type Cor = 'VERMELHO' | 'AMARELO' | 'VERDE'

export interface ConvenioCard {
  nr_convenio: string
  objeto: string
  orgao_superior: string
  cor: Cor
  motivo: string
  valor_global: number
  valor_liberado: number
  falta_liberar: number
  pct_liberado: number
  pct_tempo: number
  fim_vigencia: string
  dias_para_vencer: number
  dias_sem_liberacao: number | null
}

export interface RespostaChat {
  texto: string
  convenios: ConvenioCard[]
  fonte: string
  gerado_por: string
}

export interface NotaAcao {
  nr_convenio: string
  texto: string
  fonte: string
  gerado_por: string
}

export class ErroApi extends Error {
  status: number

  constructor(status: number, mensagem: string) {
    super(mensagem)
    this.status = status
  }
}

async function postar<T>(caminho: string, corpo?: unknown): Promise<T> {
  let resposta: Response
  try {
    resposta = await fetch(`${BASE}${caminho}`, {
      method: 'POST',
      headers: corpo === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: corpo === undefined ? undefined : JSON.stringify(corpo),
    })
  } catch {
    throw new ErroApi(0, 'Não foi possível falar com o servidor.')
  }
  if (!resposta.ok) {
    throw new ErroApi(resposta.status, await mensagemDeErro(resposta))
  }
  return (await resposta.json()) as T
}

async function mensagemDeErro(resposta: Response): Promise<string> {
  if (resposta.status === 422) return 'A pergunta precisa ter de 3 a 500 caracteres.'
  try {
    const corpo = (await resposta.json()) as { detail?: unknown }
    if (typeof corpo.detail === 'string') return corpo.detail
  } catch {
    // corpo sem JSON: cai na mensagem genérica
  }
  return 'O assistente não respondeu. Tente de novo.'
}

export function perguntar(pergunta: string): Promise<RespostaChat> {
  return postar<RespostaChat>('/assistente/perguntar', { pergunta })
}

export function gerarNota(nrConvenio: string): Promise<NotaAcao> {
  return postar<NotaAcao>(`/assistente/nota/${encodeURIComponent(nrConvenio)}`)
}

/** "llm:claude-haiku-5-5" -> redigido por IA; "template" -> texto padrão do sistema. */
export function geradoPorIa(geradoPor: string): boolean {
  return geradoPor.startsWith('llm:')
}
