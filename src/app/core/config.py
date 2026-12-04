import re
from typing import Optional
from pydantic import field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """
    Configurações da aplicação carregadas automaticamente de variáveis de ambiente
    ou de um arquivo `.env`.
    """

    database_url: str = "postgresql://user:pass@localhost:5432/db"
    webhook_api_key: str
    callmebot_user: str

    pluggy_client_id: str
    pluggy_client_secret: str
    pluggy_item_id_santander: str
    pluggy_item_id_itau: str
    pluggy_account_id_santander: Optional[str] = None
    pluggy_account_id_itau: Optional[str] = None
    pluggy_api_base_url: str = "https://api.pluggy.ai"

    @field_validator("database_url", mode="before")
    @classmethod
    def assemble_db_connection(cls, v: str) -> str:
        """
        Normaliza a string de conexão do banco removendo aspas externas e padronizando
        o esquema para `postgresql://` (usado pelo `psycopg2` no modo síncrono e
        convertido para `postgresql+asyncpg://` no modo assíncrono).

        Args:
            v: Valor bruto da variável `DATABASE_URL`.

        Returns:
            URL normalizada pronta para o SQLAlchemy.
        """
        if not v:
            return v
        v = v.strip().strip("\"'").strip()
        return re.sub(r"^postgres(?:ql)?(?:\+\w+)?://", "postgresql://", v)

    @field_validator("pluggy_account_id_santander", "pluggy_account_id_itau", mode="before")
    @classmethod
    def normalize_optional_account_id(cls, v: Optional[str]) -> Optional[str]:
        """
        Converte strings vazias ou com apenas espaços em `None` nos overrides de conta Pluggy.

        Args:
            v: Valor opcional da variável `PLUGGY_ACCOUNT_ID_*`.

        Returns:
            String sem espaços nas pontas ou `None` quando vazia.
        """
        if v is None:
            return None
        cleaned = str(v).strip()
        return cleaned or None

    @field_validator("pluggy_api_base_url", mode="before")
    @classmethod
    def normalize_pluggy_base_url(cls, v: str) -> str:
        """
        Remove espaços e barra final excedente da URL base da API Meu Pluggy.

        Args:
            v: URL base informada via ambiente ou valor padrão.

        Returns:
            URL base normalizada sem barra final.
        """
        if not v:
            return "https://api.pluggy.ai"
        return str(v).strip().rstrip("/")

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
