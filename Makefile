# Atalhos do projeto. Rode `make` sem argumentos para ver a lista.
#
# Requisitos: GNU Make, uv (backend) e Node.js com npm (frontend).
# Funciona no Windows (cmd.exe ou PowerShell) e em Linux/macOS: os comandos usam
# só `cd` e `&&`.
#
# Variáveis que podem ser trocadas na linha de comando, por exemplo:
#   make backend PORTA_BACKEND=9000
#   make teste PYVER=3.13
#   make teste UV="py -m uv"

PYVER         ?= 3.12
HOST          ?= 127.0.0.1
PORTA_BACKEND ?= 8000

ifeq ($(OS),Windows_NT)
  NULO   := NUL
  PYTHON ?= py
else
  NULO   := /dev/null
  PYTHON ?= python3
endif

# Usa `uv` se ele estiver no PATH. Senão cai para `python -m uv`, que é o caso de
# quem instalou o uv com pip.
ifndef UV
  UV := $(if $(shell uv --version 2>$(NULO)),uv,$(PYTHON) -m uv)
endif

UV_RUN := $(UV) run --python $(PYVER)

.DEFAULT_GOAL := ajuda
.PHONY: ajuda teste backend frontend app

ajuda:
	@echo Alvos disponiveis:
	@echo   make teste     roda os testes do backend (pytest)
	@echo   make backend   sobe a API em http://$(HOST):$(PORTA_BACKEND) (docs em /api/docs)
	@echo   make frontend  sobe o frontend com Vite (instala as dependencias se faltarem)
	@echo   make app       sobe backend e frontend ao mesmo tempo

teste:
	cd backend && $(UV_RUN) pytest

backend:
	cd backend && $(UV_RUN) uvicorn monitor.main:app --reload --host $(HOST) --port $(PORTA_BACKEND)

# Instala as dependencias quando node_modules nao existe ou o package.json mudou.
frontend/node_modules: frontend/package.json frontend/package-lock.json
	cd frontend && npm install

frontend: frontend/node_modules
	cd frontend && npm run dev

# Os dois alvos rodam em paralelo (-j2). Encerre com Ctrl+C. No Windows, confira
# depois se nao sobrou um processo do uvicorn ou do node aberto.
app: frontend/node_modules
	$(MAKE) -j2 backend frontend
