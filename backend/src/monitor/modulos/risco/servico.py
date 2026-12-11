from collections.abc import Iterable

ORDEM_COR = {"VERMELHO": 0, "AMARELO": 1, "VERDE": 2}


def ordenar(convenios: Iterable[dict]) -> list[dict]:
    """Vermelho, amarelo, verde; dentro da cor, o que vence primeiro."""
    return sorted(
        convenios,
        key=lambda c: (ORDEM_COR[c["cor"]], c["dias_para_vencer"], c["nr_convenio"]),
    )
