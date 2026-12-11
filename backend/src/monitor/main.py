"""Aplicação FastAPI do Monitor de Repasses.

Todas as rotas ficam sob `/api` (decisão de deploy na Vercel). `GET /health` sem o
prefixo responde 404.
"""

from fastapi import APIRouter, FastAPI

from monitor.compartilhado.api import instalar_tratamento_de_erros, saude
from monitor.compartilhado.seguranca import MiddlewareSeguranca
from monitor.modulos.acesso.rota import roteador as rotas_acesso
from monitor.modulos.acompanhamento.rota import roteador as rotas_acompanhamento
from monitor.modulos.assistente.rota import roteador as rotas_assistente
from monitor.modulos.convenios.rota import roteador as rotas_convenios

PREFIXO_API = "/api"

DESCRICAO = (
    "Semáforo de risco dos convênios federais de um município, com o valor em R$ "
    "sob risco. A cor, o motivo, os prazos, os percentuais e os valores são "
    "calculados aqui; o front só exibe. A execução é medida pelo valor liberado "
    "pela União (proxy), que não mede o avanço físico da obra. O login é "
    "mockado, apenas para a demonstração."
)


def criar_app() -> FastAPI:
    app = FastAPI(
        title="Monitor de Repasses",
        version="0.1.0",
        description=DESCRICAO,
        docs_url=f"{PREFIXO_API}/docs",
        redoc_url=None,
        openapi_url=f"{PREFIXO_API}/openapi.json",
    )
    app.add_middleware(MiddlewareSeguranca)
    instalar_tratamento_de_erros(app)

    api = APIRouter(prefix=PREFIXO_API)
    for roteador in (
        saude,
        rotas_acesso,
        rotas_convenios,
        rotas_acompanhamento,
        rotas_assistente,
    ):
        api.include_router(roteador)
    app.include_router(api)
    return app


app = criar_app()
