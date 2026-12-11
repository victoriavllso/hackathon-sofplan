import type { ConvenioResumo } from '../../api/tipos'
import { SeloCor } from '../../componentes/SeloCor'
import {
  formatarData,
  formatarMoedaOuTraco,
  formatarPercentual,
  formatarQuantidadeDias,
  rotuloStatusRevisao,
  textoLegivel,
} from '../../formatacao/formatos'

interface Props {
  itens: ConvenioResumo[]
  selecionado: string | null
  aoSelecionar: (nr: string) => void
}

/** "Vence em": dias que a API calculou, só em texto. */
function venceEm(dias: number | null): string {
  if (dias == null) return 'Sem dado'
  if (dias > 0) return formatarQuantidadeDias(dias)
  if (dias === 0) return 'Hoje'
  return 'Vencida'
}

export function TabelaConvenios({ itens, selecionado, aoSelecionar }: Props) {
  return (
    <table className="tabela">
      <caption className="visualmente-oculto">
        Convênios ordenados por prioridade de risco. Abra um convênio para ver o detalhe e a nota de ação.
      </caption>
      <thead>
        <tr>
          <th scope="col" className="tabela__col-convenio">
            Convênio
          </th>
          <th scope="col">Estado</th>
          <th scope="col">Vence em</th>
          <th scope="col">
            <abbr title="Percentual do valor liberado pela União / percentual do prazo de vigência que já passou">
              Liberado / prazo
            </abbr>
          </th>
          <th scope="col" className="tabela__numero">
            Valor sob risco
          </th>
        </tr>
      </thead>
      <tbody>
        {itens.map((item) => {
          const ativo = item.nr_convenio === selecionado
          return (
            <tr
              key={item.nr_convenio}
              className={`tabela__linha${ativo ? ' tabela__linha--ativa' : ''}`}
              onClick={() => aoSelecionar(item.nr_convenio)}
            >
              <th scope="row">
                <button
                  type="button"
                  className="tabela__objeto"
                  onClick={(e) => {
                    e.stopPropagation()
                    aoSelecionar(item.nr_convenio)
                  }}
                  aria-haspopup="dialog"
                >
                  {textoLegivel(item.objeto)}
                </button>
                <span className="tabela__meta">
                  Nº {item.nr_convenio} · {item.orgao_superior}
                </span>
                {item.revisao_status && (
                  <span className="etiqueta-revisao">{rotuloStatusRevisao(item.revisao_status)}</span>
                )}
              </th>
              <td data-rotulo="Estado">
                <SeloCor cor={item.cor} rotulo={item.cor_rotulo} />
                <span className="tabela__meta tabela__motivo">{item.motivo}</span>
              </td>
              <td className="numero" data-rotulo="Vence em">
                {venceEm(item.dias_para_vencer)}
                <span className="tabela__meta">{formatarData(item.fim_vigencia)}</span>
              </td>
              <td className="numero" data-rotulo="Liberado / prazo">
                {formatarPercentual(item.pct_liberado)} / {formatarPercentual(item.pct_tempo)}
              </td>
              <td className="tabela__numero numero" data-rotulo="Valor sob risco">
                {formatarMoedaOuTraco(item.valor_sob_risco) !== '—' ? (
                  <strong>{formatarMoedaOuTraco(item.valor_sob_risco)}</strong>
                ) : item.cor === 'VERDE' ? (
                  <span className="texto-apoio">Sem risco</span>
                ) : (
                  <span className="texto-apoio">—</span>
                )}
              </td>
            </tr>
          )
        })}
      </tbody>
    </table>
  )
}
