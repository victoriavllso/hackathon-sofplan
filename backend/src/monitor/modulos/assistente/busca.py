"""Busca por palavras (BM25) sobre os convênios do painel, sem dependência externa."""

import math
import re
import unicodedata
from collections import Counter

# Palavras que aparecem em quase toda pergunta e não ajudam a achar um convênio.
STOPWORDS = frozenset(
    [
        "a",
        "o",
        "as",
        "os",
        "de",
        "da",
        "do",
        "das",
        "dos",
        "e",
        "em",
        "no",
        "na",
        "nos",
        "nas",
        "um",
        "uma",
        "uns",
        "umas",
        "para",
        "por",
        "com",
        "sem",
        "que",
        "qual",
        "quais",
        "quanto",
        "quantos",
        "quanta",
        "quantas",
        "como",
        "onde",
        "quando",
        "se",
        "ao",
        "aos",
        "eu",
        "meu",
        "minha",
        "me",
        "esta",
        "este",
        "isso",
        "esse",
        "essa",
        "ja",
        "mais",
        "menos",
        "ou",
        "tem",
        "ha",
        "sao",
        "foi",
        "ser",
        "estao",
    ]
)

_TOKEN = re.compile(r"[a-z0-9]+")


def tokens(texto: str) -> list[str]:
    """Minúsculas, sem acento, sem stopwords e sem tokens de uma letra."""
    sem_acento = unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()
    return [t for t in _TOKEN.findall(sem_acento) if len(t) > 1 and t not in STOPWORDS]


class Indice:
    """BM25 Okapi. `buscar` devolve as posições dos documentos com pontuação > 0."""

    def __init__(self, docs: list[str], k1: float = 1.5, b: float = 0.75):
        self._docs = [Counter(tokens(d)) for d in docs]
        self._tamanhos = [sum(c.values()) for c in self._docs]
        self._media = (sum(self._tamanhos) / len(self._docs)) if self._docs else 0.0
        self._k1 = k1
        self._b = b
        n = len(self._docs)
        df = Counter(t for c in self._docs for t in c)
        # IDF com +1 para nunca ficar negativo em termos que aparecem em mais da metade.
        self._idf = {t: math.log((n - f + 0.5) / (f + 0.5) + 1) for t, f in df.items()}

    def _pontuar(self, termos: list[str], i: int) -> float:
        doc, tamanho = self._docs[i], self._tamanhos[i]
        total = 0.0
        for termo in termos:
            f = doc.get(termo, 0)
            if not f:
                continue
            norma = self._k1 * (1 - self._b + self._b * tamanho / (self._media or 1))
            total += self._idf[termo] * f * (self._k1 + 1) / (f + norma)
        return total

    def buscar(self, consulta: str, k: int | None = None) -> list[int]:
        termos = list(dict.fromkeys(tokens(consulta)))
        if not termos:
            return []
        pontos = [(self._pontuar(termos, i), i) for i in range(len(self._docs))]
        achados = sorted((p for p in pontos if p[0] > 0), key=lambda p: (-p[0], p[1]))
        posicoes = [i for _, i in achados]
        return posicoes if k is None else posicoes[:k]
