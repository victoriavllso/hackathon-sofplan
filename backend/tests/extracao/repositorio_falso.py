"""Repositório de carga em memória, com a mesma semântica prometida ao Postgres.

Contrato (vale também para o repositório real, quando o banco existir):
- tudo ou nada: se algo falha no meio, o estado anterior fica intacto;
- idempotente: gravar o mesmo recorte duas vezes não duplica nada
  (convênios por `nr_convenio`, ordens por `(nr_convenio, numero_ob)`);
- sem apagar: nada que já estava gravado some por causa de uma nova carga.
"""

from monitor.modulos.extracao.servico import ResultadoExtracao


class RepositorioEmMemoria:
    def __init__(self, falha: Exception | None = None) -> None:
        self.convenios: dict[str, object] = {}
        self.ordens: dict[tuple[str, str], object] = {}
        self.cargas: list[dict[str, object]] = []
        self.chamadas = 0
        self._falha = falha

    def gravar_carga(self, resultado: ResultadoExtracao) -> int:
        self.chamadas += 1
        # "transação": trabalha em cópias e só publica no fim
        convenios = dict(self.convenios)
        ordens = dict(self.ordens)
        for convenio in resultado.convenios:
            convenios[convenio.nr_convenio] = convenio
        if self._falha is not None:
            raise self._falha  # falha no meio: nada foi publicado
        for ordem in resultado.ordens:
            ordens[(ordem.nr_convenio, ordem.numero_ob)] = ordem
        self.convenios, self.ordens = convenios, ordens
        self.cargas.append({"data_recorte": resultado.data_recorte})
        return len(self.cargas)
