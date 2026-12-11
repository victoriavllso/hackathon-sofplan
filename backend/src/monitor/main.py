from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException

from monitor.compartilhado.db import Conexao, obter_conexao
from monitor.modulos.assistente.rota import router as assistente_router
from monitor.modulos.convenios import servico as convenios
from monitor.modulos.entes import servico as entes

app = FastAPI(title="Monitor de Repasses")
app.include_router(assistente_router)

ConexaoDep = Annotated[Conexao, Depends(obter_conexao)]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/db")
def health_db(conn: ConexaoDep) -> dict[str, int]:
    return {"convenios": convenios.contar(conn)}


@app.get("/entes/{cod_siafi}")
def obter_ente(cod_siafi: str, conn: ConexaoDep):
    ente = entes.obter(conn, cod_siafi)
    if ente is None:
        raise HTTPException(status_code=404, detail="Ente não encontrado")
    return ente


@app.get("/painel/{cod_siafi}")
def painel(cod_siafi: str, conn: ConexaoDep):
    resultado = convenios.painel(conn, cod_siafi)
    if resultado is None:
        raise HTTPException(status_code=404, detail="Ente não encontrado")
    return resultado


@app.get("/convenios/{nr_convenio}")
def detalhe_convenio(nr_convenio: str, conn: ConexaoDep):
    resultado = convenios.detalhe(conn, nr_convenio)
    if resultado is None:
        raise HTTPException(status_code=404, detail="Convênio não encontrado")
    return resultado
