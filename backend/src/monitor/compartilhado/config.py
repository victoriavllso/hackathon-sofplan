from datetime import date
from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/.env, independente do diretório de onde o processo foi iniciado.
ARQUIVO_ENV = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ARQUIVO_ENV,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # SecretStr: a URL tem a senha e não pode aparecer em repr, log ou traceback.
    database_url: SecretStr
    data_referencia: date
    municipio_padrao_siafi: str
    # Assistente de IA. Sem chave, o assistente responde com o template.
    anthropic_api_key: SecretStr | None = None
    llm_modelo: str = "claude-haiku-5-5"


@lru_cache
def obter_settings() -> Settings:
    return Settings()
