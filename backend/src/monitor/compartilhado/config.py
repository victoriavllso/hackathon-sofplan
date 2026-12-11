"""Configuração por variáveis de ambiente.

Os segredos (`SecretStr`) não aparecem em `repr`, `str`, `model_dump` nem nas
mensagens de erro de validação. Variável vazia vale como ausente, porque a Vercel
pode entregar uma variável cadastrada porém vazia.

A ausência de `ANTHROPIC_API_KEY` ou de `DATABASE_URL` não derruba a aplicação:
o assistente responde por template e as rotas que precisam do banco respondem 503.
"""

from __future__ import annotations

from datetime import date
from functools import lru_cache
from typing import Any, Final, Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

TAMANHO_MINIMO_SEGREDO: Final = 32


class Configuracao(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    ambiente: Literal["dev", "prod"] = "dev"

    database_url: SecretStr | None = None
    data_referencia: date | None = None
    municipio_padrao_siafi: str = Field("8105", pattern=r"^\d{1,10}$")
    municipio_padrao_ibge: str = Field("4205407", pattern=r"^\d{7}$")
    portal_transparencia_download_base: str | None = None

    anthropic_api_key: SecretStr | None = None
    llm_modelo: str = Field("claude-haiku-5-5", pattern=r"^[A-Za-z0-9._-]{1,64}$")

    # Login mockado da demonstração. Não é um mecanismo de produção.
    auth_segredo: SecretStr | None = None
    auth_senha_demo: SecretStr | None = None
    auth_expira_minutos: int = Field(60, ge=5, le=480)

    @field_validator(
        "database_url",
        "data_referencia",
        "portal_transparencia_download_base",
        "anthropic_api_key",
        "auth_segredo",
        "auth_senha_demo",
        mode="before",
    )
    @classmethod
    def _vazio_vira_none(cls, valor: Any) -> Any:
        if isinstance(valor, str) and not valor.strip():
            return None
        return valor

    @field_validator("database_url")
    @classmethod
    def _so_postgres(cls, valor: SecretStr | None) -> SecretStr | None:
        if valor is not None and not valor.get_secret_value().startswith(
            ("postgresql://", "postgres://")
        ):
            raise ValueError("DATABASE_URL deve começar com postgresql://")
        return valor

    @property
    def em_producao(self) -> bool:
        return self.ambiente == "prod"

    @property
    def auth_configurada(self) -> bool:
        """Só autentica com segredo forte e senha da demonstração definidos."""
        segredo = self.auth_segredo.get_secret_value() if self.auth_segredo else ""
        return len(segredo) >= TAMANHO_MINIMO_SEGREDO and self.auth_senha_demo is not None


@lru_cache
def obter_configuracao() -> Configuracao:
    return Configuracao()
