from dataclasses import dataclass
from functools import lru_cache

from infisical_sdk import InfisicalSDKClient
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str
    frontend_origins: str = "http://localhost:5173"
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.frontend_origins.split(",") if origin.strip()]


class InfisicalEnvironment(BaseSettings):
    client_id: str | None = None
    client_secret: str | None = None
    project_id: str | None = None
    environment: str | None = None
    secret_path: str | None = None
    site_url: str | None = None

    model_config = SettingsConfigDict(
        env_prefix="INFISICAL_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@dataclass(frozen=True)
class InfisicalConnection:
    client_id: str
    client_secret: str
    project_id: str
    environment: str
    secret_path: str
    site_url: str


def _required_infisical_value(value: str | None, name: str) -> str:
    if value is None or not value.strip():
        raise ValueError(f"{name} must be set when Infisical is configured.")
    return value.strip()


def get_infisical_connection() -> InfisicalConnection | None:
    configured = InfisicalEnvironment()
    values = (
        configured.client_id,
        configured.client_secret,
        configured.project_id,
        configured.environment,
        configured.secret_path,
        configured.site_url,
    )
    if not any(value and value.strip() for value in values):
        return None

    return InfisicalConnection(
        client_id=_required_infisical_value(configured.client_id, "INFISICAL_CLIENT_ID"),
        client_secret=_required_infisical_value(
            configured.client_secret, "INFISICAL_CLIENT_SECRET"
        ),
        project_id=_required_infisical_value(configured.project_id, "INFISICAL_PROJECT_ID"),
        environment=_required_infisical_value(
            configured.environment, "INFISICAL_ENVIRONMENT"
        ),
        secret_path=_required_infisical_value(
            configured.secret_path, "INFISICAL_SECRET_PATH"
        ),
        site_url=_required_infisical_value(configured.site_url, "INFISICAL_SITE_URL"),
    )


def fetch_infisical_secrets(connection: InfisicalConnection) -> dict[str, str]:
    client = InfisicalSDKClient(host=connection.site_url)
    try:
        client.auth.universal_auth.login(
            client_id=connection.client_id,
            client_secret=connection.client_secret,
        )
        response = client.secrets.list_secrets(
            project_id=connection.project_id,
            environment_slug=connection.environment,
            secret_path=connection.secret_path,
            include_imports=False,
            view_secret_value=True,
        )
        secrets: dict[str, str] = {}
        for secret in response.secrets:
            if secret.secretValueHidden:
                raise RuntimeError(
                    f"Infisical did not return the value for secret '{secret.secretKey}'. "
                    "Check the machine identity's read permissions."
                )
            secrets[secret.secretKey] = secret.secretValue
        return secrets
    finally:
        client.close()


_RUNTIME_SECRET_FIELDS = {
    "DATABASE_URL": "database_url",
    "JWT_SECRET_KEY": "jwt_secret_key",
    "FRONTEND_ORIGINS": "frontend_origins",
    "JWT_ALGORITHM": "jwt_algorithm",
    "JWT_ACCESS_TOKEN_EXPIRE_MINUTES": "jwt_access_token_expire_minutes",
}


@lru_cache
def get_settings() -> Settings:
    connection = get_infisical_connection()
    if connection is None:
        return Settings()

    secrets = fetch_infisical_secrets(connection)
    required_secrets = ("DATABASE_URL", "JWT_SECRET_KEY")
    missing_secrets = [
        name for name in required_secrets if not secrets.get(name, "").strip()
    ]
    if missing_secrets:
        raise RuntimeError(
            "Infisical is missing required backend secrets: "
            + ", ".join(missing_secrets)
        )

    settings_values = {
        setting_name: secrets[secret_name]
        for secret_name, setting_name in _RUNTIME_SECRET_FIELDS.items()
        if secret_name in secrets
    }
    return Settings(**settings_values)