"""Leitura do painel no Postgres. Único acesso ao banco do módulo de convênios.

Lê as tabelas-base (`convenio`, `carga`, `ente`, `revisao`) e calcula as métricas
em Python, sem usar a view `v_convenio_metricas`: ela depende de
`SET app.data_referencia`, que se perde no pooler em modo transação.

Todas as consultas são parametrizadas. O filtro do município usa o código SIAFI
**e** o CNPJ raiz da prefeitura, cadastrado em `ente`.
"""

from __future__ import annotations

from typing import Annotated, Any, Final, Protocol

from fastapi import Depends

from monitor.compartilhado.banco import Conectar, fabrica_de_conexao
from monitor.compartilhado.config import Configuracao, obter_configuracao
from monitor.compartilhado.erros import DadosIndisponiveis

from .modelos import Carga, ConvenioRegistro, DadosPainel, Ente, Revisao

SQL_ENTE: Final = "SELECT cod_siafi, nome, uf FROM ente WHERE cod_siafi = %s"

SQL_CONVENIOS: Final = """
SELECT c.nr_convenio, c.objeto, c.orgao_superior, c.orgao_concedente, c.situacao,
       c.tipo_instrumento, c.valor_global, c.valor_liberado, c.valor_contrapartida,
       c.inicio_vigencia, c.fim_vigencia, c.data_ultima_liberacao
  FROM convenio c
  JOIN ente e ON e.cod_siafi = c.cod_siafi_municipio
 WHERE c.cod_siafi_municipio = %s
   AND left(c.cnpj_convenente, 8) = e.cnpj_raiz
 ORDER BY c.nr_convenio
"""

SQL_CARGAS: Final = """
SELECT k.id, k.fonte, k.arquivo, k.data_recorte, k.linhas_lidas, k.linhas_gravadas,
       k.linhas_descartadas_pf, k.carregado_em
  FROM carga k
 WHERE EXISTS (SELECT 1 FROM convenio c
                WHERE c.carga_id = k.id AND c.cod_siafi_municipio = %s)
 ORDER BY k.carregado_em DESC, k.id DESC
 LIMIT %s
"""

SQL_REVISOES: Final = """
SELECT DISTINCT ON (r.nr_convenio)
       r.nr_convenio, r.status, r.observacao, r.revisado_em, u.login AS revisado_por
  FROM revisao r
  JOIN usuario u ON u.id = r.usuario_id
  JOIN convenio c ON c.nr_convenio = r.nr_convenio
 WHERE c.cod_siafi_municipio = %s
 ORDER BY r.nr_convenio, r.revisado_em DESC, r.id DESC
"""

_COLUNAS_CONVENIO: Final = tuple(ConvenioRegistro.__slots__)
_COLUNAS_CARGA: Final = tuple(Carga.__slots__)
_COLUNAS_REVISAO: Final = tuple(Revisao.__slots__)


class RepositorioPainel(Protocol):
    def carregar_painel(self, cod_siafi: str) -> DadosPainel: ...

    def listar_cargas(self, cod_siafi: str, limite: int) -> list[Carga]: ...


def _montar(classe: type[Any], colunas: tuple[str, ...], linha: dict[str, Any]) -> Any:
    return classe(**{coluna: linha[coluna] for coluna in colunas})


class RepositorioPainelPostgres:
    def __init__(self, conectar: Conectar) -> None:
        self._conectar = conectar

    def carregar_painel(self, cod_siafi: str) -> DadosPainel:
        """Quatro consultas na mesma conexão e na mesma transação."""
        with self._conectar() as conn:
            ente = conn.execute(SQL_ENTE, (cod_siafi,)).fetchone()
            convenios = conn.execute(SQL_CONVENIOS, (cod_siafi,)).fetchall()
            cargas = conn.execute(SQL_CARGAS, (cod_siafi, 1)).fetchall()
            revisoes = conn.execute(SQL_REVISOES, (cod_siafi,)).fetchall()
        return DadosPainel(
            ente=Ente(**ente) if ente else None,
            convenios=tuple(_montar(ConvenioRegistro, _COLUNAS_CONVENIO, c) for c in convenios),
            carga=_montar(Carga, _COLUNAS_CARGA, cargas[0]) if cargas else None,
            revisoes={r["nr_convenio"]: _montar(Revisao, _COLUNAS_REVISAO, r) for r in revisoes},
        )

    def listar_cargas(self, cod_siafi: str, limite: int) -> list[Carga]:
        with self._conectar() as conn:
            linhas = conn.execute(SQL_CARGAS, (cod_siafi, limite)).fetchall()
        return [_montar(Carga, _COLUNAS_CARGA, linha) for linha in linhas]


def obter_repositorio_painel(
    config: Annotated[Configuracao, Depends(obter_configuracao)],
) -> RepositorioPainel:
    if config.database_url is None:
        raise DadosIndisponiveis()
    return RepositorioPainelPostgres(fabrica_de_conexao(config.database_url))
