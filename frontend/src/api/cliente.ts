// Cliente HTTP da API. Todas as rotas ficam sob /api, no mesmo domínio do front.
// O token do login mockado fica só no sessionStorage: some quando a aba fecha.

import type {
  ConvenioDetalhe,
  ConvenioResumo,
  FiltrosConvenios,
  Indicadores,
  Nota,
  Pagina,
  RespostaChat,
  Revisao,
  StatusRevisao,
  TokenSaida,
} from './tipos'

const BASE = '/api'
const CHAVE_SESSAO = 'monitor.sessao'

export class ErroApi extends Error {
  readonly status: number
  readonly codigo: string

  constructor(status: number, codigo: string, mensagem: string) {
    super(mensagem)
    this.name = 'ErroApi'
    this.status = status
    this.codigo = codigo
  }
}

const MENSAGEM_SEM_CONEXAO = 'Não foi possível falar com o servidor. Confira a conexão e tente de novo.'

// ------------------------------------------------------------------ sessão
export function lerSessao(): TokenSaida | null {
  try {
    const bruto = sessionStorage.getItem(CHAVE_SESSAO)
    if (!bruto) return null
    const sessao = JSON.parse(bruto) as TokenSaida
    if (!sessao.access_token || Date.parse(sessao.expira_em) <= Date.now()) {
      sessionStorage.removeItem(CHAVE_SESSAO)
      return null
    }
    return sessao
  } catch {
    return null
  }
}

function gravarSessao(sessao: TokenSaida): void {
  sessionStorage.setItem(CHAVE_SESSAO, JSON.stringify(sessao))
}

export function limparSessao(): void {
  sessionStorage.removeItem(CHAVE_SESSAO)
}

type OuvinteSessao = () => void
let aoExpirar: OuvinteSessao | null = null

/** Chamado quando a API responde 401 numa rota protegida. */
export function definirAoExpirar(ouvinte: OuvinteSessao | null): void {
  aoExpirar = ouvinte
}

// ------------------------------------------------------------- requisição
async function requisitar<T>(
  caminho: string,
  init: RequestInit & { autenticado?: boolean } = {},
): Promise<T> {
  const { autenticado = true, headers, ...resto } = init
  const cabecalhos = new Headers(headers)
  cabecalhos.set('Accept', 'application/json')
  if (autenticado) {
    const sessao = lerSessao()
    if (!sessao) {
      aoExpirar?.()
      throw new ErroApi(401, 'nao_autenticado', 'Sua sessão expirou. Entre de novo.')
    }
    cabecalhos.set('Authorization', `Bearer ${sessao.access_token}`)
  }

  let resposta: Response
  try {
    resposta = await fetch(`${BASE}${caminho}`, { ...resto, headers: cabecalhos })
  } catch (erro) {
    if (erro instanceof DOMException && erro.name === 'AbortError') throw erro
    throw new ErroApi(0, 'sem_conexao', MENSAGEM_SEM_CONEXAO)
  }

  if (resposta.ok) return (await resposta.json()) as T

  let codigo = 'erro_http'
  let detalhe = 'Não foi possível concluir a operação.'
  try {
    const corpo = (await resposta.json()) as { detail?: unknown; codigo?: unknown }
    if (typeof corpo.codigo === 'string') codigo = corpo.codigo
    if (typeof corpo.detail === 'string') detalhe = corpo.detail
  } catch {
    // corpo não é JSON (proxy fora do ar, por exemplo)
    if (resposta.status >= 500) detalhe = MENSAGEM_SEM_CONEXAO
  }
  if (resposta.status === 401 && autenticado) {
    limparSessao()
    aoExpirar?.()
  }
  throw new ErroApi(resposta.status, codigo, detalhe)
}

function corpoJson(dados: unknown): RequestInit {
  return {
    body: JSON.stringify(dados),
    headers: { 'Content-Type': 'application/json' },
  }
}

// --------------------------------------------------------------- endpoints
export async function entrar(login: string, senha: string): Promise<TokenSaida> {
  const sessao = await requisitar<TokenSaida>('/auth/login', {
    method: 'POST',
    autenticado: false,
    ...corpoJson({ login, senha }),
  })
  gravarSessao(sessao)
  return sessao
}

export function obterIndicadores(sinal?: AbortSignal): Promise<Indicadores> {
  return requisitar('/indicadores', { signal: sinal })
}

export function listarConvenios(
  filtros: FiltrosConvenios,
  sinal?: AbortSignal,
): Promise<Pagina<ConvenioResumo>> {
  const parametros = new URLSearchParams()
  if (filtros.cor) parametros.append('cor', filtros.cor)
  if (filtros.busca) parametros.set('busca', filtros.busca)
  if (filtros.pagina) parametros.set('pagina', String(filtros.pagina))
  if (filtros.tamanho) parametros.set('tamanho', String(filtros.tamanho))
  const consulta = parametros.toString()
  return requisitar(`/convenios${consulta ? `?${consulta}` : ''}`, { signal: sinal })
}

/** Só o total importa aqui: quantos convênios pedem atenção (vermelho, amarelo, indeterminado). */
export function contarAlertas(sinal?: AbortSignal): Promise<Pagina<ConvenioResumo>> {
  return requisitar('/alertas?tamanho=1', { signal: sinal })
}

export function obterConvenio(nr: string, sinal?: AbortSignal): Promise<ConvenioDetalhe> {
  return requisitar(`/convenios/${encodeURIComponent(nr)}`, { signal: sinal })
}

export function registrarRevisao(
  nr: string,
  status: StatusRevisao,
  observacao: string | null,
): Promise<Revisao> {
  return requisitar(`/convenios/${encodeURIComponent(nr)}/revisao`, {
    method: 'PATCH',
    ...corpoJson({ status, observacao }),
  })
}

export function gerarNota(nr: string): Promise<Nota> {
  return requisitar(`/assistente/nota/${encodeURIComponent(nr)}`, { method: 'POST' })
}

export function perguntar(pergunta: string): Promise<RespostaChat> {
  return requisitar('/assistente/perguntar', {
    method: 'POST',
    ...corpoJson({ pergunta }),
  })
}
