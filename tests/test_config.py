from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.core import config


@pytest.fixture(autouse=True)
def clear_settings_cache():
    config.get_settings.cache_clear()
    yield
    config.get_settings.cache_clear()


def test_infisical_is_disabled_when_connection_settings_are_empty() -> None:
    assert config.get_infisical_connection() is None


def test_infisical_connection_reads_all_environment_settings(monkeypatch) -> None:
    monkeypatch.setenv("INFISICAL_CLIENT_ID", "test-client-id")
    monkeypatch.setenv("INFISICAL_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setenv("INFISICAL_PROJECT_ID", "test-project-id")
    monkeypatch.setenv("INFISICAL_ENVIRONMENT", "prod")
    monkeypatch.setenv("INFISICAL_SECRET_PATH", "/backend")
    monkeypatch.setenv("INFISICAL_SITE_URL", "https://app.infisical.com")

    assert config.get_infisical_connection() == config.InfisicalConnection(
        client_id="test-client-id",
        client_secret="test-client-secret",
        project_id="test-project-id",
        environment="prod",
        secret_path="/backend",
        site_url="https://app.infisical.com",
    )


def test_partial_infisical_configuration_is_rejected(monkeypatch) -> None:
    monkeypatch.setenv("INFISICAL_CLIENT_ID", "test-client-id")

    with pytest.raises(ValueError, match="INFISICAL_CLIENT_SECRET"):
        config.get_infisical_connection()


def test_fetch_infisical_secrets_authenticates_and_closes_client(monkeypatch) -> None:
    login = Mock()
    list_secrets = Mock(
        return_value=SimpleNamespace(
            secrets=[
                SimpleNamespace(
                    secretKey="DATABASE_URL",
                    secretValue="postgresql+psycopg://test/test",
                    secretValueHidden=False,
                )
            ]
        )
    )
    close = Mock()
    client = SimpleNamespace(
        auth=SimpleNamespace(universal_auth=SimpleNamespace(login=login)),
        secrets=SimpleNamespace(list_secrets=list_secrets),
        close=close,
    )
    client_factory = Mock(return_value=client)
    monkeypatch.setattr(config, "InfisicalSDKClient", client_factory)
    connection = config.InfisicalConnection(
        client_id="test-client-id",
        client_secret="test-client-secret",
        project_id="test-project-id",
        environment="prod",
        secret_path="/backend",
        site_url="https://app.infisical.com",
    )

    secrets = config.fetch_infisical_secrets(connection)

    client_factory.assert_called_once_with(host="https://app.infisical.com")
    login.assert_called_once_with(
        client_id="test-client-id",
        client_secret="test-client-secret",
    )
    list_secrets.assert_called_once_with(
        project_id="test-project-id",
        environment_slug="prod",
        secret_path="/backend",
        include_imports=False,
        view_secret_value=True,
    )
    close.assert_called_once_with()
    assert secrets == {"DATABASE_URL": "postgresql+psycopg://test/test"}


def test_infisical_settings_override_local_settings(monkeypatch) -> None:
    connection = config.InfisicalConnection(
        client_id="test-client-id",
        client_secret="test-client-secret",
        project_id="test-project-id",
        environment="prod",
        secret_path="/backend",
        site_url="https://app.infisical.com",
    )
    monkeypatch.setattr(config, "get_infisical_connection", lambda: connection)
    monkeypatch.setattr(
        config,
        "fetch_infisical_secrets",
        lambda _: {
            "DATABASE_URL": "sqlite:///from-infisical.db",
            "JWT_SECRET_KEY": "infisical-test-jwt-secret",
            "JWT_ACCESS_TOKEN_EXPIRE_MINUTES": "45",
        },
    )

    settings = config.get_settings()

    assert settings.database_url == "sqlite:///from-infisical.db"
    assert settings.jwt_secret_key == "infisical-test-jwt-secret"
    assert settings.jwt_access_token_expire_minutes == 45


def test_app_lifespan_initializes_and_closes_database(monkeypatch) -> None:
    from fastapi.testclient import TestClient

    from app import main

    settings = SimpleNamespace(database_url="sqlite:///startup-test.db")
    get_settings = Mock(return_value=settings)
    initialize_database = Mock()
    close_database = Mock()
    monkeypatch.setattr(main, "get_settings", get_settings)
    monkeypatch.setattr(main, "initialize_database", initialize_database)
    monkeypatch.setattr(main, "close_database", close_database)

    with TestClient(main.app):
        pass

    get_settings.assert_called_once_with()
    initialize_database.assert_called_once_with(settings.database_url)
    close_database.assert_called_once_with()


def test_missing_required_infisical_secret_fails_startup(monkeypatch) -> None:
    connection = config.InfisicalConnection(
        client_id="test-client-id",
        client_secret="test-client-secret",
        project_id="test-project-id",
        environment="prod",
        secret_path="/backend",
        site_url="https://app.infisical.com",
    )
    monkeypatch.setattr(config, "get_infisical_connection", lambda: connection)
    monkeypatch.setattr(
        config,
        "fetch_infisical_secrets",
        lambda _: {"DATABASE_URL": "sqlite:///from-infisical.db"},
    )

    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        config.get_settings()
