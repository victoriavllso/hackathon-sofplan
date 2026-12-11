"""Repositórios Postgres com uma conexão falsa: consultas parametrizadas e erros.

Não há banco nos testes. A conexão falsa registra cada SQL e seus parâmetros, o que
permite provar que nenhum valor vindo do usuário é interpolado no texto do SQL.
"""

import logging
from contextlib import contextmanager
from datetime import UTC, date, datetime
from decimal import Decimal

import psycopg
import pytest
from psycopg.types.json import Jsonb
from pydantic import SecretStr

from monitor.compartilhado import banco
from monitor.compartilhado.erros import DadosIndisponiveis
from monitor.modulos.acompanhamento.servico import RepositorioRevisaoPostgres
from monitor.modulos.assistente.servico import RegistroNota, gravador_postgres
from monitor.modulos.convenios.repositorio import RepositorioPainelPostgres

MALICIOSO = "8105' OR '1'='1"
AGORA = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)


class _Cursor:
    def __init__(self, linhas):
        self._linhas = linhas

    def fetchone(self):
        return self._linhas[0] if self._linhas else None

    def fetchall(self):
        return list(self._linhas)


class ConexaoFalsa:
    def __init__(self, respostas=None):
        self.consultas = []
        self._respostas = list(respostas or [])

    def execute(self, sql, params=None):
        self.consultas.append((sql, params))
        return _Cursor(self._respostas.pop(0) if self._respostas else [])


def _fabrica(conexao):
    aberturas = []

    @contextmanager
    def conectar():
        aberturas.append(1)
        yield conexao

    conectar.aberturas = aberturas
    return conectar


CONVENIO = {
    "nr_convenio": "953035",
    "objeto": "Obra",
    "orgao_superior": "Ministério",
    "orgao_concedente": None,
    "situacao": "EM EXECUÇÃO",
    "tipo_instrumento": "CONVENIO",
    "valor_global": Decimal("10.00"),
    "valor_liberado": Decimal("5.00"),
    "valor_contrapartida": Decimal("0.00"),
    "inicio_vigencia": date(2026, 1, 1),
    "fim_vigencia": date(2027, 1, 1),
    "data_ultima_liberacao": date(2026, 6, 1),
    "cnpj_convenente": "82892282000143",  # coluna a mais: tem de ser ignorada
}
CARGA = {
    "id": 1,
    "fonte": "Portal",
    "arquivo": "20261204_Convenios.csv",
    "data_recorte": date(2026, 12, 4),
    "linhas_lidas": 10,
    "linhas_gravadas": 5,
    "linhas_descartadas_pf": 1,
    "carregado_em": AGORA,
}


def _sem_valor_no_sql(conexao, valor):
    for sql, params in conexao.consultas:
        assert valor not in sql
        assert "%s" in sql or params is None


def test_painel_le_tudo_numa_conexao_com_consultas_parametrizadas():
    conexao = ConexaoFalsa(
        [
            [{"cod_siafi": "8105", "nome": "Florianópolis", "uf": "SC"}],
            [CONVENIO],
            [CARGA],
            [
                {
                    "nr_convenio": "953035",
                    "status": "revisado",
                    "observacao": None,
                    "revisado_em": AGORA,
                    "revisado_por": "gestor.demo",
                }
            ],
        ]
    )
    conectar = _fabrica(conexao)

    dados = RepositorioPainelPostgres(conectar).carregar_painel(MALICIOSO)

    assert len(conectar.aberturas) == 1
    assert len(conexao.consultas) == 4
    _sem_valor_no_sql(conexao, MALICIOSO)
    assert all(MALICIOSO in params for _, params in conexao.consultas)
    assert dados.ente.nome == "Florianópolis"
    assert dados.convenios[0].valor_global == Decimal("10.00")
    assert not hasattr(dados.convenios[0], "cnpj_convenente")
    assert dados.carga.id == 1
    assert dados.revisoes["953035"].status == "revisado"


