from decimal import Decimal

from monitor.compartilhado.config import obter_settings
from monitor.compartilhado.db import Conexao
from monitor.modulos.acompanhamento import servico as acompanhamento
from monitor.modulos.convenios import repositorio
from monitor.modulos.entes import servico as entes
from monitor.modulos.risco import servico as risco


def contar(conn: Conexao) -> int:
    return repositorio.contar(conn)


def listar_do_ente(conn: Conexao, cod_siafi: str) -> list[dict]:
    return repositorio.listar_por_ente(conn, cod_siafi)


def painel(conn: Conexao, cod_siafi: str) -> dict | None:
    """KPIs do ente e convênios avaliados, priorizados. None se o ente não existe."""
    if entes.obter(conn, cod_siafi) is None:
        return None
    data_referencia = obter_settings().data_referencia
    kpis = repositorio.kpis_do_ente(conn, cod_siafi, data_referencia) or {
        "cod_siafi_municipio": cod_siafi,
        "data_referencia": data_referencia,
        "valor_sob_risco": Decimal("0"),
        "qtd_vermelho": 0,
        "qtd_amarelo": 0,
        "qtd_verde": 0,
        "antecedencia_media_dias": None,
    }
    avaliacoes = repositorio.avaliacoes_do_ente(conn, cod_siafi, data_referencia)
    return {"kpis": kpis, "convenios": risco.ordenar(avaliacoes)}


def detalhe(conn: Conexao, nr_convenio: str) -> dict | None:
    """Convênio com métricas, avaliação da data de referência e checklist."""
    convenio = repositorio.buscar(conn, nr_convenio)
    if convenio is None:
        return None
    data_referencia = obter_settings().data_referencia
    return {
        "convenio": convenio,
        "avaliacao": repositorio.avaliacao_do_convenio(conn, nr_convenio, data_referencia),
        "checklist": acompanhamento.listar_checklist(conn, nr_convenio),
    }
