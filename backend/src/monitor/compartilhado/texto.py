"""Utilidades de texto compartilhadas."""

import unicodedata


def normalizar_texto(texto: str | None) -> str:
    """Maiúsculas, sem acento, sem BOM e com espaços colapsados.

    Serve para comparar rótulos (cabeçalhos de CSV, situações) sem depender de
    acentuação, caixa ou espaçamento.
    """
    if not texto:
        return ""
    sem_bom = texto.replace("\ufeff", "")
    decomposto = unicodedata.normalize("NFKD", sem_bom)
    sem_acento = "".join(c for c in decomposto if not unicodedata.combining(c))
    return " ".join(sem_acento.upper().split())
