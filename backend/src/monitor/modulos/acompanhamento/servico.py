"""Revisão do gestor sobre um convênio (botão "revisado pelo gestor").

Quem revisou vem do token, nunca do corpo. Só os perfis gestor e admin revisam.
A observação é texto livre: é sanitizada (sem caracteres de controle e com CPF
mascarado) e limitada a 500 caracteres. Ela não vai para o log.
"""

from __future__ import annotations

from typing import Annotated, Final, Literal, Protocol

from fastapi import Depends

from monitor.compartilhado.banco import Conectar, fabrica_de_conexao
from monitor.compartilhado.config import Configuracao, obter_configuracao
from monitor.compartilhado.erros import DadosIndisponiveis
from monitor.compartilhado.texto import sanitizar_texto_livre
from monitor.modulos.acesso.servico import Usuario
from monitor.modulos.convenios.servico import Painel, Revisao, obter_item

MAX_OBSERVACAO: Final = 500
PERFIS_QUE_REVISAM: Final = ("gestor", "admin")

StatusRevisao = Literal["revisado", "em_acao", "resolvido"]

SQL_REGISTRAR: Final = """
INSERT INTO revisao (nr_convenio, usuario_id, status, observacao)
SELECT %s, u.id, %s, %s FROM usuario u WHERE u.login = %s
RETURNING nr_convenio, status, observacao, revisado_em
"""


class RepositorioRevisao(Protocol):
    def registrar(
        self, nr_convenio: str, login: str, status: str, observacao: str | None
    ) -> Revisao: ...


class RepositorioRevisaoPostgres:
    def __init__(self, conectar: Conectar) -> None:
        self._conectar = conectar

    def registrar(
        self, nr_convenio: str, login: str, status: str, observacao: str | None
    ) -> Revisao:
        with self._conectar() as conn:
            linha = conn.execute(SQL_REGISTRAR, (nr_convenio, status, observacao, login)).fetchone()
        if linha is None:
            # o usuário do token não existe na tabela `usuario` (seed ausente)
            raise DadosIndisponiveis()
        return Revisao(
            nr_convenio=linha["nr_convenio"],
            status=linha["status"],
            observacao=linha["observacao"],
            revisado_em=linha["revisado_em"],
            revisado_por=login,
        )


def obter_repositorio_revisao(
    config: Annotated[Configuracao, Depends(obter_configuracao)],
) -> RepositorioRevisao:
    if config.database_url is None:
        raise DadosIndisponiveis()
    return RepositorioRevisaoPostgres(fabrica_de_conexao(config.database_url))


def registrar_revisao(
    painel: Painel,
    nr_convenio: str,
    *,
    status: StatusRevisao,
    observacao: str | None,
    usuario: Usuario,
    repositorio: RepositorioRevisao,
) -> Revisao:
    """Grava a revisão de um convênio do painel do usuário (404 se não estiver nele)."""
    obter_item(painel, nr_convenio)
    limpa = sanitizar_texto_livre(observacao, MAX_OBSERVACAO) or None
    return repositorio.registrar(nr_convenio, usuario.login, status, limpa)
