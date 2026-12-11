import { useId, useState } from 'react'
import type { Cor, Indicadores } from '../../api/tipos'
import { formatarData, formatarMoeda, formatarQuantidadeDias } from '../../formatacao/formatos'

interface Props {
  indicadores: Indicadores
  totalAlertas: number | null
}

interface CartaoCor {
  cor: Cor
  rotulo: string
  quantidade: number
  descricao: string
}

// Texto de ajuda: descreve as regras que o backend aplica (README, "Regra de risco").
// O front não avalia nenhuma delas; a cor de cada convênio chega pronta da API.
const AJUDA: Record<Cor, string[]> = {
  VERMELHO: [
    'convênio inadimplente ou prestação de contas vencida;',
    'sem execução há mais de 180 dias após o 1º repasse;',
    'vigência termina em até 60 dias e execução abaixo de 80%.',
  ],
  AMARELO: [
    'vigência termina em até 120 dias e execução abaixo de 50%;',
    'tempo decorrido supera o executado em mais de 30 pontos.',
  ],
  VERDE: ['nenhuma regra de risco vale: a execução acompanha o prazo.'],
  INDETERMINADO: ['falta dado para avaliar. Nunca é tratado como "no prazo".'],
}

const INTRO_AJUDA: Record<Cor, string> = {
  VERMELHO: 'quando ao menos uma regra vale:',
  AMARELO: 'quando ao menos uma regra vale:',
  VERDE: 'quando',
  INDETERMINADO: 'quando',
}

function Cartao({ cartao }: { cartao: CartaoCor }) {
  const [ajudaAberta, setAjudaAberta] = useState(false)
  const idAjuda = useId()
  const classe = cartao.cor.toLowerCase()
  return (
    <article className={`cartao-cor cartao-cor--${classe}`}>
      <div className="cartao-cor__topo">
        <h3 className="cartao-cor__rotulo">
          <span className={`ponto ponto--${classe}`} aria-hidden="true" />
          {cartao.rotulo}
        </h3>
        <button
          type="button"
          className="botao-info"
          aria-expanded={ajudaAberta}
          aria-controls={idAjuda}
          aria-label={`O que é ${cartao.rotulo}?`}
          onClick={() => setAjudaAberta((v) => !v)}
          onBlur={() => setAjudaAberta(false)}
        >
          i
        </button>
      </div>
      <p className="cartao-cor__numero">{cartao.quantidade}</p>
      <p className="cartao-cor__descricao">{cartao.descricao}</p>
      <div id={idAjuda} role="tooltip" className="dica" hidden={!ajudaAberta}>
        <strong>{cartao.rotulo}</strong> {INTRO_AJUDA[cartao.cor]}
        <ul>
          {AJUDA[cartao.cor].map((linha) => (
            <li key={linha}>{linha}</li>
          ))}
        </ul>
      </div>
    </article>
  )
}

export function ResumoRisco({ indicadores, totalAlertas }: Props) {
  const cartoes: CartaoCor[] = [
    {
      cor: 'VERMELHO',
      rotulo: 'Crítico',
      quantidade: indicadores.qtd_vermelho,
      descricao: 'pedem ação imediata',
    },
    {
      cor: 'AMARELO',
      rotulo: 'Atenção',
      quantidade: indicadores.qtd_amarelo,
      descricao: 'pedem acompanhamento',
    },
    {
      cor: 'VERDE',
      rotulo: 'No prazo',
      quantidade: indicadores.qtd_verde,
      descricao: 'execução acompanha o prazo',
    },
  ]
  if (indicadores.qtd_indeterminado > 0) {
    cartoes.push({
      cor: 'INDETERMINADO',
      rotulo: 'Dados insuficientes',
      quantidade: indicadores.qtd_indeterminado,
      descricao: 'sem dado para avaliar',
    })
  }

  return (
    <section className="resumo" aria-labelledby="titulo-resumo">
      <div className="resumo__total">
        <h2 id="titulo-resumo" className="resumo__rotulo">
          Valor sob risco em {indicadores.total} convênios
        </h2>
        <p className="resumo__valor">{formatarMoeda(indicadores.valor_sob_risco)}</p>
        <p className="resumo__contexto">
          {totalAlertas != null && (
            <>
              {totalAlertas === 1
                ? '1 convênio pede atenção. '
                : `${totalAlertas} convênios pedem atenção. `}
            </>
          )}
          {indicadores.fonte}
        </p>
        <p className="resumo__extra">
          Data de referência {formatarData(indicadores.data_referencia)}
          {indicadores.antecedencia_media_dias != null && (
            <>
              {' · '}Antecedência média do alerta:{' '}
              {formatarQuantidadeDias(Math.round(Number(indicadores.antecedencia_media_dias)))}
            </>
          )}
        </p>
        {indicadores.qtd_sem_saldo > 0 && (
          <p className="resumo__extra">
            {indicadores.qtd_sem_saldo === 1
              ? '1 convênio em risco não tem saldo calculável e fica fora da soma.'
              : `${indicadores.qtd_sem_saldo} convênios em risco não têm saldo calculável e ficam fora da soma.`}
          </p>
        )}
      </div>
      <div className={`resumo__cartoes resumo__cartoes--${cartoes.length}`}>
        {cartoes.map((cartao) => (
          <Cartao key={cartao.cor} cartao={cartao} />
        ))}
      </div>
    </section>
  )
}
