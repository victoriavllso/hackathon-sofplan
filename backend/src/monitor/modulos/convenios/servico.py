"""Interface pública do módulo de convênios. Outros módulos importam só daqui."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends

from monitor.compartilhado.config import Configuracao, obter_configuracao
from monitor.modulos.acesso.servico import Usuario, usuario_atual

from .esquemas import ConvenioResumoSaida
from .modelos import Carga, ConvenioAvaliado, ConvenioRegistro, DadosPainel, Ente, Painel, Revisao
from .painel import (
    LIMITACAO,
    ROTULO_COR,
    FiltroConvenios,
    filtrar,
    fonte_recorte,
    montar_painel,
    obter_item,
)
from .repositorio import RepositorioPainel, obter_repositorio_painel

__all__ = [
    "LIMITACAO",
    "ROTULO_COR",
    "Carga",
    "ConvenioAvaliado",
    "ConvenioRegistro",
    "ConvenioResumoSaida",
    "DadosPainel",
    "Ente",
    "FiltroConvenios",
    "Painel",
    "RepositorioPainel",
    "Revisao",
    "filtrar",
    "fonte_recorte",
    "montar_painel",
    "obter_item",
    "obter_repositorio_painel",
    "painel_do_usuario",
]


def painel_do_usuario(
    usuario: Annotated[Usuario, Depends(usuario_atual)],
    repositorio: Annotated[RepositorioPainel, Depends(obter_repositorio_painel)],
    config: Annotated[Configuracao, Depends(obter_configuracao)],
) -> Painel:
    """Dependência: painel do município do usuário logado, numa única ida ao banco."""
    dados = repositorio.carregar_painel(usuario.cod_siafi_ente)
    return montar_painel(dados, data_referencia=config.data_referencia)
