// Só formatação de exibição (pt-BR). Nenhum valor é calculado aqui: tudo chega pronto
// da API. Os valores em R$ são formatados a partir do texto decimal, sem passar por
// float, para não perder centavos.

const SEM_VALOR = '—'

/** "1120000.00" -> "R$ 1.120.000"; "1120000.50" -> "R$ 1.120.000,50". */
export function formatarMoeda(valor: string | null | undefined): string {
  if (valor == null || valor === '') return SEM_VALOR
  const texto = valor.trim()
  const negativo = texto.startsWith('-')
  const [inteiroBruto, fracaoBruta = ''] = texto.replace(/^[-+]/, '').split('.')
  if (!/^\d+$/.test(inteiroBruto) || !/^\d*$/.test(fracaoBruta)) return SEM_VALOR
  const inteiro = BigInt(inteiroBruto).toLocaleString('pt-BR')
  const centavos = fracaoBruta.padEnd(2, '0').slice(0, 2)
  const parteCentavos = centavos === '00' ? '' : `,${centavos}`
  return `${negativo ? '−' : ''}R$ ${inteiro}${parteCentavos}`
}

/** Mostra "—" quando o valor é nulo ou zero (convênio verde não tem valor sob risco). */
export function formatarMoedaOuTraco(valor: string | null | undefined): string {
  if (valor == null || /^[-+]?0*(\.0*)?$/.test(valor.trim())) return SEM_VALOR
  return formatarMoeda(valor)
}

const formatoPercentual = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 })

/** "22.00" -> "22%"; "45.67" -> "45,67%". */
export function formatarPercentual(valor: string | null | undefined): string {
  if (valor == null || valor === '') return SEM_VALOR
  const numero = Number(valor)
  if (!Number.isFinite(numero)) return SEM_VALOR
  return `${formatoPercentual.format(numero)}%`
}

/** "2027-01-18" -> "18/01/2027" (sem fuso: a data já é do calendário). */
export function formatarData(valor: string | null | undefined): string {
  if (!valor) return SEM_VALOR
  const [ano, mes, dia] = valor.slice(0, 10).split('-')
  if (!ano || !mes || !dia) return SEM_VALOR
  return `${dia}/${mes}/${ano}`
}

const formatoDataHora = new Intl.DateTimeFormat('pt-BR', {
  dateStyle: 'short',
  timeStyle: 'short',
})

export function formatarDataHora(valor: string | null | undefined): string {
  if (!valor) return SEM_VALOR
  const data = new Date(valor)
  return Number.isNaN(data.getTime()) ? SEM_VALOR : formatoDataHora.format(data)
}

function plural(n: number, singular: string, pluralTexto: string): string {
  return `${n} ${n === 1 ? singular : pluralTexto}`
}

export function formatarQuantidadeDias(n: number): string {
  return plural(n, 'dia', 'dias')
}

/** Texto de prazo a partir de `dias_para_vencer` (negativo = já venceu). */
export function formatarPrazo(dias: number | null | undefined): string {
  if (dias == null) return 'prazo sem dado'
  if (dias > 0) return `em ${formatarQuantidadeDias(dias)}`
  if (dias === 0) return 'vence hoje'
  return `encerrada há ${formatarQuantidadeDias(-dias)}`
}

export function formatarHaDias(dias: number | null | undefined): string {
  if (dias == null) return SEM_VALOR
  if (dias === 0) return 'hoje'
  return `há ${formatarQuantidadeDias(dias)}`
}

/** Largura de barra em CSS a partir de um percentual vindo da API (limitado a 0–100). */
export function larguraPercentual(valor: string | null | undefined): string {
  const numero = Number(valor)
  if (valor == null || !Number.isFinite(numero)) return '0%'
  return `${Math.min(100, Math.max(0, numero))}%`
}

/** "gestor.demo" -> "GD". */
export function iniciais(login: string): string {
  const partes = login.split(/[._-]+/).filter(Boolean)
  return partes
    .slice(0, 2)
    .map((parte) => parte[0]?.toUpperCase() ?? '')
    .join('')
}

/** "gestor.demo" -> "Gestor Demo". */
export function nomeExibicao(login: string): string {
  return login
    .split(/[._-]+/)
    .filter(Boolean)
    .map((parte) => parte[0].toUpperCase() + parte.slice(1))
    .join(' ')
}

const ROTULO_PERFIL: Record<string, string> = {
  gestor: 'Gestão de convênios',
  admin: 'Administração',
}

export function rotuloPerfil(perfil: string): string {
  return ROTULO_PERFIL[perfil] ?? perfil
}

const ROTULO_STATUS_REVISAO: Record<string, string> = {
  revisado: 'Revisado',
  em_acao: 'Em ação',
  resolvido: 'Resolvido',
}

export function rotuloStatusRevisao(status: string | null | undefined): string {
  if (!status) return 'Sem revisão'
  return ROTULO_STATUS_REVISAO[status] ?? status
}

/** "llm:claude-haiku-5-5" -> "IA"; "template" -> "texto padrão". */
export function rotuloGeradoPor(geradoPor: string): string {
  return geradoPor.startsWith('llm:') ? 'Redigido por IA' : 'Texto padrão (sem IA)'
}

/**
 * Os textos do portal chegam em caixa alta ("PAVIMENTAÇÃO E DRENAGEM"). Para leitura,
 * só textos inteiramente em maiúsculas viram "Pavimentação e drenagem". O conteúdo
 * não muda; textos já em caixa mista ficam como vieram.
 */
export function textoLegivel(texto: string | null | undefined): string {
  if (!texto) return ''
  const temMinuscula = texto !== texto.toUpperCase()
  if (temMinuscula) return texto
  const minusculo = texto.toLocaleLowerCase('pt-BR')
  return minusculo.replace(/(^\s*|[.!?]\s+)(\p{L})/gu, (_, antes: string, letra: string) => antes + letra.toLocaleUpperCase('pt-BR'))
}
