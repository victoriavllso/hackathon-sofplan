import type { ConvenioResumo } from '../../api/tipos'
import { SeloCor } from '../../componentes/SeloCor'
import {
  formatarData,
  formatarMoedaOuTraco,
  formatarPercentual,
  formatarPrazo,
  rotuloStatusRevisao,
  textoLegivel,
} from '../../formatacao/formatos'

interface Props {
  itens: ConvenioResumo[]
  selecionado: string | null
  aoSelecionar: (nr: string) => void
}

export function TabelaConvenios({ itens, selecionado, aoSelecionar }: Props) {
  return (
    <table className="tabela">
      <caption className="visualmente-oculto">
        Convênios ordenados por prioridade de risco. Selecione uma linha para ver o detalhe.
      </caption>
      <thead>
        <tr>
          <th scope="col">Estado</th>
          <th scope="col">Convênio</th>
          <th scope="col">Fim da vigência</th>
          <th scope="col">
            <abbr title="Percentual liberado pela União / percentual do tempo de vigência decorrido">
              Executado / tempo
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
              className={`tabela__linha tabela__linha--${item.cor.toLowerCase()}${ativo ? ' tabela__linha--ativa' : ''}`}
              onClick={() => aoSelecionar(item.nr_convenio)}
            >
              <td>
                <SeloCor cor={item.cor} rotulo={item.cor_rotulo} />
              </td>
              <td>
                <button
                  type="button"
                  className="tabela__objeto"
                  onClick={(e) => {
                    e.stopPropagation()
                    aoSelecionar(item.nr_convenio)
                  }}
                  aria-current={ativo ? 'true' : undefined}
                >
                  {textoLegivel(item.objeto)}
                </button>
                <span className="tabela__meta">
                  Nº {item.nr_convenio} · {item.orgao_superior}
                  {item.revisao_status && (
                    <span className="etiqueta-revisao">{rotuloStatusRevisao(item.revisao_status)}</span>
                  )}
                </span>
                <span className={`tabela__motivo motivo--${item.cor.toLowerCase()}`}>{item.motivo}</span>
              </td>
              <td>
                <span className="tabela__principal">{formatarData(item.fim_vigencia)}</span>
                <span className="tabela__meta">{formatarPrazo(item.dias_para_vencer)}</span>
              </td>
              <td className="tabela__principal">
                {formatarPercentual(item.pct_liberado)} / {formatarPercentual(item.pct_tempo)}
              </td>
              <td className="tabela__numero tabela__principal">
                {formatarMoedaOuTraco(item.valor_sob_risco)}
              </td>
            </tr>
          )
        })}
      </tbody>
    </table>
  )
}