def test_painel_sem_carga_nem_ente():
    dados = RepositorioPainelPostgres(_fabrica(ConexaoFalsa([[], [], [], []]))).carregar_painel(
        "8105"
    )

    assert dados.ente is None
    assert dados.carga is None
    assert dados.convenios == ()


def test_listar_cargas_passa_o_limite_como_parametro():
    conexao = ConexaoFalsa([[CARGA, CARGA]])

    cargas = RepositorioPainelPostgres(_fabrica(conexao)).listar_cargas(MALICIOSO, 2)

    assert len(cargas) == 2
    assert conexao.consultas[0][1] == (MALICIOSO, 2)
    _sem_valor_no_sql(conexao, MALICIOSO)


def test_revisao_grava_com_parametros_e_sem_interpolar_a_observacao():
    observacao = "'); DROP TABLE revisao; --"
    conexao = ConexaoFalsa(
        [
            [
                {
                    "nr_convenio": "953035",
                    "status": "revisado",
                    "observacao": observacao,
                    "revisado_em": AGORA,
                }
            ]
        ]
    )

    revisao = RepositorioRevisaoPostgres(_fabrica(conexao)).registrar(
        "953035", "gestor.demo", "revisado", observacao
    )

    sql, params = conexao.consultas[0]
    assert params == ("953035", "revisado", observacao, "gestor.demo")
    assert "DROP" not in sql
    assert revisao.revisado_por == "gestor.demo"


def test_revisao_sem_usuario_no_banco_da_indisponivel():
    with pytest.raises(DadosIndisponiveis):
        RepositorioRevisaoPostgres(_fabrica(ConexaoFalsa([[]]))).registrar(
            "1", "gestor.demo", "revisado", None
        )


def test_nota_log_grava_json_como_parametro():
    conexao = ConexaoFalsa()

    gravador_postgres(_fabrica(conexao))(
        RegistroNota("953035", {"cor": "VERMELHO"}, "texto", "template", "sem_chave", 3)
    )

    sql, params = conexao.consultas[0]
    assert "INSERT INTO nota_log" in sql
    assert isinstance(params[1], Jsonb)
    assert params[2:] == ("texto", "template", "sem_chave", 3)


# ------------------------------------------------------------------ conexão
class _ConexaoPsycopg:
    def __init__(self):
        self.executados = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        self.executados.append((sql, params))


def test_conexao_usa_os_parametros_do_pooler(monkeypatch):
    chamadas = {}
    falsa = _ConexaoPsycopg()

    def connect(url, **kwargs):
        chamadas.update(url=url, **kwargs)
        return falsa

    monkeypatch.setattr(banco.psycopg, "connect", connect)

    with banco.conexao(SecretStr("postgresql://u:p@h:6543/db")):
        pass

    assert chamadas["prepare_threshold"] is None
    assert chamadas["connect_timeout"] == 5
    assert falsa.executados == [("SELECT set_config('statement_timeout', %s, true)", ("5s",))]


def test_falha_do_banco_vira_503_sem_vazar_detalhes(monkeypatch, caplog):
    def connect(url, **kwargs):
        raise psycopg.OperationalError("conexão recusada: senha-secreta host db.interno")

    monkeypatch.setattr(banco.psycopg, "connect", connect)
    caplog.set_level(logging.DEBUG)

    with (
        pytest.raises(DadosIndisponiveis) as erro,
        banco.conexao(SecretStr("postgresql://u:senha-secreta@db.interno/db")),
    ):
        pass

    assert erro.value.__cause__ is None
    assert "senha-secreta" not in caplog.text
    assert "db.interno" not in caplog.text
    assert "OperationalError" in caplog.text


def test_erro_que_nao_e_do_banco_continua_propagando(monkeypatch):
    monkeypatch.setattr(banco.psycopg, "connect", lambda url, **kw: _ConexaoPsycopg())

    with pytest.raises(KeyError), banco.conexao(SecretStr("postgresql://u:p@h/db")):
        raise KeyError("bug de programação")
