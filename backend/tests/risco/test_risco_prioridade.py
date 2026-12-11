"""A ordem das regras fica documentada aqui.

Cada caso monta um convênio que satisfaz duas regras ao mesmo tempo e confere
que vence a primeira da ordem. Depois neutraliza o que faz a vencedora disparar
e confere que a regra seguinte passa a valer. Isso prova que o caso não é
vazio: as duas regras realmente se aplicavam.
"""

from datetime import date

import pytest

from monitor.modulos.risco.servico import ORDEM_REGRAS, Cor, classificar

REF = date(2026, 12, 11)


def test_ordem_das_regras_e_a_do_banco_final():
    assert ORDEM_REGRAS == ("R1", "R1b", "R2", "R3", "R4", "R5", "R6")


# (id, cenário com duas regras verdadeiras, vencedora, ajuste que anula a vencedora, segunda)
CASOS = [
    (
        "R1 antes de R1b",
        {"situacao": "INADIMPLENTE", "dias": -10},
        "R1",
        {"situacao": "EM EXECUÇÃO"},
        "R1b",
    ),
    (
        "R1 antes de R2",
        {"situacao": "INADIMPLENTE", "dias": 30, "decorrido": 100, "pct": "0.50"},
        "R1",
        {"situacao": "EM EXECUÇÃO"},
        "R2",
    ),
    (
        # A R1b é amarela e a R3 é vermelha, mas a R1b vem primeiro na ordem do
        # banco-final.md ("entra logo depois da R1"). Convênio vencido, ainda
        # dentro do prazo estimado de prestação, não vira vermelho pela R3.
        "R1b antes de R3, mesmo a R3 sendo vermelha",
        {"dias": -10, "decorrido": 100, "pct": "0.60", "sem_lib": 400},
        "R1b",
        {"dias": 172},
        "R3",
    ),
    (
        "R2 antes de R3 (o prazo é o motivo mais forte)",
        {"dias": 30, "decorrido": 100, "pct": "0.50", "sem_lib": 200},
        "R2",
        {"dias": 172},
        "R3",
    ),
    (
        "R2 antes de R4 (vermelho vence amarelo)",
        {"dias": 30, "decorrido": 100, "pct": "0.30"},
        "R2",
        {"dias": 100},
        "R4",
    ),
    (
        "R3 antes de R4 (vermelho vence amarelo)",
        {"dias": 100, "decorrido": 100, "pct": "0.30", "sem_lib": 200},
        "R3",
        {"sem_lib": 30},
        "R4",
    ),
    (
        "R4 antes de R5",
        {"dias": 100, "decorrido": 900, "pct": "0.30"},
        "R4",
        {"dias": 172},
        "R5",
    ),
]


@pytest.mark.parametrize(
    ("cenario", "vencedora", "ajuste", "segunda"),
    [pytest.param(c, v, a, s, id=i) for i, c, v, a, s in CASOS],
)
def test_prioridade_entre_regras_simultaneas(fabricar, cenario, vencedora, ajuste, segunda):
    assert classificar(fabricar(**cenario), REF).regra == vencedora
    assert classificar(fabricar(**{**cenario, **ajuste}), REF).regra == segunda


def test_r1_vence_todas_as_outras_juntas(fabricar):
    convenio = fabricar(situacao="INADIMPLENTE", dias=30, decorrido=900, pct="0.10", sem_lib=400)

    avaliacao = classificar(convenio, REF)

    assert (avaliacao.cor, avaliacao.regra) == (Cor.VERMELHO, "R1")
