// Formatos das respostas da API (backend/src/monitor/modulos/*/rota.py e esquemas.py).
// Valores em R$ chegam como texto decimal exato ("805000.00") e percentuais de 0 a 100
// também como texto. O front só exibe: nada aqui é recalculado.

export type Cor = 'VERMELHO' | 'AMARELO' | 'VERDE' | 'INDETERMINADO'

export type Decimal = string

export interface Usuario {
  login: string
  perfil: string
  cod_siafi_ente: string
}

export interface TokenSaida {
  access_token: string
  token_type: 'bearer'
  expira_em: string
  usuario: Usuario
}

export interface Municipio {
  cod_siafi: string
  nome: string
  uf: string
}

export interface Indicadores {
  municipio: Municipio | null
  data_referencia: string
  data_recorte: string
  total: number
  qtd_vermelho: number
  qtd_amarelo: number
  qtd_verde: number
  qtd_indeterminado: number
  qtd_sem_saldo: number
  valor_sob_risco: Decimal
  valor_global_total: Decimal
  antecedencia_media_dias: Decimal | null
  fonte: string
  limitacao: string
}

export interface ConvenioResumo {
  nr_convenio: string
  objeto: string
  orgao_superior: string
  situacao: string
  cor: Cor
  cor_rotulo: string
  regra: string
  motivo: string
  valor_global: Decimal | null
  valor_liberado: Decimal | null
  saldo_a_liberar: Decimal | null
  valor_sob_risco: Decimal | null
  pct_liberado: Decimal | null
  pct_tempo: Decimal | null
  dias_para_vencer: number | null
  fim_vigencia: string | null
  revisao_status: StatusRevisao | null
  data_referencia: string
}

export type StatusRevisao = 'revisado' | 'em_acao' | 'resolvido'

export interface Revisao {
  nr_convenio: string
  status: StatusRevisao
  observacao: string | null
  revisado_em: string
  revisado_por: string
}

export interface ConvenioDetalhe extends ConvenioResumo {
  orgao_concedente: string | null
  tipo_instrumento: string | null
  valor_contrapartida: Decimal | null
  inicio_vigencia: string | null
  data_ultima_liberacao: string | null
  dias_sem_liberacao: number | null
  limite_prestacao_estimado: string | null
  limite_prestacao_eh_estimado: boolean
  regra_versao: string
  ressalvas: string[]
  acoes_sugeridas: string[]
  revisao: Revisao | null
  fonte: string
  limitacao: string
}

export interface Pagina<T> {
  itens: T[]
  total: number
  pagina: number
  tamanho: number
  total_paginas: number
}

export interface Nota {
  nr_convenio: string
  texto: string
  fonte: string
  gerado_por: string
  requer_revisao: boolean
}

// Convênio citado pelo chat: campos de v_convenio_metricas + cor, regra, motivo e
// valor sob risco (docs/specs/assistente-ia/requirements.md, Requisito 1.3).
export interface ConvenioCitado {
  nr_convenio: string
  objeto: string
  orgao_superior?: string | null
  cor: Cor
  cor_rotulo?: string | null
  regra?: string | null
  motivo?: string | null
  valor_global?: Decimal | null
  valor_liberado?: Decimal | null
  saldo_a_liberar?: Decimal | null
  valor_sob_risco?: Decimal | null
  pct_liberado?: Decimal | null
  pct_tempo?: Decimal | null
  fim_vigencia?: string | null
  dias_para_vencer?: number | null
  dias_sem_liberacao?: number | null
}

export interface RespostaChat {
  texto: string
  convenios: ConvenioCitado[]
  fonte: string
  gerado_por: string
}

export interface FiltrosConvenios {
  cor?: Cor
  busca?: string
  pagina?: number
  tamanho?: number
}
