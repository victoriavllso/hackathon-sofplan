"""Utilidades de texto compartilhadas."""

import re
import unicodedata
from typing import Final

SUBSTITUTO_CPF: Final = "[removido]"

_CPF: Final = re.compile(r"(?<!\d)\d{3}\.?\d{3}\.?\d{3}-?\d{2}(?!\d)")
_CPF_MASCARADO: Final = re.compile(r"\*{3}\.?\d{3}\.?\d{3}-?\*{2}")
_CONTROLE: Final = re.compile(r"[\x00-\x1f\x7f]")
_SUBLINHADOS: Final = re.compile(r"_{5,}")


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


def mascarar_cpf(texto: str) -> str:
    """Troca CPF (com ou sem pontuação, inclusive mascarado) por `[removido]`.

    Nomes de pessoas não são detectáveis por regra. Texto livre exibido ao usuário
    ou enviado ao LLM continua precisando de revisão humana.
    """
    return _CPF.sub(SUBSTITUTO_CPF, _CPF_MASCARADO.sub(SUBSTITUTO_CPF, texto))


def sanitizar_texto_livre(texto: str | None, limite: int) -> str:
    """Limpa texto livre (objeto do convênio, observação do gestor).

    1. Troca caracteres de controle por espaço.
    2. Corta tudo depois de 5 ou mais sublinhados (no arquivo de convênios, o que
       vem depois dessa marca não é o objeto e já trouxe nomes de pessoas).
    3. Mascara CPF, colapsa espaços e limita o tamanho.
    """
    if not texto:
        return ""
    sem_controle = _CONTROLE.sub(" ", texto)
    cortado = _SUBLINHADOS.split(sem_controle, maxsplit=1)[0]
    return " ".join(mascarar_cpf(cortado).split())[:limite]
