"""Schemas Pydantic de saída do módulo de convênios.

Valores monetários saem como texto decimal exato (`"805000.00"`), nunca float.
Percentuais saem de 0 a 100 com duas casas: o liberado é truncado (nunca aparenta
mais do que a União repassou) e o tempo decorrido é arredondado.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from typing import Final

from pydantic import BaseModel, Field

from monitor.modulos.risco.servico import Cor

from .modelos import Carga, ConvenioAvaliado, Painel, Revisao
from .painel import LIMITACAO, ROTULO_COR, fonte_recorte

_CENTESIMO: Final = Decimal("0.01")


def _percentual(fracao: Decimal | None, arredondamento: str) -> Decimal | None:
    if fracao is None:
        return None
    return (fracao * 100).quantize(_CENTESIMO, rounding=arredondamento)


class MunicipioSaida(BaseModel):
    cod_siafi: str
    nome: str
    uf: str


class IndicadoresSaida(BaseModel):
    municipio: MunicipioSaida | None
    data_referencia: date
    data_recorte: date
    total: int
    qtd_vermelho: int
    qtd_amarelo: int
    qtd_verde: int
    qtd_indeterminado: int
    qtd_sem_saldo: int = Field(
        description="Convênios em risco sem saldo calculável (fora da soma do valor sob risco)."
    )
    valor_sob_risco: Decimal = Field(
        description="Soma de (global − liberado) dos convênios vermelhos e amarelos."
    )
    valor_global_total: Decimal
    antecedencia_media_dias: Decimal | None = Field(
        description="Média de dias para vencer dos vermelhos e amarelos ainda vigentes."
    )
    fonte: str
    limitacao: str

    @classmethod
    def de(cls, painel: Painel) -> IndicadoresSaida:
        resumo = painel.resumo
        ente = painel.ente
        return cls(
            municipio=MunicipioSaida(cod_siafi=ente.cod_siafi, nome=ente.nome, uf=ente.uf)
            if ente
            else None,
            data_referencia=painel.data_referencia,
            data_recorte=painel.data_recorte,
            total=resumo.total,
            qtd_vermelho=resumo.qtd_vermelho,
            qtd_amarelo=resumo.qtd_amarelo,
            qtd_verde=resumo.qtd_verde,
            qtd_indeterminado=resumo.qtd_indeterminado,
            qtd_sem_saldo=resumo.qtd_sem_saldo,
            valor_sob_risco=resumo.valor_sob_risco,
            valor_global_total=painel.valor_global_total,
            antecedencia_media_dias=resumo.antecedencia_media_dias,
            fonte=fonte_recorte(painel.data_recorte),
            limitacao=LIMITACAO,
        )


class RevisaoSaida(BaseModel):
    nr_convenio: str
    status: str
    observacao: str | None
    revisado_em: datetime
    revisado_por: str

    @classmethod
    def de(cls, revisao: Revisao) -> RevisaoSaida:
        return cls(
            nr_convenio=revisao.nr_convenio,
            status=revisao.status,
            observacao=revisao.observacao,
            revisado_em=revisao.revisado_em,
            revisado_por=revisao.revisado_por,
        )


class ConvenioResumoSaida(BaseModel):
    nr_convenio: str
    objeto: str
    orgao_superior: str
    situacao: str
    cor: Cor
    cor_rotulo: str
    regra: str = Field(description="Regra acionada: R1, R1b, R2 a R6, ou ND (dados insuficientes).")
    motivo: str
    valor_global: Decimal | None
    valor_liberado: Decimal | None
    saldo_a_liberar: Decimal | None = Field(description="Valor global menos liberado.")
    valor_sob_risco: Decimal | None = Field(
        description="Saldo a liberar se vermelho ou amarelo; 0 se verde; nulo se indeterminado."
    )
    pct_liberado: Decimal | None = Field(description="Percentual liberado (0 a 100), truncado.")
    pct_tempo: Decimal | None = Field(description="Percentual do tempo de vigência decorrido.")
    dias_para_vencer: int | None = Field(description="Negativo quando a vigência já venceu.")
    fim_vigencia: date | None
    revisao_status: str | None
    data_referencia: date

    @classmethod
    def de(cls, item: ConvenioAvaliado) -> ConvenioResumoSaida:
        registro, avaliacao = item.registro, item.avaliacao
        return cls(
            nr_convenio=registro.nr_convenio,
            objeto=registro.objeto,
            orgao_superior=registro.orgao_superior,
            situacao=registro.situacao,
            cor=avaliacao.cor,
            cor_rotulo=ROTULO_COR[avaliacao.cor],
            regra=avaliacao.regra,
            motivo=avaliacao.motivo,
            valor_global=avaliacao.valor_global,
            valor_liberado=avaliacao.valor_liberado,
            saldo_a_liberar=avaliacao.saldo_a_liberar,
            valor_sob_risco=avaliacao.valor_sob_risco,
            pct_liberado=_percentual(avaliacao.pct_liberado, ROUND_DOWN),
            pct_tempo=_percentual(avaliacao.pct_tempo, ROUND_HALF_UP),
            dias_para_vencer=avaliacao.dias_para_vencer,
            fim_vigencia=registro.fim_vigencia,
            revisao_status=item.revisao.status if item.revisao else None,
            data_referencia=avaliacao.data_referencia,
        )


class ConvenioDetalheSaida(ConvenioResumoSaida):
    orgao_concedente: str | None
    tipo_instrumento: str | None
    valor_contrapartida: Decimal | None
    inicio_vigencia: date | None
    data_ultima_liberacao: date | None
    dias_sem_liberacao: int | None
    limite_prestacao_estimado: date | None
    limite_prestacao_eh_estimado: bool = Field(
        True, description="O prazo de prestação é sempre estimado (fim da vigência + 60 dias)."
    )
    regra_versao: str
    ressalvas: list[str] = Field(
        description="Regras que não puderam ser verificadas por falta de dado."
    )
    acoes_sugeridas: list[str]
    revisao: RevisaoSaida | None
    fonte: str
    limitacao: str

    @classmethod
    def de_detalhe(cls, item: ConvenioAvaliado, painel: Painel) -> ConvenioDetalheSaida:
        registro, avaliacao = item.registro, item.avaliacao
        return cls(
            **ConvenioResumoSaida.de(item).model_dump(),
            orgao_concedente=registro.orgao_concedente,
            tipo_instrumento=registro.tipo_instrumento,
            valor_contrapartida=registro.valor_contrapartida,
            inicio_vigencia=registro.inicio_vigencia,
            data_ultima_liberacao=registro.data_ultima_liberacao,
            dias_sem_liberacao=avaliacao.dias_sem_liberacao,
            limite_prestacao_estimado=avaliacao.limite_prestacao_estimado,
            regra_versao=avaliacao.regra_versao,
            ressalvas=list(avaliacao.ressalvas),
            acoes_sugeridas=list(item.acoes),
            revisao=RevisaoSaida.de(item.revisao) if item.revisao else None,
            fonte=fonte_recorte(painel.data_recorte),
            limitacao=LIMITACAO,
        )


class CargaSaida(BaseModel):
    id: int
    fonte: str
    arquivo: str
    data_recorte: date
    linhas_lidas: int | None
    linhas_gravadas: int | None
    linhas_descartadas_pf: int | None
    carregado_em: datetime

    @classmethod
    def de(cls, carga: Carga) -> CargaSaida:
        return cls(
            id=carga.id,
            fonte=carga.fonte,
            arquivo=carga.arquivo,
            data_recorte=carga.data_recorte,
            linhas_lidas=carga.linhas_lidas,
            linhas_gravadas=carga.linhas_gravadas,
            linhas_descartadas_pf=carga.linhas_descartadas_pf,
            carregado_em=carga.carregado_em,
        )


class AtualizacoesSaida(BaseModel):
    itens: list[CargaSaida]
