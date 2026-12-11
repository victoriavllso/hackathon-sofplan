"""Serviço de carga: extrai, grava por um repositório e protege o que já existe.

O repositório aqui é falso. Estes testes verificam o serviço e o contrato do
repositório. A implementação com Postgres ainda não existe (o banco não foi criado).
"""

import logging
from datetime import date
from decimal import Decimal

import pytest
from ajudantes_extracao import FILTRO, criar_par, linha_conv, linha_ob
from repositorio_falso import RepositorioEmMemoria

from monitor.modulos.extracao.servico import (
    ErroDeArquivo,
    ErroDeCarga,
    ErroDeExtracao,
    executar_carga,
)


def _carregar(tmp_path, repositorio, convenios, ordens=None, **kw):
    conv, ob = criar_par(tmp_path, convenios, ordens)
    return executar_carga(
        arquivo_convenios=conv,
        arquivo_ordens=ob,
        filtro=FILTRO,
        repositorio=repositorio,
        **kw,
    )


def test_grava_e_devolve_o_resumo_da_carga(tmp_path):
    convenios = [
        linha_conv(nr="1"),
        linha_conv(nr="2"),
        linha_conv(nr="3", codigo="123.456.789-09", tipo="Pessoa Física"),
        linha_conv(nr="4", global_="abc"),
        linha_conv(nr="5", siafi="9999"),
    ]
    repositorio = RepositorioEmMemoria()

    resumo = _carregar(tmp_path, repositorio, convenios, [linha_ob(nr="1")])

    assert resumo.carga_id == 1
    assert resumo.data_recorte == date(2026, 12, 4)
    assert resumo.linhas_lidas == 5
    assert resumo.linhas_gravadas == 2
    assert resumo.linhas_descartadas_pf == 1
    assert resumo.linhas_rejeitadas == 1
    assert resumo.ordens_gravadas == 1
    assert set(repositorio.convenios) == {"1", "2"}


def test_erro_de_extracao_nao_toca_no_repositorio(tmp_path):
    repositorio = RepositorioEmMemoria()
    conv, ob = criar_par(tmp_path, [linha_conv()])
    conv.write_bytes(b"")

    with pytest.raises(ErroDeArquivo):
        executar_carga(
            arquivo_convenios=conv, arquivo_ordens=ob, filtro=FILTRO, repositorio=repositorio
        )

    assert repositorio.chamadas == 0


def test_carga_sem_nenhum_convenio_valido_nao_chega_ao_repositorio(tmp_path):
    repositorio = RepositorioEmMemoria()

    with pytest.raises(ErroDeExtracao):
        _carregar(tmp_path, repositorio, [linha_conv(global_="abc")])

    assert repositorio.chamadas == 0


# -------------------------------------------------------------- idempotência
def test_rodar_a_mesma_carga_duas_vezes_nao_duplica_nada(tmp_path):
    repositorio = RepositorioEmMemoria()
    convenios = [linha_conv(nr="1"), linha_conv(nr="2")]
    ordens = [linha_ob(nr="1", numero="OB1"), linha_ob(nr="2", numero="OB2")]

    _carregar(tmp_path, repositorio, convenios, ordens)
    primeiro = (dict(repositorio.convenios), dict(repositorio.ordens))
    _carregar(tmp_path, repositorio, convenios, ordens)

    assert (repositorio.convenios, repositorio.ordens) == primeiro
    assert len(repositorio.convenios) == 2
    assert len(repositorio.ordens) == 2


def test_nova_carga_atualiza_o_que_mudou_sem_apagar_o_resto(tmp_path):
    repositorio = RepositorioEmMemoria()
    _carregar(tmp_path, repositorio, [linha_conv(nr="1"), linha_conv(nr="2")])

    _carregar(tmp_path, repositorio, [linha_conv(nr="1", liberado="1,00")])

    assert repositorio.convenios["1"].valor_liberado == Decimal("1.00")
    assert "2" in repositorio.convenios  # não some só porque saiu do último arquivo


# ------------------------------------------------------------ falha na gravação
def test_falha_do_repositorio_nao_altera_o_que_ja_estava_gravado(tmp_path):
    repositorio = RepositorioEmMemoria()
    _carregar(tmp_path, repositorio, [linha_conv(nr="1")])
    antes = (dict(repositorio.convenios), dict(repositorio.ordens), list(repositorio.cargas))
    repositorio._falha = RuntimeError("boom")

    with pytest.raises(ErroDeCarga):
        _carregar(tmp_path, repositorio, [linha_conv(nr="1", liberado="1,00"), linha_conv(nr="2")])

    assert (repositorio.convenios, repositorio.ordens, repositorio.cargas) == antes


def test_falha_do_repositorio_nao_vaza_detalhes_internos(tmp_path, caplog):
    segredo = "postgresql://usuario:senha-secreta@db.interno:5432/monitor"
    repositorio = RepositorioEmMemoria(falha=RuntimeError(f"conexão recusada: {segredo}"))
    caplog.set_level(logging.DEBUG)

    with pytest.raises(ErroDeCarga) as erro:
        _carregar(tmp_path, repositorio, [linha_conv()])

    assert "senha-secreta" not in str(erro.value)
    assert "senha-secreta" not in caplog.text
    assert isinstance(erro.value.__cause__, RuntimeError)  # a causa fica para depuração


def test_erro_de_carga_e_um_erro_de_extracao_com_codigo_proprio(tmp_path):
    repositorio = RepositorioEmMemoria(falha=ValueError("x"))

    with pytest.raises(ErroDeExtracao) as erro:
        _carregar(tmp_path, repositorio, [linha_conv()])

    assert erro.value.codigo == "falha_na_gravacao"
