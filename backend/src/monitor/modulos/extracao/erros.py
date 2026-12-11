"""Erros da extração.

As mensagens podem citar nomes de arquivo e de coluna, contagens e códigos.
Nunca citam o conteúdo de uma célula, porque ele pode ser dado pessoal.
"""


class ErroDeExtracao(Exception):
    codigo = "extracao"

    def __init__(self, mensagem: str, *, codigo: str | None = None) -> None:
        super().__init__(mensagem)
        if codigo is not None:
            self.codigo = codigo


class ErroDeArquivo(ErroDeExtracao):
    """Arquivo ausente, vazio, sem linhas ou corrompido."""

    codigo = "arquivo"


class ErroDeEsquema(ErroDeExtracao):
    """Cabeçalho diferente do esperado."""

    codigo = "esquema"

    def __init__(self, mensagem: str, faltando: tuple[str, ...] = ()) -> None:
        super().__init__(mensagem)
        self.faltando = faltando


class ErroDeCarga(ErroDeExtracao):
    """Falha ao gravar no repositório. A mensagem é genérica de propósito."""

    codigo = "falha_na_gravacao"
